"""Parser jumlah uang dari teks bahasa Indonesia.

Modul ini mengubah teks yang diketik pengguna menjadi angka uang. Contoh:

    "5000"       -> Decimal("5000")
    "5.000"      -> Decimal("5000")
    "50.000"     -> Decimal("50000")
    "5rb"        -> Decimal("5000")
    "50rb"       -> Decimal("50000")
    "5jt"        -> Decimal("5000000")
    "1,5 juta"   -> Decimal("1500000")
    "Rp 25.000"  -> Decimal("25000")
    "seribu"     -> Decimal("1000")

Aturan penting:

- Tidak ada ``float`` di modul ini. Semua angka memakai ``Decimal``, supaya
  tidak ada galat pembulatan seperti ``0.1 + 0.2``.
- Masukan yang tidak bisa dimengerti DITOLAK dengan pesan jelas. Parser ini
  tidak pernah "menebakan" angka yang tidak ada.
- Angka yang melebihi batas wajar (1 triliun) ditolak, karena hampir pasti
  salah ketik.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

# Batas wajar jumlah uang: 1 triliun rupiah (satuan terkecil = 1).
# Nilai ini juga dipakai sebagai batas transaksi, jadi disimpan di satu tempat.
BATAS_JUMLAH_MAKSIMAL = 1_000_000_000_000

# Kata bendingan nilai: sepuluh, sebelas, dua belas, ...
_SATUAN: dict[str, int] = {
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "delapan": 8,
    "sembilan": 9,
    # "nol" dikenali supaya pesannya jelas ("harus lebih dari nol"), bukan
    # "kata tidak dikenal".
    "nol": 0,
}

# Kata yang boleh menggantung di teks dan tidak mengubah arti.
_KATA_IGNORASI = frozenset({"dan", "rupiah", "rupiahnya"})

# Suffix angka: rb/ribu/ribuan, jt/juta.
_SUFFIX: dict[str, int] = {
    "rb": 1_000,
    "ribu": 1_000,
    "ribuan": 1_000,
    "k": 1_000,
    "jt": 1_000_000,
    "juta": 1_000_000,
    "jtan": 1_000_000,
}

# Awalan mata uang: rp, rp., idr, rupiah.
_AWALAN_MATA_UANG = re.compile(r"^\s*(rp|idr|rupiah)\.?\s*")
# Akhiran mata uang: rupiah, rp.
_AKHIRAN_MATA_UANG = re.compile(r"\s*(rp|idr|rupiah)\s*$")
# Bagian depan angka: digit dengan pemisah ribuan/desimal.
_BAGIAN_ANGKA = re.compile(r"^([0-9][0-9.,]*)\s*(.*)$")


class MoneyParseError(Exception):
    """Masukan tidak bisa diubah menjadi jumlah uang.

    Pesannya ditulis dalam bahasa Indonesia sederhana karena langsung
    ditampilkan ke pengguna.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def parse_amount(text: str) -> Decimal:
    """Ubah teks menjadi jumlah uang (dalam rupiah penuh, boleh ada sen).

    Melempar ``MoneyParseError`` kalau teksnya tidak bisa dimengerti, kosong,
    nol, negatif, atau melebihi batas wajar.
    """
    if not isinstance(text, str):
        raise MoneyParseError("Jumlah transaksi harus berupa angka.")

    bersih = _bersihkan(text)
    if not bersih:
        raise MoneyParseError("Jumlah transaksi tidak boleh kosong.")

    if bersih.startswith("-"):
        raise MoneyParseError("Jumlah transaksi harus lebih dari nol.")

    nilai = _angka_dari_teks(bersih)
    _periksa_nilai(nilai)
    return nilai


# ---------------------------------------------------------------------------
# Bagian internal
# ---------------------------------------------------------------------------


def _bersihkan(text: str) -> str:
    """Bersihkan teks: lowercase, buang mata uang, rapatkan spasi."""
    teks = text.strip().lower().replace("\u00a0", " ")
    teks = _AWALAN_MATA_UANG.sub("", teks)
    teks = _AKHIRAN_MATA_UANG.sub("", teks)
    return " ".join(teks.split())


def _angka_dari_teks(teks: str) -> Decimal:
    """Ubah teks bersih menjadi ``Decimal``."""
    cocok = _BAGIAN_ANGKA.match(teks)
    if cocok:
        bagian_angka, sisa = cocok.group(1), cocok.group(2).strip()
        if not sisa or sisa in _SUFFIX:
            nilai = _angka_pemisah(bagian_angka)
            if sisa in _SUFFIX:
                nilai = nilai * _SUFFIX[sisa]
            return nilai

    return _angka_dari_kata(teks)


