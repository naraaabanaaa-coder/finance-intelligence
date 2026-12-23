import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/models/analysis.dart';

/// Akses endpoint analisis pengeluaran (Tahap 15).
class AnalysisRepository {
  AnalysisRepository({required this._apiClient});

  final ApiClient _apiClient;

  ApiException _mapError(DioException error) {
    final wrapped = error.error;
    if (wrapped is ApiException) {
      return wrapped;
    }
    return ApiException.fromDioException(error);
  }

  Future<SpendingAnalysisModel> fetchSpending({
    String period = '3-bulan',
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/analysis/spending',
        queryParameters: {'period': period},
      );
      return SpendingAnalysisModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<AnomaliesModel> fetchAnomalies({
    String period = '3-bulan',
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/analysis/anomalies',
        queryParameters: {'period': period},
      );
      return AnomaliesModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<SavingsModel> fetchSavings({
    String period = '3-bulan',
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/analysis/savings',
        queryParameters: {'period': period},
      );
      return SavingsModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }
}
