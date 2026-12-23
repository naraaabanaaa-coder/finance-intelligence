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

  Future<List<AccountModel>> fetchAccounts() async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/accounts',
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
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/accounts',
        data: {
          'name': name.trim(),
          'type': type,
          'opening_balance_minor': openingBalanceMinor,
        },
      );
      return AccountModel.fromJson(response.data!);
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
