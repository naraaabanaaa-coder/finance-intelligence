"""Tes endpoint akun.

Yang paling penting di sini: **pemeriksaan kepemilikan**. Pengguna A tidak
boleh bisa membaca, mengubah, atau mengarsipkan akun milik pengguna B.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Transaction, TransactionStatus
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "budi@contoh.com") -> dict[str, str]:
    """Daftarkan pengguna baru dan kembalikan token-nya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Budi"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "access_token": body["access_token"],
        "refresh_token": body["refresh_token"],
        "user_id": body["user"]["id"],
    }


def _header(token: str) -> dict[str, str]:
    """Header Authorization."""
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str, **data: object) -> dict[str, object]:
    """Buat akun lewat API dan kembalikan jawabannya."""
    response = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json=data or {"name": "Dompet"},
    )
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Membuat akun
# ---------------------------------------------------------------------------


def test_buat_akun_berhasil(client: TestClient) -> None:
    """Akun baru tersimpan dan jawabannya lengkap."""
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json={
            "name": "BCA",
            "type": "bank",
            "currency": "IDR",
            "opening_balance_minor": 1500000,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "BCA"
    assert body["type"] == "bank"
    assert body["type_label"] == "Rekening Bank"
    assert body["currency"] == "IDR"
    assert body["opening_balance_minor"] == 1500000
    assert body["balance_minor"] == 1500000
    assert body["is_archived"] is False


def test_saldo_awal_bisa_negatif_untuk_kartu_kredit(client: TestClient) -> None:
    """Saldo awal negatif diizinkan, misalnya utang kartu kredit."""
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json={"name": "Kartu Kredit", "type": "credit_card", "opening_balance_minor": -500000},
    )

    assert response.status_code == 201
    assert response.json()["balance_minor"] == -500000


def test_nama_akun_kosong_ditolak(client: TestClient) -> None:
    """Nama akun kosong ditolak."""
    token = _daftar(client)["access_token"]

    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": "   "})

    assert response.status_code == 422


def test_nama_akun_ganda_ditolak(client: TestClient) -> None:
    """Nama akun ganda dalam satu pengguna ditolak dengan pesan jelas."""
    token = _daftar(client)["access_token"]
    _buat_akun(client, token, name="Dompet")

    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": "Dompet"})

    assert response.status_code == 409
    assert "Dompet" in response.json()["error"]["message"]
    assert "Sudah ada akun" in response.json()["error"]["message"]


def test_nama_akun_ganda_di_users_berbeda_boleh(client: TestClient) -> None:
    """Dua pengguna berbeda boleh sama-sama punya akun bernama "Dompet"."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")

    _buat_akun(client, budi["access_token"], name="Dompet")
    _buat_akun(client, sari["access_token"], name="Dompet")

    daftar_budi = client.get("/api/v1/accounts", headers=_header(budi["access_token"])).json()
    daftar_sari = client.get("/api/v1/accounts", headers=_header(sari["access_token"])).json()

    assert daftar_budi["total"] == 1
    assert daftar_sari["total"] == 1


def test_nama_akun_dengan_spasi_kosong_dinormalkan(client: TestClient) -> None:
    """Nama akun diktrim, jadi '  Dompet  ' dianggap sama dengan 'Dompet'."""
    token = _daftar(client)["access_token"]
    _buat_akun(client, token, name="Dompet")

    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": "  Dompet  "})

    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Daftar & detail
# ---------------------------------------------------------------------------


def test_daftar_akun_kosong_untuk_pengguna_baru(client: TestClient) -> None:
    """Pengguna yang belum membuat akun mendapat daftar kosong, bukan error."""
    token = _daftar(client)["access_token"]

    response = client.get("/api/v1/accounts", headers=_header(token))

    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0


def test_daftar_akun_butuh_login(client: TestClient) -> None:
    """Tanpa token, daftar akun ditolak."""
    response = client.get("/api/v1/accounts")

    assert response.status_code == 401


def test_detail_akun(client: TestClient) -> None:
    """Detail satu akun bisa diambil."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="OVO")

    response = client.get(f"/api/v1/accounts/{akun['id']}", headers=_header(token))

    assert response.status_code == 200
    assert response.json()["name"] == "OVO"


def test_detail_akun_tidak_ada_ditolak(client: TestClient) -> None:
    """Akun dengan id yang tidak ada dijawab 404."""
    token = _daftar(client)["access_token"]

    response = client.get("/api/v1/accounts/a_tidak_ada", headers=_header(token))

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Perubahan
# ---------------------------------------------------------------------------


