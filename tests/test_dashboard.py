"""Tes endpoint dashboard.

Mencakup: angka dashboard sama dengan mesin perhitungan Tahap 7, hanya
transaksi ``saved`` yang dihitung, periode tanpa data tetap jujur, perbandingan
periode, dan deret waktu untuk grafik.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.services import calculator
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "budi@contoh.com") -> dict[str, str]:
    """Daftarkan pengguna baru dan kembalikan token-nya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Budi"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"access_token": body["access_token"], "user_id": body["user"]["id"]}


def _header(token: str) -> dict[str, str]:
    """Header Authorization."""
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str, nama: str = "Dompet") -> str:
    """Buat akun lewat API dan kembalikan id-nya."""
    response = client.post("/api/v1/accounts", headers=_header(token), json={"name": nama})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _kategori(client: TestClient, token: str, nama: str) -> str:
    """Ambil id kategori bawaan berdasarkan namanya."""
    response = client.get("/api/v1/categories", headers=_header(token))
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["name"] == nama:
            return str(item["id"])
    raise AssertionError(f"kategori '{nama}' tidak ditemukan")


def _hari_lalu(jumlah_hari: int) -> str:
    """Tanggal lokal (WIB) sejumlah hari dari sekarang, format ISO."""
    sekarang = datetime.now(UTC).replace(tzinfo=None)
    return (
        (sekarang - timedelta(days=jumlah_hari))
        .replace(hour=12, minute=0, second=0, microsecond=0)
        .isoformat()
    )


def _buat_transaksi(
    client: TestClient,
    token: str,
    account_id: str,
    *,
    tipe: str = "expense",
    amount_minor: int = 10_000,
    occurred_at: str | None = None,
    category_id: str | None = None,
    confirm: bool = True,
) -> dict[str, object]:
    """Buat transaksi lewat API."""
    data: dict[str, object] = {
        "account_id": account_id,
        "type": tipe,
        "amount_minor": amount_minor,
        "occurred_at": occurred_at or _hari_lalu(1),
        "input_method": "manual",
        "confirm": confirm,
    }
    if category_id is not None:
        data["category_id"] = category_id

    response = client.post("/api/v1/transactions", headers=_header(token), json=data)
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Ringkasan
# ---------------------------------------------------------------------------


def test_ringkasan_menghitung_pemasukan_dan_pengeluaran(client: TestClient) -> None:
    """Ringkasan menjumlahkan pemasukan dan pengeluaran dengan benar."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    _buat_transaksi(client, token, akun, tipe="income", amount_minor=5_000_000)
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=1_000_000)
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=500_000)

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    assert body["income_minor"] == 5_000_000
    assert body["expense_minor"] == 1_500_000
    assert body["net_minor"] == 3_500_000
    assert body["transaction_count"] == 3
    assert body["currency"] == "IDR"
    assert body["calculated_by"] == "app"


def test_ringkasan_sama_dengan_mesin_perhitungan(client: TestClient) -> None:
    """Angka dashboard sama persis dengan hasil mesin perhitungan Tahap 7."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")

    _buat_transaksi(client, token, akun, tipe="income", amount_minor=7_777_777)
    _buat_transaksi(
        client, token, akun, tipe="expense", amount_minor=1_234_567, category_id=makanan
    )
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=98_765)

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    # Hitung ulang dengan mesin perhitungan yang sama.
    baris = [
        calculator.AmountRow(
            type="income", amount_minor=7_777_777, occurred_at=datetime.now(UTC).date()
        ),
        calculator.AmountRow(
            type="expense", amount_minor=1_234_567, occurred_at=datetime.now(UTC).date()
        ),
        calculator.AmountRow(
            type="expense", amount_minor=98_765, occurred_at=datetime.now(UTC).date()
        ),
    ]
    assert body["income_minor"] == int(calculator.total_amount(baris, tipe="income"))
    assert body["expense_minor"] == int(calculator.total_amount(baris, tipe="expense"))
    assert body["net_minor"] == int(calculator.net_amount(baris))


