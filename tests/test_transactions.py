"""Tes endpoint transaksi.

Mencakup: alur status (draft -> confirmed -> saved), validasi jumlah dan
tanggal, pemeriksaan kepemilikan akun & kategori, idempotensi, filter &
paginasi, serta pencatatan ``audit_log``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditLog, Transaction, TransactionStatus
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


def _buat_akun(client: TestClient, token: str, nama: str = "Dompet") -> str:
    """Buat akun lewat API dan kembalikan id-nya."""
    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": nama})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _kategori_id(client: TestClient, token: str, nama: str) -> str:
    """Ambil id kategori bawaan berdasarkan namanya."""
    response = client.get("/api/v1/categories", headers=_header(token))
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["name"] == nama:
            return str(item["id"])
    raise AssertionError(f"kategori '{nama}' tidak ditemukan")


def _waktu_lokal(jam: int = 10, hari: int = 0) -> str:
    """Waktu lokal (WIB) dalam format ISO, ``hari`` hari dari sekarang."""
    sekarang = datetime.now(UTC).astimezone(UTC).replace(tzinfo=None)
    return (sekarang + timedelta(days=hari)).replace(hour=jam, minute=0, second=0).isoformat()


def _data_transaksi(
    account_id: str,
    category_id: str | None = None,
    *,
    tipe: str = "expense",
    amount_minor: int = 5000,
    occurred_at: str | None = None,
    confirm: bool = False,
) -> dict[str, object]:
    """Body permintaan untuk membuat transaksi."""
    data: dict[str, object] = {
        "account_id": account_id,
        "type": tipe,
        "amount_minor": amount_minor,
        "occurred_at": occurred_at or _waktu_lokal(),
        "input_method": "manual",
        "confirm": confirm,
    }
    if category_id is not None:
        data["category_id"] = category_id
    return data


def _buat_transaksi(
    client: TestClient,
    token: str,
    data: dict[str, object],
    headers: dict[str, str] | None = None,
) -> dict[str, object]:
    """Buat transaksi lewat API dan kembalikan jawabannya."""
    response = client.post(
        "/api/v1/transactions",
        headers=headers if headers is not None else _header(token),
        json=data,
    )
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Alur status
# ---------------------------------------------------------------------------


def test_transaksi_tanpa_confirm_disimpan_sebagai_draft(client: TestClient) -> None:
    """Tanpa ``confirm: true`` transaksi berstatus draft, BUKAN saved."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    body = _buat_transaksi(client, token, _data_transaksi(akun))

    assert body["status"] == TransactionStatus.DRAFT
    assert body["status"] != TransactionStatus.SAVED
    assert body["is_counted"] is False
    assert body["confirmed_at"] is None


def test_transaksi_dengan_confirm_disimpan_sebagai_saved(client: TestClient) -> None:
    """Dengan ``confirm: true`` transaksi langsung berstatus saved."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    body = _buat_transaksi(client, token, _data_transaksi(akun, confirm=True))

    assert body["status"] == TransactionStatus.SAVED
    assert body["is_counted"] is True
    assert body["confirmed_at"] is not None


def test_hanya_transaksi_saved_yang_dihitung(client: TestClient) -> None:
    """Transaksi draft tidak dihitung, transaksi saved dihitung."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    draft = _buat_transaksi(client, token, _data_transaksi(akun))
    tersimpan = _buat_transaksi(client, token, _data_transaksi(akun, confirm=True))

    assert draft["is_counted"] is False
    assert tersimpan["is_counted"] is True


