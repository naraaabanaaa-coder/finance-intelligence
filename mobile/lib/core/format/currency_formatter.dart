import 'package:intl/intl.dart';

/// Pemformat uang & tanggal untuk tampilan bahasa Indonesia.
///
/// Aplikasi **tidak** menghitung saldo atau total di sini; formatter ini hanya
/// menampilkan angka yang dihitung/divalidasi backend (misalnya `5000` -> `Rp 5.000`).
class CurrencyFormatter {
  const CurrencyFormatter._();

  static final NumberFormat _rupiahNumber = NumberFormat('#,##0', 'id_ID');

  /// Format satuan terkecil rupiah menjadi `Rp 5.000` (atau `-Rp 5.000`).
  static String formatRupiah(int amountMinor, {String currency = 'IDR'}) {
    if (currency.toUpperCase() != 'IDR') {
      final formatted = NumberFormat('#,##0', 'id_ID').format(amountMinor);
      return '${currency.toUpperCase()} $formatted';
    }
    if (amountMinor < 0) {
      return '-Rp ${_rupiahNumber.format(amountMinor.abs())}';
    }
    return 'Rp ${_rupiahNumber.format(amountMinor)}';
  }

  /// Format tanggal singkat bahasa Indonesia (mis. `21 Des 2026`).
  static String formatDateShort(DateTime value) {
    const months = [
      'Jan',
      'Feb',
      'Mar',
      'Apr',
      'Mei',
      'Jun',
      'Jul',
      'Agu',
      'Sep',
      'Okt',
      'Nov',
      'Des',
    ];
    final local = value.toLocal();
    return '${local.day} ${months[local.month - 1]} ${local.year}';
  }

  /// Format tanggal ISO `YYYY-MM-DD` untuk dikirim ke backend.
  static String toIsoDate(DateTime value) {
    final y = value.year.toString().padLeft(4, '0');
    final m = value.month.toString().padLeft(2, '0');
    final d = value.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }
}
