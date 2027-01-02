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
  String name = 'Kantong Utama',
  String type = 'bank',
  int balance = 9000000,
}) {
  return AccountModel(
    id: id,
    name: name,
    type: type,
    typeLabel: type == 'cash' ? 'Uang Tunai' : 'Rekening Bank',
    currency: 'IDR',
    openingBalanceMinor: balance,
    balanceMinor: balance,
    isArchived: false,
    icon: 'wallet',
    color: type == 'cash' ? '#16A34A' : '#2563EB',
    description: type == 'cash' ? 'Uang tunai' : 'Rekening utama',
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
      plannedIncomeMinor: 10000000,
      actualIncomeMinor: 10000000,
      incomeDiffMinor: 0,
      incomeProgressPercent: 100.0,
      plannedExpenseMinor: 7500000,
      actualExpenseMinor: 6400000,
      expenseDiffMinor: -1100000,
      expenseRemainingMinor: 1100000,
      expenseProgressPercent: 85.33,
      plannedNetMinor: 2500000,
      actualNetMinor: 3600000,
      unplannedIncomeMinor: 0,
      unplannedExpenseMinor: 0,
      itemCount: 2,
      realizationCount: 1,
      overBudgetCount: 1,
      totalOverBudgetMinor: 500000,
      underBudgetCount: 1,
      totalUnderBudgetMinor: 500000,
      topExpenseCategoryName: 'Makan',
      topExpenseCategoryAmountMinor: 3500000,
      dailyAverageExpenseMinor: 206452,
      spendingInsights: [
        '1 kategori melebihi anggaran (Makan), total kelebihan Rp 500.000.',
      ],
    ),
    items: const [
      MonthlyPlanItemModel(
        id: 'mpi_1',
        planId: 'mp_1',
        accountId: 'a_1',
        accountName: 'Kantong Utama',
        accountType: 'bank',
        categoryId: 'c_1',
        categoryName: 'Makan',
        type: 'expense',
        typeLabel: 'Pengeluaran',
        name: 'Makan',
        plannedAmountMinor: 3000000,
        actualAmountMinor: 3500000,
        remainingAmountMinor: -500000,
        overBudgetAmountMinor: 500000,
        budgetStatus: 'over_budget',
        statusLabel: 'Melebihi budget',
        progressPercent: 116.67,
        realizationCount: 1,
        isOverBudget: true,
        isAchieved: false,
        sortOrder: 0,
      ),
      MonthlyPlanItemModel(
        id: 'mpi_2',
        planId: 'mp_1',
        accountId: 'a_1',
        accountName: 'Kantong Utama',
        accountType: 'bank',
        categoryId: 'c_2',
        categoryName: 'Bayar hutang',
        type: 'expense',
        typeLabel: 'Pengeluaran',
        name: 'Bayar hutang',
        plannedAmountMinor: 2000000,
        actualAmountMinor: 1500000,
        remainingAmountMinor: 500000,
        budgetStatus: 'safe',
        statusLabel: 'Aman',
        progressPercent: 75.0,
        realizationCount: 1,
        isOverBudget: false,
        isAchieved: false,
        sortOrder: 1,
      ),
    ],
    pocketBreakdown: const [],
    realizations: const [],
    linkedTransactions: [
      BudgetLinkedTransactionModel(
        id: 't_1',
        type: 'expense',
        typeLabel: 'Pengeluaran',
        amountMinor: 3500000,
        occurredOn: DateTime(2027, 1, 5),
        description: 'Belanja makan Januari',
        categoryId: 'c_1',
        categoryName: 'Makan',
        accountId: 'a_1',
        accountName: 'Kantong Utama',
        matchedPlanItemId: 'mpi_1',
        matchedPlanItemName: 'Makan',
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

  testWidgets('PocketsScreen menampilkan Kantong Utama, Cash, dan transfer', (
    tester,
  ) async {
    final txRepo = FakeTransactionRepository();
    when(() => txRepo.fetchAccounts(includeArchived: false)).thenAnswer(
      (_) async => [
        _samplePocket(id: 'a_1', name: 'Kantong Utama', type: 'bank', balance: 9000000),
        _samplePocket(id: 'a_2', name: 'Kantong Cash', type: 'cash', balance: 1500000),
      ],
    );
    when(() => txRepo.fetchTransfers()).thenAnswer((_) async => const []);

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

    expect(find.text('Kantong & Tarik Tunai'), findsOneWidget);
    expect(find.text('Kantong Utama'), findsWidgets);
    expect(find.text('Kantong Cash'), findsWidgets);
    expect(find.text('Tarik Tunai'), findsOneWidget);
    expect(find.text('Tambah Kantong'), findsOneWidget);
  });

  testWidgets('MonthlyPlanScreen menampilkan tab Anggaran, Analisis, dan Histori', (
    tester,
  ) async {
    final planRepo = _MockMonthlyPlanRepository();
    final txRepo = FakeTransactionRepository();
    final sample = _samplePlan();

    when(() => planRepo.getPlanByMonth(year: 2027, month: 1)).thenAnswer(
      (_) async => sample,
    );
    when(() => planRepo.listPlans()).thenAnswer(
      (_) async => [
        MonthlyPlanOverviewModel(
          id: sample.id,
          year: sample.year,
          month: sample.month,
          monthLabel: sample.monthLabel,
          currency: sample.currency,
          summary: sample.summary,
        ),
      ],
    );
    when(() => txRepo.fetchAccounts()).thenAnswer(
      (_) async => [_samplePocket()],
    );
    when(() => txRepo.fetchCategories()).thenAnswer((_) async => const []);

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

    expect(find.text('Budgeting Bulanan'), findsOneWidget);
    expect(find.text('Rencana Januari'), findsOneWidget);
    expect(find.text('Input AI Budgeting'), findsOneWidget);
    expect(find.text('Makan'), findsOneWidget);
    expect(find.text('Bayar hutang'), findsOneWidget);

    // Pindah ke tab Analisis (Budget vs Actual)
    await tester.tap(find.text('Analisis').first);
    await tester.pumpAndSettle();
    expect(find.text('Analisis Budget vs Realisasi'), findsOneWidget);
    expect(find.text('Over Budget'), findsOneWidget);
    expect(find.text('Under Budget'), findsOneWidget);
    expect(find.text('Belanja makan Januari'), findsOneWidget);

    // Pindah ke tab Histori
    await tester.tap(find.textContaining('Histori').first);
    await tester.pumpAndSettle();
    expect(find.text('Januari 2027'), findsWidgets);
  });

  testWidgets('MonthlyPlanScreen menampilkan ajakan buat budgeting saat bulan kosong', (
    tester,
  ) async {
    final planRepo = _MockMonthlyPlanRepository();
    final txRepo = FakeTransactionRepository();

    when(() => planRepo.getPlanByMonth(year: 2027, month: 2)).thenAnswer(
      (_) async => null,
    );
    when(() => planRepo.listPlans()).thenAnswer((_) async => const []);
    when(() => txRepo.fetchAccounts()).thenAnswer((_) async => const []);
    when(() => txRepo.fetchCategories()).thenAnswer((_) async => const []);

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

    expect(find.text('Belum ada budgeting untuk Februari 2027'), findsOneWidget);
    expect(find.text('Buat Budgeting Februari 2027'), findsOneWidget);
  });

  testWidgets('Dialog buat budgeting menutup dengan bersih tanpa error dispose', (
    tester,
  ) async {
    final planRepo = _MockMonthlyPlanRepository();
    final txRepo = FakeTransactionRepository();

    when(() => planRepo.getPlanByMonth(year: 2027, month: 1)).thenAnswer(
      (_) async => null,
    );
    when(() => planRepo.listPlans()).thenAnswer((_) async => const []);
    when(
      () => planRepo.createPlan(
        year: 2027,
        month: 1,
        title: any(named: 'title'),
        notes: any(named: 'notes'),
      ),
    ).thenAnswer((_) async => _samplePlan());
    when(() => txRepo.fetchAccounts()).thenAnswer((_) async => const []);
    when(() => txRepo.fetchCategories()).thenAnswer((_) async => const []);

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

    await tester.tap(find.text('Buat Budgeting Januari 2027'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'Rencana Januari');
    await tester.tap(find.text('Buat'));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('Rencana Januari'), findsOneWidget);
  });
}
