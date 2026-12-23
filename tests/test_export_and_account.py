"""Tes ekspor CSV, cadangan JSON, dan penghapusan akun (Tahap 17)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "ekspor@contoh.com") -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Ekspor"},
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_ekspor_csv_dan_cadangan_json(client: TestClient) -> None:
    token = _daftar(client)
    akun_resp = client.post("/api/v1/accounts", headers=_header(token), json={"name": "Dompet"})
    assert akun_resp.status_code == 201
    akun_id = akun_resp.json()["id"]

    tx_resp = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": akun_id,
            "type": "expense",
            "amount_minor": 25_000,
            "occurred_at": "2026-12-20T10:00:00",
            "description": "=cmd|' /C calc'!A0",
            "input_method": "manual",
            "confirm": True,
        },
    )
    assert tx_resp.status_code == 201

    csv_resp = client.get("/api/v1/export/transactions.csv", headers=_header(token))
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    body_csv = csv_resp.content.decode("utf-8-sig")
    assert "amount_minor" in body_csv
    assert "25000" in body_csv
    # Proteksi CSV formula injection: diawali kutip tunggal.
    assert "'=cmd" in body_csv

    backup_resp = client.post("/api/v1/export/backup", headers=_header(token))
    assert backup_resp.status_code == 200
    backup = backup_resp.json()
    assert backup["user"]["email"] == "ekspor@contoh.com"
    assert "password_hash" not in backup["user"]
    assert len(backup["accounts"]) == 1
    assert len(backup["transactions"]) == 1


def test_hapus_akun_menghapus_seluruh_data_pengguna(client: TestClient) -> None:
    token_a = _daftar(client, email="hapus@contoh.com")
    token_b = _daftar(client, email="tetap@contoh.com")

    akun_a = client.post(
        "/api/v1/accounts", headers=_header(token_a), json={"name": "Dompet A"}
    ).json()["id"]
    client.post(
        "/api/v1/transactions",
        headers=_header(token_a),
        json={
            "account_id": akun_a,
            "type": "expense",
            "amount_minor": 10_000,
            "occurred_at": "2026-12-20T10:00:00",
            "input_method": "manual",
            "confirm": True,
        },
    )

    del_resp = client.delete("/api/v1/account", headers=_header(token_a))
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True

    # Token pengguna yang dihapus tidak lagi sah.
    assert client.get("/api/v1/auth/me", headers=_header(token_a)).status_code == 401
    # Pengguna lain tidak ikut terhapus.
    assert client.get("/api/v1/auth/me", headers=_header(token_b)).status_code == 200
