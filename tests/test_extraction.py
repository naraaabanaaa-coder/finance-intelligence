"""Tes ekstraksi teks dengan AI.

PENTING: tidak ada tes di sini yang memanggil AI sungguhan. Semua tes
memakai contoh keluaran Gemini yang **disimpan** di
``tests/fixtures/ai_samples/*.json``, dan transport tiruan. Jadi tes ini
tidak butuh internet, tidak butuh kunci API, dan tidak menimbulkan biaya.

Yang diuji:

- jumlah uang selalu di-parse kode, tidak pernah diambil mentah dari AI;
- kategori di luar daftar pengguna tidak pernah lolos;
- keluaran AI yang rusak ditolak dengan baik, aplikasi tidak error;
- saat AI mati atau kuota habis, endpoint menjawab ``ai_unavailable`` dan
  tidak menyimpan apa pun;
- batas permintaan harian benar-benar bekerja.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.client import (
    AIAuthError,
    AIInvalidOutputError,
    AIQuotaError,
    AIUnavailableError,
    GeminiClient,
)
from app.core.config import get_settings
from app.services import extraction_service
from app.services.extraction_service import (
    ExtractionError,
    parse_date_text,
    validasi_kandidat,
)
from tests.conftest import PASSWORD_CONTOH

# Folder contoh keluaran AI.
FOLDER_CONTOH = Path(__file__).parent / "fixtures" / "ai_samples"

# Tanggal "hari ini" yang dipakai semua tes, supaya hasilnya bisa diprediksi.
HARI_INI = date(2025, 3, 14)


@dataclass(frozen=True)
class KategoriUji:
    """Kategori tiruan untuk tes."""

    id: str
    name: str
    kind: str


KATEGORI_UJI = [
    KategoriUji("c_1", "Makanan & Minuman", "expense"),
    KategoriUji("c_2", "Transportasi", "expense"),
    KategoriUji("c_3", "Gaji", "income"),
    KategoriUji("c_4", "Lain-lain", "expense"),
]


def _contoh(nama: str) -> dict:
    """Baca satu contoh keluaran AI dari folder fixtures."""
    isi = (FOLDER_CONTOH / f"{nama}.json").read_text(encoding="utf-8")
    return json.loads(isi)


def _klien(nama_contoh: str) -> GeminiClient:
    """Buat klien Gemini yang menjawab dengan contoh keluaran yang disimpan."""
    data = _contoh(nama_contoh)["respons"]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=data)

    return GeminiClient(
        api_key="kunci-tes",
        model="model-tes",
        transport=httpx.MockTransport(handler),
    )


def _kandidat(nama_contoh: str):
    """Ambil kandidat mentah dari contoh keluaran AI."""
    return _klien(nama_contoh).extract_transaction(
        text=_contoh(nama_contoh)["_teks"],
        categories=[{"id": item.id, "name": item.name, "kind": item.kind} for item in KATEGORI_UJI],
        today=HARI_INI,
        timezone="Asia/Jakarta",
    )


def _validasi(nama_contoh: str, **kwargs):
    """Validasi kandidat dari contoh keluaran AI."""
    return validasi_kandidat(
        _kandidat(nama_contoh),
        kategori=KATEGORI_UJI,
        today=HARI_INI,
        timezone="Asia/Jakarta",
        **kwargs,
    )


# ---------------------------------------------------------------------------
# Aturan utama: jumlah uang dihitung kode
# ---------------------------------------------------------------------------


def test_beli_bakso_menghasilkan_pengeluaran_5000() -> None:
    """ "beli bakso 5000" jadi pengeluaran Rp 5.000 dengan kategori makanan."""
    hasil = _validasi("beli_bakso")

    assert hasil.status == "ready"
    assert hasil.candidate is not None
    assert hasil.candidate.type == "expense"
    assert hasil.candidate.amount_minor == 5000
    assert hasil.candidate.category_name == "Makanan & Minuman"
    assert hasil.candidate.merchant == "bakso"


def test_gaji_masuk_menghasilkan_pemasukan_5_juta() -> None:
    """ "gaji masuk 5 juta" jadi pemasukan Rp 5.000.000."""
    hasil = _validasi("gaji_masuk")

    assert hasil.status == "ready"
    assert hasil.candidate is not None
    assert hasil.candidate.type == "income"
    assert hasil.candidate.amount_minor == 5_000_000
    assert hasil.candidate.category_name == "Gaji"


@pytest.mark.parametrize(
    ("amount_text", "harapan"),
    [
        ("5000", 5000),
        ("50.000", 50_000),
        ("5rb", 5000),
        ("50rb", 50_000),
        ("5 juta", 5_000_000),
        ("1,5 juta", 1_500_000),
        ("Rp 25.000", 25_000),
    ],
)
def test_jumlah_selalu_di_parse_kode(amount_text: str, harapan: int) -> None:
    """Jumlah diambil dari teks yang ditulis AI, lalu di-parse oleh kode.

    Ini bukti bahwa AI tidak pernah menghitung: yang dihitung adalah teks
    yang dikembalikan model, memakai parser yang sama dengan input manual.
    """
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text=amount_text,
        category_guess="Makanan & Minuman",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.candidate is not None
    assert hasil.candidate.amount_minor == harapan


def test_jumlah_melebihi_batas_wajar_ditolak() -> None:
    """Jumlah di luar batas wajar tidak lolos sebagai angka final."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="2 triliun",
        category_guess="Makanan & Minuman",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.status == "needs_clarification"
    assert hasil.candidate is not None
    assert hasil.candidate.amount_minor is None
    assert any(item.field == "amount_minor" for item in hasil.questions)


