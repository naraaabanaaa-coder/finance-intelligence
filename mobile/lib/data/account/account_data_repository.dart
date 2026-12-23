import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/api/api_client.dart';

/// Akses endpoint ekspor data dan penghapusan akun (Tahap 17).
class AccountDataRepository {
  AccountDataRepository({required this._apiClient});

  final ApiClient _apiClient;

  ApiException _mapError(DioException error) {
    final wrapped = error.error;
    if (wrapped is ApiException) {
      return wrapped;
    }
    return ApiException.fromDioException(error);
  }

  Future<String> exportTransactionsCsv() async {
    try {
      final response = await _apiClient.dio.get<String>(
        '/export/transactions.csv',
        options: Options(responseType: ResponseType.plain),
      );
      return response.data ?? '';
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<Map<String, dynamic>> exportBackupJson() async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/export/backup',
      );
      return response.data ?? const <String, dynamic>{};
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<void> deleteAccount() async {
    try {
      await _apiClient.dio.delete<Map<String, dynamic>>('/account');
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }
}