def test_hanya_transaksi_saved_yang_dihitung(client: TestClient) -> None:
    """Transaksi draft dan confirmed tidak boleh memengaruhi angka."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    _buat_transaksi(client, token, akun, tipe="income", amount_minor=1_000_000, confirm=True)
    _buat_transaksi(client, token, akun, tipe="income", amount_minor=5_000_000, confirm=False)

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    assert body["income_minor"] == 1_000_000
    assert body["transaction_count"] == 1


def test_saldo_menampilkan_seluruh_akun(client: TestClient) -> None:
    """Saldo total = saldo awal + transaksi tersimpan dari semua akun."""
    token = _daftar(client)["access_token"]
    akun_satu = _buat_akun(client, token, "Dompet")
    akun_dua = _buat_akun(client, token, "Rekening")

    response = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json={"name": "Tabungan", "opening_balance_minor": 2_000_000},
    )
    assert response.status_code == 201, response.text
    akun_tiga = str(response.json()["id"])
    assert akun_tiga

    _buat_transaksi(client, token, akun_satu, tipe="income", amount_minor=1_000_000)
    _buat_transaksi(client, token, akun_dua, tipe="expense", amount_minor=300_000)

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    # 2.000.000 (saldo awal) + 1.000.000 − 300.000 = 2.700.000
    assert body["total_balance_minor"] == 2_700_000


def test_periode_tanpa_data_mengembalikan_nol_dengan_penjelasan(client: TestClient) -> None:
    """Periode tanpa data mengembalikan nol, bukan error."""
    token = _daftar(client)["access_token"]

    body = client.get(
        "/api/v1/dashboard/summary?from=2020-01-01&to=2020-01-31", headers=_header(token)
    ).json()

    assert body["income_minor"] == 0
    assert body["expense_minor"] == 0
    assert body["net_minor"] == 0
    assert body["transaction_count"] == 0
    assert body["comparison"]["available"] is False
    assert "belum ada data" in body["comparison"]["reason"].lower()
    assert body["narrative"]["available"] is False
    assert body["narrative"]["reason"]


def test_perbandingan_tidak_tersedia_tanpa_data_pembanding(client: TestClient) -> None:
    """Perbandingan periode mengembalikan available: false bila tidak ada pembanding."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=10_000)

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    assert body["comparison"]["available"] is False
    assert body["comparison"]["reason"]
    assert body["comparison"].get("expense_change_percent") is None


def test_perbandingan_tersedia_bila_ada_periode_sebelumnya(client: TestClient) -> None:
    """Perbandingan periode ada kalau periode sebelumnya punya data."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    # Periode bulan ini (default) dan periode sebelumnya.
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=10_000)
    _buat_transaksi(
        client, token, akun, tipe="expense", amount_minor=20_000, occurred_at=_hari_lalu(45)
    )

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    assert body["comparison"]["available"] is True
    assert body["comparison"]["previous_period"]["from"]
    assert body["comparison"]["previous_period"]["to"]
    # Pengeluaran naik dari 20.000 ke 10.000 -> turun 50%.
    assert body["comparison"]["expense_change_percent"] == -50.0


def test_ringkasan_menerima_nama_periode(client: TestClient) -> None:
    """Parameter period='' dipakai sebagai nama periode."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    _buat_transaksi(
        client, token, akun, tipe="expense", amount_minor=10_000, occurred_at=_hari_lalu(45)
    )

    body = client.get("/api/v1/dashboard/summary?period=bulan-lalu", headers=_header(token)).json()

    assert body["expense_minor"] == 10_000
    assert body["period"]["label"]


def test_nama_periode_tidak_dikenal_ditolak(client: TestClient) -> None:
    """Nama periode yang salah ditolak dengan pesan jelas."""
    token = _daftar(client)["access_token"]

    response = client.get("/api/v1/dashboard/summary?period=abad-ke-27", headers=_header(token))

    assert response.status_code == 422
    assert "tidak dikenal" in response.json()["error"]["message"]


def test_rentang_tanggal_tidak_lengkap_ditolak(client: TestClient) -> None:
    """from tanpa to (atau sebaliknya) ditolak."""
    token = _daftar(client)["access_token"]

    response = client.get("/api/v1/dashboard/summary?from=2026-01-01", headers=_header(token))

    assert response.status_code == 422
    assert "lengkap" in response.json()["error"]["message"]


