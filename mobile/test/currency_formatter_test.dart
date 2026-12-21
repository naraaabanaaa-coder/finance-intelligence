import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('Format rupiah', () {
    test('jumlah ditampilkan sebagai rupiah, bukan angka mentah', () {
      expect(CurrencyFormatter.formatRupiah(5000), 'Rp 5.000');
      expect(CurrencyFormatter.formatRupiah(50000), 'Rp 50.000');
      expect(CurrencyFormatter.formatRupiah(1250000), 'Rp 1.250.000');
    });

    test('jumlah negatif memakai tanda minus di depan', () {
      expect(CurrencyFormatter.formatRupiah(-5000), '-Rp 5.000');
    });

    test('mata uang lain tetap ditampilkan apa adanya', () {
      expect(CurrencyFormatter.formatRupiah(5000, currency: 'USD'), 'USD 5.000');
    });
  });

  group('Format tanggal', () {
    test('tanggal singkat bahasa Indonesia', () {
      expect(
        CurrencyFormatter.formatDateShort(DateTime(2026, 12, 21)),
        '21 Des 2026',
      );
    });

    test('tanggal ISO untuk dikirim ke backend', () {
      expect(
        CurrencyFormatter.toIsoDate(DateTime(2026, 3, 4)),
        '2026-03-04',
      );
    });
  });
}