# ---------------------------------------------------------------------------
# Kategori hanya boleh dari daftar pengguna
# ---------------------------------------------------------------------------


def test_kategori_di_luar_daftar_pengguna_ditolak() -> None:
    """Kategori yang dikarang AI tidak boleh lolos."""
    hasil = _validasi("kategori_asing")

    assert hasil.status == "needs_clarification"
    assert hasil.candidate is not None
    assert hasil.candidate.category_id is None
    assert any(item.field == "category_id" for item in hasil.questions)


def test_kategori_dengan_jenis_salah_ditolak() -> None:
    """Kategori "Gaji" (pemasukan) tidak boleh dipakai untuk pengeluaran."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="5000",
        category_guess="Gaji",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.status == "needs_clarification"
    assert hasil.candidate is not None
    assert hasil.candidate.category_id is None
    assert any(item.field == "category_id" for item in hasil.questions)


def test_kategori_tidak_ada_ditanya() -> None:
    """Kalau AI tidak menebak kategori, kategori jadi pertanyaan."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(is_transaction=True, type="expense", amount_text="5000")
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.status == "needs_clarification"
    assert any(item.field == "category_id" for item in hasil.questions)


def test_maksimal_satu_pertanyaan_per_bidang() -> None:
    """Per bidang hanya boleh ada satu pertanyaan klarifikasi."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type=None,
        amount_text="bukan angka",
        category_guess="Tidak Ada",
        date_text="juga bukan tanggal",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    bidang = [item.field for item in hasil.questions]
    assert sorted(bidang) == sorted(set(bidang))
    assert len(bidang) == len(set(bidang))


# ---------------------------------------------------------------------------
# Tanggal
# ---------------------------------------------------------------------------


def test_tanggal_kemarin_dipakai() -> None:
    """ "kemarin" dihitung kode, bukan diteruskan apa adanya."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="5000",
        category_guess="Makanan & Minuman",
        date_text="kemarin",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.candidate is not None
    assert hasil.candidate.occurred_at is not None
    assert hasil.candidate.occurred_at.date() == HARI_INI - timedelta(days=1)


def test_tanggal_tidak_bisa_diuraikan_ditanya() -> None:
    """Tanggal yang tidak dimengerti jadi pertanyaan, bukan karangan."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="5000",
        category_guess="Makanan & Minuman",
        date_text="sore-sore nanti",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.status == "needs_clarification"
    assert any(item.field == "occurred_at" for item in hasil.questions)


def test_tanggal_di_masa_depan_ditanya() -> None:
    """Tanggal lebih dari 1 hari di masa depan ditanyakan."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="5000",
        category_guess="Makanan & Minuman",
        date_text="2030-01-01",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.status == "needs_clarification"
    assert any(item.field == "occurred_at" for item in hasil.questions)


