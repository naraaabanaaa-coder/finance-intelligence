import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:finance_intelligence/features/input/transaction_input_controller.dart';
import 'package:finance_intelligence/features/input/transaction_input_screen.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';

import 'support/fakes.dart';

void main() {
  late FakeTransactionRepository repository;
  late TransactionInputController controller;

  setUp(() {
    repository = FakeTransactionRepository();
    when(() => repository.fetchAccounts()).thenAnswer(
      (_) async => [
        const AccountModel(
          id: 'a_1',
          name: 'Dompet',
          type: 'cash',
          typeLabel: 'Tunai',
          currency: 'IDR',
          openingBalanceMinor: 0,
          balanceMinor: 0,
          isArchived: false,
        ),
      ],
    );
    when(() => repository.fetchCategories()).thenAnswer(
      (_) async => [
        const CategoryModel(
          id: 'c_1',
          name: 'Makanan & Minuman',
          kind: 'expense',
          kindLabel: 'Pengeluaran',
          isSystem: true,
          isArchived: false,
        ),
      ],
    );

    controller = TransactionInputController(
      repository: repository,
      voiceRecorder: FakeVoiceRecorder(),
      refreshNotifier: DashboardRefreshNotifier(),
    );
  });

  tearDown(() {
    controller.dispose();
  });

  testWidgets('layar input menampilkan kolom teks dan tombol konfirmasi', (
    tester,
  ) async {
    await tester.pumpWidget(_wrap(controller));
    await tester.pumpAndSettle();

    expect(find.text('Catat Transaksi'), findsOneWidget);
    expect(find.byType(TextField), findsWidgets);
  });

  testWidgets('jumlah kandidat selalu tampil terformat rupiah', (
    tester,
  ) async {
    when(
      () => repository.createFromText(
        text: any(named: 'text'),
        accountId: any(named: 'accountId'),
        split: any(named: 'split'),
      ),
    ).thenAnswer(
      (_) async => FromTextResult(
        status: 'ready',
        statusLabel: 'Siap disimpan',
        message: 'Transaksi sudah siap disimpan.',
        transaction: TransactionModel(
          id: 't_1',
          status: 'draft',
          statusLabel: 'Belum disimpan',
          type: 'expense',
          typeLabel: 'Pengeluaran',
          amountMinor: 5000,
          currency: 'IDR',
          occurredAt: DateTime(2026, 12, 21),
          timezone: 'Asia/Jakarta',
          inputMethod: 'text',
          isCounted: false,
          account: const TransactionRef(id: 'a_1', name: 'Dompet'),
          category: const TransactionRef(id: 'c_1', name: 'Makanan & Minuman'),
        ),
        transactions: const [],
      ),
    );

    await tester.pumpWidget(_wrap(controller));
    await tester.pumpAndSettle();

    await controller.submitText('beli bakso 5000');
    await tester.pumpAndSettle();

    // Jumlah tampil sebagai rupiah, bukan angka mentah.
    expect(find.text('Rp 5.000'), findsOneWidget);
    expect(find.textContaining('5000'), findsNothing);
  });
}

Widget _wrap(TransactionInputController controller) {
  return ChangeNotifierProvider<TransactionInputController>.value(
    value: controller,
    child: const MaterialApp(home: TransactionInputScreen()),
  );
}
