import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:finance_intelligence/features/transactions/transaction_list_controller.dart';
import 'package:finance_intelligence/features/transactions/transaction_list_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';

class _MockDashboardRepository extends Mock implements DashboardRepository {}

TransactionModel _sampleTx(String id, String desc, int amount) {
  return TransactionModel(
    id: id,
    status: 'saved',
    statusLabel: 'Tersimpan',
    type: 'expense',
    typeLabel: 'Pengeluaran',
    amountMinor: amount,
    currency: 'IDR',
    occurredAt: DateTime(2026, 12, 21),
    timezone: 'Asia/Jakarta',
    inputMethod: 'text',
    isCounted: true,
    description: desc,
    account: const TransactionRef(id: 'a_1', name: 'Dompet'),
    category: const TransactionRef(id: 'c_1', name: 'Makanan & Minuman'),
  );
}

void main() {
  late _MockDashboardRepository repository;
  late DashboardRefreshNotifier refreshNotifier;
  late TransactionListController controller;

  setUp(() {
    repository = _MockDashboardRepository();
    refreshNotifier = DashboardRefreshNotifier();
    controller = TransactionListController(
      repository: repository,
      refreshNotifier: refreshNotifier,
    );

    when(
      () => repository.fetchTransactions(
        from: any(named: 'from'),
        to: any(named: 'to'),
        type: any(named: 'type'),
        categoryId: any(named: 'categoryId'),
        accountId: any(named: 'accountId'),
        status: any(named: 'status'),
        query: any(named: 'query'),
        limit: any(named: 'limit'),
        offset: any(named: 'offset'),
      ),
    ).thenAnswer(
      (_) async => TransactionPageModel(
        items: [
          _sampleTx('t_1', 'baso', 5000),
          _sampleTx('t_2', 'jalan jalan', 80000),
        ],
        total: 2,
        limit: 50,
        offset: 0,
      ),
    );
  });

  tearDown(() {
    controller.dispose();
    refreshNotifier.dispose();
  });

  test('deleteTransaction menghapus item dan memberi tahu dashboard', () async {
    when(() => repository.deleteTransaction('t_1')).thenAnswer((_) async {});
    final before = refreshNotifier.revision;

    await controller.load();
    final ok = await controller.deleteTransaction('t_1');

    expect(ok, isTrue);
    expect(controller.items.map((e) => e.id).toList(), ['t_2']);
    expect(controller.total, 1);
    expect(refreshNotifier.revision, greaterThan(before));
  });

  test('deleteTransaction menyimpan pesan error bila gagal', () async {
    when(() => repository.deleteTransaction('t_1')).thenThrow(
      const ApiException(
        code: 'SERVER_ERROR',
        statusCode: 500,
        message: 'Tidak dapat menghapus transaksi.',
      ),
    );

    await controller.load();
    final ok = await controller.deleteTransaction('t_1');

    expect(ok, isFalse);
    expect(controller.items, hasLength(2));
    expect(controller.errorMessage, 'Tidak dapat menghapus transaksi.');
  });

  testWidgets('TransactionListScreen menampilkan dialog konfirmasi hapus', (
    tester,
  ) async {
    when(() => repository.deleteTransaction('t_1')).thenAnswer((_) async {});

    await tester.pumpWidget(
      ChangeNotifierProvider<TransactionListController>.value(
        value: controller,
        child: const MaterialApp(home: TransactionListScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('baso'), findsOneWidget);
    await tester.tap(find.byTooltip('Hapus transaksi').first);
    await tester.pumpAndSettle();

    expect(find.text('Hapus transaksi?'), findsOneWidget);
    await tester.tap(find.text('Hapus'));
    await tester.pumpAndSettle();

    verify(() => repository.deleteTransaction('t_1')).called(1);
    expect(find.text('baso'), findsNothing);
    expect(find.text('jalan jalan'), findsOneWidget);
    expect(find.text('Transaksi berhasil dihapus.'), findsOneWidget);
  });
}