@pytest.mark.parametrize(
    ("teks", "harapan"),
    [
        ("2025-03-14", date(2025, 3, 14)),
        ("14/03/2025", date(2025, 3, 14)),
        ("14 Maret 2025", date(2025, 3, 14)),
        ("Maret 14, 2025", date(2025, 3, 14)),
        ("hari ini", date(2025, 3, 14)),
        ("kemarin", date(2025, 3, 13)),
        ("3 hari lalu", date(2025, 3, 11)),
        ("2 minggu lalu", date(2025, 2, 28)),
    ],
)
def test_teks_tanggal_yang_didukung(teks: str, harapan: date) -> None:
    """Bentuk tanggal yang didukung dikembalikan apa adanya."""
    assert parse_date_text(teks, today=HARI_INI) == harapan


def test_tanggal_tidak_didukung_melempar_galat() -> None:
    """Teks tanggal yang tidak dikenali ditolak, tidak pernah ditebak."""
    from app.services.extraction_service import DateParseError

    with pytest.raises(DateParseError):
        parse_date_text("sore-sore nanti", today=HARI_INI)


# ---------------------------------------------------------------------------
# Keluaran AI yang rusak
# ---------------------------------------------------------------------------


def test_keluaran_ai_rusak_ditolak() -> None:
    """Keluaran yang bukan JSON ditolak dengan pesan yang jelas."""
    with pytest.raises(AIInvalidOutputError):
        _kandidat("keluaran_rusak")


def test_keluaran_tidak_sesuai_skema_ditolak() -> None:
    """Keluaran yang tidak sesuai skema ditolak."""
    with pytest.raises(AIInvalidOutputError):
        _kandidat("tidak_sesuai_skema")


def test_keluaran_bukan_transaksi_dikenali() -> None:
    """Teks yang bukan transaksi dijawab apa adanya, tanpa menebak."""
    hasil = _validasi("bukan_transaksi")

    assert hasil.status == "not_a_transaction"
    assert hasil.candidate is None


def test_status_kuota_diterjemahkan() -> None:
    """HTTP 429 dari AI jadi AIQuotaError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "quota"}})

    client = GeminiClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    with pytest.raises(AIQuotaError):
        client.extract_transaction(text="x", categories=[], today=HARI_INI, timezone="Asia/Jakarta")


def test_kunci_ditolak_dijawab_ai_authex() -> None:
    """HTTP 401 dari AI jadi AIAuthError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "api key not valid"}})

    client = GeminiClient(api_key="kunci-salah", transport=httpx.MockTransport(handler))
    with pytest.raises(AIAuthError):
        client.extract_transaction(text="x", categories=[], today=HARI_INI, timezone="Asia/Jakarta")


def test_layanan_ai_mati_dijawab_ai_unavailable() -> None:
    """HTTP 500 dari AI jadi AIUnavailableError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": "boom"}})

    client = GeminiClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    with pytest.raises(AIUnavailableError):
        client.extract_transaction(text="x", categories=[], today=HARI_INI, timezone="Asia/Jakarta")


def test_waktu_habis_dijawab_ai_unavailable() -> None:
    """Waktu habis jadi AIUnavailableError, bukan error tak tertangani."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("waktu habis")

    client = GeminiClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    with pytest.raises(AIUnavailableError):
        client.extract_transaction(text="x", categories=[], today=HARI_INI, timezone="Asia/Jakarta")


def test_tanpa_kunci_api_ai_tidak_dipanggil() -> None:
    """Tanpa kunci API, fitur AI mati dengan pesan yang jelas."""
    client = GeminiClient(api_key="")

    assert client.is_enabled() is False
    with pytest.raises(AIUnavailableError):
        client.extract_transaction(text="x", categories=[], today=HARI_INI, timezone="Asia/Jakarta")


# ---------------------------------------------------------------------------
# Endpoint parse
# ---------------------------------------------------------------------------


