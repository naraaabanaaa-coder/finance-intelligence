import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:finance_intelligence/features/input/transaction_input_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';

import 'support/fakes.dart';

void main() {
  late FakeTransactionRepository repository;
  late FakeVoiceRecorder recorder;
  late DashboardRefreshNotifier refreshNotifier;
  late TransactionInputController controller;

  setUp(() {
    repository = FakeTransactionRepository();
    recorder = FakeVoiceRecorder();
    refreshNotifier = DashboardRefreshNotifier();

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
      voiceRecorder: recorder,
      refreshNotifier: refreshNotifier,
    );
  });

  tearDown(() {
    controller.dispose();
  });

  group('Alur teks sampai tersimpan', () {
    test('kandidat muncul lalu harus dikonfirmasi sebelum tersimpan', () async {
      final draf = _draf();
      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenAnswer((_) async => _hasilSiap(draf));
      when(() => repository.confirmTransaction(any(), save: any(named: 'save')))
          .thenAnswer((_) async => _draf(status: 'saved', isCounted: true));

      await controller.loadMetadata();
      await controller.submitText('beli bakso 5000');

      // Kandidat sudah tampil, tapi belum ada yang disimpan.
      expect(controller.step, InputStep.confirm);
      expect(controller.draftTransactions, hasLength(1));
      expect(controller.savedTransactions, isEmpty);
      verifyNever(() => repository.confirmTransaction(any(), save: any(named: 'save')));

      await controller.confirmDrafts();

      expect(controller.step, InputStep.success);
      expect(controller.savedTransactions, hasLength(1));
      verify(() => repository.confirmTransaction('t_1', save: true)).called(1);
    });

    test('beranda disegarkan setelah transaksi tersimpan', () async {
      final draf = _draf();
      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenAnswer((_) async => _hasilSiap(draf));
      when(() => repository.confirmTransaction(any(), save: any(named: 'save')))
          .thenAnswer((_) async => _draf(status: 'saved', isCounted: true));

      final sebelum = refreshNotifier.revision;

      await controller.loadMetadata();
      await controller.submitText('beli bakso 5000');
      await controller.confirmDrafts();

      expect(refreshNotifier.revision, greaterThan(sebelum));
    });
  });

  group('Klarifikasi', () {
    test('pertanyaan dijawab satu per satu lalu siap dikonfirmasi', () async {
      final draf = _draf();
      final pertanyaan = ClarificationModel(
        id: 'cl_1',
        field: 'category',
        fieldLabel: 'Kategori',
        question: 'Pilih kategori',
        isAnswered: false,
        transactionId: 't_1',
      );

      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenAnswer((_) async => _hasilSiap(draf, klarifikasi: [pertanyaan]));
      when(
        () => repository.answerClarification(
          transactionId: any(named: 'transactionId'),
          clarificationId: any(named: 'clarificationId'),
          answer: any(named: 'answer'),
        ),
      ).thenAnswer(
        (_) async => ClarificationAnswerResult(
          clarification: ClarificationModel(
            id: 'cl_1',
            field: 'category',
            fieldLabel: 'Kategori',
            question: 'Pilih kategori',
            isAnswered: true,
            answer: 'c_1',
            transactionId: 't_1',
          ),
          transaction: _draf(),
          openCount: 0,
          message: 'Jawaban tersimpan. Transaksi siap disimpan.',
        ),
      );

      await controller.loadMetadata();
      await controller.submitText('beli bakso');

      expect(controller.step, InputStep.clarification);
      expect(controller.currentClarification?.id, 'cl_1');

      await controller.answerCurrentClarification('c_1');

      expect(controller.step, InputStep.confirm);
      expect(controller.openClarifications, isEmpty);
    });

    test('jawaban kosong ditolak tanpa memanggil backend', () async {
      final draf = _draf();
      final pertanyaan = ClarificationModel(
        id: 'cl_1',
        field: 'category',
        fieldLabel: 'Kategori',
        question: 'Pilih kategori',
        isAnswered: false,
        transactionId: 't_1',
      );
      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenAnswer((_) async => _hasilSiap(draf, klarifikasi: [pertanyaan]));

      await controller.loadMetadata();
      await controller.submitText('beli bakso');

      await controller.answerCurrentClarification('   ');

      expect(controller.errorMessage, isNotNull);
      verifyNever(
        () => repository.answerClarification(
          transactionId: any(named: 'transactionId'),
          clarificationId: any(named: 'clarificationId'),
          answer: any(named: 'answer'),
        ),
      );
    });
  });

  group('Duplikat', () {
    test('peringatan muncul tapi pengguna tetap bisa menyimpan', () async {
      final draf = _draf();
      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenAnswer(
        (_) async => _hasilSiap(
          draf,
          peringatan: DuplicateWarning(
            hasDuplicate: true,
            message: 'Ada transaksi yang mirip.',
            matches: [
              DuplicateMatch(
                id: 't_9',
                occurredAt: DateTime(2026, 12, 21),
                amountMinor: 5000,
                type: 'expense',
                typeLabel: 'Pengeluaran',
                status: 'saved',
              ),
            ],
          ),
        ),
      );
      when(() => repository.confirmTransaction(any(), save: any(named: 'save')))
          .thenAnswer((_) async => _draf(status: 'saved', isCounted: true));

      await controller.loadMetadata();
      await controller.submitText('beli bakso 5000');

      expect(controller.duplicateWarning?.hasDuplicate, isTrue);
      expect(controller.step, InputStep.confirm);

      await controller.confirmDrafts();

      expect(controller.step, InputStep.success);
    });
  });

  group('Teks banyak transaksi', () {
    test('aplikasi menawarkan pemisahan sebelum menyimpan apa pun', () async {
      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenAnswer(
        (_) async => const FromTextResult(
          status: 'needs_split',
          statusLabel: 'Perlu dipisah',
          message: 'Teks ini memuat beberapa transaksi.',
          parts: ['beli bakso 5000', 'bayar bensin 50rb'],
        ),
      );

      await controller.loadMetadata();
      await controller.submitText('beli bakso 5000 dan bensin 50rb');

      expect(controller.step, InputStep.splitPrompt);
      expect(controller.splitParts, hasLength(2));
      expect(controller.draftTransactions, isEmpty);
    });

    test('pengguna bisa menghapus satu draf dari hasil input banyak data',
        () async {
      final draf1 = _draf(id: 't_1', description: 'baso', amountMinor: 5000);
      final draf2 =
          _draf(id: 't_2', description: 'jalan jalan', amountMinor: 80000);
      final draf3 = _draf(id: 't_3', description: 'hadiah', amountMinor: 70000);

      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: true,
        ),
      ).thenAnswer(
        (_) async => FromTextResult(
          status: 'ready',
          statusLabel: 'Siap disimpan',
          message: '3 transaksi siap disimpan.',
          transactions: [draf1, draf2, draf3],
        ),
      );
      when(() => repository.deleteTransaction('t_2'))
          .thenAnswer((_) async {});

      await controller.loadMetadata();
      await controller.submitText(
        'baso 5000, jalan jalan 80000,hadiah 70000',
        split: true,
      );

      expect(controller.step, InputStep.confirm);
      expect(controller.draftTransactions, hasLength(3));

      await controller.removeDraft('t_2');

      verify(() => repository.deleteTransaction('t_2')).called(1);
      expect(
        controller.draftTransactions.map((t) => t.id).toList(),
        ['t_1', 't_3'],
      );
      expect(controller.step, InputStep.confirm);
    });
  });

  group('AI tidak tersedia', () {
    test('aplikasi menawarkan input manual dan tidak macet', () async {
      when(
        () => repository.createFromText(
          text: any(named: 'text'),
          accountId: any(named: 'accountId'),
          split: any(named: 'split'),
        ),
      ).thenThrow(
        const ApiException(
          code: 'AI_UNAVAILABLE',
          statusCode: 503,
          message: 'Fitur AI belum diaktifkan.',
        ),
      );

      await controller.loadMetadata();
      await controller.submitText('beli bakso 5000');

      expect(controller.aiUnavailableOffer, isTrue);
      expect(controller.errorMessage, contains('AI'));
      expect(controller.step, InputStep.entry);
    });
  });

  group('Suara', () {
    test('izin mikrofon ditolak: teks tetap bisa dipakai', () async {
      recorder = FakeVoiceRecorder(permission: MicPermissionState.denied);
      controller = TransactionInputController(
        repository: repository,
        voiceRecorder: recorder,
        refreshNotifier: refreshNotifier,
      );

      await controller.loadMetadata();
      await controller.toggleRecording();

      expect(controller.isRecording, isFalse);
      expect(controller.errorMessage, contains('teks'));
      expect(controller.step, InputStep.entry);
    });
  });
}

