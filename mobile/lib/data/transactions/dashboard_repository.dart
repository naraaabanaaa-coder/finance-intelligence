import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';

/// Akses endpoint dashboard: ringkasan, rincian kategori, tren, dan daftar
/// transaksi.
///
/// Semua angka datang dari backend. Modul ini tidak menghitung apa pun.
class DashboardRepository {
  DashboardRepository({required this._apiClient});

  final ApiClient _apiClient;

  ApiException _mapError(DioException error) {
    final wrapped = error.error;
    if (wrapped is ApiException) {
      return wrapped;
    }
    return ApiException.fromDioException(error);
  }

  /// Ringkasan keuangan untuk satu periode.
  Future<DashboardSummaryModel> fetchSummary({String period = 'bulan-ini'}) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/dashboard/summary',
        queryParameters: {'period': period},
      );
      return DashboardSummaryModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Rincian jumlah per kategori (default: pengeluaran).
  Future<CategoryBreakdownModelResult> fetchByCategory({
    String period = 'bulan-ini',
    String type = 'expense',
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/dashboard/by-category',
        queryParameters: {'period': period, 'type': type},
      );
      return CategoryBreakdownModelResult.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Deret waktu untuk digambar di grafik.
  Future<TrendModel> fetchTrend({
    String period = 'bulan-ini',
    String? granularity,
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/dashboard/trend',
        queryParameters: {
          'period': period,
          if (granularity != null && granularity.isNotEmpty) 'granularity': granularity,
        },
      );
      return TrendModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Daftar transaksi dengan filter dan pencarian.
  Future<TransactionPageModel> fetchTransactions({
    String? from,
    String? to,
    String? type,
    String? categoryId,
    String? accountId,
    String? status,
    String? query,
    int limit = 50,
    int offset = 0,
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/transactions',
        queryParameters: {
          if (from != null && from.isNotEmpty) 'from': from,
          if (to != null && to.isNotEmpty) 'to': to,
          if (type != null && type.isNotEmpty) 'type': type,
          if (categoryId != null && categoryId.isNotEmpty)
            'category_id': categoryId,
          if (accountId != null && accountId.isNotEmpty) 'account_id': accountId,
          if (status != null && status.isNotEmpty) 'status': status,
          if (query != null && query.isNotEmpty) 'q': query,
          'limit': limit,
          'offset': offset,
        },
      );
      return TransactionPageModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Hapus transaksi milik pengguna (baik draf maupun tersimpan).
  Future<void> deleteTransaction(String transactionId) async {
    try {
      await _apiClient.dio.delete<void>('/transactions/$transactionId');
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }
}
