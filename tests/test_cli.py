"""Tes perintah baris untuk perawatan aplikasi.

Yang diuji: perintah ``cleanup_drafts`` menghapus draf telantar dan tidak
menyentuh transaksi yang sudah disetujui pengguna.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.cli import cleanup_drafts
from app.models import Transaction
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient) -> dict[str, str]:
    """Daftarkan pengguna baru."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "budi@contoh.com", "password": PASSWORD_CONTOH, "display_name": "Budi"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"access_token": body["access_token"], "user_id": body["user"]["id"]}


def _header(token: str) -> dict[str, str]:
    """Header Authorization."""
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str) -> str:
    """Buat akun lewat API."""
    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": "Dompet"})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _pabrik_sesi(session: Session) -> sessionmaker:
    """Pabrik sesi yang memakai database tes."""
    return sessionmaker(bind=session.get_bind(), autoflush=False, expire_on_commit=False)


def test_perintah_membersihkan_draf_telantar(client: TestClient, session: Session) -> None:
    """Draf lama dihapus; transaksi tersimpan tetap aman."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    dibuat = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": akun,
            "type": "expense",
            "amount_minor": 5000,
            "occurred_at": datetime.now().replace(microsecond=0).isoformat(),
            "input_method": "manual",
            "confirm": False,
        },
    )
    assert dibuat.status_code == 201, dibuat.text
    transaction_id = str(dibuat.json()["id"])

    # Jadikan drafnya 10 hari lalu.
    lama = datetime.now() - timedelta(days=10)
    session.query(Transaction).filter_by(id=transaction_id).update({"created_at": lama})
    session.commit()

    kode = cleanup_drafts.main(
        ["--user-id", pengguna["user_id"]], pabrik_sesi=_pabrik_sesi(session)
    )
    assert kode == 0

    hilang = client.get(f"/api/v1/transactions/{transaction_id}", headers=_header(token))
    assert hilang.status_code == 404


def test_perintah_tidak_menghapus_transaksi_tersimpan(
    client: TestClient, session: Session
) -> None:
    """Transaksi ``saved`` bukan draf — perintah ini tidak boleh menyentuhnya."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)

    dibuat = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": akun,
            "type": "expense",
            "amount_minor": 5000,
            "occurred_at": datetime.now().replace(microsecond=0).isoformat(),
            "input_method": "manual",
            "confirm": True,
        },
    )
    assert dibuat.status_code == 201, dibuat.text
    transaction_id = str(dibuat.json()["id"])

    kode = cleanup_drafts.main(
        ["--user-id", pengguna["user_id"]], pabrik_sesi=_pabrik_sesi(session)
    )
    assert kode == 0

    masih_ada = client.get(f"/api/v1/transactions/{transaction_id}", headers=_header(token))
    assert masih_ada.status_code == 200
