"""Aturan bisnis untuk prediksi arus kas (Tahap 16).

Aturan yang tidak bisa ditawar:

- Data di bawah ambang minimal 2 bulan -> jawab ``insufficient_data`` tanpa
  satu pun angka prediksi dan tanpa menyimpan baris ke tabel ``forecasts``.
- Hanya ``recurring_rules`` berstatus ``is_confirmed = True`` yang dipakai
  untuk proyeksi.
- Seluruh perhitungan memakai ``Decimal`` (bukan ``float``).
- Tiga skenario selalu berurutan: ``pesimis < wajar < optimis``.
- Daftar ``assumptions`` wajib ada setiap kali ``status == "ok"``.
- AI hanya menulis narasi dari hasil angka yang sudah dihitung kode.
"""

from __future__ import annotations

import calendar
import json
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal

from sqlalchemy.orm import Session

from app.ai.base import AIClient
from app.ai.errors import AIError
from app.core.errors import ErrorCode
from app.models import Frequency, RecurringRule, Transaction
from app.repositories import (
    account_repository,
    forecast_repository,
    recurring_repository,
    transaction_repository,
)
from app.services import account_service, calculator
from app.services.analysis_service import _format_rupiah

MIN_DATA_DAYS = 60
MIN_DATA_MONTHS = 2
SUPPORTED_HORIZONS = {"30d": 30, "60d": 60, "90d": 90}
FORECAST_METHOD = "recurring_plus_average"

# Rentang variasi konservatif untuk skenario pesimis dan optimis.
PESSIMISTIC_EXPENSE_FACTOR = Decimal("1.15")
OPTIMISTIC_EXPENSE_FACTOR = Decimal("0.85")
PESSIMISTIC_INCOME_FACTOR = Decimal("0.90")
OPTIMISTIC_INCOME_FACTOR = Decimal("1.10")
MIN_SCENARIO_SPREAD_MINOR = 1


class ForecastError(Exception):
    """Kegagalan aturan bisnis prediksi dengan pesan bahasa Indonesia."""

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