def test_konfirmasi_draft_menjadi_saved(client: TestClient) -> None:
    """Endpoint konfirmasi mengubah draft menjadi saved."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    draft = _buat_transaksi(client, token, _data_transaksi(akun))

    response = client.post(f"/api/v1/transactions/{draft['id']}/confirm", headers=_header(token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == TransactionStatus.SAVED
    assert body["is_counted"] is True


def test_konfirmasi_tanpa_simpan_memberi_status_confirmed(client: TestClient) -> None:
    """Dengan ``save: false`` statusnya confirmed, belum dihitung."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    draft = _buat_transaksi(client, token, _data_transaksi(akun))

    response = client.post(
        f"/api/v1/transactions/{draft['id']}/confirm",
        headers=_header(token),
        json={"save": False},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == TransactionStatus.CONFIRMED
    assert body["is_counted"] is False


def test_konfirmasi_transaksi_yang_sudah_saved_ditolak(client: TestClient) -> None:
    """Transaksi yang sudah tersimpan tidak bisa dikonfirmasi lagi."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    tersimpan = _buat_transaksi(client, token, _data_transaksi(akun, confirm=True))

    response = client.post(
        f"/api/v1/transactions/{tersimpan['id']}/confirm", headers=_header(token)
    )

    assert response.status_code == 409
    assert "sudah tersimpan" in response.json()["error"]["message"]


# ---------------------------------------------------------------------------
# Validasi jumlah
# ---------------------------------------------------------------------------


def test_jumlah_nol_ditolak(client: TestClient) -> None:
    """Jumlah 0 ditolak dengan pesan bahasa Indonesia."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    response = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json=_data_transaksi(akun, amount_minor=0),
    )

    assert response.status_code == 422
    pesan = response.json()["error"]["message"]
    assert "lebih dari nol" in pesan


def test_jumlah_negatif_ditolak(client: TestClient) -> None:
    """Jumlah negatif ditolak dengan pesan bahasa Indonesia."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    response = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json=_data_transaksi(akun, amount_minor=-100),
    )

    assert response.status_code == 422
    assert "lebih dari nol" in response.json()["error"]["message"]


def test_jumlah_di_atas_batas_wajar_ditolak(client: TestClient) -> None:
    """Jumlah di atas 1 triliun ditolak."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    response = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json=_data_transaksi(akun, amount_minor=1_000_000_000_001),
    )

    assert response.status_code == 422
    assert "batas wajar" in response.json()["error"]["message"]


def test_jumlah_sama_dengan_batas_wajar_diterima(client: TestClient) -> None:
    """Jumlah tepat di batas wajar (1 triliun) diterima."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    body = _buat_transaksi(client, token, _data_transaksi(akun, amount_minor=1_000_000_000_000))

    assert body["amount_minor"] == 1_000_000_000_000


# ---------------------------------------------------------------------------
# Validasi tanggal
# ---------------------------------------------------------------------------


def test_tanggal_di_masa_depan_ditolak(client: TestClient) -> None:
    """Tanggal lebih dari 1 hari di masa depan ditolak (ARCHITECTURE 7.4)."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    response = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json=_data_transaksi(akun, occurred_at=_waktu_lokal(hari=2)),
    )

    assert response.status_code == 422
    assert "masa depan" in response.json()["error"]["message"]


def test_tanggal_dalam_toleransi_satu_hari_diterima(client: TestClient) -> None:
    """Transaksi beberapa jam ke depan masih diterima (toleransi 1 hari)."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    body = _buat_transaksi(
        client, token, _data_transaksi(akun, occurred_at=_waktu_lokal(hari=0, jam=23))
    )

    assert body["status"] == TransactionStatus.DRAFT


def test_tanggal_lampau_diterima(client: TestClient) -> None:
    """Transaksi di masa lalu boleh dicatat."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    body = _buat_transaksi(client, token, _data_transaksi(akun, occurred_at=_waktu_lokal(hari=-3)))

    assert body["status"] == TransactionStatus.DRAFT


def test_waktu_utc_dihitung_dari_waktu_lokal(client: TestClient) -> None:
    """``occurred_at_utc`` dihitung dari waktu lokal + zona waktu pengguna (WIB)."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    body = _buat_transaksi(client, token, _data_transaksi(akun, occurred_at="2025-03-14T19:30:00"))

    assert body["timezone"] == "Asia/Jakarta"
    assert body["occurred_at"] == "2025-03-14T19:30:00"
    assert body["occurred_at_utc"] == "2025-03-14T12:30:00"


def test_zona_waktu_tidak_dikenal_ditolak(client: TestClient) -> None:
    """Zona waktu yang tidak dikenal ditolak dengan pesan jelas."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    data = _data_transaksi(akun)
    data["timezone"] = "Tidak/Ada"

    response = client.post("/api/v1/transactions", headers=_header(token), json=data)

    assert response.status_code == 422
    assert "Zona waktu" in response.json()["error"]["message"]


# ---------------------------------------------------------------------------
# Kepemilikan akun & kategori
# ---------------------------------------------------------------------------