def _daftar(client: TestClient, email: str = "siti@contoh.com") -> dict[str, str]:
    """Daftarkan pengguna baru dan kembalikan token-nya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Siti"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"access_token": body["access_token"], "user_id": body["user"]["id"]}


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _siapkan_ai(monkeypatch: pytest.MonkeyPatch, nama_contoh: str, *, batas: int = 200) -> None:
    """Pasang klien tiruan dan konfigurasi fake untuk tes endpoint."""
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-tes")
    monkeypatch.setenv("LLM_MAX_REQUESTS_PER_DAY", str(batas))
    get_settings.cache_clear()
    monkeypatch.setattr(extraction_service, "_klien_dari_konfigurasi", lambda: _klien(nama_contoh))


def test_endpoint_parse_mengembalikan_kandidat(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Endpoint parse mengembalikan kandidat yang sudah divalidasi."""
    _siapkan_ai(monkeypatch, "beli_bakso")
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli bakso 5000"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["candidate"]["amount_minor"] == 5000
    assert body["candidate"]["type"] == "expense"
    assert body["candidate"]["category"]["name"] == "Makanan & Minuman"
    assert body["questions"] == []


def test_endpoint_parse_tidak_menyimpan_transaksi(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Parse tidak boleh menyimpan apa pun: transaksi tetap kosong."""
    _siapkan_ai(monkeypatch, "beli_bakso")
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli bakso 5000"},
    )
    assert response.status_code == 200, response.text

    daftar = client.get("/api/v1/transactions", headers=_header(akun["access_token"]))
    assert daftar.status_code == 200, daftar.text
    assert daftar.json()["total"] == 0


def test_endpoint_parse_menampilkan_pertanyaan(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kategori yang tidak ada di daftar pengguna menghasilkan pertanyaan."""
    _siapkan_ai(monkeypatch, "kategori_asing")
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli buku 100rb"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "needs_clarification"
    assert body["candidate"]["category"] is None
    assert any(item["field"] == "category_id" for item in body["questions"])


def test_endpoint_ai_mati_menjawab_ai_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Saat AI mati, endpoint menjawab ai_unavailable dan tidak menyimpan apa pun."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli bakso 5000"},
    )

    assert response.status_code == 503, response.text
    body = response.json()
    assert body["error"]["code"] == "AI_UNAVAILABLE"
    assert "manual" in body["error"]["message"].lower()

    daftar = client.get("/api/v1/transactions", headers=_header(akun["access_token"]))
    assert daftar.json()["total"] == 0


def test_endpoint_kategori_tidak_dikenal_dipakai(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AI tidak aktif: endpoint menjawab ai_unavailable, bukan 500."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": "boom"}})

    monkeypatch.setenv("GEMINI_API_KEY", "kunci-tes")
    get_settings.cache_clear()
    monkeypatch.setattr(
        extraction_service,
        "_klien_dari_konfigurasi",
        lambda: GeminiClient(api_key="kunci-tes", transport=httpx.MockTransport(handler)),
    )
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli bakso 5000"},
    )

    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "AI_UNAVAILABLE"


