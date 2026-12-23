"""Tes prediksi arus kas (Tahap 16)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.client import GeminiClient
from app.services import forecast_service
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "prediksi@contoh.com") -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Prediksi"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return {"access_token": body["access_token"], "user_id": body["user"]["id"]}


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str, opening_balance_minor: int = 0) -> str:
    resp = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json={"name": "Dompet", "opening_balance_minor": opening_balance_minor},
    )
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
        hour=10, minute=0, second=0, microsecond=0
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


def test_data_kurang_tidak_mengembalikan_angka_prediksi(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    _buat_tx(
        client, token, akun, tipe="income", amount_minor=1_000_000, description="Gaji", hari_lalu=10
    )

    body = client.get("/api/v1/forecast/cashflow?horizon=30d", headers=_header(token)).json()
    assert body["status"] == "insufficient_data"
    assert "scenarios" not in body
    assert "predicted_net_minor" not in body
    assert body["data_months_required"] == 2

    # Tidak ada baris tersimpan di tabel forecasts.
    history = client.get("/api/v1/forecast/history", headers=_header(token)).json()
    assert history["total"] == 0


def test_prediksi_hanya_memakai_pola_terkonfirmasi_dan_urut_skenario(client: TestClient) -> None:
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token, opening_balance_minor=10_000_000)

    # Data 3 bulan terakhir (cukup di atas ambang 60 hari & >= 2 bulan).
    for hari in (75, 45, 15):
        _buat_tx(
            client,
            token,
            akun,
            tipe="income",
            amount_minor=5_000_000,
            description="Gaji bulanan",
            hari_lalu=hari,
        )
    _buat_tx(
        client,
        token,
        akun,
        tipe="expense",
        amount_minor=1_000_000,
        description="Belanja harian",
        hari_lalu=5,
    )

    # Sebelum konfirmasi -> asumsi tidak memuat "Gaji bulanan" sebagai pola berulang.
    before = client.get("/api/v1/forecast/cashflow?horizon=30d", headers=_header(token)).json()
    assert before["status"] == "ok"
    assert not any("Gaji bulanan" in a for a in before["assumptions"])

    # Konfirmasi pola berulang.
    rec = client.get("/api/v1/forecast/recurring", headers=_header(token)).json()
    rule_id = rec["items"][0]["id"]
    client.post(f"/api/v1/forecast/recurring/{rule_id}/confirm", headers=_header(token))

    after = client.get("/api/v1/forecast/cashflow?horizon=30d", headers=_header(token)).json()
    assert after["status"] == "ok"
    assert after["calculated_by"] == "app"
    assert after["method"] == "recurring_plus_average"
    assert any("Gaji bulanan" in a for a in after["assumptions"])

    sc = after["scenarios"]
    assert (
        sc["pessimistic"]["net_minor"] < sc["expected"]["net_minor"] < sc["optimistic"]["net_minor"]
    )

    # Riwayat menyimpan kedua prediksi yang berhasil.
    history = client.get("/api/v1/forecast/history", headers=_header(token)).json()
    assert history["total"] == 2
    assert len(history["items"][0]["assumptions"]) >= 1


def test_peringatan_defisit_muncul_saat_pesimis_negatif(client: TestClient) -> None:
    token = _daftar(client, email="defisit@contoh.com")["access_token"]
    akun = _buat_akun(client, token, opening_balance_minor=100_000)

    _buat_tx(
        client,
        token,
        akun,
        tipe="expense",
        amount_minor=2_000_000,
        description="Biaya A",
        hari_lalu=70,
    )
    _buat_tx(
        client,
        token,
        akun,
        tipe="expense",
        amount_minor=2_000_000,
        description="Biaya B",
        hari_lalu=35,
    )
    _buat_tx(
        client,
        token,
        akun,
        tipe="expense",
        amount_minor=2_000_000,
        description="Biaya C",
        hari_lalu=5,
    )

    body = client.get("/api/v1/forecast/cashflow?horizon=30d", headers=_header(token)).json()
    assert body["status"] == "ok"
    assert body["scenarios"]["pessimistic"]["net_minor"] < 0
    assert any("defisit" in w.lower() for w in body["warnings"])


def test_prediksi_dengan_narasi_ai_tetap_dihitung_aplikasi(
    client: TestClient, session: Session
) -> None:
    data_user = _daftar(client, email="fcai@contoh.com")
    token = data_user["access_token"]
    user_id = data_user["user_id"]
    akun = _buat_akun(client, token, opening_balance_minor=5_000_000)

    _buat_tx(
        client, token, akun, tipe="income", amount_minor=3_000_000, description="Gaji", hari_lalu=70
    )
    _buat_tx(
        client, token, akun, tipe="income", amount_minor=3_000_000, description="Gaji", hari_lalu=40
    )
    _buat_tx(
        client,
        token,
        akun,
        tipe="expense",
        amount_minor=1_000_000,
        description="Makan",
        hari_lalu=10,
    )

    class _FakeAI(GeminiClient):
        def __init__(self) -> None:
            super().__init__(api_key="dummy-key")

        def summarize(self, *, facts: str, period_label: str) -> str:
            return "Narasi prediksi singkat dari angka kode."

    result = forecast_service.build_cashflow_forecast(
        session,
        user_id=user_id,
        hari_ini=datetime.now(UTC).date(),
        horizon="30d",
        ai_client=_FakeAI(),
    )
    assert result["status"] == "ok"
    assert result["calculated_by"] == "app"
    assert result["narrative"]["available"] is True
    assert result["narrative"]["generated_by"] == "ai"
