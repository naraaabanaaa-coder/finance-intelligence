"""Tes alur klarifikasi, konfirmasi, dan pemecahan teks.

Yang diuji:

- setiap aturan "kapan bertanya" di ARCHITECTURE.md bagian 7.5;
- **maksimal satu pertanyaan per bidang**;
- transaksi berstatus ``needs_clarification`` tidak pernah dihitung di
  dashboard dan tidak bisa disimpan sebelum jawabannya lengkap;
- jawaban pengguna tersimpan di tabel ``clarifications`` beserta waktunya;
- teks dengan dua transaksi menawarkan pemisahan;
- draf telantar dibersihkan setelah jangka waktu tertentu.

PENTING: tidak ada tes di sini yang memanggil AI sungguhan. Endpoint
``/from-text`` diuji dengan ``parse_text`` yang dipalsukan, danrules
ekstraksi diuji dengan keluaran tiruan.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.schemas import ExtractionCandidate
from app.core.config import get_settings
from app.models import Clarification, Transaction, TransactionStatus
from app.services import clarification_service, extraction_service
from app.services.extraction_service import ExtractedCandidate, ExtractionResult
from tests.conftest import PASSWORD_CONTOH

HARI_INI = date(2025, 3, 14)


# ---------------------------------------------------------------------------
# Peralatan
# ---------------------------------------------------------------------------


def _daftar(client: TestClient, email: str = "budi@contoh.com") -> dict[str, str]:
    """Daftarkan pengguna baru dan kembalikan token serta id-nya."""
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


def _kategori(client: TestClient, token: str, nama: str = "Makanan & Minuman") -> str:
    """Ambil id kategori bawaan berdasarkan namanya."""
    response = client.get("/api/v1/categories", headers=_header(token))
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["name"] == nama:
            return str(item["id"])
    raise AssertionError(f"kategori '{nama}' tidak ditemukan")


def _kandidat(
    *,
    tipe: str | None = "expense",
    amount_minor: int | None = 5000,
    category_id: str | None = "c_makanan",
    occurred_at: datetime | None = None,
    date_text: str | None = None,
    description: str = "beli bakso",
) -> ExtractedCandidate:
    """Kandidat yang sudah divalidasi, untuk dipakai langsung di service."""
    return ExtractedCandidate(
        type=tipe,
        type_label="Pengeluaran" if tipe == "expense" else None,
        amount_minor=amount_minor,
        amount_text="5000" if amount_minor else None,
        currency="IDR",
        category_id=category_id,
        category_name="Makanan & Minuman" if category_id else None,
        occurred_at=occurred_at or datetime(2025, 3, 14),
        date_text=date_text,
        description=description,
        confidence=0.9,
    )


def _hasil(kandidat: ExtractedCandidate, pertanyaan: tuple[Any, ...] = ()) -> ExtractionResult:
    """Hasil ekstraksi tiruan."""
    return ExtractionResult(
        status=extraction_service.STATUS_PERLU_DITANYAKAN
        if pertanyaan
        else extraction_service.STATUS_SIAP,
        candidate=kandidat,
        questions=pertanyaan,
    )


def _hasil_multi(category_id: str) -> ExtractionResult:
    """Hasil ekstraksi tiruan untuk teks yang memuat dua transaksi."""
    bagian_satu = _hasil(_kandidat(category_id=category_id, description="beli bakso"))
    bagian_dua = _hasil(
        _kandidat(category_id=category_id, amount_minor=50000, description="bayar bensin")
    )
    return ExtractionResult(
        status=extraction_service.STATUS_PERLU_DIPISAH,
        parts=(bagian_satu, bagian_dua),
        message="Teks ini memuat beberapa transaksi.",
    )


@pytest.fixture
def ai_palsu(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Palsukan ekstraksi AI supaya tes tidak memanggil Gemini sungguhan.

    Nilai yang dikembalikan bisa diganti per tes lewat
    ``ai_palsu.hasil = ...``.
    """
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-tes")
    # Konfigurasi di-cache; unset dulu supaya kunci di atas benar-benar dibaca.
    get_settings.cache_clear()

    class Palsu:
        hasil: ExtractionResult

        def __call__(self, *args: Any, **kwargs: Any) -> ExtractionResult:
            return self.hasil

    palsu = Palsu()
    palsu.hasil = _hasil(_kandidat())
    monkeypatch.setattr(extraction_service, "parse_text", palsu)
    return palsu