def test_akun_pengguna_lain_ditolak(client: TestClient) -> None:
    """Pengguna A tidak boleh memakai akun pengguna B."""
    budi = _daftar(client, "budi@contoh.com")["access_token"]
    akun_budi = _buat_akun(client, budi, "Dompet Budi")

    siti = _daftar(client, "siti@contoh.com")["access_token"]
    akun_siti = _buat_akun(client, siti, "Dompet Siti")

    response = client.post(
        "/api/v1/transactions",
        headers=_header(siti),
        json=_data_transaksi(akun_budi),
    )

    assert response.status_code == 404
    assert "Akun tidak ditemukan" in response.json()["error"]["message"]
    # Akun milik Budi tetap ada.
    assert client.get(f"/api/v1/accounts/{akun_budi}", headers=_header(budi)).status_code == 200
    assert akun_siti


def test_kategori_pengguna_lain_ditolak(client: TestClient) -> None:
    """Kategori milik pengguna lain tidak boleh dipakai."""
    budi = _daftar(client, "budi@contoh.com")["access_token"]
    kategori_budi = _kategori_id(client, budi, "Makanan & Minuman")

    siti = _daftar(client, "siti@contoh.com")["access_token"]
    akun_siti = _buat_akun(client, siti, "Dompet Siti")

    response = client.post(
        "/api/v1/transactions",
        headers=_header(siti),
        json=_data_transaksi(akun_siti, kategori_budi),
    )

    assert response.status_code == 404
    assert "Kategori tidak ditemukan" in response.json()["error"]["message"]


def test_transaksi_pengguna_lain_tidak_bisa_dibaca(client: TestClient) -> None:
    """Transaksi milik pengguna lain tidak bisa dibaca lewat id."""
    budi = _daftar(client, "budi@contoh.com")["access_token"]
    akun_budi = _buat_akun(client, budi)
    transaksi_budi = _buat_transaksi(client, budi, _data_transaksi(akun_budi))

    siti = _daftar(client, "siti@contoh.com")["access_token"]

    response = client.get(f"/api/v1/transactions/{transaksi_budi['id']}", headers=_header(siti))

    assert response.status_code == 404
    assert "Transaksi tidak ditemukan" in response.json()["error"]["message"]


def test_kategori_jenisnya_tidak_cocok_ditolak(client: TestClient) -> None:
    """Kategori pemasukan tidak boleh dipakai untuk transaksi pengeluaran."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    gaji = _kategori_id(client, token, "Gaji")

    response = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json=_data_transaksi(akun, gaji),
    )

    assert response.status_code == 422
    assert "harus cocok dengan jenis transaksi" in response.json()["error"]["message"]


def test_akun_terarsip_ditolak(client: TestClient) -> None:
    """Akun yang sudah diarsipkan tidak bisa dipakai untuk transaksi baru."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    response = client.post(f"/api/v1/accounts/{akun}/archive", headers=_header(token))
    assert response.status_code == 200, response.text

    response = client.post(
        "/api/v1/transactions", headers=_header(token), json=_data_transaksi(akun)
    )

    assert response.status_code == 409
    assert "diarsipkan" in response.json()["error"]["message"]


# ---------------------------------------------------------------------------
# Idempotensi
# ---------------------------------------------------------------------------


def test_idempotensi_kunci_sama_hanya_membuat_satu_transaksi(client: TestClient) -> None:
    """Dua permintaan dengan kunci sama hanya membuat satu transaksi."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    data = _data_transaksi(akun, amount_minor=15000)

    headers = {**_header(token), "Idempotency-Key": "kunci-uji-1"}

    pertama = client.post("/api/v1/transactions", headers=headers, json=data)
    kedua = client.post("/api/v1/transactions", headers=headers, json=data)

    assert pertama.status_code == 201, pertama.text
    assert kedua.status_code == 200, kedua.text
    assert pertama.json()["id"] == kedua.json()["id"]

    daftar = client.get("/api/v1/transactions", headers=_header(token)).json()
    assert daftar["total"] == 1


def test_idempotensi_kunci_sama_isi_berbeda_ditolak(client: TestClient) -> None:
    """Kunci sama dengan isi berbeda ditolak dengan 409."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    headers = {**_header(token), "Idempotency-Key": "kunci-uji-2"}

    pertama = client.post(
        "/api/v1/transactions", headers=headers, json=_data_transaksi(akun, amount_minor=1000)
    )
    assert pertama.status_code == 201, pertama.text

    kedua = client.post(
        "/api/v1/transactions", headers=headers, json=_data_transaksi(akun, amount_minor=2000)
    )

    assert kedua.status_code == 409
    assert "idempotensi" in kedua.json()["error"]["message"].lower()

    daftar = client.get("/api/v1/transactions", headers=_header(token)).json()
    assert daftar["total"] == 1


