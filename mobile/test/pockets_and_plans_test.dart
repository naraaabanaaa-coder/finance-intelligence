import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/monthly_plan.dart';
import 'package:finance_intelligence/data/plans/monthly_plan_repository.dart';
import 'package:finance_intelligence/features/plans/monthly_plan_controller.dart';
import 'package:finance_intelligence/features/plans/monthly_plan_screen.dart';
import 'package:finance_intelligence/features/pockets/pockets_controller.dart';
import 'package:finance_intelligence/features/pockets/pockets_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';

import 'support/fakes.dart';

class _MockMonthlyPlanRepository extends Mock implements MonthlyPlanRepository {}

AccountModel _samplePocket({
  String id = 'a_1',
  String name = 'Kantong Makan',
  int balance = 500000,
}) {
  return AccountModel(
    id: id,
    name: name,
    type: 'pocket',
    typeLabel: 'Kantong',
    currency: 'IDR',
    openingBalanceMinor: balance,
    balanceMinor: balance,
    isArchived: false,
    icon: 'restaurant',
    color: '#0F766E',
    description: 'Dana makan harian',
  );
}

MonthlyPlanDetailModel _samplePlan() {
  return MonthlyPlanDetailModel(
    id: 'mp_1',
    year: 2027,
    month: 1,
    monthLabel: 'Januari 2027',
    title: 'Rencana Januari',
    currency: 'IDR',
    summary: const PlanSummaryModel(
      plannedIncomeMinor: 8000000,
      actualIncomeMinor: 8000000,
      incomeDiffMinor: 0,
      incomeProgressPercent: 100.0,
      plannedExpenseMinor: 2000000,
      actualExpenseMinor: 1500000,
      expenseDiffMinor: -500000,
      expenseRemainingMinor: 500000,
      expenseProgressPercent: 75.0,
      plannedNetMinor: 6000000,
      actualNetMinor: 6500000,
      unplannedIncomeMinor: 0,
      unplannedExpenseMinor: 0,
      itemCount: 1,
      realizationCount: 1,
    ),
    items: const [
      MonthlyPlanItemModel(
        id: 'mpi_1',
        planId: 'mp_1',
        accountId: 'a_1',
        accountName: 'Kantong Makan',
        accountType: 'pocket',
        type: 'expense',
        typeLabel: 'Pengeluaran',
        name: 'Belanja Dapur',
        plannedAmountMinor: 2000000,
        actualAmountMinor: 1500000,
        remainingAmountMinor: 500000,
        progressPercent: 75.0,
        realizationCount: 1,
        isOverBudget: false,
        isAchieved: false,
        sortOrder: 0,
      ),
    ],
    pocketBreakdown: const [
      PocketPlanBreakdownModel(
        accountId: 'a_1',
        accountName: 'Kantong Makan',
        accountType: 'pocket',
        accountTypeLabel: 'Kantong',
        plannedIncomeMinor: 0,
        plannedExpenseMinor: 2000000,
        plannedNetMinor: -2000000,
        actualIncomeMinor: 0,
        actualExpenseMinor: 1500000,
        actualNetMinor: -1500000,
        expenseRemainingMinor: 500000,
      ),
    ],
    realizations: [
      MonthlyPlanRealizationModel(
        id: 'mpr_1',
        planId: 'mp_1',
        planItemId: 'mpi_1',
        planItemName: 'Belanja Dapur',
        accountId: 'a_1',
        accountName: 'Kantong Makan',
        type: 'expense',
        typeLabel: 'Pengeluaran',
        amountMinor: 1500000,
        occurredOn: DateTime(2027, 1, 5),
        description: 'Belanja bulanan',
      ),
    ],
  );
}

