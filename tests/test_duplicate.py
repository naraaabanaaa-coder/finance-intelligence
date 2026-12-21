"""Tes deteksi duplikat.

Aturan dari ARCHITECTURE.md bagian 7.4: jumlah sama + jenis sama + tanggal
sama dalam rentang 24 jam -> **peringatan**, bukan penolakan.

Yang diuji:

- transaksi yang mirip terdeteksi (jumlah, jenis, dan waktu sama);
- yang berbeda jumlah / jenis / waktu **tidak** dianggap duplikat;
- peringatan duplikat tidak membatalkan penyimpanan — pengguna tetap boleh
  menyimpan;
- draf yang belum pernah dikonfirmasi tidak dihitung sebagai duplikat.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import TransactionStatus
from app.services import duplicate_service
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "budi@contoh.com") -> dict[str, str]:
    """Daftarkan pengguna baru dan kembalikan token serta id-nya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Budi"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "access_token": body["access_token"],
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


def _waktu_utc(jam_lalu: int = 1) -> datetime:
    """Waktu UTC beberapa jam yang lalu (tanpa info zona waktu)."""
    return (datetime.now(UTC) - timedelta(hours=jam_lalu)).replace(tzinfo=None, microsecond=0)


def _buat_transaksi(
    client: TestClient,
    token: str,
    account_id: str,
    *,
    tipe: str = "expense",
    amount_minor: int = 5000,
    jam_lalu: int = 1,
    confirm: bool = True,
) -> dict[str, object]:
    """Buat transaksi lewat API."""
    occurred_at = _waktu_utc(jam_lalu).isoformat()
    response = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": account_id,
            "type": tipe,
            "amount_minor": amount_minor,
            "occurred_at": occurred_at,
            "input_method": "manual",
            "confirm": confirm,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Deteksi
# ---------------------------------------------------------------------------


def test_transaksi_sama_dalam_24_jam_terdeteksi(client: TestClient, session: Session) -> None:
    """Jumlah, jenis, dan waktu sama dalam 24 jam -> kemungkinan duplikat."""
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000)

    hasil = duplicate_service.cari_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=5000,
        tipe="expense",
        occurred_at_utc=_waktu_utc(jam_lalu=2),
    )

    assert len(hasil) == 1
    assert hasil[0].amount_minor == 5000
    assert hasil[0].status == TransactionStatus.SAVED


def test_transaksi_di_luar_24_jam_bukan_duplikat(client: TestClient, session: Session) -> None:
    """Selisih waktu lebih dari 24 jam bukan duplikat."""
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000, jam_lalu=72)

    hasil = duplicate_service.cari_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=5000,
        tipe="expense",
        occurred_at_utc=_waktu_utc(jam_lalu=1),
    )

    assert hasil == ()


def test_jumlah_berbeda_bukan_duplikat(client: TestClient, session: Session) -> None:
    """Jumlah yang berbeda tidak dianggap duplikat."""
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000)

    hasil = duplicate_service.cari_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=7000,
        tipe="expense",
        occurred_at_utc=_waktu_utc(jam_lalu=1),
    )

    assert hasil == ()


def test_jenis_berbeda_bukan_duplikat(client: TestClient, session: Session) -> None:
    """Jenis yang berbeda tidak dianggap duplikat."""
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000, tipe="expense")

    hasil = duplicate_service.cari_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=5000,
        tipe="income",
        occurred_at_utc=_waktu_utc(jam_lalu=1),
    )

    assert hasil == ()


def test_draf_belum_dikonfirmasi_bukan_duplikat(client: TestClient, session: Session) -> None:
    """Draf yang belum pernah dikonfirmasi bukan transaksi sungguhan.

    Kalau draf ikut dihitung, pengguna akan melihat peringatan duplikat untuk
    transaksi yang belum pernah dia setujui.
    """
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000, confirm=False)

    hasil = duplicate_service.cari_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=5000,
        tipe="expense",
        occurred_at_utc=_waktu_utc(jam_lalu=1),
    )

    assert hasil == ()


def test_warning_duplikat_punya_pesan_yang_membantu(client: TestClient, session: Session) -> None:
    """Peringatan duplikat_isinya menjelaskan, bukan sekadar error."""
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000)

    warning = duplicate_service.warning_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=5000,
        tipe="expense",
        occurred_at_utc=_waktu_utc(jam_lalu=1),
    )

    assert warning.has_duplicates is True
    assert len(warning.transactions) == 1
    assert "duplikat" in warning.message.lower() or "mirip" in warning.message.lower()


def test_tanpa_duplikat_warning_kosong(client: TestClient, session: Session) -> None:
    """Kalau tidak ada yang mirip, warning-nya kosong — bukan error."""
    pengguna = _daftar(client)
    akun = _buat_akun(client, pengguna["access_token"])
    _buat_transaksi(client, pengguna["access_token"], akun, amount_minor=5000)

    warning = duplicate_service.warning_duplikat(
        session,
        user_id=pengguna["user_id"],
        amount_minor=9000,
        tipe="expense",
        occurred_at_utc=_waktu_utc(jam_lalu=1),
    )

    assert warning.has_duplicates is False
    assert warning.transactions == ()
    assert warning.message == ""


# ---------------------------------------------------------------------------
# Peringatan bukan penolakan
# ---------------------------------------------------------------------------


def test_pengguna_tetap_bisa_menyimpan_walau_ada_duplikat(client: TestClient) -> None:
    """Transaksi serupa dua kali tetap bisa tersimpan — keputusan ada di pengguna."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    pertama = _buat_transaksi(client, token, akun, amount_minor=5000)
    kedua = _buat_transaksi(client, token, akun, amount_minor=5000)

    assert pertama["status"] == TransactionStatus.SAVED
    assert kedua["status"] == TransactionStatus.SAVED
    assert pertama["id"] != kedua["id"]


def test_endpoint_konfirmasi_membawa_peringatan_duplikat(client: TestClient) -> None:
    """Konfirmasi transaksi mirip tetap berhasil, tapi-warning-nya ikut dikirim."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    _buat_transaksi(client, token, akun, amount_minor=5000)
    draf = _buat_transaksi(client, token, akun, amount_minor=5000, confirm=False)

    konfirmasi = client.post(
        f"/api/v1/transactions/{draf['id']}/confirm", headers=_header(token)
    )
    assert konfirmasi.status_code == 200, konfirmasi.text
    body = konfirmasi.json()

    # Tetap tersimpan: duplikat itu peringatan, bukan penolakan.
    assert body["status"] == TransactionStatus.SAVED
    assert body["duplicate_warning"] is not None
    assert body["duplicate_warning"]["has_duplicate"] is True
    assert len(body["duplicate_warning"]["matches"]) == 1


def test_endpoint_konfirmasi_tanpa_duplikat_tidak_ada_peringatan(client: TestClient) -> None:
    """Transaksi tunggal tidak membawa peringatan duplikat."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    draf = _buat_transaksi(client, token, akun, amount_minor=5000, confirm=False)

    konfirmasi = client.post(
        f"/api/v1/transactions/{draf['id']}/confirm", headers=_header(token)
    )
    assert konfirmasi.status_code == 200, konfirmasi.text
    peringatan = konfirmasi.json()["duplicate_warning"]
    assert peringatan is not None
    assert peringatan["has_duplicate"] is False
    assert peringatan["matches"] == []