def test_idempotensi_tanpa_kunci_membuat_transaksi_terpisah(client: TestClient) -> None:
    """Tanpa kunci idempotensi, dua permintaan membuat dua transaksi."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    data = _data_transaksi(akun)

    client.post("/api/v1/transactions", headers=_header(token), json=data)
    client.post("/api/v1/transactions", headers=_header(token), json=data)

    daftar = client.get("/api/v1/transactions", headers=_header(token)).json()
    assert daftar["total"] == 2


# ---------------------------------------------------------------------------
# Filter & paginasi
# ---------------------------------------------------------------------------


def test_filter_dan_paginasi_berfungsi(client: TestClient) -> None:
    """Filter tanggal, jenis, kategori, akun, status, dan paginasi bekerja."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    akun_kedua = _buat_akun(client, token, "Rekening")
    makanan = _kategori_id(client, token, "Makanan & Minuman")
    gaji = _kategori_id(client, token, "Gaji")

    _buat_transaksi(
        client,
        token,
        _data_transaksi(
            akun, makanan, tipe="expense", amount_minor=10000, occurred_at="2025-03-10T12:00:00"
        ),
    )
    _buat_transaksi(
        client,
        token,
        _data_transaksi(
            akun,
            gaji,
            tipe="income",
            amount_minor=5000000,
            occurred_at="2025-03-12T12:00:00",
            confirm=True,
        ),
    )
    _buat_transaksi(
        client,
        token,
        _data_transaksi(
            akun_kedua,
            makanan,
            tipe="expense",
            amount_minor=25000,
            occurred_at="2025-03-15T12:00:00",
        ),
    )

    semua = client.get("/api/v1/transactions", headers=_header(token)).json()
    assert semua["total"] == 3

    # Filter tanggal.
    rentang = client.get(
        "/api/v1/transactions?from=2025-03-11&to=2025-03-14", headers=_header(token)
    ).json()
    assert rentang["total"] == 1
    assert rentang["items"][0]["amount_minor"] == 5000000

    # Filter jenis.
    pemasukan = client.get("/api/v1/transactions?type=income", headers=_header(token)).json()
    assert pemasukan["total"] == 1
    assert pemasukan["items"][0]["type"] == "income"

    # Filter kategori.
    per_kategori = client.get(
        f"/api/v1/transactions?category_id={makanan}", headers=_header(token)
    ).json()
    assert per_kategori["total"] == 2

    # Filter akun.
    per_akun = client.get(
        f"/api/v1/transactions?account_id={akun_kedua}", headers=_header(token)
    ).json()
    assert per_akun["total"] == 1

    # Filter status.
    tersimpan = client.get("/api/v1/transactions?status=saved", headers=_header(token)).json()
    assert tersimpan["total"] == 1
    assert tersimpan["items"][0]["status"] == TransactionStatus.SAVED

    draft = client.get("/api/v1/transactions?status=draft", headers=_header(token)).json()
    assert draft["total"] == 2

    # Paginasi.
    halaman_1 = client.get("/api/v1/transactions?limit=2", headers=_header(token)).json()
    assert halaman_1["total"] == 3
    assert len(halaman_1["items"]) == 2

    halaman_2 = client.get("/api/v1/transactions?limit=2&offset=2", headers=_header(token)).json()
    assert len(halaman_2["items"]) == 1


def test_daftar_transaksi_hanya_memuat_transaksi_pengguna(client: TestClient) -> None:
    """Transaksi pengguna lain tidak muncul di daftar."""
    budi = _daftar(client, "budi@contoh.com")["access_token"]
    akun_budi = _buat_akun(client, budi)
    _buat_transaksi(client, budi, _data_transaksi(akun_budi))

    siti = _daftar(client, "siti@contoh.com")["access_token"]
    akun_siti = _buat_akun(client, siti)
    _buat_transaksi(client, siti, _data_transaksi(akun_siti))

    daftar = client.get("/api/v1/transactions", headers=_header(siti)).json()
    assert daftar["total"] == 1


