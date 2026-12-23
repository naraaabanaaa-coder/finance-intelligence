import 'package:finance_intelligence/data/analysis/analysis_repository.dart';
import 'package:finance_intelligence/data/forecast/forecast_repository.dart';
import 'package:finance_intelligence/data/models/analysis.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:finance_intelligence/data/models/forecast.dart';
import 'package:finance_intelligence/features/analysis/analysis_controller.dart';
import 'package:finance_intelligence/features/analysis/analysis_screen.dart';
import 'package:finance_intelligence/features/forecast/forecast_controller.dart';
import 'package:finance_intelligence/features/forecast/forecast_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';

class _MockAnalysisRepository extends Mock implements AnalysisRepository {}

class _MockForecastRepository extends Mock implements ForecastRepository {}

void main() {
  testWidgets('AnalysisScreen menampilkan badge basis deterministic dan AI', (
    tester,
  ) async {
    final repo = _MockAnalysisRepository();
    final controller = AnalysisController(repository: repo);

    when(() => repo.fetchSpending(period: any(named: 'period'))).thenAnswer(
      (_) async => const SpendingAnalysisModel(
        status: 'ok',
        period: PeriodInfoModel(
          from: '2026-10-01',
          to: '2026-12-21',
          label: '3 Bulan',
        ),
        isComparable: false,
        comparisonNote: 'Periode belum penuh.',
        currency: 'IDR',
        totalExpenseMinor: 300000,
        byCategory: [
          CategorySpendingTrendModel(
            categoryId: 'c_1',
            name: 'Makanan & Minuman',
            amountMinor: 300000,
            transactionCount: 3,
            trend: 'up',
            changePercent: 25.0,
          ),
        ],
        insights: InsightsBlockModel(
          available: true,
          items: [
            InsightItemModel(
              text: 'Kategori terbesar adalah Makanan & Minuman.',
              basis: 'deterministic',
            ),
            InsightItemModel(
              text: 'Narasi AI singkat.',
              basis: 'ai',
              disclaimer: 'Dibuat AI dari angka aplikasi.',
            ),
          ],
        ),
      ),
    );
    when(() => repo.fetchAnomalies(period: any(named: 'period'))).thenAnswer(
      (_) async => const AnomaliesModel(
        status: 'insufficient_data',
        period: PeriodInfoModel(
          from: '2026-10-01',
          to: '2026-12-21',
          label: '3 Bulan',
        ),
        currency: 'IDR',
        items: [],
        message: 'Data belum cukup untuk menilai kebiasaan Anda.',
        insights: InsightsBlockModel(available: false),
      ),
    );
    when(() => repo.fetchSavings(period: any(named: 'period'))).thenAnswer(
      (_) async => const SavingsModel(
        status: 'ok',
        period: PeriodInfoModel(
          from: '2026-10-01',
          to: '2026-12-21',
          label: '3 Bulan',
        ),
        currency: 'IDR',
        items: [],
        insights: InsightsBlockModel(available: true),
      ),
    );

    await tester.pumpWidget(
      ChangeNotifierProvider<AnalysisController>.value(
        value: controller,
        child: const MaterialApp(home: AnalysisScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Dihitung kode'), findsOneWidget);
    expect(find.text('Narasi AI'), findsOneWidget);
    expect(find.text('Narasi AI singkat.'), findsOneWidget);
    expect(
      find.text('Data belum cukup untuk menilai kebiasaan Anda.'),
      findsOneWidget,
    );
  });

  testWidgets('ForecastScreen jujur saat data belum cukup', (tester) async {
    final repo = _MockForecastRepository();
    final controller = ForecastController(repository: repo);

    when(() => repo.fetchCashflow(horizon: any(named: 'horizon'))).thenAnswer(
      (_) async => const CashflowForecastModel(
        status: 'insufficient_data',
        message: 'Minimal diperlukan 2 bulan data transaksi.',
        dataMonthsAvailable: 0.5,
        dataMonthsRequired: 2,
        estimatedReadyDate: '2027-02-01',
      ),
    );
    when(() => repo.fetchRecurring()).thenAnswer(
      (_) async => const RecurringListModel(
        items: [],
        confirmedCount: 0,
        pendingConfirmationCount: 0,
        note: 'Pola yang belum dikonfirmasi tidak dipakai.',
      ),
    );
    when(() => repo.fetchHistory()).thenAnswer((_) async => const []);

    await tester.pumpWidget(
      ChangeNotifierProvider<ForecastController>.value(
        value: controller,
        child: const MaterialApp(home: ForecastScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Data belum cukup'), findsOneWidget);
    expect(find.text('Minimal diperlukan 2 bulan data transaksi.'), findsOneWidget);
    expect(find.text('Pesimis'), findsNothing);
  });
}