void main() {
  test('AccountModel mem-parsing metadata kantong', () {
    final model = AccountModel.fromJson({
      'id': 'a_p1',
      'name': 'Tabungan Liburan',
      'type': 'pocket',
      'type_label': 'Kantong',
      'currency': 'IDR',
      'opening_balance_minor': 250000,
      'balance_minor': 250000,
      'is_archived': false,
      'icon': 'flight',
      'color': '#2563EB',
      'description': 'Liburan akhir tahun',
    });

    expect(model.type, 'pocket');
    expect(model.typeLabel, 'Kantong');
    expect(model.icon, 'flight');
    expect(model.color, '#2563EB');
    expect(model.description, 'Liburan akhir tahun');
  });

  testWidgets('PocketsScreen menampilkan daftar kantong', (tester) async {
    final txRepo = FakeTransactionRepository();
    when(() => txRepo.fetchAccounts(includeArchived: false)).thenAnswer(
      (_) async => [
        _samplePocket(id: 'a_1', name: 'Kantong Makan', balance: 500000),
        _samplePocket(id: 'a_2', name: 'Kantong Transport', balance: 300000),
      ],
    );

    final controller = PocketsController(repository: txRepo);

    await tester.pumpWidget(
      MaterialApp(
        home: ChangeNotifierProvider<PocketsController>.value(
          value: controller,
          child: const PocketsScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Kantong Makan'), findsOneWidget);
    expect(find.text('Kantong Transport'), findsOneWidget);
    expect(find.text('2 kantong/akun ditampilkan'), findsOneWidget);
    expect(find.text('Tambah Kantong'), findsOneWidget);
  });

  testWidgets('MonthlyPlanScreen menampilkan ringkasan, pos rencana, dan realisasi', (
    tester,
  ) async {
    final planRepo = _MockMonthlyPlanRepository();
    final txRepo = FakeTransactionRepository();

    when(() => planRepo.getPlanByMonth(year: 2027, month: 1)).thenAnswer(
      (_) async => _samplePlan(),
    );
    when(() => txRepo.fetchAccounts()).thenAnswer(
      (_) async => [_samplePocket()],
    );

    final controller = MonthlyPlanController(
      planRepository: planRepo,
      transactionRepository: txRepo,
      initialMonth: DateTime(2027, 1, 1),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ChangeNotifierProvider<MonthlyPlanController>.value(
          value: controller,
          child: const MonthlyPlanScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Januari 2027'), findsOneWidget);
    expect(find.text('Rencana Januari'), findsOneWidget);
    expect(find.text('Belanja Dapur'), findsOneWidget);
    expect(find.text('Kantong: Kantong Makan'), findsOneWidget);

    // Pindah ke tab Realisasi
    await tester.tap(find.text('Realisasi').first);
    await tester.pumpAndSettle();
    expect(find.text('Belanja bulanan'), findsOneWidget);

    // Pindah ke tab Kantong
    await tester.tap(find.text('Kantong').first);
    await tester.pumpAndSettle();
    expect(find.text('Kantong Makan'), findsOneWidget);
  });

  testWidgets('MonthlyPlanScreen menampilkan ajakan buat rencana saat bulan kosong', (
    tester,
  ) async {
    final planRepo = _MockMonthlyPlanRepository();
    final txRepo = FakeTransactionRepository();

    when(() => planRepo.getPlanByMonth(year: 2027, month: 2)).thenAnswer(
      (_) async => null,
    );
    when(() => txRepo.fetchAccounts()).thenAnswer((_) async => const []);

    final controller = MonthlyPlanController(
      planRepository: planRepo,
      transactionRepository: txRepo,
      initialMonth: DateTime(2027, 2, 1),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ChangeNotifierProvider<MonthlyPlanController>.value(
          value: controller,
          child: const MonthlyPlanScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Belum ada rencana untuk Februari 2027'), findsOneWidget);
    expect(find.text('Buat Rencana Februari 2027'), findsOneWidget);
  });

  testWidgets('Dialog buat rencana menutup dengan bersih tanpa error dispose', (
    tester,
  ) async {
    final planRepo = _MockMonthlyPlanRepository();
    final txRepo = FakeTransactionRepository();

    when(() => planRepo.getPlanByMonth(year: 2027, month: 1)).thenAnswer(
      (_) async => null,
    );
    when(
      () => planRepo.createPlan(
        year: 2027,
        month: 1,
        title: any(named: 'title'),
        notes: any(named: 'notes'),
      ),
    ).thenAnswer((_) async => _samplePlan());
    when(() => txRepo.fetchAccounts()).thenAnswer((_) async => const []);

    final controller = MonthlyPlanController(
      planRepository: planRepo,
      transactionRepository: txRepo,
      initialMonth: DateTime(2027, 1, 1),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ChangeNotifierProvider<MonthlyPlanController>.value(
          value: controller,
          child: const MonthlyPlanScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Buat Rencana Januari 2027'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'Rencana Januari');
    await tester.tap(find.text('Buat'));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('Rencana Januari'), findsOneWidget);
  });
}
