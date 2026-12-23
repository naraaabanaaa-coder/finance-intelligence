"""Aturan bisnis untuk analisis pengeluaran (Tahap 15).

Prinsip yang dijaga ketat di modul ini:

- Seluruh angka berasal dari mesin perhitungan ``Decimal`` (Tahap 7).
- AI hanya boleh menulis narasi tambahan dari fakta angka yang sudah jadi;
  setiap wawasan diberi penanda ``basis: "deterministic"`` atau ``"ai"``.
- Perbandingan jujur bila data pembanding belum ada atau panjang periode
  belum sebanding (misalnya bulan berjalan vs bulan penuh sebelumnya).
- Nada bahasa ramah dan tidak menghakimi.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_EVEN, Decimal

from sqlalchemy.orm import Session

from app.ai.base import AIClient
from app.ai.errors import AIError
from app.core.errors import ErrorCode
from app.models import Transaction
from app.repositories import transaction_repository
from app.services import calculator, periods
from app.services.calculator import AmountRow
from app.services.dashboard_service import _label_periode
from app.services.periods import Period

# Ambang deteksi transaksi tidak wajar dibanding kebiasaan pengguna sendiri.
MIN_CATEGORY_SAMPLES = 3
MIN_OVERALL_SAMPLES = 5
CATEGORY_ANOMALY_MULTIPLIER = Decimal("3")
OVERALL_ANOMALY_MULTIPLIER = Decimal("4")
MIN_ANOMALY_DIFF_MINOR = 10_000

# Ambang peluang penghematan (deterministik).
GROWTH_SAVING_THRESHOLD_PERCENT = Decimal("20")
LARGE_SHARE_THRESHOLD_PERCENT = Decimal("30")
FREQUENT_SMALL_MIN_COUNT = 8


class AnalysisError(Exception):
    """Kegagalan permintaan analisis dengan pesan bahasa Indonesia."""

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


def _format_rupiah(amount_minor: int | Decimal, currency: str = "IDR") -> str:
    """Format nominal rupiah sederhana (`Rp 50.000`)."""
    bulat = int(Decimal(amount_minor).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    teks = f"{abs(bulat):,}".replace(",", ".")
    if currency.upper() != "IDR":
        return f"-{currency.upper()} {teks}" if bulat < 0 else f"{currency.upper()} {teks}"
    return f"-Rp {teks}" if bulat < 0 else f"Rp {teks}"


def _format_persen(nilai: Decimal) -> str:
    """Format persentase dengan koma gaya Indonesia (`17,2%`)."""
    return f"{abs(nilai):.1f}%".replace(".", ",")


def _persen(nilai: Decimal | None) -> float | None:
    if nilai is None:
        return None
    return float(nilai)


def _periode_dari_permintaan(
    *,
    nama_periode: str | None,
    tanggal_dari: date | None,
    tanggal_sampai: date | None,
    hari_ini: date,
) -> Period:
    if (tanggal_dari is None) != (tanggal_sampai is None):
        raise AnalysisError("Rentang tanggal harus diisi lengkap: tanggal awal dan tanggal akhir.")
    try:
        if tanggal_dari is not None and tanggal_sampai is not None:
            return periods.period_from_range(tanggal_dari, tanggal_sampai)
        return periods.resolve_period(nama_periode or "3-bulan", today=hari_ini)
    except periods.PeriodError as exc:
        raise AnalysisError(exc.message) from exc


def _ke_amount_row(tx: Transaction) -> AmountRow:
    kategori = tx.category
    return AmountRow(
        type=tx.type,
        amount_minor=tx.amount_minor,
        occurred_at=tx.occurred_at.date(),
        category_id=tx.category_id,
        category_name=kategori.name if kategori is not None else None,
    )


def _ambil_pengeluaran(
    session: Session,
    *,
    user_id: str,
    periode: Period | None = None,
) -> list[Transaction]:
    semua = transaction_repository.list_saved_transactions(
        session,
        user_id=user_id,
        tanggal_dari=periode.start if periode is not None else None,
        tanggal_sampai=periode.end if periode is not None else None,
    )
    return [tx for tx in semua if tx.type == calculator.TIPE_PENGELUARAN]


def _cek_kesebandingan(
    periode: Period, sebelumnya: Period, hari_ini: date
) -> tuple[bool, str | None]:
    """Periksa apakah periode berjalan sebanding dengan periode pembanding."""
    if periode.start <= hari_ini < periode.end:
        elapsed = (hari_ini - periode.start).days + 1
        return (
            False,
            f"Periode ini masih berjalan ({elapsed} dari {periode.days} hari), "
            f"sedangkan pembanding ({_label_periode(sebelumnya)}) sudah penuh "
            f"({sebelumnya.days} hari). Gunakan perbandingan ini sebagai gambaran awal.",
        )
    if abs(periode.days - sebelumnya.days) > 3:
        return (
            False,
            f"Panjang periode ({periode.days} hari) berbeda cukup jauh dari "
            f"pembanding ({sebelumnya.days} hari), sehingga perbandingan langsung "
            "bisa kurang akurat.",
        )
    return True, None


def _tambah_narasi_ai(
    *,
    ai_client: AIClient | None,
    facts: str,
    period_label: str,
    items: list[dict[str, object]],
) -> None:
    """Tambahkan wawasan naratif AI bila klien aktif. Kegagalan tidak memblokir."""
    if ai_client is None or not ai_client.is_enabled() or not facts.strip():
        return
    try:
        teks = ai_client.summarize(facts=facts, period_label=period_label)
    except AIError:
        return
    items.append(
        {
            "text": teks,
            "basis": "ai",
            "disclaimer": "Narasi ini dibuat AI dari angka yang sudah dihitung aplikasi.",
        }
    )


# ---------------------------------------------------------------------------
# 1. Tren Pengeluaran per Kategori
# ---------------------------------------------------------------------------


def build_spending_analysis(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    nama_periode: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    ai_client: AIClient | None = None,
) -> dict[str, object]:
    """Analisis tren pengeluaran per kategori dibanding periode sebelumnya."""
    periode = _periode_dari_permintaan(
        nama_periode=nama_periode,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        hari_ini=hari_ini,
    )
    sebelumnya = periode.previous()

    tx_now = _ambil_pengeluaran(session, user_id=user_id, periode=periode)
    tx_prev = _ambil_pengeluaran(session, user_id=user_id, periode=sebelumnya)

    rows_now = [_ke_amount_row(tx) for tx in tx_now]
    rows_prev = [_ke_amount_row(tx) for tx in tx_prev]

    total_now = calculator.total_amount(rows_now, tipe=calculator.TIPE_PENGELUARAN)
    total_prev = calculator.total_amount(rows_prev, tipe=calculator.TIPE_PENGELUARAN)
    ada_pembanding = total_prev > 0
    sebanding, catatan_banding = _cek_kesebandingan(periode, sebelumnya, hari_ini)

    period_info = {
        "from_date": periode.start,
        "to_date": periode.end,
        "label": _label_periode(periode),
    }
    prev_period_info = (
        {
            "from_date": sebelumnya.start,
            "to_date": sebelumnya.end,
            "label": _label_periode(sebelumnya),
        }
        if ada_pembanding
        else None
    )

    if not rows_now:
        return {
            "status": "insufficient_data",
            "period": period_info,
            "previous_period": prev_period_info,
            "is_comparable": sebanding,
            "comparison_note": catatan_banding,
            "currency": currency,
            "total_expense_minor": 0,
            "previous_total_expense_minor": int(total_prev) if ada_pembanding else None,
            "largest_category": None,
            "by_category": [],
            "insights": {
                "available": False,
                "items": [],
                "reason": "Data belum cukup. Belum ada pengeluaran tersimpan pada periode ini.",
            },
            "calculated_by": "app",
            "generated_at": datetime.now(UTC),
        }

    kategori_now = calculator.total_by_category(rows_now, tipe=calculator.TIPE_PENGELUARAN)
    kategori_prev_map = {
        item.category_id: item.total
        for item in calculator.total_by_category(rows_prev, tipe=calculator.TIPE_PENGELUARAN)
    }

    by_category: list[dict[str, object]] = []
    for item in kategori_now:
        prev_amount = kategori_prev_map.get(item.category_id, Decimal(0))
        if ada_pembanding and prev_amount > 0:
            diff = item.total - prev_amount
            change = calculator.percentage(diff, prev_amount)
            if diff > 0:
                trend = "up"
            elif diff < 0:
                trend = "down"
            else:
                trend = "flat"
            prev_val: int | None = int(prev_amount)
        else:
            change = None
            trend = "insufficient_data"
            prev_val = int(prev_amount) if ada_pembanding else None

        by_category.append(
            {
                "category_id": item.category_id,
                "name": item.category_name,
                "amount_minor": int(item.total),
                "transaction_count": item.count,
                "share_percent": _persen(calculator.percentage(item.total, total_now)),
                "previous_amount_minor": prev_val,
                "change_percent": _persen(change),
                "trend": trend,
            }
        )

    largest = by_category[0] if by_category else None

    insights: list[dict[str, object]] = []
    if largest is not None:
        share_pct = largest["share_percent"]
        share_text = (
            f" ({share_pct:.1f}% dari total)".replace(".", ",")
            if isinstance(share_pct, float)
            else ""
        )
        largest_amount = largest["amount_minor"]
        assert isinstance(largest_amount, int)
        insights.append(
            {
                "text": (
                    f"Kategori pengeluaran terbesar adalah {largest['name']} "
                    f"sebesar {_format_rupiah(largest_amount, currency)}{share_text}."
                ),
                "basis": "deterministic",
            }
        )

    if ada_pembanding:
        if not sebanding and catatan_banding:
            insights.append({"text": catatan_banding, "basis": "deterministic"})
        for cat in by_category:
            chg = cat["change_percent"]
            if isinstance(chg, float) and abs(chg) >= 10:
                arah = "naik" if chg > 0 else "turun"
                insights.append(
                    {
                        "text": (
                            f"Pengeluaran {cat['name']} {arah} "
                            f"{_format_persen(Decimal(str(chg)))} dibanding periode sebelumnya."
                        ),
                        "basis": "deterministic",
                    }
                )
    else:
        insights.append(
            {
                "text": (
                    "Data belum cukup untuk membandingkan tren karena belum ada "
                    "pengeluaran tersimpan pada periode sebelumnya."
                ),
                "basis": "deterministic",
            }
        )

    facts = "\n".join(str(item["text"]) for item in insights[:5])
    _tambah_narasi_ai(
        ai_client=ai_client,
        facts=facts,
        period_label=str(period_info["label"]),
        items=insights,
    )

    return {
        "status": "ok",
        "period": period_info,
        "previous_period": prev_period_info,
        "is_comparable": sebanding,
        "comparison_note": catatan_banding,
        "currency": currency,
        "total_expense_minor": int(total_now),
        "previous_total_expense_minor": int(total_prev) if ada_pembanding else None,
        "largest_category": largest,
        "by_category": by_category,
        "insights": {
            "available": bool(insights),
            "items": insights,
            "reason": None,
        },
        "calculated_by": "app",
        "generated_at": datetime.now(UTC),
    }


# ---------------------------------------------------------------------------
# 2. Deteksi Transaksi Tidak Wajar (Anomali)
# ---------------------------------------------------------------------------


def build_anomalies(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    nama_periode: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    ai_client: AIClient | None = None,
) -> dict[str, object]:
    """Deteksi pengeluaran yang menyimpang jauh dari kebiasaan pengguna sendiri."""
    periode = _periode_dari_permintaan(
        nama_periode=nama_periode,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
        hari_ini=hari_ini,
    )
    period_info = {
        "from_date": periode.start,
        "to_date": periode.end,
        "label": _label_periode(periode),
    }

    semua_pengeluaran = _ambil_pengeluaran(session, user_id=user_id, periode=None)
    tx_periode = [tx for tx in semua_pengeluaran if periode.contains(tx.occurred_at.date())]

    if len(semua_pengeluaran) < MIN_OVERALL_SAMPLES or not tx_periode:
        return {
            "status": "insufficient_data",
            "period": period_info,
            "currency": currency,
            "items": [],
            "message": (
                "Data belum cukup untuk menilai kebiasaan pengeluaran Anda. "
                f"Minimal diperlukan {MIN_OVERALL_SAMPLES} transaksi pengeluaran tersimpan."
            ),
            "insights": {
                "available": False,
                "items": [],
                "reason": "Riwayat pengeluaran belum cukup untuk menjadi pembanding.",
            },
            "calculated_by": "app",
            "generated_at": datetime.now(UTC),
        }

    # Kelompokkan berdasarkan kategori dari seluruh riwayat pengguna.
    per_kategori: dict[str | None, list[Transaction]] = {}
    for tx in semua_pengeluaran:
        per_kategori.setdefault(tx.category_id, []).append(tx)

    anomalies: list[dict[str, object]] = []
    for tx in tx_periode:
        kategori_nama = tx.category.name if tx.category is not None else "Tanpa kategori"
        kandidat_kategori = [
            other for other in per_kategori.get(tx.category_id, []) if other.id != tx.id
        ]

        if len(kandidat_kategori) >= MIN_CATEGORY_SAMPLES:
            pembanding_nilai = [
                calculator.from_minor_units(item.amount_minor) for item in kandidat_kategori
            ]
            ambang_kali = CATEGORY_ANOMALY_MULTIPLIER
            lingkup = f"kategori {kategori_nama}"
        else:
            lainnya = [other for other in semua_pengeluaran if other.id != tx.id]
            pembanding_nilai = [calculator.from_minor_units(item.amount_minor) for item in lainnya]
            ambang_kali = OVERALL_ANOMALY_MULTIPLIER
            lingkup = "kebiasaan pengeluaran Anda secara umum"

        rata_rata = calculator.average(pembanding_nilai)
        if rata_rata is None or rata_rata <= 0:
            continue

        nilai_tx = calculator.from_minor_units(tx.amount_minor)
        if nilai_tx >= rata_rata * ambang_kali and (nilai_tx - rata_rata) >= Decimal(
            MIN_ANOMALY_DIFF_MINOR
        ):
            rasio = (nilai_tx / rata_rata).quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN)
            explanation = (
                f"Biasanya {_format_rupiah(rata_rata, currency)} pada {lingkup}, "
                f"kali ini {_format_rupiah(tx.amount_minor, currency)} ({rasio}x lebih tinggi). "
                "Tidak masalah jika memang kebutuhan khusus."
            )
            anomalies.append(
                {
                    "transaction_id": tx.id,
                    "occurred_at": tx.occurred_at,
                    "amount_minor": tx.amount_minor,
                    "currency": tx.currency,
                    "category_id": tx.category_id,
                    "category_name": kategori_nama,
                    "description": tx.description,
                    "baseline_average_minor": calculator.to_minor_units(rata_rata),
                    "ratio_to_baseline": float(rasio),
                    "explanation": explanation,
                    "basis": "deterministic",
                }
            )

    anomalies.sort(
        key=lambda item: (
            float(item["ratio_to_baseline"])
            if isinstance(item["ratio_to_baseline"], (int, float))
            else 0.0
        ),
        reverse=True,
    )

    insights: list[dict[str, object]] = []
    if anomalies:
        insights.append(
            {
                "text": (
                    f"Ditemukan {len(anomalies)} transaksi yang jauh lebih besar "
                    "dari kebiasaan Anda sendiri pada periode ini."
                ),
                "basis": "deterministic",
            }
        )
    else:
        insights.append(
            {
                "text": (
                    "Tidak ada transaksi yang menyimpang jauh dari kebiasaan Anda pada periode ini."
                ),
                "basis": "deterministic",
            }
        )

    facts = "\n".join(str(item["explanation"]) for item in anomalies[:3]) or str(
        insights[0]["text"]
    )
    _tambah_narasi_ai(
        ai_client=ai_client,
        facts=facts,
        period_label=str(period_info["label"]),
        items=insights,
    )

    return {
        "status": "ok",
        "period": period_info,
        "currency": currency,
        "items": anomalies,
        "message": None,
        "insights": {
            "available": True,
            "items": insights,
            "reason": None,
        },
        "calculated_by": "app",
        "generated_at": datetime.now(UTC),
    }


# ---------------------------------------------------------------------------
# 3. Peluang Penghematan (tidak menghakimi)
# ---------------------------------------------------------------------------


def build_savings(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    nama_periode: str | None = None,
    tanggal_dari: date | None = None,
    tanggal_sampai: date | None = None,
    ai_client: AIClient | None = None,
) -> dict[str, object]:
    """Susun peluang penghematan secara hati-hati dan tidak menghakimi."""
    spending = build_spending_analysis(
        session,
        user_id=user_id,
        currency=currency,
        hari_ini=hari_ini,
        nama_periode=nama_periode,
        tanggal_dari=tanggal_dari,
        tanggal_sampai=tanggal_sampai,
    )

    if spending["status"] == "insufficient_data":
        return {
            "status": "insufficient_data",
            "period": spending["period"],
            "currency": currency,
            "items": [],
            "message": "Data belum cukup untuk menyarankan peluang penghematan.",
            "insights": {
                "available": False,
                "items": [],
                "reason": "Belum ada pengeluaran tersimpan pada periode ini.",
            },
            "calculated_by": "app",
            "generated_at": datetime.now(UTC),
        }

    by_category = spending["by_category"]
    assert isinstance(by_category, list)

    opportunities: list[dict[str, object]] = []
    for cat in by_category:
        nama = str(cat["name"])
        amount = int(cat["amount_minor"])
        count = int(cat["transaction_count"])
        share = cat["share_percent"]
        change = cat["change_percent"]
        cat_id = cat["category_id"]

        if (
            spending["is_comparable"]
            and isinstance(change, float)
            and Decimal(str(change)) >= GROWTH_SAVING_THRESHOLD_PERCENT
        ):
            opportunities.append(
                {
                    "category_id": cat_id,
                    "category_name": nama,
                    "amount_minor": amount,
                    "reason": (
                        f"Pengeluaran {nama} naik {_format_persen(Decimal(str(change)))} "
                        "dibanding periode sebelumnya."
                    ),
                    "suggestion": (
                        f"Jika memungkinkan, coba tinjau transaksi utama pada {nama} "
                        "untuk melihat bagian yang masih nyaman disesuaikan."
                    ),
                    "basis": "deterministic",
                }
            )
            continue

        if isinstance(share, float) and Decimal(str(share)) >= LARGE_SHARE_THRESHOLD_PERCENT:
            opportunities.append(
                {
                    "category_id": cat_id,
                    "category_name": nama,
                    "amount_minor": amount,
                    "reason": (
                        f"Kategori {nama} menyumbang {_format_persen(Decimal(str(share)))} "
                        f"({_format_rupiah(amount, currency)}) dari total pengeluaran Anda."
                    ),
                    "suggestion": (
                        f"Menyisihkan sedikit target bulanan untuk {nama} biasanya memberi "
                        "dampak terbesar tanpa harus mengubah banyak kebiasaan lain."
                    ),
                    "basis": "deterministic",
                }
            )
            continue

        if count >= FREQUENT_SMALL_MIN_COUNT:
            opportunities.append(
                {
                    "category_id": cat_id,
                    "category_name": nama,
                    "amount_minor": amount,
                    "reason": (
                        f"Ada {count} transaksi {nama} dalam periode ini "
                        f"dengan total {_format_rupiah(amount, currency)}."
                    ),
                    "suggestion": (
                        f"Pengeluaran rutin kecil pada {nama} sering terasa ringan per transaksi, "
                        "jadi Anda bisa mempertimbangkan batas mingguan sederhana bila cocok."
                    ),
                    "basis": "deterministic",
                }
            )

    insights: list[dict[str, object]] = []
    if opportunities:
        insights.append(
            {
                "text": (
                    f"Ada {len(opportunities)} area yang bisa dipertimbangkan untuk "
                    "diperiksa kembali sesuai prioritas Anda."
                ),
                "basis": "deterministic",
            }
        )
    else:
        insights.append(
            {
                "text": (
                    "Pola pengeluaran periode ini terlihat cukup seimbang. "
                    "Tidak ada kategori yang melonjak tajam dibanding periode sebelumnya."
                ),
                "basis": "deterministic",
            }
        )

    period_info = spending["period"]
    assert isinstance(period_info, dict)
    facts = "\n".join(str(item["reason"]) for item in opportunities[:4]) or str(insights[0]["text"])
    _tambah_narasi_ai(
        ai_client=ai_client,
        facts=facts,
        period_label=str(period_info["label"]),
        items=insights,
    )

    return {
        "status": "ok",
        "period": period_info,
        "currency": currency,
        "items": opportunities,
        "message": None,
        "insights": {
            "available": True,
            "items": insights,
            "reason": None,
        },
        "calculated_by": "app",
        "generated_at": datetime.now(UTC),
    }


__all__ = [
    "AnalysisError",
    "build_anomalies",
    "build_savings",
    "build_spending_analysis",
]