# ---------------------------------------------------------------------------
# Aturan "kapan bertanya" (ARCHITECTURE.md bagian 7.5)
# ---------------------------------------------------------------------------


def test_semua_jelas_tidak_bertanya() -> None:
    """Kalau semua data jelas, aplikasi tidak bertanya apa pun."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=5000,
        kategori_terpilih=True,
        tanggal_ada=False,
    )

    assert pertanyaan == ()


def test_jumlah_kosong_ditanya() -> None:
    """Aturan 1: jumlah tidak ada -> bertanya jumlah."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=None,
        kategori_terpilih=True,
        tanggal_ada=False,
    )

    assert [item.field for item in pertanyaan] == ["amount"]


def test_jenis_kosong_ditanya() -> None:
    """Aturan 2: jenis tidak diketahui -> bertanya jenis."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe=None,
        amount_minor=5000,
        kategori_terpilih=True,
        tanggal_ada=False,
    )

    assert [item.field for item in pertanyaan] == ["type"]


def test_kategori_kosong_ditanya() -> None:
    """Aturan 3: kategori tidak ada di daftar pengguna -> bertanya kategori."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=5000,
        kategori_terpilih=False,
        tanggal_ada=False,
    )

    assert [item.field for item in pertanyaan] == ["category"]


def test_tanggal_tidak_bisa_diuraikan_ditanya() -> None:
    """Aturan 4: ada teks tanggal tapi tidak bisa dimengerti -> bertanya tanggal."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=5000,
        kategori_terpilih=True,
        tanggal_ada=True,
        tanggal_bisa_diuraikan=False,
    )

    assert [item.field for item in pertanyaan] == ["date"]


def test_jumlah_mencurigakan_ditanya_bukan_ditolak() -> None:
    """Aturan 5: jumlah di luar kebiasaan -> pertanyaan, bukan penolakan."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=1_000_000,
        kategori_terpilih=True,
        tanggal_ada=False,
        jumlah_pembanding=10_000,
    )

    assert [item.field for item in pertanyaan] == ["amount"]
    assert "besar" in pertanyaan[0].question.lower()


