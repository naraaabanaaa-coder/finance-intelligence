"""Tes endpoint analisis pengeluaran (Tahap 15)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.client import GeminiClient
from app.services import analysis_service
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "sari@contoh.com") -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Sari"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"access_token": body["access_token"], "user_id": body["user"]["id"]}


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str, nama: str = "Dompet") -> str:
    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": nama})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _kategori(client: TestClient, token: str, nama: str) -> str:
    response = client.get("/api/v1/categories", headers=_header(token))
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["name"] == nama:
            return str(item["id"])
    raise AssertionError(f"kategori '{nama}' tidak ditemukan")


def _tanggal(hari_lalu: int) -> str:
    waktu = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=hari_lalu)
    return waktu.replace(hour=10, minute=0, second=0, microsecond=0).isoformat()


def _buat_tx(
    client: TestClient,
    token: str,
    account_id: str,
    *,
    category_id: str | None = None,
    tipe: str = "expense",
    amount_minor: int = 50_000,
    occurred_at: str | None = None,
    description: str | None = None,
    confirm: bool = True,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "account_id": account_id,
        "type": tipe,
        "amount_minor": amount_minor,
        "occurred_at": occurred_at or _tanggal(1),
        "input_method": "manual",
        "confirm": confirm,
    }
    if category_id is not None:
        payload["category_id"] = category_id
    if description is not None:
        payload["description"] = description
    response = client.post("/api/v1/transactions", headers=_header(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_spending_tanpa_data_jujur_insufficient_data(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    body = client.get("/api/v1/analysis/spending", headers=_header(token)).json()
    assert body["status"] == "insufficient_data"
    assert body["total_expense_minor"] == 0
    assert body["insights"]["available"] is False
    assert "belum cukup" in body["insights"]["reason"].lower()


def test_spending_membandingkan_periode_dan_menandai_basis(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")
    transport = _kategori(client, token, "Transportasi")

    # Gunakan rentang tanggal penuh yang sebanding (2 periode @ 10 hari).
    awal_ini = (datetime.now(UTC).date() - timedelta(days=10)).isoformat()
    akhir_ini = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()
    awal_prev = (datetime.now(UTC).date() - timedelta(days=20)).isoformat()
    akhir_prev = (datetime.now(UTC).date() - timedelta(days=11)).isoformat()

    _buat_tx(
        client,
        token,
        akun,
        category_id=makanan,
        amount_minor=100_000,
        occurred_at=f"{awal_prev}T10:00:00",
    )
    _buat_tx(
        client,
        token,
        akun,
        category_id=makanan,
        amount_minor=150_000,
        occurred_at=f"{awal_ini}T10:00:00",
    )
    _buat_tx(
        client,
        token,
        akun,
        category_id=transport,
        amount_minor=50_000,
        occurred_at=f"{akhir_ini}T10:00:00",
    )
    # Transaksi draf tidak boleh ikut terhitung.
    _buat_tx(
        client,
        token,
        akun,
        category_id=makanan,
        amount_minor=9_000_000,
        occurred_at=f"{akhir_ini}T12:00:00",
        confirm=False,
    )

    resp = client.get(
        f"/api/v1/analysis/spending?from={awal_ini}&to={akhir_ini}",
        headers=_header(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["status"] == "ok"
    assert body["is_comparable"] is True
    assert body["total_expense_minor"] == 200_000
    assert body["previous_total_expense_minor"] == 100_000
    assert body["largest_category"]["name"] == "Makanan & Minuman"
    assert body["by_category"][0]["trend"] == "up"
    assert body["by_category"][0]["change_percent"] == 50.0
    assert all(item["basis"] == "deterministic" for item in body["insights"]["items"])
    assert body["previous_period"]["from"] == awal_prev
    assert body["previous_period"]["to"] == akhir_prev


def test_spending_peringatan_periode_belum_penuh(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")
    _buat_tx(client, token, akun, category_id=makanan, amount_minor=50_000, occurred_at=_tanggal(1))
    _buat_tx(
        client, token, akun, category_id=makanan, amount_minor=40_000, occurred_at=_tanggal(35)
    )

    # Bulan ini biasanya belum selesai -> is_comparable False jika bukan hari terakhir.
    body = client.get(
        "/api/v1/analysis/spending?period=bulan-ini",
        headers=_header(token),
    ).json()
    assert body["status"] == "ok"
    today = datetime.now(UTC).date()
    if today.day < 28:
        assert body["is_comparable"] is False
        assert body["comparison_note"] is not None


def test_anomalies_mendeteksi_pengeluaran_tidak_wajar_dengan_alasan(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")

    for i in range(1, 6):
        _buat_tx(
            client,
            token,
            akun,
            category_id=makanan,
            amount_minor=50_000,
            occurred_at=_tanggal(i + 2),
            description=f"Makan {i}",
        )
    _buat_tx(
        client,
        token,
        akun,
        category_id=makanan,
        amount_minor=800_000,
        occurred_at=_tanggal(1),
        description="Makan besar",
    )

    body = client.get("/api/v1/analysis/anomalies?period=30-hari", headers=_header(token)).json()
    assert body["status"] == "ok"
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["amount_minor"] == 800_000
    assert item["baseline_average_minor"] == 50_000
    assert "Rp 50.000" in item["explanation"]
    assert "Rp 800.000" in item["explanation"]
    assert item["basis"] == "deterministic"


def test_anomalies_data_kurang_mengembalikan_insufficient_data(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    _buat_tx(client, token, akun, amount_minor=50_000)

    body = client.get("/api/v1/analysis/anomalies", headers=_header(token)).json()
    assert body["status"] == "insufficient_data"
    assert body["items"] == []


def test_savings_menyarankan_area_tanpa_menghakimi(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")
    transport = _kategori(client, token, "Transportasi")

    awal_ini = (datetime.now(UTC).date() - timedelta(days=10)).isoformat()
    akhir_ini = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()
    awal_prev = (datetime.now(UTC).date() - timedelta(days=20)).isoformat()

    _buat_tx(
        client,
        token,
        akun,
        category_id=makanan,
        amount_minor=100_000,
        occurred_at=f"{awal_prev}T10:00:00",
    )
    _buat_tx(
        client,
        token,
        akun,
        category_id=makanan,
        amount_minor=200_000,
        occurred_at=f"{awal_ini}T10:00:00",
    )
    _buat_tx(
        client,
        token,
        akun,
        category_id=transport,
        amount_minor=100_000,
        occurred_at=f"{akhir_ini}T10:00:00",
    )

    body = client.get(
        f"/api/v1/analysis/savings?from={awal_ini}&to={akhir_ini}",
        headers=_header(token),
    ).json()
    assert body["status"] == "ok"
    assert len(body["items"]) >= 1
    assert any(item["category_name"] == "Makanan & Minuman" for item in body["items"])
    assert all(item["basis"] == "deterministic" for item in body["items"])


def test_narasi_ai_ditandai_basis_ai(client: TestClient, session: Session) -> None:
    akun_data = _daftar(client, email="ai@contoh.com")
    token = akun_data["access_token"]
    user_id = akun_data["user_id"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")
    _buat_tx(client, token, akun, category_id=makanan, amount_minor=100_000)

    class _FakeAI(GeminiClient):
        def __init__(self) -> None:
            super().__init__(api_key="dummy-key")

        def summarize(self, *, facts: str, period_label: str) -> str:
            return "Ringkasan AI singkat untuk periode ini."

    data = analysis_service.build_spending_analysis(
        session,
        user_id=user_id,
        hari_ini=datetime.now(UTC).date(),
        ai_client=_FakeAI(),
    )
    ai_items = [item for item in data["insights"]["items"] if item["basis"] == "ai"]
    assert len(ai_items) == 1
    assert ai_items[0]["disclaimer"] is not None