// ---------------------------------------------------------------------------
// Bantuan
// ---------------------------------------------------------------------------

TransactionModel _draf({
  String id = 't_1',
  String status = 'draft',
  bool isCounted = false,
  String? description,
  int amountMinor = 5000,
}) {
  return TransactionModel(
    id: id,
    status: status,
    statusLabel: status == 'saved' ? 'Tersimpan' : 'Belum disimpan',
    type: 'expense',
    typeLabel: 'Pengeluaran',
    amountMinor: amountMinor,
    description: description,
    currency: 'IDR',
    occurredAt: DateTime(2026, 12, 21),
    timezone: 'Asia/Jakarta',
    inputMethod: 'text',
    isCounted: isCounted,
    account: const TransactionRef(id: 'a_1', name: 'Dompet'),
    category: const TransactionRef(id: 'c_1', name: 'Makanan & Minuman'),
  );
}

FromTextResult _hasilSiap(
  TransactionModel draf, {
  List<ClarificationModel> klarifikasi = const [],
  DuplicateWarning? peringatan,
}) {
  return FromTextResult(
    status: klarifikasi.isEmpty ? 'ready' : 'needs_clarification',
    statusLabel: klarifikasi.isEmpty ? 'Siap disimpan' : 'Perlu jawaban',
    message: 'Transaksi sudah siap disimpan.',
    transaction: draf,
    transactions: [draf],
    clarifications: klarifikasi,
    duplicateWarning: peringatan,
  );
}
