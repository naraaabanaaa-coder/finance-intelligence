import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/transaction.dart';

/// Akses endpoint akun, kategori, transaksi, transkripsi, dan ringkasan dashboard.
class TransactionRepository {
  TransactionRepository({required this._apiClient});

  final ApiClient _apiClient;

  ApiException _mapError(DioException error) {
    final wrapped = error.error;
    if (wrapped is ApiException) {
      return wrapped;
    }
    return ApiException.fromDioException(error);
  }

  Future<List<AccountModel>> fetchAccounts({
    bool includeArchived = false,
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/accounts',
        queryParameters: {
          if (includeArchived) 'include_archived': true,
          'limit': 500,
        },
      );
      final items = response.data?['items'];
      if (items is! List) return const [];
      return items
          .whereType<Map<String, dynamic>>()
          .map(AccountModel.fromJson)
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountModel> createAccount({
    required String name,
    String type = 'cash',
    int openingBalanceMinor = 0,
    String? icon,
    String? color,
    String? description,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/accounts',
        data: {
          'name': name.trim(),
          'type': type,
          'opening_balance_minor': openingBalanceMinor,
          if (icon != null && icon.trim().isNotEmpty) 'icon': icon.trim(),
          if (color != null && color.trim().isNotEmpty) 'color': color.trim(),
          if (description != null && description.trim().isNotEmpty)
            'description': description.trim(),
        },
      );
      return AccountModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountModel> updateAccount({
    required String accountId,
    String? name,
    String? type,
    int? openingBalanceMinor,
    String? icon,
    bool updateIcon = false,
    String? color,
    bool updateColor = false,
    String? description,
    bool updateDescription = false,
  }) async {
    try {
      final data = <String, dynamic>{
        if (name != null) 'name': name.trim(),
        'type': ?type,
        'opening_balance_minor': ?openingBalanceMinor,
        if (updateIcon)
          'icon': (icon != null && icon.trim().isNotEmpty) ? icon.trim() : null,
        if (updateColor)
          'color':
              (color != null && color.trim().isNotEmpty) ? color.trim() : null,
        if (updateDescription)
          'description': (description != null && description.trim().isNotEmpty)
              ? description.trim()
              : null,
      };
      final response = await _apiClient.dio.patch<Map<String, dynamic>>(
        '/accounts/$accountId',
        data: data,
      );
      return AccountModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountModel> archiveAccount(String accountId) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/accounts/$accountId/archive',
      );
      return AccountModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountModel> unarchiveAccount(String accountId) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/accounts/$accountId/unarchive',
      );
      return AccountModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<List<AccountModel>> ensureDefaultPockets() async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/accounts/ensure-default-pockets',
      );
      final items = response.data?['items'];
      if (items is! List) return const [];
      return items
          .whereType<Map<String, dynamic>>()
          .map(AccountModel.fromJson)
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountActivityModel> fetchAccountActivity(String accountId) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/accounts/$accountId/activity',
      );
      return AccountActivityModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<List<AccountTransferModel>> fetchTransfers({
    String? accountId,
    String? type,
    int limit = 100,
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/transfers',
        queryParameters: {
          if (accountId != null && accountId.isNotEmpty)
            'account_id': accountId,
          if (type != null && type.isNotEmpty) 'type': type,
          'limit': limit,
        },
      );
      final items = response.data?['items'];
      if (items is! List) return const [];
      return items
          .whereType<Map<String, dynamic>>()
          .map(AccountTransferModel.fromJson)
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountTransferModel> createTransfer({
    required String fromAccountId,
    required String toAccountId,
    required int amountMinor,
    required DateTime occurredAt,
    String transferType = 'transfer',
    String? description,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/transfers',
        data: {
          'from_account_id': fromAccountId,
          'to_account_id': toAccountId,
          'amount_minor': amountMinor,
          'transfer_type': transferType,
          'occurred_at': occurredAt.toIso8601String(),
          if (description != null && description.trim().isNotEmpty)
            'description': description.trim(),
        },
      );
      return AccountTransferModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AccountTransferModel> updateTransfer({
    required String transferId,
    String? fromAccountId,
    String? toAccountId,
    int? amountMinor,
    String? transferType,
    DateTime? occurredAt,
    String? description,
    bool updateDescription = false,
  }) async {
    try {
      final response = await _apiClient.dio.patch<Map<String, dynamic>>(
        '/transfers/$transferId',
        data: {
          'from_account_id': ?fromAccountId,
          'to_account_id': ?toAccountId,
          'amount_minor': ?amountMinor,
          'transfer_type': ?transferType,
          if (occurredAt != null) 'occurred_at': occurredAt.toIso8601String(),
          if (updateDescription)
            'description':
                (description != null && description.trim().isNotEmpty)
                    ? description.trim()
                    : null,
        },
      );
      return AccountTransferModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<void> deleteTransfer(String transferId) async {
    try {
      await _apiClient.dio.delete<void>('/transfers/$transferId');
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<TransactionModel> updateTransaction({
    required String transactionId,
    String? accountId,
    String? categoryId,
    String? type,
    int? amountMinor,
    DateTime? occurredAt,
    String? description,
    String? merchant,
  }) async {
    try {
      final response = await _apiClient.dio.patch<Map<String, dynamic>>(
        '/transactions/$transactionId',
        data: {
          'account_id': ?accountId,
          'category_id': ?categoryId,
          'type': ?type,
          'amount_minor': ?amountMinor,
          if (occurredAt != null) 'occurred_at': occurredAt.toIso8601String(),
          'description': ?description,
          'merchant': ?merchant,
        },
      );
      return TransactionModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<List<CategoryModel>> fetchCategories({String? kind}) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/categories',
        queryParameters: kind != null ? {'kind': kind} : null,
      );
      final items = response.data?['items'];
      if (items is! List) return const [];
      return items
          .whereType<Map<String, dynamic>>()
          .map(CategoryModel.fromJson)
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Kirim berkas audio ke backend untuk diubah menjadi teks saja.
  ///
  /// Endpoint ini tidak menyimpan apa pun; hasilnya wajib dikoreksi pengguna.
  Future<TranscriptionModel> transcribeAudio({
    required String filePath,
    String filename = 'rekaman.wav',
  }) async {
    try {
      final formData = FormData.fromMap({
        'file': await MultipartFile.fromFile(filePath, filename: filename),
      });
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/transactions/transcribe',
        data: formData,
        options: Options(
          contentType: 'multipart/form-data',
          receiveTimeout: const Duration(seconds: 120),
        ),
      );
      return TranscriptionModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Ubah teks bebas menjadi draf transaksi.
  ///
  /// `confirm` sengaja selalu `false` supaya tidak ada transaksi tersimpan
  /// tanpa konfirmasi eksplisit dari pengguna.
  Future<FromTextResult> createFromText({
    required String text,
    String? accountId,
    bool split = false,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/transactions/from-text',
        data: {
          'text': text.trim(),
          if (accountId != null && accountId.isNotEmpty)
            'account_id': accountId,
          'confirm': false,
          'split': split,
        },
        options: Options(receiveTimeout: const Duration(seconds: 45)),
      );
      return FromTextResult.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Ambil daftar pertanyaan klarifikasi milik satu transaksi.
  Future<List<ClarificationModel>> fetchClarifications(
    String transactionId,
  ) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/transactions/$transactionId/clarifications',
      );
      final items = response.data?['items'];
      if (items is! List) return const [];
      return items
          .whereType<Map<String, dynamic>>()
          .map(
            (item) => ClarificationModel.fromJson(
              item,
              transactionId: transactionId,
            ),
          )
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Jawab satu pertanyaan klarifikasi.
  Future<ClarificationAnswerResult> answerClarification({
    required String transactionId,
    required String clarificationId,
    required String answer,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/transactions/$transactionId/clarifications/$clarificationId/answer',
        data: {'answer': answer.trim()},
      );
      return ClarificationAnswerResult.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Konfirmasi dan simpan draf transaksi.
  Future<TransactionModel> confirmTransaction(
    String transactionId, {
    bool save = true,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/transactions/$transactionId/confirm',
        data: {'save': save},
      );
      return TransactionModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Hapus draf transaksi (misalnya saat pengguna membatalkan atau menandai duplikat).
  Future<void> deleteTransaction(String transactionId) async {
    try {
      await _apiClient.dio.delete<void>('/transactions/$transactionId');
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Buat transaksi manual (jalur cadangan saat AI tidak tersedia).
  Future<TransactionModel> createManualTransaction({
    required String accountId,
    required String type,
    required int amountMinor,
    required DateTime occurredAt,
    String? categoryId,
    String? description,
    String? merchant,
    String? rawInput,
    String inputMethod = 'manual',
    bool confirm = true,
    String? idempotencyKey,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/transactions',
        data: {
          'account_id': accountId,
          if (categoryId != null && categoryId.isNotEmpty)
            'category_id': categoryId,
          'type': type,
          'amount_minor': amountMinor,
          'occurred_at': occurredAt.toIso8601String(),
          if (description != null && description.trim().isNotEmpty)
            'description': description.trim(),
          if (merchant != null && merchant.trim().isNotEmpty)
            'merchant': merchant.trim(),
          if (rawInput != null && rawInput.trim().isNotEmpty)
            'raw_input': rawInput.trim(),
          'input_method': inputMethod,
          'confirm': confirm,
        },
        options: idempotencyKey != null
            ? Options(headers: {'Idempotency-Key': idempotencyKey})
            : null,
      );
      return TransactionModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Ambil ringkasan dashboard bulan ini untuk menyegarkan beranda.
  Future<DashboardSummarySnapshot> fetchSummarySnapshot({
    String period = 'bulan-ini',
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/dashboard/summary',
        queryParameters: {'period': period},
      );
      return DashboardSummarySnapshot.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }
}
