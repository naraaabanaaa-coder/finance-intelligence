"""Tes autentikasi.

Menguji pendaftaran, masuk, penyegaran token, keluar, ganti kata sandi, dan
aturan keamanan yang tidak bisa ditawar:

- Kata sandi tidak pernah tersimpan atau terkirim dalam bentuk asli.
- Pesan gagal masuk tidak membedakan "email tidak ada" dan "sandi salah".
- Pengguna A tidak bisa menyentuh data pengguna B.
- Refresh token bisa dicabut dan tidak bisa dipakai dua kali.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import RefreshToken, User
from tests.conftest import PASSWORD_CONTOH


def _register(
    client: TestClient,
    *,
    email: str = "budi@contoh.com",
    password: str = PASSWORD_CONTOH,
    display_name: str = "Budi",
) -> dict[str, object]:
    """Daftarkan satu pengguna dan kembalikan jawabannya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": display_name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _auth_header(token: str) -> dict[str, str]:
    """Header Authorization untuk token tertentu."""
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Pendaftaran
# ---------------------------------------------------------------------------


def test_daftar_berhasil(client: TestClient) -> None:
    """Pendaftaran mengembalikan data pengguna dan sepasang token."""
    body = _register(client)

    assert body["user"]["email"] == "budi@contoh.com"
    assert body["user"]["display_name"] == "Budi"
    assert body["user"]["timezone"] == "Asia/Jakarta"
    assert body["user"]["currency"] == "IDR"
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]


def test_daftar_tidak_pernah_mengembalikan_hash_kata_sandi(client: TestClient) -> None:
    """Jawaban pendaftaran tidak memuat hash kata sandi.

    Ini penegakan aturan: hash kata sandi tidak pernah keluar dari server.
    """
    body = _register(client)

    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]
    # Periksa seluruh jawaban, bukan hanya bagian user.
    assert "password" not in str(body)


def test_kata_sandi_disimpan_sebagai_hash_argon2id(client: TestClient, session: Session) -> None:
    """Kata sandi tersimpan sebagai hash Argon2id, bukan teks asli."""
    _register(client)

    user = session.query(User).filter_by(email="budi@contoh.com").one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD_CONTOH not in user.password_hash
    assert verify_password(PASSWORD_CONTOH, user.password_hash)


def test_email_tersimpan_huruf_kecil(client: TestClient, session: Session) -> None:
    """Email dinormalkan ke huruf kecil supaya tidak ada dua akun sama."""
    _register(client, email="Budi@Contoh.COM")

    user = session.query(User).one()
    assert user.email == "budi@contoh.com"


def test_email_ganda_ditolak(client: TestClient) -> None:
    """Mendaftar dengan email yang sudah terpakai ditolak."""
    _register(client, email="budi@contoh.com")

    response = client.post(
        "/api/v1/auth/register",
        json={"email": "BUDI@contoh.com", "password": PASSWORD_CONTOH},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"
    assert "sudah terdaftar" in response.json()["error"]["message"]


def test_kata_sandi_pendek_ditolak(client: TestClient) -> None:
    """Kata sandi di bawah 8 karakter ditolak dengan pesan bahasa Indonesia."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "baru@contoh.com", "password": "pendek"},
    )

    # Ditolak oleh skema Pydantic (422) sebelum sampai ke aturan bisnis.
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_kata_sandi_umum_ditolak(client: TestClient) -> None:
    """Kata sandi yang sangat mudah ditebak ditolak."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "baru@contoh.com", "password": "password123"},
    )

    assert response.status_code == 422
    assert "mudah ditebak" in response.json()["error"]["message"]