def _to_minor(val: Decimal) -> int:
    return int(val.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def _total_saldo(session: Session, *, user_id: str) -> int:
    akun_list = account_repository.list_accounts(
        session, user_id=user_id, include_archived=True, limit=500
    )
    total = 0
    for akun in akun_list:
        total += account_service.calculate_balance(session, account=akun)
    return total


def _rule_occurrences_in_range(rule: RecurringRule, start: date, end: date) -> int:
    """Hitung berapa kali aturan berulang terjadi dalam ``[start, end]``."""
    effective_start = max(start, rule.start_date)
    effective_end = min(end, rule.end_date) if rule.end_date is not None else end
    if effective_start > effective_end:
        return 0

    interval = max(1, rule.interval)
    count = 0

    if rule.frequency == Frequency.DAILY:
        cursor = rule.start_date
        step = timedelta(days=interval)
        while cursor <= effective_end:
            if cursor >= effective_start:
                count += 1
            cursor += step
        return count

    if rule.frequency == Frequency.WEEKLY:
        cursor = rule.start_date
        step = timedelta(days=7 * interval)
        while cursor <= effective_end:
            if cursor >= effective_start:
                count += 1
            cursor += step
        return count

    if rule.frequency == Frequency.MONTHLY:
        target_day = rule.day_of_month or rule.start_date.day
        year, month = rule.start_date.year, rule.start_date.month
        while True:
            max_day = calendar.monthrange(year, month)[1]
            occ = date(year, month, min(target_day, max_day))
            if occ > effective_end:
                break
            if occ >= effective_start and occ >= rule.start_date:
                count += 1
            total_months = (year * 12 + (month - 1)) + interval
            year, month = divmod(total_months, 12)
            month += 1
        return count

    if rule.frequency == Frequency.YEARLY:
        target_month = rule.start_date.month
        target_day = rule.start_date.day
        year = rule.start_date.year
        while True:
            max_day = calendar.monthrange(year, target_month)[1]
            occ = date(year, target_month, min(target_day, max_day))
            if occ > effective_end:
                break
            if occ >= effective_start and occ >= rule.start_date:
                count += 1
            year += interval
        return count

    return 0


def _matches_recurring(tx: Transaction, rule: RecurringRule) -> bool:
    """Heuristik sederhana untuk tidak menghitung ganda transaksi yang sudah masuk aturan."""
    if tx.type != rule.type:
        return False
    rule_desc = (rule.description or "").strip().lower()
    tx_desc = (tx.description or tx.merchant or "").strip().lower()
    if rule_desc and tx_desc and rule_desc == tx_desc:
        return True
    if rule.category_id and tx.category_id == rule.category_id:
        ref = max(rule.amount_minor, tx.amount_minor)
        if ref > 0 and Decimal(abs(rule.amount_minor - tx.amount_minor)) / Decimal(ref) <= Decimal(
            "0.10"
        ):
            return True
    return False


def confirm_recurring_rule(session: Session, *, user_id: str, rule_id: str) -> RecurringRule:
    """Konfirmasi pola berulang milik pengguna agar boleh dipakai untuk prediksi."""
    rule = recurring_repository.get_recurring_rule(session, user_id=user_id, rule_id=rule_id)
    if rule is None:
        raise ForecastError(
            "Pola transaksi berulang tidak ditemukan.",
            code=ErrorCode.NOT_FOUND,
            status_code=404,
        )
    updated = recurring_repository.update_recurring_rule(session, rule, data={"is_confirmed": True})
    session.commit()
    return updated


def build_cashflow_forecast(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
    hari_ini: date,
    horizon: str = "30d",
    ai_client: AIClient | None = None,
) -> dict[str, object]:
    """Hitung prediksi arus kas deterministik untuk horizon tertentu."""
    horizon_key = horizon.strip().lower()
    if horizon_key not in SUPPORTED_HORIZONS:
        raise ForecastError("Horizon prediksi tidak dikenal. Pilihan yang tersedia: 30d, 60d, 90d.")
    days = SUPPORTED_HORIZONS[horizon_key]

    saved = transaction_repository.list_saved_transactions(session, user_id=user_id)
    if not saved:
        return {
            "status": "insufficient_data",
            "message": (
                "Data belum cukup untuk membuat prediksi. Prediksi memerlukan "
                f"minimal {MIN_DATA_MONTHS} bulan data transaksi tersimpan."
            ),
            "data_months_available": 0.0,
            "data_months_required": MIN_DATA_MONTHS,
            "estimated_ready_date": hari_ini + timedelta(days=MIN_DATA_DAYS),
        }

    earliest = min(tx.occurred_at.date() for tx in saved)
    span_days = max(1, (hari_ini - earliest).days + 1)
    distinct_months = {(tx.occurred_at.year, tx.occurred_at.month) for tx in saved}
    months_available_dec = (Decimal(span_days) / Decimal(30)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_EVEN
    )

    if span_days < MIN_DATA_DAYS or len(distinct_months) < MIN_DATA_MONTHS:
        remaining_days = max(0, MIN_DATA_DAYS - span_days)
        ready_date = hari_ini + timedelta(days=remaining_days)
        return {
            "status": "insufficient_data",
            "message": (
                "Data belum cukup untuk membuat prediksi. Prediksi memerlukan "
                f"minimal {MIN_DATA_MONTHS} bulan data transaksi. Saat ini Anda baru "
                f"memiliki sekitar {str(months_available_dec).replace('.', ',')} bulan data."
            ),
            "data_months_available": float(months_available_dec),
            "data_months_required": MIN_DATA_MONTHS,
            "estimated_ready_date": ready_date,
        }

    horizon_start = hari_ini + timedelta(days=1)
    horizon_end = hari_ini + timedelta(days=days)
    current_balance = _total_saldo(session, user_id=user_id)

    # HANYA gunakan aturan berulang yang sudah dikonfirmasi pengguna.
    confirmed_rules = recurring_repository.list_recurring_rules(
        session, user_id=user_id, confirmed_only=True
    )

    recurring_income = Decimal(0)
    recurring_expense = Decimal(0)
    assumptions: list[str] = []

    for rule in confirmed_rules:
        occ = _rule_occurrences_in_range(rule, horizon_start, horizon_end)
        if occ <= 0:
            continue
        subtotal = calculator.from_minor_units(rule.amount_minor) * Decimal(occ)
        label = rule.description or (
            "Pemasukan berulang" if rule.type == "income" else "Pengeluaran berulang"
        )
        if rule.type == calculator.TIPE_PEMASUKAN:
            recurring_income += subtotal
        else:
            recurring_expense += subtotal
        freq_id = {
            Frequency.DAILY: "harian",
            Frequency.WEEKLY: "mingguan",
            Frequency.MONTHLY: "bulanan",
            Frequency.YEARLY: "tahunan",
        }.get(rule.frequency, rule.frequency)
        assumptions.append(
            f"{label} ({freq_id}) diperkirakan {_format_rupiah(rule.amount_minor, currency)} "
            f"x {occ} kali dalam {days} hari ke depan."
        )

    # Hitung rata-rata harian transaksi non-berulang dari data historis nyata.
    non_recurring_expenses = [
        calculator.from_minor_units(tx.amount_minor)
        for tx in saved
        if tx.type == calculator.TIPE_PENGELUARAN
        and not any(_matches_recurring(tx, rule) for rule in confirmed_rules)
    ]
    non_recurring_incomes = [
        calculator.from_minor_units(tx.amount_minor)
        for tx in saved
        if tx.type == calculator.TIPE_PEMASUKAN
        and not any(_matches_recurring(tx, rule) for rule in confirmed_rules)
    ]

    span_dec = Decimal(span_days)
    avg_daily_expense = calculator.sum_amounts(non_recurring_expenses) / span_dec
    avg_daily_income = calculator.sum_amounts(non_recurring_incomes) / span_dec

    days_dec = Decimal(days)
    variable_expense_expected = avg_daily_expense * days_dec
    variable_income_expected = avg_daily_income * days_dec

    expected_net = (recurring_income + variable_income_expected) - (
        recurring_expense + variable_expense_expected
    )
    pessimistic_net = (
        recurring_income * PESSIMISTIC_INCOME_FACTOR
        + variable_income_expected * PESSIMISTIC_INCOME_FACTOR
    ) - (recurring_expense + variable_expense_expected * PESSIMISTIC_EXPENSE_FACTOR)
    optimistic_net = (
        recurring_income * OPTIMISTIC_INCOME_FACTOR
        + variable_income_expected * OPTIMISTIC_INCOME_FACTOR
    ) - (recurring_expense + variable_expense_expected * OPTIMISTIC_EXPENSE_FACTOR)

    expected_minor = _to_minor(expected_net)
    low_minor = _to_minor(pessimistic_net)
    high_minor = _to_minor(optimistic_net)

    # Pastikan urutan ketat pesimis < wajar < optimis.
    if low_minor >= expected_minor:
        spread = max(MIN_SCENARIO_SPREAD_MINOR, abs(expected_minor) // 10 or 1000)
        low_minor = expected_minor - spread
    if high_minor <= expected_minor:
        spread = max(MIN_SCENARIO_SPREAD_MINOR, abs(expected_minor) // 10 or 1000)
        high_minor = expected_minor + spread

    assumptions.append(
        f"Pengeluaran harian rata-rata (di luar pola berulang terkonfirmasi) "
        f"{_format_rupiah(avg_daily_expense, currency)} dihitung dari {span_days} hari terakhir."
    )
    if avg_daily_income > 0:
        assumptions.append(
            f"Pemasukan tidak rutin rata-rata "
            f"{_format_rupiah(avg_daily_income, currency)} per hari."
        )
    assumptions.append(
        "Belum termasuk transaksi tak terduga seperti biaya kesehatan atau perbaikan darurat."
    )

    warnings: list[str] = []
    if low_minor < 0:
        warnings.append(
            "Peringatan defisit: pada skenario pesimis, arus kas diperkirakan negatif "
            f"({_format_rupiah(low_minor, currency)}) dalam {days} hari ke depan."
        )
    if current_balance + low_minor < 0:
        warnings.append(
            "Peringatan saldo: pada skenario pesimis, saldo akhir diperkirakan berada di bawah nol."
        )

    data_months_used = max(MIN_DATA_MONTHS, span_days // 30)
    saved_forecast = forecast_repository.create_forecast(
        session,
        data={
            "user_id": user_id,
            "horizon_start": horizon_start,
            "horizon_end": horizon_end,
            "method": FORECAST_METHOD,
            "assumptions": json.dumps(assumptions, ensure_ascii=False),
            "data_months_used": data_months_used,
            "predicted_net_low_minor": low_minor,
            "predicted_net_minor": expected_minor,
            "predicted_net_high_minor": high_minor,
            "currency": currency,
            "actual_net_minor": None,
        },
    )
    session.commit()

    narrative: dict[str, object] = {
        "available": False,
        "reason": "Narasi AI belum diaktifkan; angka di atas dihitung deterministik oleh aplikasi.",
    }
    if ai_client is not None and ai_client.is_enabled():
        facts = (
            f"Saldo saat ini: {_format_rupiah(current_balance, currency)}. "
            f"Perkiraan arus kas bersih {days} hari: "
            f"pesimis {_format_rupiah(low_minor, currency)}, "
            f"wajar {_format_rupiah(expected_minor, currency)}, "
            f"optimis {_format_rupiah(high_minor, currency)}."
        )
        try:
            text = ai_client.summarize(
                facts=facts,
                period_label=f"{days} hari ke depan ({horizon_start} s.d. {horizon_end})",
            )
            narrative = {
                "available": True,
                "text": text,
                "generated_by": "ai",
                "disclaimer": (
                    "Ringkasan ini dibuat AI dari angka prediksi yang sudah dihitung aplikasi."
                ),
            }
        except AIError:
            narrative = {
                "available": False,
                "reason": (
                    "Ringkasan AI sedang tidak tersedia. Angka prediksi tetap "
                    "akurat dari perhitungan aplikasi."
                ),
            }

    return {
        "status": "ok",
        "forecast_id": saved_forecast.id,
        "horizon": {
            "from_date": horizon_start,
            "to_date": horizon_end,
            "days": days,
        },
        "currency": currency,
        "current_balance_minor": current_balance,
        "data_months_used": data_months_used,
        "scenarios": {
            "pessimistic": {
                "net_minor": low_minor,
                "end_balance_minor": current_balance + low_minor,
            },
            "expected": {
                "net_minor": expected_minor,
                "end_balance_minor": current_balance + expected_minor,
            },
            "optimistic": {
                "net_minor": high_minor,
                "end_balance_minor": current_balance + high_minor,
            },
        },
        "assumptions": assumptions,
        "warnings": warnings,
        "narrative": narrative,
        "calculated_by": "app",
        "method": FORECAST_METHOD,
    }


def list_forecast_history(
    session: Session,
    *,
    user_id: str,
    hari_ini: date,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, object]]:
    """Ambil riwayat prediksi dan lengkapi realisasi bila periode sudah selesai."""
    records = forecast_repository.list_forecasts(
        session, user_id=user_id, limit=limit, offset=offset
    )
    items: list[dict[str, object]] = []
    updated_any = False

    for rec in records:
        actual = rec.actual_net_minor
        if actual is None and rec.horizon_end <= hari_ini:
            txs = transaction_repository.list_saved_transactions(
                session,
                user_id=user_id,
                tanggal_dari=rec.horizon_start,
                tanggal_sampai=rec.horizon_end,
            )
            rows = [
                calculator.AmountRow(
                    type=tx.type,
                    amount_minor=tx.amount_minor,
                    occurred_at=tx.occurred_at.date(),
                    category_id=tx.category_id,
                )
                for tx in txs
            ]
            actual = _to_minor(calculator.net_amount(rows))
            forecast_repository.update_forecast_actual(session, rec, actual_net_minor=actual)
            updated_any = True

        try:
            assumptions = json.loads(rec.assumptions)
            if not isinstance(assumptions, list):
                assumptions = [str(assumptions)]
        except ValueError:
            assumptions = [rec.assumptions]

        error_minor = (actual - rec.predicted_net_minor) if actual is not None else None
        within_range = (
            (rec.predicted_net_low_minor <= actual <= rec.predicted_net_high_minor)
            if actual is not None
            else None
        )

        items.append(
            {
                "id": rec.id,
                "horizon_start": rec.horizon_start,
                "horizon_end": rec.horizon_end,
                "method": rec.method,
                "assumptions": [str(a) for a in assumptions],
                "data_months_used": rec.data_months_used,
                "predicted_net_low_minor": rec.predicted_net_low_minor,
                "predicted_net_minor": rec.predicted_net_minor,
                "predicted_net_high_minor": rec.predicted_net_high_minor,
                "currency": rec.currency,
                "actual_net_minor": actual,
                "error_minor": error_minor,
                "within_range": within_range,
                "created_at": rec.created_at,
            }
        )

    if updated_any:
        session.commit()

    return items


__all__ = [
    "ForecastError",
    "build_cashflow_forecast",
    "confirm_recurring_rule",
    "list_forecast_history",
]
