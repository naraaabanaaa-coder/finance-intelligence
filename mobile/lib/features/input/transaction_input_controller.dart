import 'dart:io';

import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:flutter/foundation.dart';

/// Langkah-langkah alur input transaksi pintar (Tahap 13).
enum InputStep {
  /// Layar awal: ketik kalimat, rekam suara, atau pilih input manual.
  entry,

  /// Wajib mengoreksi hasil transkripsi suara sebelum diproses.
  voiceReview,

  /// Teks memuat lebih dari satu transaksi; tawarkan pemisahan.
  splitPrompt,

  /// Menjawab pertanyaan klarifikasi satu per satu tanpa kehilangan data.
  clarification,

  /// Pratinjau kandidat akhir + peringatan duplikat; menunggu konfirmasi pengguna.
  confirm,

  /// Jalur cadangan input manual (misalnya saat AI tidak tersedia).
  manualForm,

  /// Ringkasan transaksi yang berhasil disimpan.
  success,
}

/// Pengelolaan keadaan untuk seluruh alur input transaksi (teks, suara, manual).
///
/// Prinsip yang dijaga controller ini:
/// - Tidak ada transaksi tersimpan tanpa pengguna menekan tombol konfirmasi.
/// - Hasil suara selalu berhenti di [InputStep.voiceReview] untuk dikoreksi.
/// - Saat AI tidak tersedia (`AI_UNAVAILABLE`), pengguna ditawarkan input manual
///   tanpa kehilangan teks yang sudah diketik.
/// - Peringatan duplikat tampil, tetapi pengguna tetap bisa memilih lanjut simpan.
class TransactionInputController extends ChangeNotifier {
  TransactionInputController({
    required this._repository,
    required this._voiceRecorder,
    required this._refreshNotifier,
  });

  final TransactionRepository _repository;
  final VoiceRecorder _voiceRecorder;
  final DashboardRefreshNotifier _refreshNotifier;

  InputStep _step = InputStep.entry;
  bool _isLoadingMeta = false;
  bool _isBusy = false;
  bool _isRecording = false;
  bool _aiUnavailableOffer = false;
  bool _duplicateRejected = false;
  String? _errorMessage;
  String? _infoMessage;

  List<AccountModel> _accounts = const [];
  List<CategoryModel> _categories = const [];
  String? _selectedAccountId;

  String _rawText = '';
  String _voiceText = '';
  String? _voiceProvider;
  String? _voiceMessage;
  String _lastInputMethod = 'text';

  List<String> _splitParts = const [];
  List<TransactionModel> _draftTransactions = const [];
  List<ClarificationModel> _openClarifications = const [];
  DuplicateWarning? _duplicateWarning;
  List<TransactionModel> _savedTransactions = const [];

  // Nilai formulir manual (tetap tersimpan saat berpindah antar langkah).
  String _manualType = 'expense';
  String _manualAmountText = '';
  String? _manualCategoryId;
  String _manualDescription = '';
  String _manualMerchant = '';
  DateTime _manualDate = DateTime.now();

  // --- Getter ---
  InputStep get step => _step;
  bool get isLoadingMeta => _isLoadingMeta;
  bool get isBusy => _isBusy;
  bool get isRecording => _isRecording;
  bool get aiUnavailableOffer => _aiUnavailableOffer;
  bool get duplicateRejected => _duplicateRejected;
  String? get errorMessage => _errorMessage;
  String? get infoMessage => _infoMessage;

  List<AccountModel> get accounts => _accounts;
  List<CategoryModel> get categories => _categories;
  String? get selectedAccountId => _selectedAccountId;

  String get rawText => _rawText;
  String get voiceText => _voiceText;
  String? get voiceProvider => _voiceProvider;
  String? get voiceMessage => _voiceMessage;

  List<String> get splitParts => _splitParts;
  List<TransactionModel> get draftTransactions => _draftTransactions;
  List<ClarificationModel> get openClarifications => _openClarifications;
  ClarificationModel? get currentClarification =>
      _openClarifications.isNotEmpty ? _openClarifications.first : null;
  DuplicateWarning? get duplicateWarning => _duplicateWarning;
  List<TransactionModel> get savedTransactions => _savedTransactions;

  String get manualType => _manualType;
  String get manualAmountText => _manualAmountText;
  String? get manualCategoryId => _manualCategoryId;
  String get manualDescription => _manualDescription;
  String get manualMerchant => _manualMerchant;
  DateTime get manualDate => _manualDate;

