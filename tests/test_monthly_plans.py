"""Tes fitur kantong (perluasan akun) dan rencana bulanan beserta realisasinya."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "budi@contoh.com") -> dict[str, str]:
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
    return {"Authorization": f"Bearer {token}"}


def _buat_kantong(
    client: TestClient,
    token: str,
    name: str,
    *,
    account_type: str = "pocket",
    color: str | None = "#0F766E",
    icon: str | None = "wallet",
    description: str | None = None,
    opening_balance_minor: int = 0,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": name,
        "type": account_type,
        "opening_balance_minor": opening_balance_minor,
    }
    if color is not None:
        payload["color"] = color
    if icon is not None:
        payload["icon"] = icon
    if description is not None:
        payload["description"] = description

    response = client.post("/api/v1/accounts", headers=_header(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _buat_rencana(
    client: TestClient,
    token: str,
    year: int = 2027,
    month: int = 1,
    *,
    title: str | None = None,
    notes: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {"year": year, "month": month}
    if title is not None:
        payload["title"] = title
    if notes is not None:
        payload["notes"] = notes
    response = client.post("/api/v1/plans", headers=_header(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Perluasan Akun -> Kantong (tanpa batas jumlah)
# ---------------------------------------------------------------------------


def test_buat_banyak_kantong_dengan_metadata(client: TestClient) -> None:
    """Pengguna bisa membuat banyak kantong dengan ikon, warna, dan catatan."""
    token = _daftar(client)["access_token"]

    for idx in range(1, 16):
        kantong = _buat_kantong(
            client,
            token,
            f"Kantong {idx}",
            color="#0F766E",
            icon="savings",
            description=f"Catatan kantong {idx}",
        )
        assert kantong["type"] == "pocket"
        assert kantong["type_label"] == "Kantong"
        assert kantong["color"] == "#0F766E"
        assert kantong["icon"] == "savings"
        assert kantong["description"] == f"Catatan kantong {idx}"

    daftar = client.get("/api/v1/accounts", headers=_header(token)).json()
    assert daftar["total"] == 15
    assert len(daftar["items"]) == 15


def test_ubah_dan_hapus_metadata_kantong(client: TestClient) -> None:
    """Warna, ikon, dan catatan kantong bisa diubah atau dikosongkan."""
    token = _daftar(client)["access_token"]
    kantong = _buat_kantong(client, token, "Tabungan Liburan", color="#2563EB", icon="flight")

    res = client.patch(
        f"/api/v1/accounts/{kantong['id']}",
        headers=_header(token),
        json={"color": "#d97706", "description": "Ke Bali", "icon": None},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["color"] == "#D97706"
    assert body["description"] == "Ke Bali"
    assert body["icon"] is None


def test_warna_kantong_tidak_valid_ditolak(client: TestClient) -> None:
    """Format warna selain hex ditolak 422."""
    token = _daftar(client)["access_token"]
    res = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json={"name": "Kantong A", "type": "pocket", "color": "hijau"},
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# Rencana Bulanan & Realisasi
# ---------------------------------------------------------------------------


def test_crud_rencana_bulanan(client: TestClient) -> None:
    """Buat, baca per bulan, daftar, ubah, dan hapus rencana bulanan."""
    token = _daftar(client)["access_token"]

    plan = _buat_rencana(client, token, 2027, 1, title="Awal Tahun", notes="Fokus hemat")
    assert plan["month_label"] == "Januari 2027"
    assert plan["title"] == "Awal Tahun"
    assert plan["summary"]["planned_income_minor"] == 0
    assert plan["summary"]["actual_expense_minor"] == 0

    # Duplikat bulan yang sama ditolak 409
    dup = client.post("/api/v1/plans", headers=_header(token), json={"year": 2027, "month": 1})
    assert dup.status_code == 409

    # Ambil lewat by-month
    by_month = client.get("/api/v1/plans/by-month/2027/1", headers=_header(token))
    assert by_month.status_code == 200
    assert by_month.json()["id"] == plan["id"]

    # Update judul & catatan
    upd = client.patch(
        f"/api/v1/plans/{plan['id']}",
        headers=_header(token),
        json={"title": "Rencana Fix", "notes": None},
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Rencana Fix"
    assert upd.json()["notes"] is None

    # Daftar rencana
    listed = client.get("/api/v1/plans", headers=_header(token)).json()
    assert listed["total"] == 1
    assert listed["items"][0]["month_label"] == "Januari 2027"

    # Hapus rencana
    deleted = client.delete(f"/api/v1/plans/{plan['id']}", headers=_header(token))
    assert deleted.status_code == 204

    not_found = client.get(f"/api/v1/plans/{plan['id']}", headers=_header(token))
    assert not_found.status_code == 404


def test_rencana_dan_realisasi_menghitung_selisih_dan_per_kantong(client: TestClient) -> None:
    """Alur lengkap: buat rencana dulu -> catat realisasi uang masuk & keluar."""
    token = _daftar(client)["access_token"]
    k_utama = _buat_kantong(client, token, "Kantong Utama", opening_balance_minor=1_000_000)
    k_makan = _buat_kantong(client, token, "Kantong Makan")
    plan = _buat_rencana(client, token, 2027, 2)

    # 1. Buat pos rencana pemasukan & pengeluaran
    r_inc = client.post(
        f"/api/v1/plans/{plan['id']}/items",
        headers=_header(token),
        json={
            "account_id": k_utama["id"],
            "type": "income",
            "name": "Gaji",
            "planned_amount_minor": 8_000_000,
        },
    )
    assert r_inc.status_code == 201
    inc_item_id = r_inc.json()["items"][0]["id"]

    r_exp = client.post(
        f"/api/v1/plans/{plan['id']}/items",
        headers=_header(token),
        json={
            "account_id": k_makan["id"],
            "type": "expense",
            "name": "Makan & Dapur",
            "planned_amount_minor": 2_000_000,
        },
    )
    assert r_exp.status_code == 201
    exp_item_id = [i for i in r_exp.json()["items"] if i["name"] == "Makan & Dapur"][0]["id"]

    # 2. Catat realisasi gaji masuk (mewarisi kantong & jenis dari pos)
    res_gaji = client.post(
        f"/api/v1/plans/{plan['id']}/realizations",
        headers=_header(token),
        json={
            "plan_item_id": inc_item_id,
            "amount_minor": 8_500_000,
            "occurred_on": "2027-02-01",
            "description": "Gaji + lembur",
        },
    )
    assert res_gaji.status_code == 201

    # 3. Catat dua kali realisasi makan (total 2.250.000 -> over budget)
    client.post(
        f"/api/v1/plans/{plan['id']}/realizations",
        headers=_header(token),
        json={
            "plan_item_id": exp_item_id,
            "amount_minor": 1_250_000,
            "occurred_on": "2027-02-05",
            "description": "Belanja mingguan 1",
        },
    )
    client.post(
        f"/api/v1/plans/{plan['id']}/realizations",
        headers=_header(token),
        json={
            "plan_item_id": exp_item_id,
            "amount_minor": 1_000_000,
            "occurred_on": "2027-02-15",
            "description": "Belanja mingguan 2",
        },
    )

    # 4. Catat satu realisasi di luar rencana (tanpa plan_item_id)
    res_adhoc = client.post(
        f"/api/v1/plans/{plan['id']}/realizations",
        headers=_header(token),
        json={
            "account_id": k_utama["id"],
            "type": "expense",
            "amount_minor": 150_000,
            "occurred_on": "2027-02-20",
            "description": "Servis ban dadakan",
        },
    )
    assert res_adhoc.status_code == 201
    detail = res_adhoc.json()

    summary = detail["summary"]
    assert summary["planned_income_minor"] == 8_000_000
    assert summary["actual_income_minor"] == 8_500_000
    assert summary["income_diff_minor"] == 500_000
    assert summary["income_progress_percent"] == 106.25
    assert summary["planned_expense_minor"] == 2_000_000
    assert summary["actual_expense_minor"] == 2_400_000
    assert summary["expense_diff_minor"] == 400_000
    assert summary["expense_remaining_minor"] == -400_000
    assert summary["expense_progress_percent"] == 120.0
    assert summary["planned_net_minor"] == 6_000_000
    assert summary["actual_net_minor"] == 6_100_000
    assert summary["unplanned_expense_minor"] == 150_000
    assert summary["unplanned_income_minor"] == 0
    assert summary["item_count"] == 2
    assert summary["realization_count"] == 4

    items_by_name = {i["name"]: i for i in detail["items"]}
    assert items_by_name["Gaji"]["is_achieved"] is True
    assert items_by_name["Gaji"]["is_over_budget"] is False
    assert items_by_name["Makan & Dapur"]["actual_amount_minor"] == 2_250_000
    assert items_by_name["Makan & Dapur"]["remaining_amount_minor"] == -250_000
    assert items_by_name["Makan & Dapur"]["is_over_budget"] is True
    assert items_by_name["Makan & Dapur"]["realization_count"] == 2

    pockets = {p["account_name"]: p for p in detail["pocket_breakdown"]}
    assert pockets["Kantong Utama"]["actual_income_minor"] == 8_500_000
    assert pockets["Kantong Utama"]["actual_expense_minor"] == 150_000
    assert pockets["Kantong Makan"]["planned_expense_minor"] == 2_000_000
    assert pockets["Kantong Makan"]["actual_expense_minor"] == 2_250_000

    # 5. Pastikan terpisah sepenuhnya dari transaksi dashboard & saldo akun!
    txs = client.get("/api/v1/transactions", headers=_header(token)).json()
    assert txs["total"] == 0

    dash = client.get("/api/v1/dashboard/summary?period=bulan-ini", headers=_header(token)).json()
    assert dash["income_minor"] == 0
    assert dash["expense_minor"] == 0

    akun_utama = client.get(f"/api/v1/accounts/{k_utama['id']}", headers=_header(token)).json()
    assert akun_utama["balance_minor"] == 1_000_000


def test_realisasi_salah_jenis_dan_hapus_pos(client: TestClient) -> None:
    """Validasi jenis realisasi & hapus pos tidak menghapus histori realisasi."""
    token = _daftar(client)["access_token"]
    kantong = _buat_kantong(client, token, "Kantong Transport")
    plan = _buat_rencana(client, token, 2027, 3)

    item_res = client.post(
        f"/api/v1/plans/{plan['id']}/items",
        headers=_header(token),
        json={
            "account_id": kantong["id"],
            "type": "expense",
            "name": "Bensin",
            "planned_amount_minor": 300_000,
        },
    )
    item_id = item_res.json()["items"][0]["id"]

    # Jenis tidak cocok ditolak 422
    wrong_type = client.post(
        f"/api/v1/plans/{plan['id']}/realizations",
        headers=_header(token),
        json={"plan_item_id": item_id, "type": "income", "amount_minor": 50_000},
    )
    assert wrong_type.status_code == 422

    # Realisasi valid
    ok = client.post(
        f"/api/v1/plans/{plan['id']}/realizations",
        headers=_header(token),
        json={"plan_item_id": item_id, "amount_minor": 100_000},
    )
    assert ok.status_code == 201
    real_id = ok.json()["realizations"][0]["id"]

    # Tidak bisa ubah jenis pos jika sudah ada realisasi
    chg = client.patch(
        f"/api/v1/plans/{plan['id']}/items/{item_id}",
        headers=_header(token),
        json={"type": "income"},
    )
    assert chg.status_code == 409

    # Hapus pos -> realisasi tetap ada sebagai di luar rencana
    del_item = client.delete(f"/api/v1/plans/{plan['id']}/items/{item_id}", headers=_header(token))
    assert del_item.status_code == 200
    body = del_item.json()
    assert body["summary"]["item_count"] == 0
    assert body["summary"]["realization_count"] == 1
    assert body["summary"]["unplanned_expense_minor"] == 100_000
    assert body["realizations"][0]["plan_item_id"] is None

    # Update & delete realisasi
    upd_real = client.patch(
        f"/api/v1/plans/{plan['id']}/realizations/{real_id}",
        headers=_header(token),
        json={"amount_minor": 120_000, "description": "Pertamax"},
    )
    assert upd_real.status_code == 200
    assert upd_real.json()["summary"]["actual_expense_minor"] == 120_000

    del_real = client.delete(
        f"/api/v1/plans/{plan['id']}/realizations/{real_id}", headers=_header(token)
    )
    assert del_real.status_code == 200
    assert del_real.json()["summary"]["realization_count"] == 0


def test_salin_pos_dari_bulan_sebelumnya(client: TestClient) -> None:
    """Salin seluruh pos rencana dari bulan lalu ke bulan target."""
    token = _daftar(client)["access_token"]
    kantong = _buat_kantong(client, token, "Kantong Gaji")
    jan = _buat_rencana(client, token, 2027, 1)
    client.post(
        f"/api/v1/plans/{jan['id']}/items",
        headers=_header(token),
        json={
            "account_id": kantong["id"],
            "type": "income",
            "name": "Gaji Pokok",
            "planned_amount_minor": 5_000_000,
        },
    )
    client.post(
        f"/api/v1/plans/{jan['id']}/items",
        headers=_header(token),
        json={
            "account_id": kantong["id"],
            "type": "expense",
            "name": "Kontrakan",
            "planned_amount_minor": 1_500_000,
        },
    )

    feb = _buat_rencana(client, token, 2027, 2)
    copied = client.post(
        f"/api/v1/plans/{feb['id']}/copy-from",
        headers=_header(token),
        json={"source_year": 2027, "source_month": 1},
    )
    assert copied.status_code == 200
    data = copied.json()
    assert data["copied_count"] == 2
    assert data["plan"]["summary"]["planned_income_minor"] == 5_000_000
    assert data["plan"]["summary"]["planned_expense_minor"] == 1_500_000
    assert data["plan"]["summary"]["actual_income_minor"] == 0


def test_isolasi_kepemilikan_rencana_bulanan(client: TestClient) -> None:
    """Pengguna A tidak boleh mengakses atau mengubah rencana milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    kantong_budi = _buat_kantong(client, budi["access_token"], "Kantong Budi")
    kantong_sari = _buat_kantong(client, sari["access_token"], "Kantong Sari")
    plan_sari = _buat_rencana(client, sari["access_token"], 2027, 4)

    # Budi tidak bisa lihat/ubah/hapus rencana Sari
    assert (
        client.get(
            f"/api/v1/plans/{plan_sari['id']}", headers=_header(budi["access_token"])
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/plans/{plan_sari['id']}",
            headers=_header(budi["access_token"]),
            json={"title": "Hacked"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/plans/{plan_sari['id']}", headers=_header(budi["access_token"])
        ).status_code
        == 404
    )

    # Budi tidak bisa menambah pos ke rencana Sari atau memakai kantong Sari
    assert (
        client.post(
            f"/api/v1/plans/{plan_sari['id']}/items",
            headers=_header(budi["access_token"]),
            json={
                "account_id": kantong_budi["id"],
                "type": "expense",
                "name": "Ilegal",
                "planned_amount_minor": 10_000,
            },
        ).status_code
        == 404
    )

    plan_budi = _buat_rencana(client, budi["access_token"], 2027, 4)
    assert (
        client.post(
            f"/api/v1/plans/{plan_budi['id']}/items",
            headers=_header(budi["access_token"]),
            json={
                "account_id": kantong_sari["id"],
                "type": "expense",
                "name": "Pakai Kantong Sari",
                "planned_amount_minor": 10_000,
            },
        ).status_code
        == 404
    )


def _buat_kategori(
    client: TestClient, token: str, name: str, kind: str = "expense"
) -> dict[str, object]:
    res = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": name, "kind": kind},
    )
    if res.status_code == 409:
        listed = client.get("/api/v1/categories", headers=_header(token)).json()["items"]
        for cat in listed:
            if cat["name"].lower() == name.lower() and cat["kind"] == kind:
                return cat
    assert res.status_code == 201, res.text
    return res.json()


