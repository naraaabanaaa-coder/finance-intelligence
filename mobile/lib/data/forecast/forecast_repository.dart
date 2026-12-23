import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/models/forecast.dart';

/// Akses endpoint prediksi arus kas dan pola berulang (Tahap 16).
class ForecastRepository {
  ForecastRepository({required this._apiClient});

  final ApiClient _apiClient;

  ApiException _mapError(DioException error) {
    final wrapped = error.error;
    if (wrapped is ApiException) {
      return wrapped;
    }
    return ApiException.fromDioException(error);
  }

  Future<CashflowForecastModel> fetchCashflow({String horizon = '30d'}) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/forecast/cashflow',
        queryParameters: {'horizon': horizon},
      );
      return CashflowForecastModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<RecurringListModel> fetchRecurring() async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/forecast/recurring',
      );
      return RecurringListModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<RecurringRuleModel> confirmRecurring(String ruleId) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/forecast/recurring/$ruleId/confirm',
      );
      return RecurringRuleModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<List<ForecastHistoryItemModel>> fetchHistory() async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/forecast/history',
      );
      final raw = response.data?['items'];
      if (raw is! List) return const [];
      return raw
          .whereType<Map<String, dynamic>>()
          .map(ForecastHistoryItemModel.fromJson)
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }
}