def test_duplikat_terdeteksi_ditanya() -> None:
    """Aturan 7: kemungkinan duplikat -> pertanyaannya muncul."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=5000,
        kategori_terpilih=True,
        tanggal_ada=False,
        duplikat_terdeteksi=True,
    )

    assert [item.field for item in pertanyaan] == ["duplicate"]


def test_maksimal_satu_pertanyaan_per_bidang() -> None:
    """Tidak boleh ada dua pertanyaan untuk bidang yang sama."""
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe=None,
        amount_minor=None,
        kategori_terpilih=False,
        tanggal_ada=True,
        tanggal_bisa_diuraikan=False,
        jumlah_pembanding=0,
        duplikat_terdeteksi=True,
    )

    field = [item.field for item in pertanyaan]
    assert len(field) == len(set(field))
    assert field == ["amount", "type", "category", "date", "duplicate"]


def test_pertanyaan_kategori_punya_pilihan() -> None:
    """Pertanyaan kategori selalu punya pilihan yang bisa dipilih."""
    pilihan = (
        clarification_service.OpsiKlarifikasi(id="c_1", label="Makanan & Minuman"),
        clarification_service.OpsiKlarifikasi(id="c_2", label="Transportasi"),
    )
    pertanyaan = clarification_service.pertanyaan_untuk(
        tipe="expense",
        amount_minor=5000,
        kategori_terpilih=False,
        tanggal_ada=False,
        kategori_pilihan=pilihan,
    )

    assert pertanyaan[0].options == pilihan


# ---------------------------------------------------------------------------
# Alur draf -> klarifikasi -> konfirmasi
# ---------------------------------------------------------------------------


def test_draf_ambigu_tidak_ikut_dihitung_dashboard(client: TestClient, ai_palsu: Any) -> None:
    """Transaksi ``needs_clarification`` tidak pernah muncul di dashboard."""
    ai_palsu.hasil = _hasil(
        _kandidat(category_id=None),
        (extraction_service.ClarificationQuestion("category_id", "Pilih kategori"),),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)

    response = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000"},
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["status"] == "needs_clarification"
    assert body["transaction"]["status"] == TransactionStatus.NEEDS_CLARIFICATION
    assert body["transaction"]["is_counted"] is False
    assert body["clarifications"]

    ringkasan = client.get(
        "/api/v1/dashboard/summary", headers=_header(token), params={"period": "bulan-ini"}
    )
    assert ringkasan.status_code == 200, ringkasan.text
    assert ringkasan.json()["expense_minor"] == 0
    assert ringkasan.json()["transaction_count"] == 0


def test_transaksi_yang_masih_ada_pertanyaan_tidak_bisa_disimpan(
    client: TestClient, ai_palsu: Any
) -> None:
    """Belum jawab -> ``confirm`` ditolak."""
    ai_palsu.hasil = _hasil(
        _kandidat(category_id=None),
        (extraction_service.ClarificationQuestion("category_id", "Pilih kategori"),),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)

    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000"},
    )
    assert dibuat.status_code == 200, dibuat.text
    transaction_id = dibuat.json()["transaction"]["id"]

    konfirmasi = client.post(
        f"/api/v1/transactions/{transaction_id}/confirm", headers=_header(token)
    )
    assert konfirmasi.status_code == 409, konfirmasi.text


def test_jawaban_tersimpan_beserta_waktunya(
    client: TestClient, ai_palsu: Any, session: Session
) -> None:
    """Jawaban pengguna masuk ke tabel ``clarifications`` beserta waktunya."""
    ai_palsu.hasil = _hasil(
        _kandidat(amount_minor=None, category_id=None),
        (
            extraction_service.ClarificationQuestion("amount_minor", "Berapa jumlah?"),
            extraction_service.ClarificationQuestion("category_id", "Pilih kategori"),
        ),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)
    kategori_id = _kategori(client, token)

    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso"},
    )
    assert dibuat.status_code == 200, dibuat.text
    body = dibuat.json()
    transaction_id = body["transaction"]["id"]

    daftar = client.get(
        f"/api/v1/transactions/{transaction_id}/clarifications", headers=_header(token)
    )
    assert daftar.status_code == 200, daftar.text
    assert daftar.json()["open_count"] == 2

    for item in body["clarifications"]:
        jawaban = "7000" if item["field"] == "amount" else kategori_id
        response = client.post(
            f"/api/v1/transactions/{transaction_id}/clarifications/{item['id']}/answer",
            headers=_header(token),
            json={"answer": jawaban},
        )
        assert response.status_code == 200, response.text

    tersimpan = session.query(Clarification).all()
    assert len(tersimpan) == 2
    for item in tersimpan:
        assert item.answer is not None
        assert item.answered_at is not None
        assert item.is_answered is True


def test_jawaban_jumlah_terpasang_ke_transaksi(client: TestClient, ai_palsu: Any) -> None:
    """Jawaban jumlah benar-benar mengubah isi transaksi."""
    ai_palsu.hasil = _hasil(
        _kandidat(amount_minor=None),
        (extraction_service.ClarificationQuestion("amount_minor", "Berapa jumlah?"),),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)

    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso"},
    )
    assert dibuat.status_code == 200, dibuat.text
    body = dibuat.json()
    transaction_id = body["transaction"]["id"]
    klarifikasi = body["clarifications"][0]

    response = client.post(
        f"/api/v1/transactions/{transaction_id}/clarifications/{klarifikasi['id']}/answer",
        headers=_header(token),
        json={"answer": "7000"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["transaction"]["amount_minor"] == 7000


def test_setelah_semua_terjawab_transaksi_bisa_disimpan(client: TestClient, ai_palsu: Any) -> None:
    """Semua pertanyaan terjawab -> status ``draft`` -> bisa disimpan."""
    ai_palsu.hasil = _hasil(
        _kandidat(category_id=None),
        (extraction_service.ClarificationQuestion("category_id", "Pilih kategori"),),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)
    kategori_id = _kategori(client, token)

    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000"},
    )
    assert dibuat.status_code == 200, dibuat.text
    body = dibuat.json()
    transaction_id = body["transaction"]["id"]

    jawab = client.post(
        f"/api/v1/transactions/{transaction_id}/clarifications/"
        f"{body['clarifications'][0]['id']}/answer",
        headers=_header(token),
        json={"answer": kategori_id},
    )
    assert jawab.status_code == 200, jawab.text
    assert jawab.json()["open_count"] == 0
    assert jawab.json()["transaction"]["status"] == TransactionStatus.DRAFT

    konfirmasi = client.post(
        f"/api/v1/transactions/{transaction_id}/confirm", headers=_header(token)
    )
    assert konfirmasi.status_code == 200, konfirmasi.text
    assert konfirmasi.json()["status"] == TransactionStatus.SAVED


def test_kategori_yang_jenisnya_berbeda_ditolak_saat_menjawab(
    client: TestClient, ai_palsu: Any
) -> None:
    """Kategori harus cocok dengan jenis transaksi."""
    ai_palsu.hasil = _hasil(
        _kandidat(category_id=None),
        (extraction_service.ClarificationQuestion("category_id", "Pilih kategori"),),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)
    kategori_gaji = _kategori(client, token, "Gaji")

    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000"},
    )
    assert dibuat.status_code == 200, dibuat.text
    body = dibuat.json()

    jawab = client.post(
        f"/api/v1/transactions/{body['transaction']['id']}/clarifications/"
        f"{body['clarifications'][0]['id']}/answer",
        headers=_header(token),
        json={"answer": kategori_gaji},
    )
    assert jawab.status_code == 422, jawab.text


# ---------------------------------------------------------------------------
# Teks dengan lebih dari satu transaksi
# ---------------------------------------------------------------------------


def test_teks_dua_transaksi_menawarkan_pemisahan(client: TestClient, ai_palsu: Any) -> None:
    """Teks yang memuat dua transaksi -&gt; tawaran memisah, belum disimpan."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)
    kategori_id = _kategori(client, token)

    ai_palsu.hasil = _hasil_multi(kategori_id)

    response = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000 dan bensin 50rb"},
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["status"] == "needs_split"
    assert len(body["parts"]) == 2
    assert body["transactions"] == []

    # Belum ada transaksi yang tersimpan.
    daftar = client.get("/api/v1/transactions", headers=_header(token))
    assert daftar.json()["total"] == 0


