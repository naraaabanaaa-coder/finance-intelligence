"""Tes skema database.

Yang diuji di sini adalah **bentuk dan batasan** database: kolom ada, tipe
benar, kunci asing bekerja, dan aturan penting (uang sebagai bilangan bulat)
benar-benar ditegakkan. Perilaku aplikasinya diuji di tahap berikutnya.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import BigInteger, Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Account,
    AuditLog,
    Base,
    Category,
    Clarification,
    Forecast,
    RecurringRule,
    Transaction,
    TransactionStatus,
    User,
)

EXPECTED_TABLES = {
    "users",
    "accounts",
    "categories",
    "transactions",
    "clarifications",
    "recurring_rules",
    "forecasts",
    "audit_log",
    # Ditambahkan pada Tahap 4: daftar refresh token yang bisa dicabut.
    "refresh_tokens",
    # Perencanaan bulanan & realisasi terpisah.
    "monthly_plans",
    "monthly_plan_items",
    "monthly_plan_realizations",
}


def _make_user(session: Session, email: str = "budi@contoh.com") -> User:
    """Buat satu pengguna untuk dipakai di tes."""
    user = User(email=email, password_hash="hash-argon2-contoh")
    session.add(user)
    session.flush()
    return user


# ---------------------------------------------------------------------------
# Bentuk skema
# ---------------------------------------------------------------------------


def test_seluruh_tabel_terbentuk(engine: Engine) -> None:
    """Delapan tabel dari rancangan benar-benar ada."""
    tables = set(inspect(engine).get_table_names())

    assert EXPECTED_TABLES.issubset(tables)


def test_kolom_uang_bertipe_bilangan_bulat(engine: Engine) -> None:
    """Setiap kolom jumlah uang bertipe BigInteger, BUKAN pecahan.

    Ini penegakan prinsip: uang tidak boleh disimpan sebagai bilangan pecahan
    mengambang, karena bisa menghasilkan galat pembulatan.
    """
    kolom_uang = {
        "accounts": ["opening_balance_minor"],
        "transactions": ["amount_minor"],
        "recurring_rules": ["amount_minor"],
        "forecasts": [
            "predicted_net_low_minor",
            "predicted_net_minor",
            "predicted_net_high_minor",
            "actual_net_minor",
        ],
    }

    inspector = inspect(engine)
    for tabel, nama_kolom in kolom_uang.items():
        kolom = {c["name"]: c for c in inspector.get_columns(tabel)}
        for nama in nama_kolom:
            assert nama in kolom, f"{tabel}.{nama} tidak ada"
            tipe = kolom[nama]["type"]
            assert isinstance(tipe, BigInteger), f"{tabel}.{nama} bertipe {tipe}, bukan BigInteger"


def test_accounts_tidak_punya_kolom_saldo(engine: Engine) -> None:
    """Tabel accounts TIDAK menyimpan saldo.

    Saldo selalu dihitung dari saldo awal + transaksi tersimpan. Kalau saldo
    disimpan, ada risiko tidak sinkron saat transaksi dihapus.
    """
    nama_kolom = {c["name"] for c in inspect(engine).get_columns("accounts")}

    assert "balance_minor" not in nama_kolom
    assert "balance" not in nama_kolom
    # Yang ada hanyalah saldo AWAL, bukan saldo berjalan.
    assert "opening_balance_minor" in nama_kolom


def test_indeks_penting_ada(engine: Engine) -> None:
    """Indeks untuk pencarian yang sering dipakai benar-benar dibuat."""
    inspector = inspect(engine)
    indeks_transactions = {i["name"] for i in inspector.get_indexes("transactions")}

    assert "ix_transactions_user_id_occurred_at" in indeks_transactions
    assert "ix_transactions_user_id_status" in indeks_transactions
    assert "ix_transactions_duplicate_lookup" in indeks_transactions


# ---------------------------------------------------------------------------
# Kunci asing benar-benar ditegakkan
# ---------------------------------------------------------------------------


def test_kunci_asing_ditegakkan(engine: Engine) -> None:
    """Kunci asing ditegakkan oleh database, bukan hanya oleh kode.

    SQLite mematikan penegakan kunci asing secara bawaan. Tes ini membuktikan
    PRAGMA foreign_keys=ON benar-benar dipasang di sambungan kita.
    """
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_transaksi_tidak_bisa_menunjuk_pengguna_yang_tidak_ada(session: Session) -> None:
    """Transaksi dengan user_id palsu ditolak oleh database."""
    session.add(
        Transaction(
            user_id="u_tidak_ada",
            account_id="a_tidak_ada",
            type="expense",
            amount_minor=5000,
            occurred_at=datetime.now(UTC),
            occurred_at_utc=datetime.now(UTC),
            timezone="Asia/Jakarta",
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


# ---------------------------------------------------------------------------
# Aturan yang tidak bisa ditawar
# ---------------------------------------------------------------------------


def test_nama_akun_unik_per_pengguna(session: Session) -> None:
    """Satu pengguna tidak boleh punya dua akun bernama sama."""
    user = _make_user(session)
    session.add(Account(user_id=user.id, name="Dompet"))
    session.flush()

    session.add(Account(user_id=user.id, name="Dompet"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_pengguna_berbeda_boleh_punya_nama_akun_sama(session: Session) -> None:
    """Dua pengguna berbeda boleh sama-sama punya akun bernama "Dompet"."""
    budi = _make_user(session, "budi@contoh.com")
    sari = _make_user(session, "sari@contoh.com")

    session.add(Account(user_id=budi.id, name="Dompet"))
    session.add(Account(user_id=sari.id, name="Dompet"))
    session.flush()  # tidak boleh error

    assert session.query(Account).count() == 2


def test_email_pengguna_unik(session: Session) -> None:
    """Dua pengguna tidak boleh memakai email yang sama."""
    _make_user(session, "sama@contoh.com")
    session.flush()

    session.add(User(email="sama@contoh.com", password_hash="hash-lain"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_nama_kategori_unik_per_jenis(session: Session) -> None:
    """Nama kategori unik per pengguna per jenis.

    "Makanan" untuk pengeluaran dan "Makanan" untuk pemasukan tetap boleh
    berdampingan, karena keduanya jenis yang berbeda.
    """
    user = _make_user(session)
    session.add(Category(user_id=user.id, name="Makanan", kind="expense"))
    session.flush()

    # Jenis berbeda: boleh.
    session.add(Category(user_id=user.id, name="Makanan", kind="income"))
    session.flush()

    # Jenis sama: ditolak.
    session.add(Category(user_id=user.id, name="Makanan", kind="expense"))
    with pytest.raises(IntegrityError):
        session.flush()


# ---------------------------------------------------------------------------
# Perilaku model
# ---------------------------------------------------------------------------


def test_hanya_transaksi_saved_yang_dihitung(session: Session) -> None:
    """Properti is_counted hanya benar untuk status saved.

    Ini penegakan prinsip "tidak ada transaksi tersimpan tanpa konfirmasi":
    transaksi draft tidak boleh ikut dihitung di dashboard.
    """
    user = _make_user(session)
    account = Account(user_id=user.id, name="Dompet")
    session.add(account)
    session.flush()

    sekarang = datetime.now(UTC)
    for status, diharapkan in [
        (TransactionStatus.DRAFT, False),
        (TransactionStatus.NEEDS_CLARIFICATION, False),
        (TransactionStatus.CONFIRMED, False),
        (TransactionStatus.SAVED, True),
    ]:
        trx = Transaction(
            user_id=user.id,
            account_id=account.id,
            type="expense",
            amount_minor=5000,
            occurred_at=sekarang,
            occurred_at_utc=sekarang,
            timezone="Asia/Jakarta",
            status=status,
        )
        assert trx.is_counted is diharapkan, f"status {status} salah"


def test_status_bawaan_transaksi_adalah_draft(session: Session) -> None:
    """Transaksi baru selalu mulai sebagai draft, bukan langsung saved."""
    user = _make_user(session)
    account = Account(user_id=user.id, name="Dompet")
    session.add(account)
    session.flush()

    sekarang = datetime.now(UTC)
    trx = Transaction(
        user_id=user.id,
        account_id=account.id,
        type="expense",
        amount_minor=5000,
        occurred_at=sekarang,
        occurred_at_utc=sekarang,
        timezone="Asia/Jakarta",
    )
    session.add(trx)
    session.flush()

    assert trx.status == TransactionStatus.DRAFT
    assert trx.is_counted is False


def test_id_tidak_berurutan(session: Session) -> None:
    """Id memakai awalan jenis data dan tidak berurutan.

    Id berurutan berbahaya: orang bisa menebak id milik pengguna lain.
    """
    user = _make_user(session)
    account = Account(user_id=user.id, name="Dompet")
    session.add(account)
    session.flush()

    assert user.id.startswith("u_")
    assert account.id.startswith("a_")
    assert len(user.id) > 20


def test_kolom_waktu_terisi_otomatis(session: Session) -> None:
    """created_at dan updated_at terisi sendiri saat data dibuat."""
    user = _make_user(session)
    session.flush()

    assert user.created_at is not None
    assert user.updated_at is not None


def test_kategori_bawaan_bisa_disimpan(session: Session) -> None:
    """Kategori bawaan bahasa Indonesia bisa dimuat ke database."""
    from app.seed.categories import DEFAULT_CATEGORIES

    user = _make_user(session)
    for item in DEFAULT_CATEGORIES:
        session.add(
            Category(
                user_id=user.id,
                name=item["name"],
                kind=item["kind"],
                icon=item["icon"],
                color=item["color"],
                is_system=True,
            )
        )
    session.flush()

    jumlah = session.query(Category).filter_by(user_id=user.id).count()
    assert jumlah == len(DEFAULT_CATEGORIES)
    assert jumlah > 0


def test_kategori_bawaan_tidak_ada_nama_ganda_dalam_satu_jenis() -> None:
    """Daftar kategori bawaan tidak memuat nama kembar dalam satu jenis.

    Kalau ada, pemuatan kategori bawaan saat pendaftaran akan gagal karena
    batasan nama unik.
    """
    from app.seed.categories import DEFAULT_CATEGORIES

    pasangan = [(item["kind"], item["name"]) for item in DEFAULT_CATEGORIES]
    assert len(pasangan) == len(set(pasangan))


# ---------------------------------------------------------------------------
# Tabel pendukung
# ---------------------------------------------------------------------------


def test_klarifikasi_menyimpan_jawaban(session: Session) -> None:
    """Klarifikasi bisa menyimpan pertanyaan dan jawabannya."""
    user = _make_user(session)
    account = Account(user_id=user.id, name="Dompet")
    session.add(account)
    session.flush()

    sekarang = datetime.now(UTC)
    trx = Transaction(
        user_id=user.id,
        account_id=account.id,
        type="expense",
        amount_minor=50000,
        occurred_at=sekarang,
        occurred_at_utc=sekarang,
        timezone="Asia/Jakarta",
    )
    session.add(trx)
    session.flush()

    kl = Clarification(
        transaction_id=trx.id,
        user_id=user.id,
        field="category",
        question="Transaksi ini masuk kategori apa?",
    )
    session.add(kl)
    session.flush()

    assert kl.is_answered is False
    assert kl.answered_at is None

    kl.answer = "Makanan & Minuman"
    kl.answered_at = datetime.now(UTC)
    session.flush()

    assert kl.is_answered is True


def test_pola_berulang_belum_dikonfirmasi_secara_bawaan(session: Session) -> None:
    """Pola berulang baru selalu belum dikonfirmasi.

    Pola yang belum dikonfirmasi tidak boleh dipakai untuk prediksi.
    """
    user = _make_user(session)
    account = Account(user_id=user.id, name="Dompet")
    session.add(account)
    session.flush()

    rule = RecurringRule(
        user_id=user.id,
        account_id=account.id,
        type="income",
        amount_minor=5_000_000,
        frequency="monthly",
        start_date=datetime.now(UTC).date(),
    )
    session.add(rule)
    session.flush()

    assert rule.is_confirmed is False
    assert rule.interval == 1


def test_forecast_menyimpan_tiga_skenario(session: Session) -> None:
    """Prediksi menyimpan skenario pesimis, wajar, dan optimis."""
    user = _make_user(session)
    hari_ini = datetime.now(UTC).date()

    forecast = Forecast(
        user_id=user.id,
        horizon_start=hari_ini,
        horizon_end=hari_ini + timedelta(days=30),
        method="recurring_plus_average",
        assumptions='["Gaji masuk tiap tanggal 25"]',
        data_months_used=4,
        predicted_net_low_minor=-450_000,
        predicted_net_minor=750_000,
        predicted_net_high_minor=2_100_000,
    )
    session.add(forecast)
    session.flush()

    assert forecast.predicted_net_low_minor < forecast.predicted_net_minor
    assert forecast.predicted_net_minor < forecast.predicted_net_high_minor
    assert forecast.actual_net_minor is None


def test_audit_log_boleh_tanpa_pengguna(session: Session) -> None:
    """Catatan audit untuk kejadian sistem tidak wajib punya pengguna."""
    log = AuditLog(entity="system", action="create", changes='{"catatan": "migrasi"}')
    session.add(log)
    session.flush()

    assert log.user_id is None


def test_metadata_memuat_semua_tabel() -> None:
    """Base.metadata memuat tepat delapan tabel dari rancangan.

    Kalau ada model baru yang lupa diimpor di app/models/__init__.py, tabelnya
    tidak akan terlihat Alembic dan migrasinya akan kosong. Tes ini menangkap
    kesalahan itu.
    """
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES
