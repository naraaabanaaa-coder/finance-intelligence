"""Validasi deterministik hasil ekstraksi AI.

Modul ini adalah **satu-satunya** tempat yang memutuskan apakah hasil AI
boleh dipakai. Aturannya mengikuti ARCHITECTURE.md bagian 7.4 dan 7.5:

- jumlah uang SELALU di-parse kode (``app/services/money_parser.py``), tidak
  pernah diambil apa adanya dari AI;
- kategori harus ada di daftar kategori milik pengguna;
- tanggal harus bisa diuraikan dan tidak boleh di masa depan;
- kalau ada yang tidak jelas, APLIKASI BERTANYA — bukan menebak.

Modul ini juga mengurus batas pemakaian harian, supaya biaya AI tidak
meng Surprise lewat.

Yang TIDAK ada di sini: pemanggilan API AI. Itu milik ``app/ai/client.py``.
Pemisahan ini penting supaya seluruh aturan di atas bisa diuji tanpa internet
dan tanpa biaya.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.ai.client import AIError, AIQuotaError, GeminiClient
from app.ai.schemas import ExtractionCandidate
from app.core.config import get_settings
from app.core.errors import ErrorCode
from app.models import AuditAction
from app.repositories import audit_log_repository, category_repository, transaction_repository
from app.services import money_parser
from app.services.money_parser import MoneyParseError

# Nama entitas di ``audit_log`` untuk satu permintaan AI.
# Dipakai untuk menghitung batas permintaan harian.
ENTITAS_AI = "ai_parse"

# Berapa kali lebih besar dari rata-rata transaksi sejenis yang masih dianggap
# "mencurigakan". Kalau seorang pengguna belanja Rp 5.000 rata-rata, lalu
# sekaligus Rp 1.000.000, itu memang layak dikonfirmasi.
FAKTOR_MENYUSUPKAN = 5

# Jumlah transaksi sejenis yang minimal dipakai sebagai pembanding. Kalau
# datanya terlalu sedikit, tidak ada yang bisa dianggap "kebiasaan".
MINIMAL_CONTOH_PEMBANDING = 3

# Rentang waktu (hari) transaksi yang dipakai sebagai pembanding kebiasaan.
RENTANG_PEMBANDING_HARI = 30

# Nama hari dalam bahasa Indonesia, untuk teks seperti "kamis lalu".
_NAMA_HARI = {
    "senin": 0,
    "selasa": 1,
    "rabu": 2,
    "kamis": 3,
    "jumat": 4,
    "jum'at": 4,
    "sabtu": 5,
    "minggu": 6,
    "ahad": 6,
}

# Batas jumlah item transaksi dalam satu kali input gabungan (pisah koma / baris baru).
MAX_BATCH_ENTRIES = 20

# Nama bulan dalam bahasa Indonesia.
_NAMA_BULAN = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
}

_LABEL_TIPE = {"income": "Pemasukan", "expense": "Pengeluaran"}


class ExtractionError(Exception):
    """Kegagalan ekstraksi, dengan pesan aman untuk pengguna."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        status_code: int = 422,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class DateParseError(Exception):
    """Teks tanggal tidak bisa diuraikan menjadi tanggal."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class ClarificationQuestion:
    """Satu pertanyaan klarifikasi untuk pengguna.

    Aturan: **maksimal satu pertanyaan per bidang**. Kalau ada dua masalah
    dengan jumlah, hanya satu pertanyaan jumlah yang dikirim.
    """

    field: str
    question: str


@dataclass(frozen=True)
class ExtractedCandidate:
    """Kandidat transaksi yang sudah divalidasi kode."""

    type: str | None = None
    type_label: str | None = None
    amount_minor: int | None = None
    amount_text: str | None = None
    currency: str = "IDR"
    category_id: str | None = None
    category_name: str | None = None
    occurred_at: datetime | None = None
    date_text: str | None = None
    merchant: str | None = None
    description: str | None = None
    confidence: float | None = None

    @property
    def is_complete(self) -> bool:
        """True kalau kandidat ini cukup lengkap untuk disimpan."""
        return (
            self.type is not None
            and self.amount_minor is not None
            and self.category_id is not None
            and self.occurred_at is not None
        )


@dataclass(frozen=True)
class ExtractionResult:
    """Hasil akhir ekstraksi, siap dikirim ke aplikasi."""

    status: str
    candidate: ExtractedCandidate | None = None
    questions: tuple[ClarificationQuestion, ...] = field(default_factory=tuple)
    raw_ai: dict[str, Any] = field(default_factory=dict)
    message: str | None = None
    # Kalau teksnya memuat lebih dari satu transaksi, hasil per transaksi ada
    # di sini. Statusnya ``needs_split`` — aplikasi menawarkan untuk memecah.
    parts: tuple[ExtractionResult, ...] = field(default_factory=tuple)
    # Teks asal segmen ketika dipecah dari input banyak transaksi.
    source_text: str | None = None


# Status hasil ekstraksi.
STATUS_SIAP = "ready"
STATUS_PERLU_DITANYAKAN = "needs_clarification"
STATUS_BUKAN_TRANSAKSI = "not_a_transaction"
# Teks memuat lebih dari satu transaksi — aplikasi menawarkan memisah.
STATUS_PERLU_DIPISAH = "needs_split"


class KategoriLike(Protocol):
    """Yang perlu dari sebuah kategori.

    Dipakai supaya modul ini bisa dipakai dengan model ``Category`` maupun
    dengan data sementara (misalnya kategori bawaan saat pemeriksaan manual).
    """

    @property
    def id(self) -> str: ...

    @property
    def name(self) -> str: ...

    @property
    def kind(self) -> str: ...


class AIExtractor(Protocol):
    """Yang perlu dari klien AI.

    Dipakai supaya tes bisa memakai objek tiruan tanpa memanggil Gemini
    sungguhan.
    """

    def is_enabled(self) -> bool: ...

    def extract_transaction(
        self,
        *,
        text: str,
        categories: Sequence[dict[str, Any]],
        today: date,
        timezone: str,
    ) -> ExtractionCandidate: ...


# ---------------------------------------------------------------------------
# Parsing tanggal
# ---------------------------------------------------------------------------


def parse_date_text(text: str, *, today: date) -> date:
    """Ubah teks tanggal menjadi tanggal nyata.

    Bentuk yang didukung: ``2025-03-14``, ``14/03/2025``, ``14-03-2025``,
    ``14 Maret 2025``, ``Maret 14, 2025``, ``hari ini``, ``kemarin``,
    ``tadi``, ``3 hari lalu``, ``2 minggu lalu``, dan nama hari
    (``senin``, ``rabu``, ...).

    Melempar ``DateParseError`` kalau teksnya tidak bisa dimengerti. Tidak
    pernah menebak.
    """
    if not isinstance(text, str):
        raise DateParseError("Tanggal transaksi tidak bisa dimengerti.")

    teks = text.strip().lower().rstrip(".,")
    teks = re.sub(r"\s+", " ", teks)
    if not teks:
        raise DateParseError("Tanggal transaksi tidak bisa dimengerti.")

    # --- Relatif harian ---
    if teks in {"hari ini", "today", "hari ini.", "pagi ini"}:
        return today
    if teks in {"kemarin", "tadi", "yesterday", "semalam"}:
        return today - timedelta(days=1)

    cocok = re.fullmatch(r"(\d{1,3})\s*(hari|minggu|pekan)\s*(yang\s*lalu|lalu)?", teks)
    if cocok:
        jumlah = int(cocok.group(1))
        satuan = cocok.group(2)
        if jumlah <= 0:
            raise DateParseError("Tanggal transaksi tidak bisa dimengerti.")
        if satuan == "hari":
            return today - timedelta(days=jumlah)
        return today - timedelta(weeks=jumlah)

    # --- Nama hari ---
    if teks in _NAMA_HARI:
        return _hari_sebelum(_NAMA_HARI[teks], today)

    # --- ISO: 2025-03-14 ---
    cocok = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", teks)
    if cocok:
        return _tanggal_dari_angka(int(cocok.group(1)), int(cocok.group(2)), int(cocok.group(3)))

    # --- 14/03/2025 (hari/bulan/tahun) ---
    cocok = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", teks)
    if cocok:
        return _tanggal_dari_angka(int(cocok.group(3)), int(cocok.group(2)), int(cocok.group(1)))

    # --- 14 Maret 2025 ---
    cocok = re.fullmatch(r"(\d{1,2})\s+([a-z]+)\s+(\d{4})", teks)
    if cocok and cocok.group(2) in _NAMA_BULAN:
        return _tanggal_dari_angka(
            int(cocok.group(3)), _NAMA_BULAN[cocok.group(2)], int(cocok.group(1))
        )

    # --- Maret 14, 2025 ---
    cocok = re.fullmatch(r"([a-z]+)\s+(\d{1,2}),?\s+(\d{4})", teks)
    if cocok and cocok.group(1) in _NAMA_BULAN:
        return _tanggal_dari_angka(
            int(cocok.group(3)), _NAMA_BULAN[cocok.group(1)], int(cocok.group(2))
        )

    raise DateParseError(
        "Tanggal transaksi tidak bisa dimengerti. Mohon tuliskan tanggal seperti 14/03/2025."
    )


def _tanggal_dari_angka(tahun: int, bulan: int, hari: int) -> date:
    """Bentuk tanggal dari angka, dengan pesan error yang jelas."""
    try:
        return date(tahun, bulan, hari)
    except ValueError as exc:
        raise DateParseError(
            "Tanggal transaksi tidak valid. Mohon periksa kembali tanggalnya."
        ) from exc


def _hari_sebelum(urutan: int, today: date) -> date:
    """Tanggal hari tertentu yang paling akhir (tidak lewat dari ``today``)."""
    selisih = (today.weekday() - urutan) % 7
    return today - timedelta(days=selisih)


# ---------------------------------------------------------------------------
# Pencocokan kategori
# ---------------------------------------------------------------------------


def _normalisasi(nama: str) -> str:
    """Bikin nama kategori bisa dibandingkan: huruf kecil, spasi rapat."""
    return re.sub(r"\s+", " ", nama.strip().lower())


def cocokkan_kategori(
    *, tebakan: str | None, kategori: Sequence[KategoriLike], tipe: str | None
) -> KategoriLike | None:
    """Cari kategori milik pengguna yang cocok dengan tebakan AI.

    Dua syarat harus terpenuhi: namanya sama (tidak case-sensitive), dan
    jenisnya cocok dengan jenis transaksi. Kalau tebakan AI tidak ada di
    daftar pengguna, hasilnya ``None`` — kategori tidak pernah dikarang.
    """
    if not tebakan:
        return None

    target = _normalisasi(tebakan)
    for item in kategori:
        if _normalisasi(item.name) != target:
            continue
        if tipe is not None and item.kind != tipe:
            # Kategori ada, tapi jenisnya beda (misalnya "Lain-lain" income
            # untuk pengeluaran). regarded tidak cocok.
            continue
        return item
    return None


_POLA_AKHIR_BULAN_TANGGAL = re.compile(
    r"(?:januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\s+\d{1,2}\s*$",
    re.IGNORECASE,
)
_POLA_AWAL_TAHUN = re.compile(r"^\d{4}(?:\b|$)")


def _adalah_tanggal_saja(teks: str, *, today: date) -> bool:
    """True jika segmen hanya berupa keterangan tanggal tanpa isi transaksi."""
    try:
        parse_date_text(teks, today=today)
    except DateParseError:
        return False
    return True


def split_entry_segments(text: str, *, today: date | None = None) -> list[str]:
    """Pecah input banyak transaksi yang dipisahkan tanda koma (,) atau baris baru.

    Aturan yang dijaga:
    - koma di dalam angka (``1,5 juta``, ``50,000``) tidak ikut dipecah;
    - koma di dalam tanggal gaya ``Maret 14, 2025`` tidak ikut dipecah;
    - keterangan tanggal tunggal setelah koma (``beli bakso 5000, kemarin``)
      tetap digabung ke item sebelumnya;
    - item kosong dan spasi berlebih dibuang.
    """
    acuan = today or date.today()
    hasil: list[str] = []

    for baris in re.split(r"\r?\n+", text or ""):
        baris_bersih = baris.strip()
        if not baris_bersih:
            continue

        # Koma yang TIDAK berada di antara dua digit dianggap pemisah item.
        potongan_awal = [item.strip() for item in re.split(r"(?<!\d),|,(?!\d)", baris_bersih)]
        potongan_baris: list[str] = []
        for potongan in potongan_awal:
            if not potongan:
                continue
            if potongan_baris and (
                (
                    _POLA_AKHIR_BULAN_TANGGAL.search(potongan_baris[-1])
                    and _POLA_AWAL_TAHUN.match(potongan)
                )
                or _adalah_tanggal_saja(potongan, today=acuan)
            ):
                potongan_baris[-1] = f"{potongan_baris[-1]}, {potongan}"
            else:
                potongan_baris.append(potongan)

        hasil.extend(potongan_baris)

    return hasil


def pecah_kandidat(candidate: ExtractionCandidate) -> list[ExtractionCandidate]:
    """Pecah kandidat AI yang memuat beberapa transaksi.

    Kalau AI mengembalikan array ``transactions`` (teks seperti "beli bakso
    5000 dan bensin 50rb"), setiap elemennya jadi kandidat sendiri. Dua
    transaksi tidak pernah digabung jadi satu.

    Kalau array-nya kosong, kandidat dikembalikan apa adanya.
    """
    bagian = candidate.transactions
    if not bagian:
        return [candidate]

    hasil: list[ExtractionCandidate] = []
    for item in bagian:
        hasil.append(
            ExtractionCandidate(
                is_transaction=True,
                type=item.type,
                amount_text=item.amount_text,
                currency=item.currency,
                category_guess=item.category_guess,
                date_text=item.date_text,
                merchant=item.merchant,
                description=item.description,
                confidence=item.confidence,
            )
        )
    return hasil


# ---------------------------------------------------------------------------
# Batas pemakaian harian
# ---------------------------------------------------------------------------


def hitung_permintaan_hari_ini(
    session: Session, *, user_id: str, timezone: str, hari_ini: date
) -> int:
    """Hitung berapa permintaan AI yang sudah dibuat hari ini.

    Dihitung dari ``audit_log`` dengan entitas ``ai_parse``, jadi batasnya
    bekerja lintas restart aplikasi dan lintas instance.
    """
    awal_hari = _awal_hari_utc(hari_ini, timezone)
    return audit_log_repository.count_audit_logs(
        session,
        user_id=user_id,
        entity=ENTITAS_AI,
        action=AuditAction.CREATE,
        since=awal_hari,
    )


def catat_permintaan_ai(session: Session, *, user_id: str) -> None:
    """Catat satu permintaan AI ke ``audit_log``.

    Dicatat **sebelum** AI dipanggil, supaya permintaan yang gagal pun tetap
    terhitung dalam batas harian.
    """
    audit_log_repository.add_audit_log(
        session,
        user_id=user_id,
        entity=ENTITAS_AI,
        entity_id=None,
        action=AuditAction.CREATE,
    )


def _awal_hari_utc(hari_ini: date, timezone: str) -> datetime:
    """Titik awal hari ini dalam zona waktu pengguna, expressed sebagai UTC."""
    try:
        zona = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        zona = ZoneInfo("Asia/Jakarta")
    lokal = datetime.combine(hari_ini, time.min, tzinfo=zona)
    return lokal.astimezone(UTC).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Validasi kandidat
# ---------------------------------------------------------------------------


def validasi_kandidat(
    candidate: ExtractionCandidate,
    *,
    kategori: Sequence[KategoriLike],
    today: date,
    timezone: str,
    jumlah_pembanding: int | None = None,
) -> ExtractionResult:
    """Periksa kandidat AI dengan aturan deterministik.

    Mengembalikan ``ExtractionResult`` yang berisi kandidat yang sudah
    dibersihkan plus daftar pertanyaan klarifikasi. Kalau ada yang tidak
    jelas, hasilnya berstatus ``needs_clarification``.
    """
    if not candidate.is_transaction:
        return ExtractionResult(
            status=STATUS_BUKAN_TRANSAKSI,
            message=(
                "Teks itu kelihatan bukan transaksi. "
                "Mohon tuliskan transaksi seperti 'beli bakso 5000' atau 'gaji masuk 5 juta'."
            ),
        )

    pertanyaan: list[ClarificationQuestion] = []
    fields_bertanya: set[str] = set()

    def tanya(nama_field: str, teks: str) -> None:
        """Ajukan satu pertanyaan, maksimal satu per bidang."""
        if nama_field in fields_bertanya:
            return
        fields_bertanya.add(nama_field)
        pertanyaan.append(ClarificationQuestion(field=nama_field, question=teks))

    # --- Jenis transaksi ---
    tipe = candidate.type if candidate.type in {"income", "expense"} else None
    if tipe is None:
        tanya("type", "Ini pemasukan atau pengeluaran?")

    # --- Jumlah uang (selalu di-parse kode, bukan diambil dari AI) ---
    amount_minor: int | None = None
    if candidate.amount_text:
        try:
            nilai = money_parser.parse_amount(candidate.amount_text)
            amount_minor = int(nilai)
        except MoneyParseError as exc:
            tanya("amount_minor", exc.message)
    else:
        tanya("amount_minor", "Berapa jumlah transaksinya?")

    # Jumlah yang jauh di atas kebiasaan pengguna: tetap jadi pertanyaan,
    # bukan penolakan. Keputusan ada di pengguna.
    if (
        amount_minor is not None
        and jumlah_pembanding
        and jumlah_pembanding > 0
        and amount_minor > jumlah_pembanding * FAKTOR_MENYUSUPKAN
    ):
        tanya(
            "amount_minor",
            "Jumlah ini jauh lebih besar dari transaksi sejenis biasanya. "
            "Mohon periksa kembali jumlahnya.",
        )

    # --- Kategori ---
    kategori_terpilih = cocokkan_kategori(
        tebakan=candidate.category_guess, kategori=kategori, tipe=tipe
    )
    if kategori_terpilih is None:
        if candidate.category_guess:
            tanya(
                "category_id",
                "Kategori yang cocok belum ada. Silakan pilih kategorinya, "
                "atau buat kategori baru.",
            )
        else:
            tanya("category_id", "Mohon pilih kategori transaksi ini.")

    # --- Tanggal ---
    occurred_at: datetime | None = None
    if candidate.date_text:
        try:
            tanggal = parse_date_text(candidate.date_text, today=today)
        except DateParseError as exc:
            tanya("occurred_at", exc.message)
        else:
            if tanggal > today + timedelta(days=1):
                tanya(
                    "occurred_at",
                    "Tanggal transaksi tidak boleh lebih dari 1 hari di masa depan. "
                    "Mohon periksa kembali tanggalnya.",
                )
            else:
                occurred_at = datetime.combine(tanggal, time.min)

    kandidat = ExtractedCandidate(
        type=tipe,
        type_label=_LABEL_TIPE.get(tipe or "", ""),
        amount_minor=amount_minor,
        amount_text=candidate.amount_text,
        currency=(candidate.currency or "IDR").upper(),
        category_id=kategori_terpilih.id if kategori_terpilih else None,
        category_name=kategori_terpilih.name if kategori_terpilih else None,
        occurred_at=occurred_at,
        date_text=candidate.date_text,
        merchant=candidate.merchant,
        description=candidate.description,
        confidence=candidate.confidence,
    )

    if pertanyaan:
        return ExtractionResult(
            status=STATUS_PERLU_DITANYAKAN,
            candidate=kandidat,
            questions=tuple(pertanyaan),
            raw_ai=candidate.model_dump(exclude_none=True),
            message="Ada beberapa hal yang perlu dikonfirmasi sebelum transaksi disimpan.",
        )

    return ExtractionResult(
        status=STATUS_SIAP,
        candidate=kandidat,
        questions=(),
        raw_ai=candidate.model_dump(exclude_none=True),
    )


# ---------------------------------------------------------------------------
# Alur lengkap
# ---------------------------------------------------------------------------


def parse_text(
    session: Session,
    *,
    user_id: str,
    text: str,
    timezone: str,
    today: date,
    client: AIExtractor | None = None,
    pemeriksa_batas: bool = True,
) -> ExtractionResult:
    """Ubah teks pengguna menjadi kandidat transaksi yang sudah divalidasi.

    Urutannya: cek batas harian -> panggil AI -> validasi dengan kode.

    Kalau AI tidak bisa dipakai, ``ExtractionError`` dilempar. Pesannya
    selalu menawarkan input manual, dan **tidak ada** yang disimpan ke
    database.
    """
    teks = (text or "").strip()
    if not teks:
        raise ExtractionError("Teks transaksi tidak boleh kosong.")

    if client is None:
        client = _klien_dari_konfigurasi()

    if not client.is_enabled():
        raise ExtractionError(
            "Fitur AI belum diaktifkan. Mohon isi kunci API di pengaturan AI pada "
            "aplikasi, atau minta pengelola server mengisi GEMINI_API_KEY, "
            "sementara transaksi bisa dicatat lewat input manual.",
            code=ErrorCode.AI_UNAVAILABLE,
            status_code=503,
        )

    if pemeriksa_batas:
        periksa_batas_harian(session, user_id=user_id, timezone=timezone, today=today)

    # Daftar kategori milik pengguna dikirim ke AI, supaya model tidak bisa
    # mengarang kategori yang tidak ada.
    kategori = category_repository.list_categories(session, user_id=user_id, limit=200)
    daftar_kategori = [{"id": item.id, "name": item.name, "kind": item.kind} for item in kategori]

    segmen = split_entry_segments(teks, today=today)
    if len(segmen) > MAX_BATCH_ENTRIES:
        raise ExtractionError(
            f"Maksimal {MAX_BATCH_ENTRIES} transaksi sekaligus dalam satu kali input. "
            "Mohon bagi menjadi beberapa bagian."
        )

    teks_ai = teks
    if len(segmen) > 1:
        daftar_bernomor = "\n".join(f"{i}. {item}" for i, item in enumerate(segmen, start=1))
        teks_ai = (
            f"Terdapat {len(segmen)} item transaksi terpisah (dipisahkan koma atau baris baru). "
            "Ekstrak SEMUA item secara terpisah ke dalam array transactions "
            "dengan urutan yang sama:\n"
            f"{daftar_bernomor}"
        )

    try:
        candidate = client.extract_transaction(
            text=teks_ai,
            categories=daftar_kategori,
            today=today,
            timezone=timezone,
        )
    except AIError as exc:
        raise _error_dari_ai(exc) from exc

    bagian = pecah_kandidat(candidate)

    if len(segmen) > 1:
        # Jika AI melewati atau menggabungkan item, ekstrak ulang per segmen
        # supaya semua data yang dimasukkan pengguna tetap terbaca.
        pasangan_kandidat: list[tuple[str, ExtractionCandidate]] = []
        if candidate.is_transaction and len(bagian) == len(segmen):
            for teks_segmen, item in zip(segmen, bagian, strict=True):
                kandidat_isi = (
                    item
                    if (item.description or "").strip()
                    else item.model_copy(update={"description": teks_segmen})
                )
                pasangan_kandidat.append((teks_segmen, kandidat_isi))
        else:
            def _ekstrak_satu(teks_segmen: str) -> tuple[str, ExtractionCandidate]:
                return teks_segmen, client.extract_transaction(
                    text=teks_segmen,
                    categories=daftar_kategori,
                    today=today,
                    timezone=timezone,
                )

            try:
                # Jalankan fallback tiap segmen secara paralel supaya waktu tunggu
                # tidak menumpuk (sebelumnya N kali berurutan).
                with ThreadPoolExecutor(max_workers=min(len(segmen), 5)) as executor:
                    hasil_sub = list(executor.map(_ekstrak_satu, segmen))
            except AIError as exc:
                raise _error_dari_ai(exc) from exc

            for teks_segmen, sub in hasil_sub:
                sub_bagian = pecah_kandidat(sub)
                if not sub.is_transaction or not sub_bagian:
                    pasangan_kandidat.append(
                        (
                            teks_segmen,
                            ExtractionCandidate(is_transaction=True, description=teks_segmen),
                        )
                    )
                    continue

                for item in sub_bagian:
                    kandidat_isi = (
                        item
                        if item.is_transaction
                        else ExtractionCandidate(is_transaction=True, description=teks_segmen)
                    )
                    if not (kandidat_isi.description or "").strip():
                        kandidat_isi = kandidat_isi.model_copy(update={"description": teks_segmen})
                    pasangan_kandidat.append((teks_segmen, kandidat_isi))

        hasil_bagian_multi: list[ExtractionResult] = []
        for teks_segmen, item in pasangan_kandidat:
            pembanding_bagian = _jumlah_pembanding(
                session, user_id=user_id, tipe=item.type, today=today
            )
            hasil_satu = validasi_kandidat(
                item,
                kategori=kategori,
                today=today,
                timezone=timezone,
                jumlah_pembanding=pembanding_bagian,
            )
            if hasil_satu.candidate is None:
                hasil_satu = validasi_kandidat(
                    ExtractionCandidate(is_transaction=True, description=teks_segmen),
                    kategori=kategori,
                    today=today,
                    timezone=timezone,
                    jumlah_pembanding=pembanding_bagian,
                )
            hasil_bagian_multi.append(
                ExtractionResult(
                    status=hasil_satu.status,
                    candidate=hasil_satu.candidate,
                    questions=hasil_satu.questions,
                    raw_ai=hasil_satu.raw_ai,
                    message=hasil_satu.message,
                    source_text=teks_segmen,
                )
            )

        return ExtractionResult(
            status=STATUS_PERLU_DIPISAH,
            parts=tuple(hasil_bagian_multi),
            raw_ai=candidate.model_dump(exclude_none=True),
            message=(
                f"Ditemukan {len(hasil_bagian_multi)} transaksi. "
                "Mohon izinkan memisahkannya supaya tiap transaksi dicatat sendiri."
            ),
        )

    pembanding = _jumlah_pembanding(session, user_id=user_id, tipe=candidate.type, today=today)

    if len(bagian) > 1:
        # Teks memuat beberapa transaksi. Validasi tiap bagian secara terpisah
        # dan tawarkan memisah ke pengguna.
        hasil_bagian: list[ExtractionResult] = []
        for item in bagian:
            pembanding_bagian = _jumlah_pembanding(
                session, user_id=user_id, tipe=item.type, today=today
            )
            hasil_bagian.append(
                validasi_kandidat(
                    item,
                    kategori=kategori,
                    today=today,
                    timezone=timezone,
                    jumlah_pembanding=pembanding_bagian,
                )
            )
        return ExtractionResult(
            status=STATUS_PERLU_DIPISAH,
            parts=tuple(hasil_bagian),
            raw_ai=candidate.model_dump(exclude_none=True),
            message=(
                "Teks ini memuat beberapa transaksi. "
                "Mohon izinkan memisahkannya supaya tiap transaksi dicatat sendiri."
            ),
        )

    tunggal = bagian[0]
    if tunggal is not candidate:
        pembanding = _jumlah_pembanding(session, user_id=user_id, tipe=tunggal.type, today=today)

    return validasi_kandidat(
        tunggal,
        kategori=kategori,
        today=today,
        timezone=timezone,
        jumlah_pembanding=pembanding,
    )


def periksa_batas_harian(session: Session, *, user_id: str, timezone: str, today: date) -> None:
    """Lempar ``ExtractionError`` kalau batas harian sudah habis."""
    batas = get_settings().llm_max_requests_per_day
    if batas <= 0:
        raise ExtractionError(
            "Permintaan AI sudah dinonaktifkan untuk akun ini.",
            code=ErrorCode.RATE_LIMITED,
            status_code=429,
        )

    dipakai = hitung_permintaan_hari_ini(
        session, user_id=user_id, timezone=timezone, hari_ini=today
    )
    if dipakai >= batas:
        raise ExtractionError(
            f"Batas {batas} permintaan AI per hari sudah tercapai. "
            "Mohon coba lagi besok, atau catat transaksi lewat input manual.",
            code=ErrorCode.RATE_LIMITED,
            status_code=429,
        )


def _jumlah_pembanding(
    session: Session, *, user_id: str, tipe: str | None, today: date
) -> int | None:
    """Rata-rata jumlah transaksi sejenis yang sudah tersimpan (30 hari terakhir).

    Dipakai untuk mendeteksi jumlah yang "jauh di atas kebiasaan pengguna".
    """
    if tipe not in {"income", "expense"}:
        return None

    transaksi = transaction_repository.list_saved_transactions(
        session,
        user_id=user_id,
        tanggal_dari=today - timedelta(days=RENTANG_PEMBANDING_HARI),
        tanggal_sampai=today,
    )
    jumlah = [item.amount_minor for item in transaksi if item.type == tipe]
    if len(jumlah) < MINIMAL_CONTOH_PEMBANDING:
        return None
    return sum(jumlah) // len(jumlah)


def _klien_dari_konfigurasi() -> GeminiClient:
    """Buat klien Gemini dari konfigurasi aplikasi."""
    settings = get_settings()
    return GeminiClient(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )


def _error_dari_ai(exc: AIError) -> ExtractionError:
    """Terjemahkan kegagalan AI menjadi ``ExtractionError``.

    Semua kegagalan AI berakhir sebagai kode ``AI_UNAVAILABLE`` supaya
    aplikasi selalu tahu harus menawarkan input manual.
    """
    status_code = 429 if isinstance(exc, AIQuotaError) else 503
    return ExtractionError(
        exc.message,
        code=ErrorCode.AI_UNAVAILABLE,
        status_code=status_code,
    )


__all__ = [
    "ENTITAS_AI",
    "MAX_BATCH_ENTRIES",
    "STATUS_BUKAN_TRANSAKSI",
    "STATUS_PERLU_DIPISAH",
    "STATUS_PERLU_DITANYAKAN",
    "STATUS_SIAP",
    "AIExtractor",
    "ClarificationQuestion",
    "DateParseError",
    "ExtractedCandidate",
    "ExtractionError",
    "ExtractionResult",
    "KategoriLike",
    "catat_permintaan_ai",
    "cocokkan_kategori",
    "hitung_permintaan_hari_ini",
    "pecah_kandidat",
    "periksa_batas_harian",
    "parse_date_text",
    "parse_text",
    "split_entry_segments",
    "validasi_kandidat",
]