def test_realisasi_otomatis_terhubung_dari_transaksi_tersimpan(client: TestClient) -> None:
    """Budget makan 3jt + transaksi makan 4jt otomatis mendeteksi melebihi budget 1jt."""
    token = _daftar(client)["access_token"]
    kantong = _buat_kantong(client, token, "Dompet Utama")
    kat_makan = _buat_kategori(client, token, "Makan", "expense")
    kat_hutang = _buat_kategori(client, token, "Bayar Hutang", "expense")
    kat_gaji = _buat_kategori(client, token, "Gaji", "income")

    plan = _buat_rencana(client, token, 2026, 5)
    client.post(
        f"/api/v1/plans/{plan['id']}/items/batch",
        headers=_header(token),
        json={
            "items": [
                {
                    "account_id": kantong["id"],
                    "category_id": kat_gaji["id"],
                    "type": "income",
                    "name": "Gaji Bulanan",
                    "planned_amount_minor": 8_000_000,
                },
                {
                    "account_id": kantong["id"],
                    "category_id": kat_makan["id"],
                    "type": "expense",
                    "name": "Budget Makan",
                    "planned_amount_minor": 3_000_000,
                },
                {
                    "account_id": kantong["id"],
                    "category_id": kat_hutang["id"],
                    "type": "expense",
                    "name": "Cicilan Hutang",
                    "planned_amount_minor": 1_500_000,
                },
            ]
        },
    )

    # Transaksi tersimpan: makan 2.5jt + 1.5jt = 4jt (over budget 1jt)
    for amount, desc, day in [
        (2_500_000, "Makan minggu 1-2", "2026-05-05T12:00:00"),
        (1_500_000, "Makan minggu 3-4", "2026-05-20T12:00:00"),
    ]:
        r = client.post(
            "/api/v1/transactions",
            headers=_header(token),
            json={
                "account_id": kantong["id"],
                "category_id": kat_makan["id"],
                "type": "expense",
                "amount_minor": amount,
                "occurred_at": day,
                "description": desc,
                "confirm": True,
            },
        )
        assert r.status_code == 201, r.text

    # Draft transaksi TIDAK boleh masuk realisasi
    draft = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": kantong["id"],
            "category_id": kat_makan["id"],
            "type": "expense",
            "amount_minor": 999_000,
            "occurred_at": "2026-05-21T12:00:00",
            "description": "Masih draf",
            "confirm": False,
        },
    )
    assert draft.status_code == 201

    # Transaksi di luar budget (tanpa pos yang cocok)
    r_luar = client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": kantong["id"],
            "type": "expense",
            "amount_minor": 200_000,
            "occurred_at": "2026-05-22T12:00:00",
            "description": "Servis dadakan",
            "confirm": True,
        },
    )
    assert r_luar.status_code == 201

    detail = client.get("/api/v1/plans/by-month/2026/5", headers=_header(token)).json()
    summary = detail["summary"]
    assert summary["planned_expense_minor"] == 4_500_000
    assert summary["actual_expense_minor"] == 4_200_000
    assert summary["unplanned_expense_minor"] == 200_000
    assert summary["over_budget_count"] == 1
    assert summary["total_over_budget_minor"] == 1_000_000
    assert summary["linked_transaction_count"] == 3

    by_name = {i["name"]: i for i in detail["items"]}
    makan = by_name["Budget Makan"]
    assert makan["actual_amount_minor"] == 4_000_000
    assert makan["remaining_amount_minor"] == -1_000_000
    assert makan["over_budget_amount_minor"] == 1_000_000
    assert makan["is_over_budget"] is True
    assert makan["budget_status"] == "over_budget"
    assert makan["status_label"] == "Melebihi budget"
    assert makan["linked_transaction_count"] == 2

    hutang = by_name["Cicilan Hutang"]
    assert hutang["actual_amount_minor"] == 0
    assert hutang["is_over_budget"] is False
    assert hutang["budget_status"] == "safe"