  List<CategoryModel> get manualCategoriesForType =>
      _categories.where((c) => c.kind == _manualType && !c.isArchived).toList();

  /// Muat akun dan kategori pengguna. Aman dipanggil saat layar dibuka.
  Future<void> loadMetadata() async {
    _isLoadingMeta = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final results = await Future.wait([
        _repository.fetchAccounts(),
        _repository.fetchCategories(),
      ]);
      _accounts = results[0] as List<AccountModel>;
      _categories = results[1] as List<CategoryModel>;
      if (_accounts.isNotEmpty &&
          (_selectedAccountId == null ||
              !_accounts.any((a) => a.id == _selectedAccountId))) {
        _selectedAccountId = _accounts.first.id;
      }
      _syncManualCategory();
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage =
          'Tidak dapat memuat daftar akun dan kategori. Mohon coba lagi.';
    } finally {
      _isLoadingMeta = false;
      notifyListeners();
    }
  }

  /// Buat akun cepat bila pengguna baru belum memiliki akun sama sekali.
  Future<bool> createQuickAccount({
    required String name,
    String type = 'cash',
    int openingBalanceMinor = 0,
  }) async {
    _setBusy(true);
    try {
      final account = await _repository.createAccount(
        name: name,
        type: type,
        openingBalanceMinor: openingBalanceMinor,
      );
      _accounts = [..._accounts, account];
      _selectedAccountId = account.id;
      _infoMessage = "Akun '${account.name}' siap dipakai.";
      return true;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      return false;
    } finally {
      _setBusy(false);
    }
  }

  void setSelectedAccountId(String? accountId) {
    _selectedAccountId = accountId;
    notifyListeners();
  }

  void updateRawText(String text) {
    _rawText = text;
  }

  void updateVoiceText(String text) {
    _voiceText = text;
  }

  void setManualType(String type) {
    if (_manualType == type) return;
    _manualType = type;
    _syncManualCategory();
    notifyListeners();
  }

  void setManualAmountText(String value) {
    _manualAmountText = value;
  }

  void setManualCategoryId(String? categoryId) {
    _manualCategoryId = categoryId;
    notifyListeners();
  }

  void setManualDescription(String value) {
    _manualDescription = value;
  }

  void setManualMerchant(String value) {
    _manualMerchant = value;
  }

  void setManualDate(DateTime date) {
    _manualDate = date;
    notifyListeners();
  }

  void _syncManualCategory() {
    final matching = manualCategoriesForType;
    if (_manualCategoryId != null &&
        !matching.any((c) => c.id == _manualCategoryId)) {
      _manualCategoryId = null;
    }
  }

  /// Buka formulir manual dengan membawa teks/deskripsi yang sudah diketik.
  void openManualFallback({String? prefillDescription}) {
    _errorMessage = null;
    _aiUnavailableOffer = false;
    final candidate = (prefillDescription ?? _rawText).trim();
    if (candidate.isNotEmpty && _manualDescription.trim().isEmpty) {
      _manualDescription = candidate;
    }
    _step = InputStep.manualForm;
    notifyListeners();
  }

  void backToEntry() {
    _errorMessage = null;
    _infoMessage = null;
    _duplicateRejected = false;
    _step = InputStep.entry;
    notifyListeners();
  }

  void clearMessages() {
    if (_errorMessage != null || _infoMessage != null) {
      _errorMessage = null;
      _infoMessage = null;
      notifyListeners();
    }
  }

  // ---------------------------------------------------------------------------
  // Input Suara (STT)
  // ---------------------------------------------------------------------------

  /// Mulai atau hentikan rekaman suara.
  ///
  /// Jika izin mikrofon ditolak, aplikasi tetap menampilkan pesan ramah dan
  /// input teks/manual tetap bisa dipakai seperti biasa.
  Future<void> toggleRecording() async {
    if (_isBusy) return;

    if (_isRecording) {
      await _stopAndTranscribe();
      return;
    }

    _errorMessage = null;
    _infoMessage = null;

    final permission = await _voiceRecorder.requestPermission();
    if (permission != MicPermissionState.granted) {
      _errorMessage = permission == MicPermissionState.permanentlyDenied
          ? 'Izin mikrofon ditolak permanen. Anda tetap bisa mencatat lewat teks, atau aktifkan izin di pengaturan perangkat.'
          : 'Izin mikrofon diperlukan untuk merekam suara. Anda tetap bisa mencatat lewat teks.';
      notifyListeners();
      return;
    }

    try {
      await _voiceRecorder.startRecording();
      _isRecording = true;
      _infoMessage = 'Sedang merekam... Ketuk lagi tombol mikrofon untuk selesai.';
      notifyListeners();
    } catch (_) {
      _isRecording = false;
      _errorMessage =
          'Tidak dapat memulai rekaman suara. Silakan catat lewat input teks.';
      notifyListeners();
    }
  }

  Future<void> cancelRecording() async {
    if (!_isRecording) return;
    await _voiceRecorder.cancelRecording();
    _isRecording = false;
    _infoMessage = null;
    notifyListeners();
  }

  Future<void> _stopAndTranscribe() async {
    _isRecording = false;
    _setBusy(true);
    String? audioPath;
    try {
      audioPath = await _voiceRecorder.stopRecording();
      if (audioPath == null || audioPath.isEmpty) {
        _errorMessage =
            'Rekaman suara tidak ditemukan. Mohon coba lagi atau ketik teks.';
        return;
      }

      final filename = audioPath.split(Platform.pathSeparator).last;
      final result = await _repository.transcribeAudio(
        filePath: audioPath,
        filename: filename.isNotEmpty ? filename : 'rekaman.wav',
      );

      _voiceText = result.text;
      _voiceProvider = result.provider;
      _voiceMessage = result.message;
      _lastInputMethod = 'voice';
      _infoMessage = null;
      _step = InputStep.voiceReview;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage =
          'Gagal memproses rekaman suara. Silakan coba lagi atau ketik teks.';
    } finally {
      if (audioPath != null && audioPath.isNotEmpty) {
        final file = File(audioPath);
        if (file.existsSync()) {
          try {
            await file.delete();
          } catch (_) {
            // Abaikan error hapus file sementara.
          }
        }
      }
      _setBusy(false);
    }
  }

  /// Setelah pengguna mengoreksi teks suara, kirim teks tersebut ke alur teks.
  Future<void> submitReviewedVoiceText(String correctedText) async {
    _voiceText = correctedText.trim();
    _rawText = _voiceText;
    await submitText(_voiceText, split: false);
  }

  // ---------------------------------------------------------------------------
  // Input Teks -> Draf -> Klarifikasi -> Konfirmasi
  // ---------------------------------------------------------------------------

  Future<void> submitText(String text, {bool split = false}) async {
    final cleaned = text.trim();
    if (cleaned.isEmpty) {
      _errorMessage = 'Mohon tulis transaksi terlebih dahulu.';
      notifyListeners();
      return;
    }

    if (_accounts.isEmpty) {
      _errorMessage =
          'Belum ada akun yang bisa dipakai. Buat akun terlebih dahulu.';
      notifyListeners();
      return;
    }

    _rawText = cleaned;
    _aiUnavailableOffer = false;
    _duplicateRejected = false;
    _setBusy(true);

    try {
      final result = await _repository.createFromText(
        text: cleaned,
        accountId: _selectedAccountId,
        split: split,
      );

      if (result.status == 'not_a_transaction') {
        _errorMessage = result.message ??
            "Teks tersebut kelihatan bukan transaksi. Contoh: 'beli bakso 5000'.";
        _step = InputStep.entry;
        return;
      }

      if (result.status == 'needs_split') {
        _splitParts = result.parts;
        _infoMessage = result.message;
        _step = InputStep.splitPrompt;
        return;
      }

      _draftTransactions = result.transactions.isNotEmpty
          ? List<TransactionModel>.from(result.transactions)
          : (result.transaction != null ? [result.transaction!] : []);
      _duplicateWarning = result.duplicateWarning;
      _splitParts = result.parts;

      // Bila lebih dari 1 draf dibuat (hasil split), ambil klarifikasi per transaksi
      // agar setiap jawaban selalu dikirim ke id transaksi yang tepat.
      if (_draftTransactions.length > 1 && result.clarifications.isNotEmpty) {
        final combined = <ClarificationModel>[];
        for (final tx in _draftTransactions) {
          final items = await _repository.fetchClarifications(tx.id);
          combined.addAll(items.where((c) => !c.isAnswered));
        }
        _openClarifications = combined;
      } else {
        final defaultTxId =
            _draftTransactions.isNotEmpty ? _draftTransactions.first.id : null;
        _openClarifications = result.clarifications
            .where((c) => !c.isAnswered)
            .map((c) => c.copyWith(transactionId: c.transactionId ?? defaultTxId))
            .toList();
      }

      if (_openClarifications.isNotEmpty) {
        _infoMessage = result.message;
        _step = InputStep.clarification;
      } else {
        _infoMessage = result.message;
        _step = InputStep.confirm;
      }
    } on ApiException catch (error) {
      _errorMessage = error.message;
      if (error.isAiUnavailable || error.isRateLimited) {
        _aiUnavailableOffer = true;
      }
    } catch (_) {
      _errorMessage =
          'Gagal menganalisis teks transaksi. Anda bisa mencoba lagi atau memakai input manual.';
      _aiUnavailableOffer = true;
    } finally {
      _setBusy(false);
    }
  }

  /// Jawab pertanyaan klarifikasi yang sedang ditampilkan.
  Future<void> answerCurrentClarification(String answer) async {
    final target = currentClarification;
    if (target == null) return;

    final cleaned = answer.trim();
    if (cleaned.isEmpty) {
      _errorMessage = 'Mohon isi atau pilih jawaban terlebih dahulu.';
      notifyListeners();
      return;
    }

    final txId = target.transactionId ??
        (_draftTransactions.isNotEmpty ? _draftTransactions.first.id : null);
    if (txId == null) {
      _errorMessage = 'Transaksi tidak ditemukan.';
      notifyListeners();
      return;
    }

    _setBusy(true);
    try {
      final result = await _repository.answerClarification(
        transactionId: txId,
        clarificationId: target.id,
        answer: cleaned,
      );

      // Perbarui draf terkait di memori tanpa kehilangan draf lain.
      _draftTransactions = _draftTransactions
          .map((tx) => tx.id == result.transaction.id ? result.transaction : tx)
          .toList();

      _openClarifications =
          _openClarifications.where((c) => c.id != target.id).toList();
      _infoMessage = result.message;

      if (target.field == 'duplicate' &&
          result.clarification.answer?.toLowerCase() == 'tidak') {
        _duplicateRejected = true;
        _step = InputStep.confirm;
        return;
      }

      if (_openClarifications.isEmpty) {
        _step = InputStep.confirm;
      } else {
        _step = InputStep.clarification;
      }
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Gagal menyimpan jawaban. Mohon coba lagi.';
    } finally {
      _setBusy(false);
    }
  }

  /// Ubah kantong/akun sumber dana pada draf sebelum dikonfirmasi.
  Future<void> updateDraftAccount(String transactionId, String accountId) async {
    _setBusy(true);
    try {
      final updated = await _repository.updateTransaction(
        transactionId: transactionId,
        accountId: accountId,
      );
      _draftTransactions = _draftTransactions
          .map((tx) => tx.id == updated.id ? updated : tx)
          .toList();
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Gagal mengganti kantong sumber dana.';
    } finally {
      _setBusy(false);
    }
  }

  /// Konfirmasi dan simpan seluruh draf yang sudah siap.
  Future<void> confirmDrafts() async {
    if (_draftTransactions.isEmpty) return;

    if (_duplicateRejected) {
      _errorMessage =
          'Draf ini sudah ditandai sebagai duplikat. Silakan hapus draf untuk membatalkan.';
      notifyListeners();
      return;
    }

    _setBusy(true);
    try {
      final saved = <TransactionModel>[];
      for (final draft in _draftTransactions) {
        final tx = await _repository.confirmTransaction(draft.id, save: true);
        saved.add(tx);
      }
      _savedTransactions = saved;
      _refreshNotifier.notifyTransactionSaved();
      _step = InputStep.success;
      _infoMessage = saved.length > 1
          ? '${saved.length} transaksi berhasil disimpan.'
          : 'Transaksi berhasil disimpan.';
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Gagal menyimpan transaksi. Mohon coba lagi.';
    } finally {
      _setBusy(false);
    }
  }

  /// Hapus satu draf tertentu dari daftar draf yang belum disimpan.
  Future<void> removeDraft(String transactionId) async {
    final targetIndex =
        _draftTransactions.indexWhere((tx) => tx.id == transactionId);
    if (targetIndex == -1) return;

    final target = _draftTransactions[targetIndex];
    _setBusy(true);
    try {
      if (!target.isCounted) {
        try {
          await _repository.deleteTransaction(target.id);
        } on ApiException {
          // Lanjutkan menghapus dari state lokal agar pengguna tidak buntu.
        }
      }
      _draftTransactions = _draftTransactions
          .where((tx) => tx.id != transactionId)
          .toList();
      _openClarifications = _openClarifications
          .where((c) => c.transactionId != transactionId)
          .toList();

      if (_draftTransactions.isEmpty) {
        _duplicateWarning = null;
        _duplicateRejected = false;
        _splitParts = const [];
        _infoMessage = 'Semua draf dibatalkan.';
        _step = InputStep.entry;
      } else {
        _infoMessage =
            'Draf dihapus. ${_draftTransactions.length} transaksi tersisa.';
      }
    } finally {
      _setBusy(false);
    }
  }

  /// Hapus draf yang belum disimpan dan kembali ke layar input.
  Future<void> discardDrafts() async {
    _setBusy(true);
    try {
      for (final draft in _draftTransactions) {
        if (!draft.isCounted) {
          try {
            await _repository.deleteTransaction(draft.id);
          } on ApiException {
            // Lanjutkan membersihkan state lokal.
          }
        }
      }
      _draftTransactions = const [];
      _openClarifications = const [];
      _duplicateWarning = null;
      _duplicateRejected = false;
      _splitParts = const [];
      _infoMessage = 'Draf dibatalkan.';
      _step = InputStep.entry;
    } finally {
      _setBusy(false);
    }
  }

  // ---------------------------------------------------------------------------
  // Input Manual (jalur cadangan saat AI tidak tersedia)
  // ---------------------------------------------------------------------------

  Future<void> submitManual() async {
    final accountId = _selectedAccountId;
    if (accountId == null || accountId.isEmpty) {
      _errorMessage = 'Mohon pilih akun terlebih dahulu.';
      notifyListeners();
      return;
    }

    final digits = _manualAmountText.replaceAll(RegExp(r'[^0-9]'), '');
    final amountMinor = int.tryParse(digits);
    if (amountMinor == null || amountMinor <= 0) {
      _errorMessage = 'Jumlah transaksi harus berupa angka lebih dari nol.';
      notifyListeners();
      return;
    }

    _setBusy(true);
    try {
      final idempotencyKey =
          'm_${DateTime.now().microsecondsSinceEpoch}_$amountMinor';
      final tx = await _repository.createManualTransaction(
        accountId: accountId,
        categoryId: _manualCategoryId,
        type: _manualType,
        amountMinor: amountMinor,
        occurredAt: _manualDate,
        description: _manualDescription,
        merchant: _manualMerchant,
        rawInput: _rawText.isNotEmpty ? _rawText : null,
        inputMethod: _lastInputMethod == 'voice' ? 'voice' : 'manual',
        confirm: true,
        idempotencyKey: idempotencyKey,
      );
      _savedTransactions = [tx];
      _refreshNotifier.notifyTransactionSaved();
      _infoMessage = 'Transaksi berhasil disimpan.';
      _step = InputStep.success;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Gagal menyimpan transaksi. Mohon coba lagi.';
    } finally {
      _setBusy(false);
    }
  }

  /// Reset alur untuk mencatat transaksi baru.
  void startNew() {
    _rawText = '';
    _voiceText = '';
    _voiceProvider = null;
    _voiceMessage = null;
    _lastInputMethod = 'text';
    _splitParts = const [];
    _draftTransactions = const [];
    _openClarifications = const [];
    _duplicateWarning = null;
    _duplicateRejected = false;
    _savedTransactions = const [];
    _aiUnavailableOffer = false;
    _errorMessage = null;
    _infoMessage = null;
    _manualType = 'expense';
    _manualAmountText = '';
    _manualCategoryId = null;
    _manualDescription = '';
    _manualMerchant = '';
    _manualDate = DateTime.now();
    _step = InputStep.entry;
    notifyListeners();
  }

  void _setBusy(bool value) {
    _isBusy = value;
    if (value) {
      _errorMessage = null;
    }
    notifyListeners();
  }

  @override
  void dispose() {
    _voiceRecorder.dispose();
    super.dispose();
  }
}
