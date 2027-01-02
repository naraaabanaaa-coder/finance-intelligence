"""Tes end-to-end Budgeting vs Realisasi, Cash Pocket, Tarik Tunai, dan Transfer."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "uji@contoh.com") -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Uji"},
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _kategori(client: TestClient, token: str, name: str, kind: str = "expense") -> dict:
    res = client.post(
        "/api/v1/categories",
        headers=_h(token),
        json={"name": name, "kind": kind},
    )
    if res.status_code == 409:
        items = client.get("/api/v1/categories", headers=_h(token)).json()["items"]
        for c in items:
            if c["name"].lower() == name.lower() and c["kind"] == kind:
                return c
    assert res.status_code == 201, res.text
    return res.json()


def test_ensure_default_pockets_idempoten(client: TestClient) -> None:
    """Siapkan Kantong Utama & Kantong Cash sekali saja tanpa duplikat."""
    token = _daftar(client)

    r1 = client.post("/api/v1/accounts/ensure-default-pockets", headers=_h(token))
    assert r1.status_code == 200
    items1 = r1.json()["items"]
    names = {a["name"] for a in items1}
    assert "Kantong Utama" in names
    assert "Kantong Cash" in names
    assert len(items1) == 2

    # Panggilan kedua tidak menggandakan
    r2 = client.post("/api/v1/accounts/ensure-default-pockets", headers=_h(token))
    assert r2.status_code == 200
    assert r2.json()["total"] == 2


def test_skenario_tarik_tunai_pengeluaran_edit_hapus_dan_dashboard(client: TestClient) -> None:
    """Skenario penuh sesuai prompt: saldo awal 10jt + 500rb -> tarik 1jt -> belanja."""
    token = _daftar(client)
    pockets = client.post("/api/v1/accounts/ensure-default-pockets", headers=_h(token)).json()["items"]
    utama = next(a for a in pockets if a["name"] == "Kantong Utama")
    cash = next(a for a in pockets if a["name"] == "Kantong Cash")

    # Atur saldo awal: Utama 10jt, Cash 500rb
    assert (
        client.patch(
            f"/api/v1/accounts/{utama['id']}",
            headers=_h(token),
            json={"opening_balance_minor": 10_000_000},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/accounts/{cash['id']}",
            headers=_h(token),
            json={"opening_balance_minor": 500_000},
        ).status_code
        == 200
    )

    # 1. Tarik tunai Rp 1.000.000 dari Kantong Utama -> Kantong Cash
    tr_res = client.post(
        "/api/v1/transfers",
        headers=_h(token),
        json={
            "from_account_id": utama["id"],
            "to_account_id": cash["id"],
            "amount_minor": 1_000_000,
            "transfer_type": "cash_withdrawal",
            "occurred_at": "2026-01-10T09:00:00",
            "description": "Tarik tunai ATM",
        },
    )
    assert tr_res.status_code == 201, tr_res.text
    tr_body = tr_res.json()
    assert tr_body["transfer_type"] == "cash_withdrawal"
    assert tr_body["from_account"]["balance_minor"] == 9_000_000
    assert tr_body["to_account"]["balance_minor"] == 1_500_000

    # Total saldo aset tidak berubah, dan tarik tunai BUKAN pengeluaran!
    dash = client.get(
        "/api/v1/dashboard/summary?from=2026-01-01&to=2026-01-31", headers=_h(token)
    ).json()
    assert dash["total_balance_minor"] == 10_500_000
    assert dash["expense_minor"] == 0
    assert dash["income_minor"] == 0
    assert dash["pocket_summary"]["main_pocket_balance_minor"] == 9_000_000
    assert dash["pocket_summary"]["cash_pocket_balance_minor"] == 1_500_000

    # 2. Validasi cegah saldo negatif saat transfer melebihi saldo
    bad_tr = client.post(
        "/api/v1/transfers",
        headers=_h(token),
        json={
            "from_account_id": cash["id"],
            "to_account_id": utama["id"],
            "amount_minor": 2_000_000,
            "occurred_at": "2026-01-10T10:00:00",
        },
    )
    assert bad_tr.status_code == 422
    assert "tidak mencukupi" in bad_tr.json()["error"]["message"].lower()

    # 3. Pengeluaran Rp 50.000 dari Kantong Cash & Rp 200.000 dari Kantong Utama
    kat_makan = _kategori(client, token, "Makan", "expense")
    kat_belanja = _kategori(client, token, "Belanja", "expense")

    tx_cash = client.post(
        "/api/v1/transactions",
        headers=_h(token),
        json={
            "account_id": cash["id"],
            "category_id": kat_makan["id"],
            "type": "expense",
            "amount_minor": 50_000,
            "occurred_at": "2026-01-11T12:00:00",
            "description": "Makan siang tunai",
            "confirm": True,
        },
    ).json()
    tx_main = client.post(
        "/api/v1/transactions",
        headers=_h(token),
        json={
            "account_id": utama["id"],
            "category_id": kat_belanja["id"],
            "type": "expense",
            "amount_minor": 200_000,
            "occurred_at": "2026-01-12T15:00:00",
            "description": "Belanja rekening",
            "confirm": True,
        },
    ).json()

    assert client.get(f"/api/v1/accounts/{cash['id']}", headers=_h(token)).json()["balance_minor"] == 1_450_000
    assert client.get(f"/api/v1/accounts/{utama['id']}", headers=_h(token)).json()["balance_minor"] == 8_800_000

    dash2 = client.get(
        "/api/v1/dashboard/summary?from=2026-01-01&to=2026-01-31", headers=_h(token)
    ).json()
    assert dash2["expense_minor"] == 250_000
    assert dash2["total_balance_minor"] == 10_250_000

    # 4. Riwayat aktivitas per kantong menampilkan transaksi + transfer
    act_cash = client.get(f"/api/v1/accounts/{cash['id']}/activity", headers=_h(token)).json()
    assert act_cash["total"] == 2
    kinds = {item["kind"] for item in act_cash["items"]}
    assert kinds == {"transaction", "transfer_in"}

    # 5. Edit transaksi (ubah nominal makan 50rb -> 75rb) -> saldo cash ikut berubah
    upd_tx = client.patch(
        f"/api/v1/transactions/{tx_cash['id']}",
        headers=_h(token),
        json={"amount_minor": 75_000},
    )
    assert upd_tx.status_code == 200
    assert client.get(f"/api/v1/accounts/{cash['id']}", headers=_h(token)).json()["balance_minor"] == 1_425_000

    # 6. Edit transfer (tarik tunai 1jt -> 1,5jt) -> Utama 8,3jt, Cash 1,925jt
    upd_tr = client.patch(
        f"/api/v1/transfers/{tr_body['id']}",
        headers=_h(token),
        json={"amount_minor": 1_500_000},
    )
    assert upd_tr.status_code == 200
    assert upd_tr.json()["from_account"]["balance_minor"] == 8_300_000
    assert upd_tr.json()["to_account"]["balance_minor"] == 1_925_000

    # 7. Hapus transfer & transaksi -> saldo kembali akurat
    assert client.delete(f"/api/v1/transfers/{tr_body['id']}", headers=_h(token)).status_code == 204
    assert client.delete(f"/api/v1/transactions/{tx_main['id']}", headers=_h(token)).status_code == 204
    assert client.get(f"/api/v1/accounts/{utama['id']}", headers=_h(token)).json()["balance_minor"] == 10_000_000
    assert client.get(f"/api/v1/accounts/{cash['id']}", headers=_h(token)).json()["balance_minor"] == 425_000


def test_isolasi_kepemilikan_transfer(client: TestClient) -> None:
    """Pengguna lain tidak boleh melihat, mengubah, atau menghapus transfer."""
    budi = _daftar(client, "budi_tr@contoh.com")
    sari = _daftar(client, "sari_tr@contoh.com")
    pockets = client.post("/api/v1/accounts/ensure-default-pockets", headers=_h(budi)).json()["items"]
    utama = next(a for a in pockets if a["name"] == "Kantong Utama")
    cash = next(a for a in pockets if a["name"] == "Kantong Cash")
    client.patch(
        f"/api/v1/accounts/{utama['id']}", headers=_h(budi), json={"opening_balance_minor": 500_000}
    )
    tr = client.post(
        "/api/v1/transfers",
        headers=_h(budi),
        json={
            "from_account_id": utama["id"],
            "to_account_id": cash["id"],
            "amount_minor": 100_000,
            "occurred_at": "2026-01-10T09:00:00",
        },
    ).json()

    assert client.get(f"/api/v1/transfers/{tr['id']}", headers=_h(sari)).status_code == 404
    assert (
        client.patch(
            f"/api/v1/transfers/{tr['id']}", headers=_h(sari), json={"amount_minor": 50_000}
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/transfers/{tr['id']}", headers=_h(sari)).status_code == 404


def test_analisis_budget_vs_actual_lengkap_contoh_prompt(client: TestClient) -> None:
    """Contoh budgeting Januari & perbandingan aktual sesuai prompt."""
    token = _daftar(client, "budget@contoh.com")
    pockets = client.post("/api/v1/accounts/ensure-default-pockets", headers=_h(token)).json()["items"]
    utama = next(a for a in pockets if a["name"] == "Kantong Utama")

    k_makan = _kategori(client, token, "Makan", "expense")
    k_hutang = _kategori(client, token, "Bayar hutang", "expense")
    k_jalan = _kategori(client, token, "Jalan-jalan", "expense")
    k_trans = _kategori(client, token, "Transportasi", "expense")
    k_belanja = _kategori(client, token, "Belanja kebutuhan", "expense")
    k_gaji = _kategori(client, token, "Pemasukan", "income")

    jan = client.post("/api/v1/plans", headers=_h(token), json={"year": 2026, "month": 1}).json()
    batch = client.post(
        f"/api/v1/plans/{jan['id']}/items/batch",
        headers=_h(token),
        json={
            "items": [
                {"account_id": utama["id"], "category_id": k_makan["id"], "type": "expense", "name": "Makan", "planned_amount_minor": 3_000_000},
                {"account_id": utama["id"], "category_id": k_hutang["id"], "type": "expense", "name": "Bayar hutang", "planned_amount_minor": 2_000_000},
                {"account_id": utama["id"], "category_id": k_jalan["id"], "type": "expense", "name": "Jalan-jalan", "planned_amount_minor": 1_000_000},
                {"account_id": utama["id"], "category_id": k_trans["id"], "type": "expense", "name": "Transportasi", "planned_amount_minor": 500_000},
                {"account_id": utama["id"], "category_id": k_belanja["id"], "type": "expense", "name": "Belanja kebutuhan", "planned_amount_minor": 1_000_000},
                {"account_id": utama["id"], "category_id": k_gaji["id"], "type": "income", "name": "Pemasukan", "planned_amount_minor": 10_000_000},
            ]
        },
    )
    assert batch.status_code == 201
    s0 = batch.json()["summary"]
    assert s0["planned_expense_minor"] == 7_500_000
    assert s0["planned_income_minor"] == 10_000_000
    assert s0["planned_net_minor"] == 2_500_000

    # Budgeting tidak memengaruhi dashboard aktual!
    dash0 = client.get(
        "/api/v1/dashboard/summary?from=2026-01-01&to=2026-01-31", headers=_h(token)
    ).json()
    assert dash0["expense_minor"] == 0
    assert dash0["income_minor"] == 0

    # Input transaksi aktual Januari 2026
    for cat_id, amt, desc in [
        (k_makan["id"], 3_500_000, "Total makan Januari"),
        (k_hutang["id"], 1_500_000, "Bayar hutang Januari"),
        (k_jalan["id"], 800_000, "Liburan Januari"),
        (k_trans["id"], 600_000, "Bensin & ojol Januari"),
    ]:
        r = client.post(
            "/api/v1/transactions",
            headers=_h(token),
            json={
                "account_id": utama["id"],
                "category_id": cat_id,
                "type": "expense",
                "amount_minor": amt,
                "occurred_at": "2026-01-15T12:00:00",
                "description": desc,
                "confirm": True,
            },
        )
        assert r.status_code == 201

    # Budgeting bulan Februari tidak boleh mengubah Januari
    feb = client.post("/api/v1/plans", headers=_h(token), json={"year": 2026, "month": 2}).json()
    assert feb["summary"]["planned_expense_minor"] == 0

    detail = client.get("/api/v1/plans/by-month/2026/1", headers=_h(token)).json()
    s = detail["summary"]
    assert s["planned_expense_minor"] == 7_500_000  # tidak berubah oleh transaksi aktual!
    assert s["actual_expense_minor"] == 6_400_000
    assert s["over_budget_count"] == 2  # Makan & Transportasi
    assert s["total_over_budget_minor"] == 600_000  # 500k + 100k
    assert s["under_budget_count"] == 3  # Hutang (500k) + Jalan (200k) + Belanja (1jt)
    assert s["total_under_budget_minor"] == 1_700_000
    assert s["top_expense_category_name"] == "Makan"
    assert s["top_expense_category_amount_minor"] == 3_500_000
    assert s["daily_average_expense_minor"] > 0
    assert len(s["spending_insights"]) >= 3

    by_name = {i["name"]: i for i in detail["items"]}
    assert by_name["Makan"]["budget_status"] == "over_budget"
    assert by_name["Makan"]["remaining_amount_minor"] == -500_000
    assert by_name["Bayar hutang"]["remaining_amount_minor"] == 500_000
    assert by_name["Jalan-jalan"]["remaining_amount_minor"] == 200_000
    assert by_name["Transportasi"]["budget_status"] == "over_budget"
    assert by_name["Transportasi"]["remaining_amount_minor"] == -100_000


def test_ai_realisasi_otomatis_mendeteksi_kantong_cash(client: TestClient) -> None:
    """Kalimat transaksi yang menyebut 'cash' otomatis memilih Kantong Cash."""
    from app.ai.schemas import ExtractionCandidate
    from app.api.deps import get_ai_client

    class FakeAI:
        provider_id = "gemini"
        api_key = "fake"
        model = "fake"

        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, *, text, categories, today, timezone):  # noqa: ANN001
            return ExtractionCandidate(
                is_transaction=True,
                type="expense",
                amount_text="35 ribu",
                category_guess="Makanan & Minuman",
                description="Makan siang",
            )

        def summarize(self, *, facts, period_label):  # noqa: ANN001
            return ""

    token = _daftar(client, "aicash@contoh.com")
    pockets = client.post("/api/v1/accounts/ensure-default-pockets", headers=_h(token)).json()["items"]
    utama = next(a for a in pockets if a["name"] == "Kantong Utama")
    cash = next(a for a in pockets if a["name"] == "Kantong Cash")

    client.app.dependency_overrides[get_ai_client] = lambda: FakeAI()
    try:
        res = client.post(
            "/api/v1/transactions/from-text",
            headers=_h(token),
            json={
                "text": "Hari ini makan siang 35 ribu pakai cash",
                "account_id": utama["id"],
                "confirm": False,
            },
        )
    finally:
        client.app.dependency_overrides.pop(get_ai_client, None)

    assert res.status_code == 200, res.text
    tx = res.json()["transaction"]
    assert tx is not None
    assert tx["status"] == "draft"
    assert tx["amount_minor"] == 35_000
    assert tx["account"]["id"] == cash["id"]
    assert tx["account"]["name"] == "Kantong Cash"