def _angka_pemisah(teks: str) -> Decimal:
    """Ubah teks angka berkoma/titik menjadi ``Decimal``.

    Aturan pemisah (gaya Indonesia):
    - "50.000" dan "50,000" -> 50000 (pemisah ribuan)
    - "1,5" -> 1.5 (pemisah desimal)
    - "5.000.000,50" -> 5000000.50
    """
    if "." in teks and "," in teks:
        # Pemisah desimal dicari dari yang paling kanan. Kalau tidak ada yang
        # cocok, dua-duanya pemisah ribuan.
        desimal = _pemisah_desimal(teks)
        if desimal is None:
            teks = teks.replace(".", "").replace(",", "")
        else:
            ribuan = "." if desimal == "," else ","
            teks = teks.replace(ribuan, "").replace(desimal, ".")
    elif "." in teks or "," in teks:
        pemisah = "." if "." in teks else ","
        if teks.count(pemisah) > 1:
            # Beberapa pemisah pasti ribuan: tiap kelompok sesudah yang pertama
            # harus tepat 3 digit (misalnya "5.000.000"), bukan "1.234.5".
            bagian = teks.split(pemisah)
            if any(not b.isdigit() or len(b) != 3 for b in bagian[1:]):
                raise MoneyParseError(
                    "Jumlah transaksi tidak bisa dimengerti. "
                    "Mohon tuliskan angka, misalnya 5000 atau 5rb."
                )
            teks = teks.replace(pemisah, "")
        elif len(teks.split(pemisah)[1]) == 3:
            # Tiga digit setelah pemisah = ribuan ("50.000").
            teks = teks.replace(pemisah, "")
        else:
            teks = teks.replace(pemisah, ".")

    try:
        return Decimal(teks)
    except InvalidOperation as exc:  # pragma: no cover - jaring pengaman
        # Dari teks pengguna, bagian ini tidak pernah terjadi: teks yang lolos
        # dari penyaringan di atas selalu berupa angka. Tetap dijaga supaya kalau
        # aturan parsing diubah, hasilnya tetap pesan yang ramah.
        raise MoneyParseError(
            "Jumlah transaksi tidak bisa dimengerti. Mohon tuliskan angka, misalnya 5000 atau 5rb."
        ) from exc


def _pemisah_desimal(teks: str) -> str | None:
    """Cari pemisah desimal dari teks.

    Pemisah desimal adalah pemisah yang diikuti satu atau dua digit. Kalau
    diikuti tiga digit, itu pemisah ribuan ("50.000" = 50000).
    """
    for pemisah in (",", "."):
        bagian = teks.rsplit(pemisah, 1)[1]
        if bagian.isdigit() and len(bagian) in (1, 2):
            return pemisah
    return None


def _angka_dari_kata(teks: str) -> Decimal:
    """Ubah kata angka bahasa Indonesia menjadi ``Decimal``."""
    kata = [item for item in teks.replace(",", " ").split() if item not in _KATA_IGNORASI]

    if not kata:
        raise MoneyParseError(
            "Jumlah transaksi tidak bisa dimengerti. Mohon tuliskan angka, misalnya 5000 atau 5rb."
        )

    total = 0
    # Bagian "ratus" dan bagian satuan (puluh + satuan) dari kelompok yang
    # sedang dibaca. Dipisah karena strukturnya: [ratus] [puluh] [satuan].
    ratus = 0
    satuan = 0

    for item in kata:
        if item in _SATUAN:
            satuan += _SATUAN[item]
        elif item == "sepuluh":
            satuan += 10
        elif item == "sebelas":
            satuan += 11
        elif item == "belas":
            # "dua belas" = 12, "tiga belas" = 13. Tidak valid kalau berdiri sendiri.
            if satuan < 2 or satuan > 9:
                raise MoneyParseError(
                    "Kata 'belas' tidak bisa berdiri sendiri sebagai jumlah uang. "
                    "Mohon tuliskan angka, misalnya 5000 atau 5rb."
                )
            satuan += 10
        elif item == "seratus":
            ratus = 100
            satuan = 0
        elif item == "seribu":
            total += 1_000
            ratus = 0
            satuan = 0
        elif item == "puluh":
            # "dua puluh" = 20; "sembilan ratus sembilan puluh" = 990.
            satuan = (satuan or 1) * 10
        elif item == "ratus":
            # "dua ratus" = 200; "sembilan ratus" = 900.
            ratus = (satuan or 1) * 100
            satuan = 0
        elif item == "ribu":
            total += (ratus + satuan or 1) * 1_000
            ratus = 0
            satuan = 0
        elif item == "juta":
            total += (ratus + satuan or 1) * 1_000_000
            ratus = 0
            satuan = 0
        else:
            raise MoneyParseError(
                f"Kata '{item}' tidak bisa dimengerti sebagai jumlah uang. "
                "Mohon tuliskan angka, misalnya 5000 atau 5rb."
            )

    hasil = total + ratus + satuan

    if hasil <= 0:
        raise MoneyParseError("Jumlah transaksi harus lebih dari nol.")

    return Decimal(hasil)


def _periksa_nilai(nilai: Decimal) -> None:
    """Pastikan nilainya masuk akal: lebih dari nol dan di bawah batas wajar."""
    # Jaring pengaman: dari teks pengguna tidak mungkin menghasilkan NaN atau
    # tak hingga, tapi modul ini dipanggil juga dari tempat lain.
    if not nilai.is_finite():  # pragma: no cover
        raise MoneyParseError("Jumlah transaksi harus berupa angka yang wajar.")

    if nilai <= 0:
        raise MoneyParseError("Jumlah transaksi harus lebih dari nol.")

    if nilai > Decimal(BATAS_JUMLAH_MAKSIMAL):
        raise MoneyParseError(
            "Jumlah transaksi melebihi batas wajar (maksimal Rp 1 triliun). "
            "Mohon periksa kembali jumlahnya."
        )


__all__ = [
    "BATAS_JUMLAH_MAKSIMAL",
    "MoneyParseError",
    "parse_amount",
]