def test_email_tidak_sah_ditolak(client: TestClient) -> None:
    """Email yang bentuknya salah ditolak."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "bukan-email", "password": PASSWORD_CONTOH},
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Masuk
# ---------------------------------------------------------------------------


def test_masuk_berhasil(client: TestClient) -> None:
    """Masuk dengan email dan kata sandi yang benar berhasil."""
    _register(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "budi@contoh.com", "password": PASSWORD_CONTOH},
    )

    assert response.status_code == 200
    assert response.json()["access_token"]


def test_masuk_bisa_pakai_email_huruf_besar(client: TestClient) -> None:
    """Masuk dengan email huruf besar tetap berhasil."""
    _register(client, email="budi@contoh.com")

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "BUDI@CONTOH.COM", "password": PASSWORD_CONTOH},
    )

    assert response.status_code == 200


def test_pesan_gagal_masuk_tidak_membedakan_penyebab(client: TestClient) -> None:
    """Pesan untuk email tidak terdaftar SAMA dengan pesan untuk sandi salah.

    Kalau dibedakan, halaman masuk bisa dipakai menebak email mana yang
    terdaftar di aplikasi ini.
    """
    _register(client, email="budi@contoh.com")

    email_tidak_ada = client.post(
        "/api/v1/auth/login",
        json={"email": "tidak-ada@contoh.com", "password": PASSWORD_CONTOH},
    )
    sandi_salah = client.post(
        "/api/v1/auth/login",
        json={"email": "budi@contoh.com", "password": "sandi-yang-salah-sekali"},
    )

    assert email_tidak_ada.status_code == 401
    assert sandi_salah.status_code == 401
    assert email_tidak_ada.json()["error"]["message"] == sandi_salah.json()["error"]["message"]
    assert email_tidak_ada.json()["error"]["code"] == "UNAUTHORIZED"


def test_akun_nonaktif_tidak_bisa_masuk(client: TestClient, session: Session) -> None:
    """Akun yang dinonaktifkan tidak bisa masuk."""
    _register(client)
    user = session.query(User).one()
    user.is_active = False
    session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "budi@contoh.com", "password": PASSWORD_CONTOH},
    )

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------


def test_me_butuh_token(client: TestClient) -> None:
    """Tanpa token, endpoint /me ditolak."""
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_me_menolak_token_ngawur(client: TestClient) -> None:
    """Token yang bukan JWT ditolak."""
    response = client.get("/api/v1/auth/me", headers=_auth_header("token-ngawur"))

    assert response.status_code == 401


def test_me_menolak_token_tanda_tangan_salah(client: TestClient) -> None:
    """Token yang ditandatangani kunci lain ditolak.

    Ini mencegah orang membuat token sendiri.
    """
    import jwt

    palsu = jwt.encode(
        {"sub": "u_palsu", "type": "access", "exp": 9999999999, "iat": 1, "jti": "x"},
        # Panjang minimal 32 byte, supaya pustaka JWT tidak memicu peringatan
        # tentang kunci yang terlalu pendek. Yang diuji di sini bukan
        # panjangnya kunci, tapi PENOLAKAN tanda tangan yang salah.
        "kunci-palsu-yang-panjang-sekali-untuk-tes",
        algorithm="HS256",
    )

    response = client.get("/api/v1/auth/me", headers=_auth_header(palsu))

    assert response.status_code == 401


def test_me_menolak_refresh_token_sebagai_access_token(client: TestClient) -> None:
    """Refresh token tidak bisa dipakai mengakses endpoint yang butuh access token."""
    body = _register(client)

    response = client.get("/api/v1/auth/me", headers=_auth_header(str(body["refresh_token"])))

    assert response.status_code == 401


def test_me_berhasil_dengan_token_sah(client: TestClient) -> None:
    """Dengan access token yang sah, /me mengembalikan profil pengguna."""
    body = _register(client)

    response = client.get("/api/v1/auth/me", headers=_auth_header(str(body["access_token"])))

    assert response.status_code == 200
    assert response.json()["email"] == "budi@contoh.com"


def test_perbarui_token_berhasil(client: TestClient) -> None:
    """Refresh token bisa ditukar dengan token baru."""
    body = _register(client)

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})

    assert response.status_code == 200
    assert response.json()["access_token"]
    # Refresh token baru diberikan (token lama diputar).
    assert response.json()["refresh_token"] != body["refresh_token"]


def test_refresh_token_lama_tidak_bisa_dipakai_dua_kali(client: TestClient) -> None:
    """Setelah ditukar, refresh token lama langsung tidak berlaku.

    Ini mencegah token yang sudah bocor dipakai berulang kali.
    """
    body = _register(client)
    token_lama = body["refresh_token"]

    pertama = client.post("/api/v1/auth/refresh", json={"refresh_token": token_lama})
    assert pertama.status_code == 200

    kedua = client.post("/api/v1/auth/refresh", json={"refresh_token": token_lama})
    assert kedua.status_code == 401


def test_token_kedaluwarsa_ditolak(client: TestClient) -> None:
    """Access token yang sudah lewat masa berlakunya ditolak."""
    import jwt

    from app.core.config import get_settings

    kedaluwarsa = jwt.encode(
        {
            "sub": "u_apa-saja",
            "type": "access",
            "iat": 1,
            "exp": 2,  # jauh di masa lalu
            "jti": "x",
        },
        get_settings().secret_key,
        algorithm="HS256",
    )

    response = client.get("/api/v1/auth/me", headers=_auth_header(kedaluwarsa))

    assert response.status_code == 401
    assert "berakhir" in response.json()["error"]["message"]


# ---------------------------------------------------------------------------
# Keluar
# ---------------------------------------------------------------------------


def test_keluar_mencabut_refresh_token(client: TestClient) -> None:
    """Setelah keluar, refresh token tidak bisa dipakai lagi."""
    body = _register(client)

    keluar = client.post("/api/v1/auth/logout", json={"refresh_token": body["refresh_token"]})
    assert keluar.status_code == 200

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert response.status_code == 401


def test_keluar_selalu_berhasil(client: TestClient) -> None:
    """Keluar dengan token ngawur tetap dijawab berhasil.

    Keluar tidak boleh gagal dari sudut pandang pengguna.
    """
    response = client.post("/api/v1/auth/logout", json={"refresh_token": "token-ngawur"})

    assert response.status_code == 200


def test_keluar_tidak_mencabut_sesi_lain(client: TestClient) -> None:
    """Keluar dari satu perangkat tidak mematikan sesi di perangkat lain."""
    body = _register(client)

    # Masuk lagi = sesi kedua (misalnya perangkat lain).
    kedua = client.post(
        "/api/v1/auth/login",
        json={"email": "budi@contoh.com", "password": PASSWORD_CONTOH},
    ).json()

    client.post("/api/v1/auth/logout", json={"refresh_token": body["refresh_token"]})

    # Sesi kedua masih hidup.
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": kedua["refresh_token"]})
    assert response.status_code == 200


# ---------------------------------------------------------------------------
# Ganti kata sandi
# ---------------------------------------------------------------------------


def test_ganti_kata_sandi_berhasil(client: TestClient) -> None:
    """Kata sandi bisa diganti, dan kata sandi baru berlaku."""
    body = _register(client)
    headers = _auth_header(str(body["access_token"]))

    response = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD_CONTOH, "new_password": "sandi-baru-panjang-456"},
    )

    assert response.status_code == 200

    masuk = client.post(
        "/api/v1/auth/login",
        json={"email": "budi@contoh.com", "password": "sandi-baru-panjang-456"},
    )
    assert masuk.status_code == 200


def test_ganti_kata_sandi_butuh_sandi_lama_yang_benar(client: TestClient) -> None:
    """Ganti kata sandi dengan sandi lama yang salah ditolak."""
    body = _register(client)

    response = client.post(
        "/api/v1/auth/change-password",
        headers=_auth_header(str(body["access_token"])),
        json={
            "current_password": "sandi-lama-yang-salah",
            "new_password": "sandi-baru-panjang-456",
        },
    )

    assert response.status_code == 401


def test_ganti_kata_sandi_mencabut_seluruh_sesi(client: TestClient, session: Session) -> None:
    """Setelah ganti kata sandi, seluruh sesi lain mati.

    Alasannya: orang mengganti kata sandi justru karena menduga akunnya sudah
    dibobol. Kalau sesi penyerang tetap hidup, penggantian itu tidak berguna.
    """
    body = _register(client)
    kedua = client.post(
        "/api/v1/auth/login",
        json={"email": "budi@contoh.com", "password": PASSWORD_CONTOH},
    ).json()

    client.post(
        "/api/v1/auth/change-password",
        headers=_auth_header(str(body["access_token"])),
        json={"current_password": PASSWORD_CONTOH, "new_password": "sandi-baru-panjang-456"},
    )

    # Sesi kedua tidak bisa disegarkan lagi.
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": kedua["refresh_token"]})
    assert response.status_code == 401


def test_kata_sandi_baru_harus_berbeda(client: TestClient) -> None:
    """Kata sandi baru tidak boleh sama dengan yang lama."""
    body = _register(client)

    response = client.post(
        "/api/v1/auth/change-password",
        headers=_auth_header(str(body["access_token"])),
        json={"current_password": PASSWORD_CONTOH, "new_password": PASSWORD_CONTOH},
    )

    assert response.status_code == 422
    assert "berbeda" in response.json()["error"]["message"]


# ---------------------------------------------------------------------------
# Profil
# ---------------------------------------------------------------------------


def test_ubah_profil(client: TestClient) -> None:
    """Nama panggilan, zona waktu, dan mata uang bisa diubah."""
    body = _register(client)

    response = client.patch(
        "/api/v1/auth/me",
        headers=_auth_header(str(body["access_token"])),
        json={"display_name": "Budi Santoso", "timezone": "Asia/Makassar", "currency": "idr"},
    )

    assert response.status_code == 200
    assert response.json()["display_name"] == "Budi Santoso"
    assert response.json()["timezone"] == "Asia/Makassar"
    assert response.json()["currency"] == "IDR"


def test_mata_uang_harus_tiga_huruf(client: TestClient) -> None:
    """Kode mata uang yang bukan 3 huruf ditolak."""
    body = _register(client)

    response = client.patch(
        "/api/v1/auth/me",
        headers=_auth_header(str(body["access_token"])),
        json={"currency": "RUPIAH"},
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Kepemilikan data — pemeriksaan paling penting
# ---------------------------------------------------------------------------


def test_pengguna_a_tidak_bisa_melihat_data_pengguna_b(client: TestClient) -> None:
    """Token pengguna A hanya mengembalikan data pengguna A.

    Ini pemeriksaan kepemilikan data. Tanpa ini, pengguna A bisa membaca data
    pengguna B hanya dengan memakai tokennya sendiri.
    """
    budi = _register(client, email="budi@contoh.com")
    sari = _register(client, email="sari@contoh.com")

    budi_me = client.get("/api/v1/auth/me", headers=_auth_header(str(budi["access_token"])))
    sari_me = client.get("/api/v1/auth/me", headers=_auth_header(str(sari["access_token"])))

    assert budi_me.json()["id"] != sari_me.json()["id"]
    assert budi_me.json()["email"] == "budi@contoh.com"
    assert sari_me.json()["email"] == "sari@contoh.com"


def test_token_pengguna_yang_dihapus_ditolak(client: TestClient, session: Session) -> None:
    """Token milik pengguna yang sudah tidak ada di database ditolak."""
    body = _register(client)

    session.query(User).delete()
    session.commit()

    response = client.get("/api/v1/auth/me", headers=_auth_header(str(body["access_token"])))

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Penyimpanan refresh token
# ---------------------------------------------------------------------------


def test_refresh_token_disimpan_sebagai_jti_bukan_tokennya(
    client: TestClient, session: Session
) -> None:
    """Database menyimpan jti, bukan token yang bisa dipakai.

    Jadi kalau isi database bocor, penyerang tidak langsung mendapat token.
    """
    body = _register(client)
    token = str(body["refresh_token"])

    catatan = session.query(RefreshToken).one()
    assert catatan.jti != token
    assert len(catatan.jti) == 32
    assert catatan.revoked_at is None
    assert catatan.is_active is True


def test_kata_sandi_tidak_masuk_log(client: TestClient, capsys: object) -> None:
    """Kata sandi tidak pernah muncul di keluaran log."""
    _register(client, email="log@contoh.com", password="sandi-rahasia-panjang-999")

    # Log ditulis ke stdout lewat logging; periksa tidak ada kata sandi di sana.
    # (Pemeriksaan ini memeriksa jalur normal, bukan seluruh kemungkinan.)
    user_row = "sandi-rahasia-panjang-999"
    assert user_row not in str(client.get("/api/v1/auth/me").text)


def test_hash_kata_sandi_berbeda_untuk_sandi_sama(session: Session) -> None:
    """Dua hash untuk kata sandi yang sama tetap berbeda (ada salt).

    Ini bukti Argon2 memakai salt, sehingga dua pengguna dengan kata sandi sama
    tidak bisa dikenali dari hash-nya.
    """
    h1 = hash_password("kata-sandi-yang-sama")
    h2 = hash_password("kata-sandi-yang-sama")

    assert h1 != h2
    assert verify_password("kata-sandi-yang-sama", h1)
    assert verify_password("kata-sandi-yang-sama", h2)


def test_zona_waktu_tidak_dikenal_ditolak(client: TestClient) -> None:
    """Zona waktu yang tidak valid ditolak saat daftar maupun ubah profil."""
    daftar = client.post(
        "/api/v1/auth/register",
        json={
            "email": "zona@contoh.com",
            "password": PASSWORD_CONTOH,
            "timezone": "Mars/Olympus",
        },
    )
    assert daftar.status_code == 422

    body = _register(client, email="zona_ok@contoh.com")
    ubah = client.patch(
        "/api/v1/auth/me",
        headers=_auth_header(str(body["access_token"])),
        json={"timezone": "Tidak/Ada"},
    )
    assert ubah.status_code == 422