def test_batas_permintaan_harian_berfungsi(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Setelah batas harian tercapai, permintaan berikutnya ditolak."""
    _siapkan_ai(monkeypatch, "beli_bakso", batas=1)
    akun = _daftar(client)

    pertama = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli bakso 5000"},
    )
    assert pertama.status_code == 200, pertama.text

    kedua = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "beli bakso 6000"},
    )
    assert kedua.status_code == 429, kedua.text
    assert kedua.json()["error"]["code"] == "RATE_LIMITED"


def test_batas_harian_dihitung_terpisah_per_pengguna(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Batas harian milik satu pengguna, bukan semua pengguna."""
    _siapkan_ai(monkeypatch, "beli_bakso", batas=1)
    pertama = _daftar(client, "andi@contoh.com")
    kedua = _daftar(client, "budi@contoh.com")

    assert (
        client.post(
            "/api/v1/transactions/parse",
            headers=_header(pertama["access_token"]),
            json={"text": "beli bakso 5000"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/transactions/parse",
            headers=_header(kedua["access_token"]),
            json={"text": "beli bakso 5000"},
        ).status_code
        == 200
    )


def test_endpoint_parse_menolak_teks_kosong(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Teks kosong ditolak."""
    _siapkan_ai(monkeypatch, "beli_bakso")
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "   "},
    )

    assert response.status_code == 422, response.text


def test_endpoint_parse_menolak_teks_terlalu_panjang(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Teks yang melebihi batas panjang ditolak."""
    _siapkan_ai(monkeypatch, "beli_bakso")
    akun = _daftar(client)

    response = client.post(
        "/api/v1/transactions/parse",
        headers=_header(akun["access_token"]),
        json={"text": "a" * 600},
    )

    assert response.status_code == 422, response.text


def test_parse_menolak_tanggal_masa_depan_lewat_layanan(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Layanan ekstraksi menolak tanggal di masa depan (salah ketik)."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="5000",
        category_guess="Makanan & Minuman",
        date_text="2100-01-01",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.status == "needs_clarification"
    assert any(item.field == "occurred_at" for item in hasil.questions)


def test_gagal_dengan_ai_menghasilkan_extraction_error(session) -> None:
    """Kegagalan AI diterjemahkan jadi ExtractionError berkode AI_UNAVAILABLE."""

    class KlienRusak:
        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, **kwargs):  # noqa: ANN003, ARG002
            raise AIUnavailableError("Layanan AI sedang bermasalah.")

    with pytest.raises(ExtractionError) as info:
        extraction_service.parse_text(
            session=session,
            user_id="u_1",
            text="beli bakso 5000",
            timezone="Asia/Jakarta",
            today=HARI_INI,
            client=KlienRusak(),
            pemeriksa_batas=False,
        )

    assert info.value.code.value == "AI_UNAVAILABLE"
    assert info.value.status_code == 503


def test_waktu_transaksi_tersimpan_berupa_datetime() -> None:
    """Tanggal hasil ekstraksi disimpan sebagai waktu lokal tanpa zona waktu."""
    from app.ai.schemas import ExtractionCandidate

    kandidat = ExtractionCandidate(
        is_transaction=True,
        type="expense",
        amount_text="5000",
        category_guess="Makanan & Minuman",
        date_text="2025-03-14",
    )
    hasil = validasi_kandidat(
        kandidat, kategori=KATEGORI_UJI, today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert hasil.candidate is not None
    assert hasil.candidate.occurred_at == datetime(2025, 3, 14, 0, 0)
    assert hasil.candidate.occurred_at.tzinfo is None


def test_skema_ditolak_lalu_dicoba_tanpa_skema() -> None:
    """Kalau API menolak ``responseSchema``, percobaan kedua tanpa skema dipakai.

    Keluaran tetap diminta sebagai JSON dan tetap diperiksa kode, jadi tidak
    ada aturan yang dilanggar.
    """
    data = _contoh("beli_bakso")["respons"]
    panggilan: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        isi = json.loads(request.content.decode("utf-8"))
        panggilan.append(isi)
        if len(panggilan) == 1:
            return httpx.Response(400, json={"error": {"message": "unsupported schema"}})
        return httpx.Response(200, json=data)

    client = GeminiClient(api_key="kunci-tes", transport=httpx.MockTransport(handler))
    kandidat = client.extract_transaction(
        text="beli bakso 5000", categories=[], today=HARI_INI, timezone="Asia/Jakarta"
    )

    assert kandidat.amount_text == "5000"
    assert len(panggilan) == 2
    assert "responseSchema" in panggilan[0]["generationConfig"]
    assert "responseSchema" not in panggilan[1]["generationConfig"]


# ---------------------------------------------------------------------------
# Input banyak transaksi (dipisah koma atau baris baru)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("teks", "harapan"),
    [
        (
            "baso 5000, jalan jalan 80000,hadiah 70000",
            ["baso 5000", "jalan jalan 80000", "hadiah 70000"],
        ),
        (
            "baso 5000\njalan jalan 80000\nhadiah 70000",
            ["baso 5000", "jalan jalan 80000", "hadiah 70000"],
        ),
        (
            "baso 5000,\r\n\r\njalan jalan 80000,\nhadiah 70000,",
            ["baso 5000", "jalan jalan 80000", "hadiah 70000"],
        ),
        (
            "gaji 1,5 juta, bakso 5000",
            ["gaji 1,5 juta", "bakso 5000"],
        ),
        (
            "bensin 50,000, parkir 2,000",
            ["bensin 50,000", "parkir 2,000"],
        ),
        (
            "Maret 14, 2025 beli bakso 5000",
            ["Maret 14, 2025 beli bakso 5000"],
        ),
        (
            "beli bakso 5000, kemarin",
            ["beli bakso 5000, kemarin"],
        ),
    ],
)
def test_split_entry_segments(teks: str, harapan: list[str]) -> None:
    """Pemecahan koma/enter menjaga angka berkoma dan keterangan tanggal."""
    assert extraction_service.split_entry_segments(teks, today=HARI_INI) == harapan


def test_parse_text_banyak_item_dalam_satu_panggilan_ai(session) -> None:
    """Jika AI mengembalikan semua segmen, cukup satu kali panggilan AI."""
    from app.ai.schemas import ExtractionCandidate, TransactionPart

    panggilan: list[str] = []

    class KlienLengkap:
        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, *, text: str, **kwargs):  # noqa: ANN003
            panggilan.append(text)
            return ExtractionCandidate(
                is_transaction=True,
                transactions=[
                    TransactionPart(type="expense", amount_text="5000", description="baso"),
                    TransactionPart(type="expense", amount_text="80000", description="jalan jalan"),
                    TransactionPart(type="expense", amount_text="70000", description="hadiah"),
                ],
            )

    hasil = extraction_service.parse_text(
        session=session,
        user_id="u_multi_1",
        text="baso 5000, jalan jalan 80000,hadiah 70000",
        timezone="Asia/Jakarta",
        today=HARI_INI,
        client=KlienLengkap(),
        pemeriksa_batas=False,
    )

    assert len(panggilan) == 1
    assert hasil.status == extraction_service.STATUS_PERLU_DIPISAH
    assert len(hasil.parts) == 3
    assert [part.candidate.amount_minor for part in hasil.parts if part.candidate] == [
        5000,
        80000,
        70000,
    ]
    assert [part.source_text for part in hasil.parts] == [
        "baso 5000",
        "jalan jalan 80000",
        "hadiah 70000",
    ]


def test_parse_text_fallback_per_segmen_jika_ai_melewatkan_item(session) -> None:
    """Jika AI hanya mengembalikan sebagian item, fallback mengekstrak tiap segmen."""
    from app.ai.schemas import ExtractionCandidate, TransactionPart

    panggilan: list[str] = []

    class KlienTidakLengkap:
        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, *, text: str, **kwargs):  # noqa: ANN003
            panggilan.append(text)
            if len(panggilan) == 1:
                # Sengaja hanya mengembalikan 2 dari 3 item.
                return ExtractionCandidate(
                    is_transaction=True,
                    transactions=[
                        TransactionPart(type="expense", amount_text="5000", description="baso"),
                        TransactionPart(
                            type="expense", amount_text="80000", description="jalan jalan"
                        ),
                    ],
                )
            mapping = {
                "baso 5000": ("5000", "baso"),
                "jalan jalan 80000": ("80000", "jalan jalan"),
                "hadiah 70000": ("70000", "hadiah"),
            }
            amount_text, desc = mapping[text]
            return ExtractionCandidate(
                is_transaction=True,
                type="expense",
                amount_text=amount_text,
                description=desc,
            )

    hasil = extraction_service.parse_text(
        session=session,
        user_id="u_multi_2",
        text="baso 5000, jalan jalan 80000,hadiah 70000",
        timezone="Asia/Jakarta",
        today=HARI_INI,
        client=KlienTidakLengkap(),
        pemeriksa_batas=False,
    )

    assert len(panggilan) == 4  # 1 percobaan gabungan + 3 fallback per segmen
    assert hasil.status == extraction_service.STATUS_PERLU_DIPISAH
    assert len(hasil.parts) == 3
    assert [part.candidate.amount_minor for part in hasil.parts if part.candidate] == [
        5000,
        80000,
        70000,
    ]
    assert [part.candidate.description for part in hasil.parts if part.candidate] == [
        "baso",
        "jalan jalan",
        "hadiah",
    ]


def test_parse_text_menolak_terlalu_banyak_item_sekaligus(session) -> None:
    """Input lebih dari batas MAX_BATCH_ENTRIES ditolak dengan pesan jelas."""

    class KlienPalsu:
        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, **kwargs):  # noqa: ANN003
            raise AssertionError("AI tidak boleh dipanggil")

    teks = ", ".join(f"item{i} 1000" for i in range(extraction_service.MAX_BATCH_ENTRIES + 1))
    with pytest.raises(ExtractionError) as info:
        extraction_service.parse_text(
            session=session,
            user_id="u_multi_3",
            text=teks,
            timezone="Asia/Jakarta",
            today=HARI_INI,
            client=KlienPalsu(),
            pemeriksa_batas=False,
        )

    assert info.value.status_code == 422
    assert str(extraction_service.MAX_BATCH_ENTRIES) in info.value.message