def test_dashboard_pengguna_lain_tidak_bocor(client: TestClient) -> None:
    """Dashboard hanya berisi data pengguna yang sedang masuk."""
    budi = _daftar(client, "budi@contoh.com")["access_token"]
    akun_budi = _buat_akun(client, budi)
    _buat_transaksi(client, budi, akun_budi, tipe="expense", amount_minor=100_000)

    siti = _daftar(client, "siti@contoh.com")["access_token"]

    body = client.get("/api/v1/dashboard/summary", headers=_header(siti)).json()

    assert body["expense_minor"] == 0
    assert body["transaction_count"] == 0


# ---------------------------------------------------------------------------
# Rincian per kategori
# ---------------------------------------------------------------------------


def test_rincian_kategori_terurut_dari_terbesar(client: TestClient) -> None:
    """Rincian kategori diurutkan dari jumlah terbesar."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    makanan = _kategori(client, token, "Makanan & Minuman")
    transportasi = _kategori(client, token, "Transportasi")

    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=10_000, category_id=makanan)
    _buat_transaksi(
        client, token, akun, tipe="expense", amount_minor=50_000, category_id=transportasi
    )
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=30_000, category_id=makanan)

    body = client.get("/api/v1/dashboard/by-category", headers=_header(token)).json()

    assert body["total_minor"] == 90_000
    assert body["type"] == "expense"
    assert [item["name"] for item in body["items"]] == ["Transportasi", "Makanan & Minuman"]
    assert body["items"][0]["amount_minor"] == 50_000
    assert body["items"][0]["share_percent"] == 55.56
    assert body["items"][1]["transaction_count"] == 2


def test_rincian_kategori_bisa_menampilkan_pemasukan(client: TestClient) -> None:
    """Rincian kategori bisa difilter ke pemasukan."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    gaji = _kategori(client, token, "Gaji")

    _buat_transaksi(client, token, akun, tipe="income", amount_minor=5_000_000, category_id=gaji)

    body = client.get("/api/v1/dashboard/by-category?type=income", headers=_header(token)).json()

    assert body["type"] == "income"
    assert body["total_minor"] == 5_000_000
    assert body["items"][0]["name"] == "Gaji"


def test_rincian_kategori_tanpa_data_kosong(client: TestClient) -> None:
    """Tanpa transaksi, rincian kategori kosong dengan total nol."""
    token = _daftar(client)["access_token"]

    body = client.get("/api/v1/dashboard/by-category", headers=_header(token)).json()

    assert body["total_minor"] == 0
    assert body["items"] == []


def test_jenis_kategori_tidak_sah_ditolak(client: TestClient) -> None:
    """Jenis yang tidak dikenal (termasuk substring) ditolak dengan pesan jelas."""
    token = _daftar(client)["access_token"]

    for tipe_salah in ("uang", "in", "ex", "com", ""):
        response = client.get(
            "/api/v1/dashboard/by-category",
            params={"type": tipe_salah},
            headers=_header(token),
        )
        assert response.status_code == 422, tipe_salah
        assert "income" in response.json()["error"]["message"]


def test_label_periode_harian_berbahasa_indonesia(client: TestClient) -> None:
    """Label periode satu hari memakai nama bulan bahasa Indonesia."""
    token = _daftar(client)["access_token"]

    body = client.get("/api/v1/dashboard/summary?period=hari-ini", headers=_header(token)).json()

    nama_bulan_inggris = (
        "January",
        "February",
        "March",
        "May",
        "June",
        "July",
        "August",
        "October",
        "December",
    )
    assert all(bulan not in body["period"]["label"] for bulan in nama_bulan_inggris)


# ---------------------------------------------------------------------------
# Tren
# ---------------------------------------------------------------------------