def test_parse_budget_dengan_ai_dan_simpan_batch(client: TestClient) -> None:
    """Endpoint parse-ai mengembalikan kandidat tanpa menulis ke database."""
    from app.ai.schemas import ExtractionCandidate, TransactionPart
    from app.api.deps import get_ai_client

    class FakeAI:
        provider_id = "gemini"
        api_key = "fake-key"
        model = "fake-model"

        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, *, text, categories, today, timezone):  # noqa: ANN001
            return ExtractionCandidate(
                is_transaction=True,
                transactions=[
                    TransactionPart(
                        type="expense",
                        amount_text="3jt",
                        category_guess="Makan",
                        description="Makan",
                    ),
                    TransactionPart(
                        type="expense",
                        amount_text="1,5jt",
                        category_guess="Bayar Hutang",
                        description="Bayar hutang",
                    ),
                    TransactionPart(
                        type="income",
                        amount_text="8jt",
                        category_guess="Gaji",
                        description="Gaji",
                    ),
                ],
            )

        def summarize(self, *, facts, period_label):  # noqa: ANN001
            return ""

    token = _daftar(client)["access_token"]
    kantong = _buat_kantong(client, token, "Kantong Utama")
    _buat_kategori(client, token, "Makan", "expense")
    _buat_kategori(client, token, "Bayar Hutang", "expense")
    _buat_kategori(client, token, "Gaji", "income")
    plan = _buat_rencana(client, token, 2027, 6)

    client.app.dependency_overrides[get_ai_client] = lambda: FakeAI()
    try:
        res = client.post(
            f"/api/v1/plans/{plan['id']}/items/parse-ai",
            headers=_header(token),
            json={"text": "budget makan 3jt, bayar hutang 1,5jt, gaji 8jt"},
        )
    finally:
        client.app.dependency_overrides.pop(get_ai_client, None)

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "ready"
    assert len(body["items"]) == 3
    assert body["items"][0]["planned_amount_minor"] == 3_000_000
    assert body["items"][0]["category_name"] == "Makan"
    assert body["items"][1]["planned_amount_minor"] == 1_500_000
    assert body["items"][1]["category_name"] == "Bayar Hutang"
    assert body["items"][2]["type"] == "income"
    assert body["items"][2]["planned_amount_minor"] == 8_000_000

    # Belum ada yang tersimpan sebelum pengguna mengonfirmasi
    current = client.get(f"/api/v1/plans/{plan['id']}", headers=_header(token)).json()
    assert current["summary"]["item_count"] == 0

    # Simpan batch setelah konfirmasi pengguna
    batch = client.post(
        f"/api/v1/plans/{plan['id']}/items/batch",
        headers=_header(token),
        json={
            "items": [
                {
                    "account_id": kantong["id"],
                    "category_id": item["category_id"],
                    "type": item["type"],
                    "name": item["name"],
                    "planned_amount_minor": item["planned_amount_minor"],
                }
                for item in body["items"]
            ]
        },
    )
    assert batch.status_code == 201, batch.text
    assert batch.json()["summary"]["item_count"] == 3
    assert batch.json()["summary"]["planned_expense_minor"] == 4_500_000
    assert batch.json()["summary"]["planned_income_minor"] == 8_000_000
