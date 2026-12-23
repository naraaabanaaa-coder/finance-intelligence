import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/features/dashboard/dashboard_controller.dart';
import 'package:finance_intelligence/features/dashboard/dashboard_screen.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';

class _MockDashboardRepository extends Mock implements DashboardRepository {}

DashboardSummaryModel _sampleSummary({
  bool comparisonAvailable = false,
  bool narrativeAvailable = false,
}) {
  return DashboardSummaryModel(
    period: const PeriodInfoModel(
      from: '2026-12-01',
      to: '2026-12-31',
      label: 'Desember 2026',
    ),
    currency: 'IDR',
    incomeMinor: 5000000,
    expenseMinor: 1500000,
    netMinor: 3500000,
    totalBalanceMinor: 12500000,
    transactionCount: 2,
    comparison: ComparisonModel(
      available: comparisonAvailable,
      reason: comparisonAvailable
          ? null
          : 'Belum ada data pada periode sebelumnya untuk dibandingkan.',
    ),
    narrative: NarrativeModel(
      available: narrativeAvailable,
      text: narrativeAvailable ? 'Ringkasan bulan Desember.' : null,
      generatedBy: narrativeAvailable ? 'ai' : null,
      disclaimer: narrativeAvailable
          ? 'Ringkasan ini dibuat AI dari angka yang sudah dihitung aplikasi.'
          : null,
      reason: narrativeAvailable
          ? null
          : 'Ringkasan naratif belum tersedia.',
    ),
    calculatedBy: 'app',
  );
}

void main() {
  late _MockDashboardRepository repository;
  late DashboardRefreshNotifier refreshNotifier;
  late DashboardController controller;

  setUp(() {
    repository = _MockDashboardRepository();
    refreshNotifier = DashboardRefreshNotifier();
    controller = DashboardController(
      repository: repository,
      refreshNotifier: refreshNotifier,
    );

    when(() => repository.fetchSummary(period: any(named: 'period')))
        .thenAnswer((_) async => _sampleSummary());
    when(() => repository.fetchByCategory(period: any(named: 'period')))
        .thenAnswer(
      (_) async => const CategoryBreakdownModelResult(
        period: PeriodInfoModel(
          from: '2026-12-01',
          to: '2026-12-31',
          label: 'Desember 2026',
        ),
        currency: 'IDR',
        type: 'expense',
        totalMinor: 1500000,
        items: [
          CategoryBreakdownModel(
            categoryId: 'c_1',
            name: 'Makanan & Minuman',
            amountMinor: 1500000,
            transactionCount: 2,
            sharePercent: 100.0,
          ),
        ],
        calculatedBy: 'app',
      ),
    );
    when(() => repository.fetchTrend(period: any(named: 'period'))).thenAnswer(
      (_) async => const TrendModel(
        period: PeriodInfoModel(
          from: '2026-12-01',
          to: '2026-12-31',
          label: 'Desember 2026',
        ),
        currency: 'IDR',
        granularity: 'day',
        points: [
          TrendPointModel(
            date: '2026-12-01',
            label: '01/12/2026',
            incomeMinor: 5000000,
            expenseMinor: 500000,
            netMinor: 4500000,
          ),
          TrendPointModel(
            date: '2026-12-02',
            label: '02/12/2026',
            incomeMinor: 0,
            expenseMinor: 1000000,
            netMinor: -1000000,
          ),
        ],
        calculatedBy: 'app',
      ),
    );
    when(
      () => repository.fetchTransactions(
        from: any(named: 'from'),
        to: any(named: 'to'),
        query: any(named: 'query'),
      ),
    ).thenAnswer(
      (_) async => TransactionPageModel(
        items: [
          TransactionModel(
            id: 't_1',
            status: 'saved',
            statusLabel: 'Tersimpan',
            type: 'expense',
            typeLabel: 'Pengeluaran',
            amountMinor: 500000,
            currency: 'IDR',
            occurredAt: DateTime(2026, 12, 1, 12),
            timezone: 'Asia/Jakarta',
            inputMethod: 'manual',
            isCounted: true,
            account: const TransactionRef(id: 'a_1', name: 'Dompet'),
            category: const TransactionRef(id: 'c_1', name: 'Makanan & Minuman'),
            description: 'Belanja makan',
          ),
        ],
        total: 1,
        limit: 50,
        offset: 0,
      ),
    );
  });

  test('DashboardController menandai data perbandingan belum cukup', () async {
    await controller.load();
    expect(controller.summary?.totalBalanceMinor, 12500000);
    expect(controller.comparisonUnavailable, isTrue);
    expect(controller.comparisonMessage, isNotNull);
  });

  testWidgets('DashboardScreen menampilkan angka backend dan penanda jujur', (
    tester,
  ) async {
    await tester.pumpWidget(
      ChangeNotifierProvider<DashboardController>.value(
        value: controller,
        child: const MaterialApp(home: DashboardScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Rp 12.500.000'), findsOneWidget);
    expect(find.text('Rp 5.000.000'), findsOneWidget);
    expect(find.text('Data belum cukup'), findsOneWidget);
    expect(find.text('Buatan AI'), findsOneWidget);

    final verticalScroll = find
        .descendant(
          of: find.byType(ListView),
          matching: find.byType(Scrollable),
        )
        .first;
    await tester.scrollUntilVisible(
      find.text('Tren Arus Kas'),
      300,
      scrollable: verticalScroll,
    );
    expect(find.text('Tren Arus Kas'), findsOneWidget);

    await tester.scrollUntilVisible(
      find.text('Makanan & Minuman'),
      300,
      scrollable: verticalScroll,
    );
    expect(find.text('Makanan & Minuman'), findsAtLeastNWidgets(1));
  });

  testWidgets('DashboardScreen menampilkan narasi AI dengan disclaimer', (
    tester,
  ) async {
    when(() => repository.fetchSummary(period: any(named: 'period')))
        .thenAnswer((_) async => _sampleSummary(narrativeAvailable: true));

    await tester.pumpWidget(
      ChangeNotifierProvider<DashboardController>.value(
        value: controller,
        child: const MaterialApp(home: DashboardScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Ringkasan bulan Desember.'), findsOneWidget);
    expect(
      find.text(
        'Ringkasan ini dibuat AI dari angka yang sudah dihitung aplikasi.',
      ),
      findsOneWidget,
    );
  });

  testWidgets('DashboardScreen bisa menghapus transaksi dengan konfirmasi', (
    tester,
  ) async {
    when(() => repository.deleteTransaction('t_1'))
        .thenAnswer((_) async {});

    await tester.pumpWidget(
      ChangeNotifierProvider<DashboardController>.value(
        value: controller,
        child: const MaterialApp(home: DashboardScreen()),
      ),
    );
    await tester.pumpAndSettle();

    final verticalScroll = find
        .descendant(
          of: find.byType(ListView),
          matching: find.byType(Scrollable),
        )
        .first;
    await tester.scrollUntilVisible(
      find.byTooltip('Hapus transaksi'),
      300,
      scrollable: verticalScroll,
    );
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Hapus transaksi'));
    await tester.pumpAndSettle();

    expect(find.text('Hapus transaksi?'), findsOneWidget);
    await tester.tap(find.text('Hapus'));
    await tester.pumpAndSettle();

    verify(() => repository.deleteTransaction('t_1')).called(1);
    expect(find.text('Transaksi berhasil dihapus.'), findsWidgets);
  });
}
