"""Tes deteksi pola transaksi berulang (Tahap 16)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "pola@contoh.com") -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Pola"},
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str) -> str:
    resp = client.post("/api/v1/accounts", headers=_header(token), json={"name": "BCA"})
    assert resp.status_code == 201, resp.text
    return str(resp.json()["id"])


def _buat_tx(
    client: TestClient,
    token: str,
    account_id: str,
    *,
    tipe: str,
    amount_minor: int,
    description: str,
    hari_lalu: int,
) -> None:
    waktu = (datetime.now(UTC).replace(tzinfo=None) - timedelta(days=hari_lalu)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )
    resp = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": account_id,
            "type": tipe,
            "amount_minor": amount_minor,
            "description": description,
            "occurred_at": waktu.isoformat(),
            "input_method": "manual",
            "confirm": True,
        },
    )
    assert resp.status_code == 201, resp.text


def test_deteksi_pola_bulanan_belum_terkonfirmasi(client: TestClient) -> None:
    token = _daftar(client)
    akun = _buat_akun(client, token)

    _buat_tx(
        client,
        token,
        akun,
        tipe="income",
        amount_minor=5_000_000,
        description="Gaji bulanan",
        hari_lalu=62,
    )
    _buat_tx(
        client,
        token,
        akun,
        tipe="income",
        amount_minor=5_000_000,
        description="Gaji bulanan",
        hari_lalu=32,
    )
    _buat_tx(
        client,
        token,
        akun,
        tipe="income",
        amount_minor=5_000_000,
        description="Gaji bulanan",
        hari_lalu=2,
    )

    body = client.get("/api/v1/forecast/recurring", headers=_header(token)).json()
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["frequency"] == "monthly"
    assert item["amount_minor"] == 5_000_000
    assert item["is_confirmed"] is False
    assert body["confirmed_count"] == 0
    assert body["pending_confirmation_count"] == 1


def test_konfirmasi_pola_dan_isolasi_pengguna(client: TestClient) -> None:
    token_a = _daftar(client, email="a@contoh.com")
    token_b = _daftar(client, email="b@contoh.com")
    akun_a = _buat_akun(client, token_a)

    _buat_tx(
        client,
        token_a,
        akun_a,
        tipe="expense",
        amount_minor=500_000,
        description="Sewa kost",
        hari_lalu=61,
    )
    _buat_tx(
        client,
        token_a,
        akun_a,
        tipe="expense",
        amount_minor=500_000,
        description="Sewa kost",
        hari_lalu=31,
    )

    recurring = client.get("/api/v1/forecast/recurring", headers=_header(token_a)).json()
    rule_id = recurring["items"][0]["id"]

    # Pengguna B tidak bisa mengonfirmasi aturan pengguna A.
    forbidden = client.post(
        f"/api/v1/forecast/recurring/{rule_id}/confirm", headers=_header(token_b)
    )
    assert forbidden.status_code == 404

    ok = client.post(f"/api/v1/forecast/recurring/{rule_id}/confirm", headers=_header(token_a))
    assert ok.status_code == 200
    assert ok.json()["is_confirmed"] is True