# ---------------------------------------------------------------------------
# Ubah & hapus
# ---------------------------------------------------------------------------


def test_ubah_transaksi(client: TestClient) -> None:
    """Ubah isi transaksi, dan statusnya tidak berubah."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    transaksi = _buat_transaksi(client, token, _data_transaksi(akun, amount_minor=5000))

    response = client.patch(
        f"/api/v1/transactions/{transaksi['id']}",
        headers=_header(token),
        json={"amount_minor": 7500, "description": "Bakso dan es teh"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["amount_minor"] == 7500
    assert body["description"] == "Bakso dan es teh"
    assert body["status"] == TransactionStatus.DRAFT


def test_ubah_transaksi_milik_orang_lain_ditolak(client: TestClient) -> None:
    """Transaksi milik pengguna lain tidak bisa diubah."""
    budi = _daftar(client, "budi@contoh.com")["access_token"]
    akun_budi = _buat_akun(client, budi)
    transaksi_budi = _buat_transaksi(client, budi, _data_transaksi(akun_budi))

    siti = _daftar(client, "siti@contoh.com")["access_token"]

    response = client.patch(
        f"/api/v1/transactions/{transaksi_budi['id']}",
        headers=_header(siti),
        json={"amount_minor": 999},
    )

    assert response.status_code == 404


def test_hapus_transaksi(client: TestClient) -> None:
    """Transaksi bisa dihapus, lalu tidak ada lagi."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    transaksi = _buat_transaksi(client, token, _data_transaksi(akun))

    response = client.delete(f"/api/v1/transactions/{transaksi['id']}", headers=_header(token))
    assert response.status_code == 204, response.text

    response = client.get(f"/api/v1/transactions/{transaksi['id']}", headers=_header(token))
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------


def test_setiap_perubahan_tercatat_di_audit_log(client: TestClient, session: Session) -> None:
    """Pembuatan, perubahan, dan penghapusan transaksi tercatat di audit_log."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)
    transaksi = _buat_transaksi(client, token, _data_transaksi(akun, amount_minor=5000))

    client.patch(
        f"/api/v1/transactions/{transaksi['id']}",
        headers=_header(token),
        json={"amount_minor": 6000},
    )
    client.delete(f"/api/v1/transactions/{transaksi['id']}", headers=_header(token))

    catatan = (
        session.query(AuditLog)
        .filter(
            AuditLog.user_id == pengguna["user_id"],
            AuditLog.entity == "transactions",
            AuditLog.entity_id == transaksi["id"],
        )
        .order_by(AuditLog.created_at.asc())
        .all()
    )

    assert [item.action for item in catatan] == ["create", "update", "delete"]
    assert "amount_minor" in (catatan[1].changes or "")


def test_audit_log_tidak_membocorkan_isi_transaksi(client: TestClient, session: Session) -> None:
    """Audit log tidak memuat teks bebas dari transaksi."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    data = _data_transaksi(akun)
    data["description"] = "rahasia pribadi pengguna"
    data["raw_input"] = "teks asli pengguna"
    _buat_transaksi(client, token, data)

    catatan = (
        session.query(AuditLog)
        .filter(AuditLog.user_id == pengguna["user_id"], AuditLog.entity == "transactions")
        .all()
    )

    assert catatan
    for item in catatan:
        isi = item.changes or ""
        assert "rahasia pribadi" not in isi
        assert "teks asli" not in isi


def test_transaksi_tersimpan_tidak_bermasalah_di_database(
    client: TestClient, session: Session
) -> None:
    """Data yang tersimpan sesuai aturan: zona waktu, status, dan id idempotensi."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    headers = {**_header(token), "Idempotency-Key": "kunci-uji-3"}
    _buat_transaksi(
        client,
        token,
        _data_transaksi(akun, amount_minor=25000, occurred_at="2025-03-14T19:30:00"),
        headers=headers,
    )

    baris = session.query(Transaction).filter(Transaction.user_id == pengguna["user_id"]).one()

    assert baris.status == TransactionStatus.DRAFT
    assert baris.timezone == "Asia/Jakarta"
    assert baris.occurred_at == datetime(2025, 3, 14, 19, 30)
    assert baris.occurred_at_utc == datetime(2025, 3, 14, 12, 30)
    assert baris.input_method == "manual"
    assert baris.idempotency_key == "kunci-uji-3"
    assert baris.idempotency_fingerprint
