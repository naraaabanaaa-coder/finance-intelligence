"""Deteksi pola transaksi berulang secara deterministik (Tahap 16).

Aturan wajib:
- Pola dideteksi oleh kode (bukan AI) dari transaksi berstatus ``saved``.
- Pola baru selalu disimpan dengan ``is_confirmed = False`` dan **tidak boleh**
  dipakai dalam prediksi sebelum pengguna mengonfirmasinya.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal

from sqlalchemy.orm import Session

from app.models import Frequency, RecurringRule, Transaction
from app.repositories import recurring_repository, transaction_repository
from app.services import calculator

# Toleransi kesamaan nominal agar gaji/tagihan yang selisih tipis tetap terdeteksi.
AMOUNT_TOLERANCE_RATIO = Decimal("0.10")
MIN_OCCURRENCES = 2


def _normalize_label(tx: Transaction) -> str:
    """Kunci pengelompokan teks (deskripsi atau toko) untuk mencari pola."""
    raw = (tx.description or tx.merchant or "").strip().lower()
    return " ".join(raw.split())


def _is_amount_similar(a: int, b: int) -> bool:
    if a <= 0 or b <= 0:
        return False
    ref = max(a, b)
    diff = abs(a - b)
    return Decimal(diff) / Decimal(ref) <= AMOUNT_TOLERANCE_RATIO


def _infer_frequency(gaps: list[int]) -> str | None:
    """Tentukan frekuensi dari jarak antar transaksi (dalam hari)."""
    if not gaps:
        return None
    avg_gap = sum(gaps) / len(gaps)
    if 6 <= avg_gap <= 8:
        return Frequency.WEEKLY
    if 26 <= avg_gap <= 35:
        return Frequency.MONTHLY
    if 350 <= avg_gap <= 380:
        return Frequency.YEARLY
    return None


def _rule_matches_group(
    rule: RecurringRule,
    *,
    tipe: str,
    avg_amount: int,
    frequency: str,
    label: str,
) -> bool:
    if rule.type != tipe or rule.frequency != frequency:
        return False
    if not _is_amount_similar(rule.amount_minor, avg_amount):
        return False
    rule_label = (rule.description or "").strip().lower()
    if rule_label and label:
        return rule_label == label
    return True


def detect_and_sync_recurring_rules(
    session: Session,
    *,
    user_id: str,
    currency: str = "IDR",
) -> list[RecurringRule]:
    """Deteksi pola berulang dari transaksi ``saved`` dan simpan usulan baru.

    Aturan yang sudah ada (terutama yang sudah dikonfirmasi) tidak ditimpa
    status ``is_confirmed``-nya.
    """
    saved = transaction_repository.list_saved_transactions(session, user_id=user_id)
    existing = recurring_repository.list_recurring_rules(session, user_id=user_id)

    # Kelompokkan berdasarkan (tipe, kategori, label yang dinormalisasi).
    groups: dict[tuple[str, str | None, str], list[Transaction]] = defaultdict(list)
    for tx in saved:
        label = _normalize_label(tx)
        groups[(tx.type, tx.category_id, label)].append(tx)

    for (tipe, category_id, label), txs in groups.items():
        if len(txs) < MIN_OCCURRENCES:
            continue
        # Jika tidak ada label deskripsi maupun kategori, terlalu berisiko ditebak.
        if not label and category_id is None:
            continue

        txs_sorted = sorted(txs, key=lambda item: item.occurred_at)
        # Ambil subkelompok dengan nominal yang mirip.
        clusters: list[list[Transaction]] = []
        for tx in txs_sorted:
            placed = False
            for cluster in clusters:
                if _is_amount_similar(cluster[0].amount_minor, tx.amount_minor):
                    cluster.append(tx)
                    placed = True
                    break
            if not placed:
                clusters.append([tx])

        for cluster in clusters:
            if len(cluster) < MIN_OCCURRENCES:
                continue

            unique_dates: list[date] = sorted({item.occurred_at.date() for item in cluster})
            if len(unique_dates) < MIN_OCCURRENCES:
                continue

            gaps = [
                (unique_dates[i] - unique_dates[i - 1]).days for i in range(1, len(unique_dates))
            ]
            frequency = _infer_frequency(gaps)
            if frequency is None:
                continue

            avg_dec = calculator.average(
                [calculator.from_minor_units(t.amount_minor) for t in cluster]
            )
            if avg_dec is None or avg_dec <= 0:
                continue
            avg_minor = int(avg_dec.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))

            latest = cluster[-1]
            display_desc = (
                latest.description
                or latest.merchant
                or (latest.category.name if latest.category is not None else "Transaksi berulang")
            )

            matched = next(
                (
                    r
                    for r in existing
                    if _rule_matches_group(
                        r,
                        tipe=tipe,
                        avg_amount=avg_minor,
                        frequency=frequency,
                        label=label,
                    )
                ),
                None,
            )
            if matched is not None:
                if matched.last_seen_at is None or unique_dates[-1] > matched.last_seen_at:
                    recurring_repository.update_recurring_rule(
                        session, matched, data={"last_seen_at": unique_dates[-1]}
                    )
                continue

            created = recurring_repository.create_recurring_rule(
                session,
                data={
                    "user_id": user_id,
                    "account_id": latest.account_id,
                    "category_id": category_id,
                    "type": tipe,
                    "amount_minor": avg_minor,
                    "currency": currency,
                    "description": display_desc,
                    "frequency": frequency,
                    "interval": 1,
                    "day_of_month": (
                        unique_dates[-1].day if frequency == Frequency.MONTHLY else None
                    ),
                    "start_date": unique_dates[0],
                    "end_date": None,
                    "last_seen_at": unique_dates[-1],
                    "is_confirmed": False,  # Wajib dikonfirmasi pengguna!
                },
            )
            existing.append(created)

    session.commit()
    return recurring_repository.list_recurring_rules(session, user_id=user_id)


__all__ = ["detect_and_sync_recurring_rules"]