def test_ubah_akun(client: TestClient) -> None:
    """Nama, jenis, dan saldo awal bisa diubah."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="Dompet")

    response = client.patch(
        f"/api/v1/accounts/{akun['id']}",
        headers=_header(token),
        json={"name": "Dompet Kanto", "type": "bank", "opening_balance_minor": 50000},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Dompet Kanto"
    assert body["type"] == "bank"
    assert body["balance_minor"] == 50000


def test_ubah_akun_ke_nama_yang_bentrok_ditolak(client: TestClient) -> None:
    """Mengubah nama jadi nama akun lain ditolak."""
    token = _daftar(client)["access_token"]
    _buat_akun(client, token, name="Dompet")
    kedua = _buat_akun(client, token, name="BCA")

    response = client.patch(
        f"/api/v1/accounts/{kedua['id']}", headers=_header(token), json={"name": "Dompet"}
    )

    assert response.status_code == 409


def test_ubah_akun_dengan_nama_yang_sama_boleh(client: TestClient) -> None:
    """Menyimpan nama yang sama dengan nama itself-nya boleh."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="Dompet")

    response = client.patch(
        f"/api/v1/accounts/{akun['id']}",
        headers=_header(token),
        json={"name": "Dompet", "type": "bank"},
    )

    assert response.status_code == 200
    assert response.json()["type"] == "bank"


# ---------------------------------------------------------------------------
# Arsip
# ---------------------------------------------------------------------------


def test_arsipkan_akun(client: TestClient) -> None:
    """Akun yang diarsipkan hilang dari daftar aktif."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="Dompet")

    response = client.post(f"/api/v1/accounts/{akun['id']}/archive", headers=_header(token))
    assert response.status_code == 200
    assert response.json()["is_archived"] is True

    daftar = client.get("/api/v1/accounts", headers=_header(token)).json()
    assert daftar["total"] == 0

    dengan_arsip = client.get(
        "/api/v1/accounts?include_archived=true", headers=_header(token)
    ).json()
    assert dengan_arsip["total"] == 1


def test_akun_terarsip_masih_bisa_dilihat(client: TestClient) -> None:
    """Akun terarsip masih bisa diambil detailnya."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="Dompet")
    client.post(f"/api/v1/accounts/{akun['id']}/archive", headers=_header(token))

    response = client.get(f"/api/v1/accounts/{akun['id']}", headers=_header(token))

    assert response.status_code == 200
    assert response.json()["is_archived"] is True


def test_kembalikan_akun_dari_arsip(client: TestClient) -> None:
    """Akun terarsip bisa diaktifkan lagi."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="Dompet")
    client.post(f"/api/v1/accounts/{akun['id']}/archive", headers=_header(token))

    response = client.post(f"/api/v1/accounts/{akun['id']}/unarchive", headers=_header(token))

    assert response.status_code == 200
    assert response.json()["is_archived"] is False


def test_transaksi_akun_terarsip_tidak_hilang(client: TestClient, session: Session) -> None:
    """Mengarsipkan akun tidak menghapus transaksinya.

    Ini alasan kenapa arsip dipakai, bukan hapus.
    """
    from datetime import UTC, datetime

    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, name="Dompet")

    session.add(
        Transaction(
            user_id=_daftar(client, "sari@contoh.com")["user_id"],
            account_id=akun["id"],
            type="expense",
            amount_minor=5000,
            occurred_at=datetime.now(UTC),
            occurred_at_utc=datetime.now(UTC),
            timezone="Asia/Jakarta",
            status=TransactionStatus.SAVED,
        )
    )
    session.commit()

    client.post(f"/api/v1/accounts/{akun['id']}/archive", headers=_header(token))

    assert session.query(Transaction).filter_by(account_id=akun["id"]).count() == 1


# ---------------------------------------------------------------------------
# Kepemilikan data — pemeriksaan paling penting
# ---------------------------------------------------------------------------


def test_pengguna_a_tidak_bisa_melihat_akun_pengguna_b(client: TestClient) -> None:
    """Token pengguna A tidak bisa membuka akun milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    akun_sari = _buat_akun(client, sari["access_token"], name="Dompet Sari")

    response = client.get(
        f"/api/v1/accounts/{akun_sari['id']}", headers=_header(budi["access_token"])
    )

    assert response.status_code == 404


def test_pengguna_a_tidak_bisa_mengubah_akun_pengguna_b(client: TestClient) -> None:
    """Token pengguna A tidak bisa mengubah akun milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    akun_sari = _buat_akun(client, sari["access_token"], name="Dompet Sari")

    response = client.patch(
        f"/api/v1/accounts/{akun_sari['id']}",
        headers=_header(budi["access_token"]),
        json={"name": "Diburu Budi"},
    )

    assert response.status_code == 404

    # Datanya benar-benar tidak berubah.
    cek = client.get(
        f"/api/v1/accounts/{akun_sari['id']}", headers=_header(sari["access_token"])
    ).json()
    assert cek["name"] == "Dompet Sari"


def test_pengguna_a_tidak_bisa_mengarsipkan_akun_pengguna_b(client: TestClient) -> None:
    """Token pengguna A tidak bisa mengarsipkan akun milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    akun_sari = _buat_akun(client, sari["access_token"], name="Dompet Sari")

    response = client.post(
        f"/api/v1/accounts/{akun_sari['id']}/archive", headers=_header(budi["access_token"])
    )

    assert response.status_code == 404


def test_daftar_akun_tidak_menampilkan_akun_pengguna_lain(client: TestClient) -> None:
    """Daftar akun hanya berisi akun milik pengguna yang sedang masuk."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    _buat_akun(client, sari["access_token"], name="Dompet Sari")

    daftar = client.get("/api/v1/accounts", headers=_header(budi["access_token"])).json()

    assert daftar["total"] == 0
    assert daftar["items"] == []