def test_setelah_pengguna_setuju_teks_dipecah(client: TestClient, ai_palsu: Any) -> None:
    """Pengguna setuju memecah -&gt; dua draf dibuat, masing-masing sendiri."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)
    kategori_id = _kategori(client, token)

    ai_palsu.hasil = _hasil_multi(kategori_id)

    response = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000 dan bensin 50rb", "split": True},
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["status"] == "ready"
    assert len(body["transactions"]) == 2
    assert body["transactions"][0]["amount_minor"] == 5000
    assert body["transactions"][1]["amount_minor"] == 50000

    daftar = client.get("/api/v1/transactions", headers=_header(token))
    assert daftar.json()["total"] == 2


def test_ekstraksi_mendeteksi_teks_multi_transaksi() -> None:
    """Keluaran AI dengan array ``transactions`` dipecah jadi beberapa kandidat."""

    class KlienPalsu:
        def is_enabled(self) -> bool:
            return True

        def extract_transaction(self, **kwargs: Any) -> ExtractionCandidate:
            return ExtractionCandidate(
                is_transaction=True,
                transactions=[
                    {"type": "expense", "amount_text": "5000", "description": "beli bakso"},
                    {"type": "expense", "amount_text": "50rb", "description": "bayar bensin"},
                ],
            )

    kandidat = KlienPalsu().extract_transaction()
    bagian = extraction_service.pecah_kandidat(kandidat)

    assert len(bagian) == 2
    assert bagian[0].amount_text == "5000"
    assert bagian[1].amount_text == "50rb"


# ---------------------------------------------------------------------------
# Kebersihan draf telantar
# ---------------------------------------------------------------------------


def test_draf_telantar_dibersihkan(client: TestClient, session: Session) -> None:
    """Draf yang tidak pernah dikonfirmasi dihapus setelah jangka waktu tertentu."""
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

    # Jadikan drafnya lama: 10 hari lalu.
    lama = datetime.now() - timedelta(days=10)
    session.query(Transaction).filter_by(id=transaction_id).update({"created_at": lama})
    session.commit()

    response = client.post("/api/v1/transactions/drafts/cleanup", headers=_header(token))
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] == 1

    hilang = client.get(f"/api/v1/transactions/{transaction_id}", headers=_header(token))
    assert hilang.status_code == 404


def test_transaksi_tersimpan_tidak_pernah_dibersihkan(client: TestClient, session: Session) -> None:
    """Transaksi ``saved`` bukan draf telantar — tidak boleh dihapus."""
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

    response = client.post("/api/v1/transactions/drafts/cleanup", headers=_header(token))
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] == 0

    masih_ada = client.get(f"/api/v1/transactions/{transaction_id}", headers=_header(token))
    assert masih_ada.status_code == 200


def test_jawaban_duplikat_tidak_mencegah_konfirmasi(client: TestClient, ai_palsu: Any) -> None:
    """Jawaban 'tidak' pada duplikat menjaga transaksi tetap tidak bisa disimpan."""
    pengguna = _daftar(client)
    token = pengguna["access_token"]
    akun = _buat_akun(client, token)
    kategori_id = _kategori(client, token)

    # Buat transaksi yang sudah tersimpan hari ini agar memicu peringatan duplikat.
    client.post(
        "/api/v1/transactions",
        headers=_header(token),
        json={
            "account_id": akun,
            "category_id": kategori_id,
            "type": "expense",
            "amount_minor": 5000,
            "occurred_at": datetime.now().replace(microsecond=0).isoformat(),
            "input_method": "manual",
            "confirm": True,
        },
    )

    ai_palsu.hasil = _hasil(
        _kandidat(
            category_id=kategori_id,
            occurred_at=datetime.now().replace(microsecond=0),
        )
    )
    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000"},
    )
    assert dibuat.status_code == 200, dibuat.text
    body = dibuat.json()
    tx_id = body["transaction"]["id"]
    cl_id = body["clarifications"][0]["id"]

    # Jawaban tidak valid ditolak 422.
    invalid = client.post(
        f"/api/v1/transactions/{tx_id}/clarifications/{cl_id}/answer",
        headers=_header(token),
        json={"answer": "mungkin"},
    )
    assert invalid.status_code == 422

    # Jawaban 'tidak' (memang duplikat) menahan status di needs_clarification.
    jawab = client.post(
        f"/api/v1/transactions/{tx_id}/clarifications/{cl_id}/answer",
        headers=_header(token),
        json={"answer": "tidak"},
    )
    assert jawab.status_code == 200, jawab.text
    assert jawab.json()["transaction"]["status"] == TransactionStatus.NEEDS_CLARIFICATION
    assert "duplikat" in jawab.json()["message"].lower()

    konfirmasi = client.post(f"/api/v1/transactions/{tx_id}/confirm", headers=_header(token))
    assert konfirmasi.status_code == 409


def test_draf_dengan_pertanyaan_yang_tidak_terjawab_tidak_bisa_disimpan(
    client: TestClient, ai_palsu: Any, session: Session
) -> None:
    """ Status ``draft`` pun tidak cukup: pertanyaan yang belum terjawab tetap menahan.

    Pengaman lapis dua: ``needs_clarification`` obviously ditolak, tapi kalau
    statusnya dipaksa jadi ``draft`` sementara masih ada pertanyaan yang
    belum terjawab, transaksi tetap tidak boleh tersimpan.
    """
    ai_palsu.hasil = _hasil(
        _kandidat(category_id=None),
        (extraction_service.ClarificationQuestion("category_id", "Pilih kategori"),),
    )

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    _buat_akun(client, token)

    dibuat = client.post(
        "/api/v1/transactions/from-text",
        headers=_header(token),
        json={"text": "beli bakso 5000"},
    )
    assert dibuat.status_code == 200, dibuat.text
    transaction_id = dibuat.json()["transaction"]["id"]

    # Paksa statusnya jadi draft, tapi pertahankan pertanyaannya.
    session.query(Transaction).filter_by(id=transaction_id).update(
        {"status": TransactionStatus.DRAFT}
    )
    session.commit()

    konfirmasi = client.post(
        f"/api/v1/transactions/{transaction_id}/confirm", headers=_header(token)
    )
    assert konfirmasi.status_code == 409, konfirmasi.text

    # Dan transaksinya masih ada — bukan dihapus diam-diam.
    masih_ada = client.get(f"/api/v1/transactions/{transaction_id}", headers=_header(token))
    assert masih_ada.status_code == 200