def test_trend_mengembalikan_deret_waktu(client: TestClient) -> None:
    """Deret waktu berisi titik per hari, siap digambar."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=10_000)
    _buat_transaksi(
        client, token, akun, tipe="income", amount_minor=20_000, occurred_at=_hari_lalu(2)
    )

    body = client.get(
        "/api/v1/dashboard/trend?from=2026-03-01&to=2026-03-05&granularity=day",
        headers=_header(token),
    ).json()

    assert body["granularity"] == "day"
    assert len(body["points"]) == 5
    assert body["points"][0]["date"] == "2026-03-01"
    # Titik tanpa transaksi tetap ada dengan angka nol.
    assert body["points"][0]["income_minor"] == 0
    assert body["points"][0]["expense_minor"] == 0
    assert body["points"][0]["net_minor"] == 0
    assert body["points"][-1]["label"]


def test_trend_harian_menampilkan_transaksi(client: TestClient) -> None:
    """Transaksi masuk ke titik hari yang sesuai."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)

    hari_ini = (
        datetime.now(UTC).replace(tzinfo=None).replace(hour=12, minute=0, second=0, microsecond=0)
    )
    _buat_transaksi(
        client,
        token,
        akun,
        tipe="expense",
        amount_minor=30_000,
        occurred_at=hari_ini.isoformat(),
    )

    body = client.get(
        "/api/v1/dashboard/trend?from=2026-03-01&to=2026-03-05&granularity=day",
        headers=_header(token),
    ).json()

    # Transaksi hari ini ada di luar rentang contoh, jadi tidak masuk.
    assert all(point["expense_minor"] == 0 for point in body["points"])

    body2 = client.get("/api/v1/dashboard/trend?granularity=day", headers=_header(token)).json()

    # Titik untuk hari transaksi harus membawa angkanya.
    titik = next(point for point in body2["points"] if point["date"] == hari_ini.date().isoformat())
    assert titik["expense_minor"] == 30_000
    assert titik["net_minor"] == -30_000


def test_trend_mingguan_dan_bulanan(client: TestClient) -> None:
    """Granularitas mingguan dan bulanan bisa dipilih."""
    token = _daftar(client)["access_token"]

    minggu = client.get(
        "/api/v1/dashboard/trend?from=2026-03-01&to=2026-03-31&granularity=week",
        headers=_header(token),
    ).json()
    assert minggu["granularity"] == "week"
    assert len(minggu["points"]) >= 4

    bulan = client.get(
        "/api/v1/dashboard/trend?from=2026-01-01&to=2026-03-31&granularity=month",
        headers=_header(token),
    ).json()
    assert bulan["granularity"] == "month"
    assert len(bulan["points"]) == 3
    assert bulan["points"][0]["label"] == "Januari 2026"


def test_granularitas_otomatis_berubah_bila_periode_panjang(client: TestClient) -> None:
    """Periode lebih dari 60 hari otomatis jadi mingguan."""
    token = _daftar(client)["access_token"]

    harian = client.get(
        "/api/v1/dashboard/trend?from=2026-03-01&to=2026-03-30", headers=_header(token)
    ).json()
    assert harian["granularity"] == "day"

    mingguan = client.get(
        "/api/v1/dashboard/trend?from=2026-01-01&to=2026-03-30", headers=_header(token)
    ).json()
    assert mingguan["granularity"] == "week"

    bulanan = client.get(
        "/api/v1/dashboard/trend?from=2024-01-01&to=2026-03-30", headers=_header(token)
    ).json()
    assert bulanan["granularity"] == "month"


def test_granularitas_tidak_sah_ditolak(client: TestClient) -> None:
    """Granularitas yang tidak dikenal ditolak dengan pesan jelas."""
    token = _daftar(client)["access_token"]

    response = client.get("/api/v1/dashboard/trend?granularity=jam", headers=_header(token))

    assert response.status_code == 422
    assert "day" in response.json()["error"]["message"]


def test_tidak_ada_panggilan_ai_di_tahap_ini(client: TestClient) -> None:
    """Narasi selalu belum tersedia, dan tidak ada panggilan AI sama sekali."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=10_000)

    body = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    assert body["narrative"]["available"] is False
    assert body["narrative"]["text"] is None
    assert body["narrative"]["generated_by"] is None
    assert body["calculated_by"] == "app"


def test_dashboard_mengubaah_tidak_mengubah_angka(client: TestClient) -> None:
    """Membaca dashboard berkali-kali tidak mengubah angkanya."""
    token = _daftar(client)["access_token"]
    akun = _buat_akun(client, token)
    _buat_transaksi(client, token, akun, tipe="expense", amount_minor=10_000)

    pertama = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()
    kedua = client.get("/api/v1/dashboard/summary", headers=_header(token)).json()

    assert pertama["expense_minor"] == kedua["expense_minor"]
    assert pertama["total_balance_minor"] == kedua["total_balance_minor"]
