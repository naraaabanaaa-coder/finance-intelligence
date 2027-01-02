import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/models/monthly_plan.dart';

/// Akses endpoint perencanaan bulanan dan realisasi uang masuk/keluar.
class MonthlyPlanRepository {
  MonthlyPlanRepository({required this._apiClient});

  final ApiClient _apiClient;

  ApiException _mapError(DioException error) {
    final wrapped = error.error;
    if (wrapped is ApiException) {
      return wrapped;
    }
    return ApiException.fromDioException(error);
  }

  Future<List<MonthlyPlanOverviewModel>> listPlans() async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>('/plans');
      final items = response.data?['items'];
      if (items is! List) return const [];
      return items
          .whereType<Map<String, dynamic>>()
          .map(MonthlyPlanOverviewModel.fromJson)
          .toList();
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  /// Ambil rencana berdasarkan tahun & bulan. Mengembalikan `null` bila 404.
  Future<MonthlyPlanDetailModel?> getPlanByMonth({
    required int year,
    required int month,
  }) async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/plans/by-month/$year/$month',
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      final mapped = _mapError(error);
      if (mapped.statusCode == 404) {
        return null;
      }
      throw mapped;
    }
  }

  Future<MonthlyPlanDetailModel> createPlan({
    required int year,
    required int month,
    String? title,
    String? notes,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/plans',
        data: {
          'year': year,
          'month': month,
          if (title != null && title.trim().isNotEmpty) 'title': title.trim(),
          if (notes != null && notes.trim().isNotEmpty) 'notes': notes.trim(),
        },
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> updatePlan({
    required String planId,
    String? title,
    bool updateTitle = false,
    String? notes,
    bool updateNotes = false,
  }) async {
    try {
      final response = await _apiClient.dio.patch<Map<String, dynamic>>(
        '/plans/$planId',
        data: {
          if (updateTitle)
            'title':
                (title != null && title.trim().isNotEmpty) ? title.trim() : null,
          if (updateNotes)
            'notes':
                (notes != null && notes.trim().isNotEmpty) ? notes.trim() : null,
        },
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<void> deletePlan(String planId) async {
    try {
      await _apiClient.dio.delete<void>('/plans/$planId');
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<CopyItemsResult> copyFromMonth({
    required String planId,
    required int sourceYear,
    required int sourceMonth,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/plans/$planId/copy-from',
        data: {
          'source_year': sourceYear,
          'source_month': sourceMonth,
        },
      );
      return CopyItemsResult.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> addItem({
    required String planId,
    required String accountId,
    required String type,
    required String name,
    required int plannedAmountMinor,
    String? categoryId,
    String? notes,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/plans/$planId/items',
        data: {
          'account_id': accountId,
          'type': type,
          'name': name.trim(),
          'planned_amount_minor': plannedAmountMinor,
          if (categoryId != null && categoryId.isNotEmpty)
            'category_id': categoryId,
          if (notes != null && notes.trim().isNotEmpty) 'notes': notes.trim(),
        },
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<PlanParseAIResult> parseBudgetWithAI({
    required String planId,
    required String text,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/plans/$planId/items/parse-ai',
        data: {'text': text.trim()},
      );
      return PlanParseAIResult.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> addItemsBatch({
    required String planId,
    required List<Map<String, dynamic>> items,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/plans/$planId/items/batch',
        data: {'items': items},
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> updateItem({
    required String planId,
    required String itemId,
    String? accountId,
    String? categoryId,
    bool updateCategory = false,
    String? type,
    String? name,
    int? plannedAmountMinor,
    String? notes,
    bool updateNotes = false,
  }) async {
    try {
      final response = await _apiClient.dio.patch<Map<String, dynamic>>(
        '/plans/$planId/items/$itemId',
        data: {
          'account_id': ?accountId,
          if (updateCategory)
            'category_id': (categoryId != null && categoryId.isNotEmpty)
                ? categoryId
                : null,
          'type': ?type,
          if (name != null) 'name': name.trim(),
          'planned_amount_minor': ?plannedAmountMinor,
          if (updateNotes)
            'notes':
                (notes != null && notes.trim().isNotEmpty) ? notes.trim() : null,
        },
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> deleteItem({
    required String planId,
    required String itemId,
  }) async {
    try {
      final response = await _apiClient.dio.delete<Map<String, dynamic>>(
        '/plans/$planId/items/$itemId',
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> addRealization({
    required String planId,
    required int amountMinor,
    String? planItemId,
    String? accountId,
    String? type,
    DateTime? occurredOn,
    String? description,
  }) async {
    try {
      final response = await _apiClient.dio.post<Map<String, dynamic>>(
        '/plans/$planId/realizations',
        data: {
          'amount_minor': amountMinor,
          if (planItemId != null && planItemId.isNotEmpty)
            'plan_item_id': planItemId,
          if (accountId != null && accountId.isNotEmpty)
            'account_id': accountId,
          if (type != null && type.isNotEmpty) 'type': type,
          if (occurredOn != null)
            'occurred_on': CurrencyFormatter.toIsoDate(occurredOn),
          if (description != null && description.trim().isNotEmpty)
            'description': description.trim(),
        },
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> updateRealization({
    required String planId,
    required String realizationId,
    String? planItemId,
    bool updatePlanItem = false,
    String? accountId,
    String? type,
    int? amountMinor,
    DateTime? occurredOn,
    String? description,
    bool updateDescription = false,
  }) async {
    try {
      final response = await _apiClient.dio.patch<Map<String, dynamic>>(
        '/plans/$planId/realizations/$realizationId',
        data: {
          if (updatePlanItem)
            'plan_item_id': (planItemId != null && planItemId.isNotEmpty)
                ? planItemId
                : null,
          'account_id': ?accountId,
          'type': ?type,
          'amount_minor': ?amountMinor,
          if (occurredOn != null)
            'occurred_on': CurrencyFormatter.toIsoDate(occurredOn),
          if (updateDescription)
            'description': (description != null && description.trim().isNotEmpty)
                ? description.trim()
                : null,
        },
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<MonthlyPlanDetailModel> deleteRealization({
    required String planId,
    required String realizationId,
  }) async {
    try {
      final response = await _apiClient.dio.delete<Map<String, dynamic>>(
        '/plans/$planId/realizations/$realizationId',
      );
      return MonthlyPlanDetailModel.fromJson(response.data!);
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }
}
