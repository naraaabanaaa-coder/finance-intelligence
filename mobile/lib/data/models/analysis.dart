import 'package:finance_intelligence/data/models/dashboard.dart';

/// Satu butir wawasan analisis dengan penanda asal (`deterministic` / `ai`).
class InsightItemModel {
  const InsightItemModel({
    required this.text,
    required this.basis,
    this.disclaimer,
  });

  final String text;
  final String basis;
  final String? disclaimer;

  bool get isAi => basis == 'ai';

  factory InsightItemModel.fromJson(Map<String, dynamic> json) {
    return InsightItemModel(
      text: (json['text'] as String?) ?? '',
      basis: (json['basis'] as String?) ?? 'deterministic',
      disclaimer: json['disclaimer'] as String?,
    );
  }
}

class InsightsBlockModel {
  const InsightsBlockModel({
    required this.available,
    this.items = const [],
    this.reason,
  });

  final bool available;
  final List<InsightItemModel> items;
  final String? reason;

  factory InsightsBlockModel.fromJson(Map<String, dynamic> json) {
    final raw = json['items'];
    return InsightsBlockModel(
      available: (json['available'] as bool?) ?? false,
      items: raw is List
          ? raw
                .whereType<Map<String, dynamic>>()
                .map(InsightItemModel.fromJson)
                .toList()
          : const <InsightItemModel>[],
      reason: json['reason'] as String?,
    );
  }
}

class CategorySpendingTrendModel {
  const CategorySpendingTrendModel({
    required this.categoryId,
    required this.name,
    required this.amountMinor,
    required this.transactionCount,
    required this.trend,
    this.sharePercent,
    this.previousAmountMinor,
    this.changePercent,
  });

  final String? categoryId;
  final String name;
  final int amountMinor;
  final int transactionCount;
  final double? sharePercent;
  final int? previousAmountMinor;
  final double? changePercent;
  final String trend;

  factory CategorySpendingTrendModel.fromJson(Map<String, dynamic> json) {
    return CategorySpendingTrendModel(
      categoryId: json['category_id'] as String?,
      name: (json['name'] as String?) ?? 'Tanpa kategori',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      transactionCount: (json['transaction_count'] as int?) ?? 0,
      sharePercent: (json['share_percent'] as num?)?.toDouble(),
      previousAmountMinor: json['previous_amount_minor'] as int?,
      changePercent: (json['change_percent'] as num?)?.toDouble(),
      trend: (json['trend'] as String?) ?? 'insufficient_data',
    );
  }
}

class SpendingAnalysisModel {
  const SpendingAnalysisModel({
    required this.status,
    required this.period,
    required this.isComparable,
    required this.currency,
    required this.totalExpenseMinor,
    required this.byCategory,
    required this.insights,
    this.previousPeriod,
    this.comparisonNote,
    this.previousTotalExpenseMinor,
    this.largestCategory,
  });

  final String status;
  final PeriodInfoModel period;
  final PeriodInfoModel? previousPeriod;
  final bool isComparable;
  final String? comparisonNote;
  final String currency;
  final int totalExpenseMinor;
  final int? previousTotalExpenseMinor;
  final CategorySpendingTrendModel? largestCategory;
  final List<CategorySpendingTrendModel> byCategory;
  final InsightsBlockModel insights;

  bool get isInsufficientData => status == 'insufficient_data';

  factory SpendingAnalysisModel.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    final prevPeriod = json['previous_period'];
    final largest = json['largest_category'];
    final rawCats = json['by_category'];
    final insights = json['insights'] as Map<String, dynamic>?;

    return SpendingAnalysisModel(
      status: (json['status'] as String?) ?? 'insufficient_data',
      period: period != null
          ? PeriodInfoModel.fromJson(period)
          : const PeriodInfoModel(from: '', to: '', label: ''),
      previousPeriod: prevPeriod is Map<String, dynamic>
          ? PeriodInfoModel.fromJson(prevPeriod)
          : null,
      isComparable: (json['is_comparable'] as bool?) ?? false,
      comparisonNote: json['comparison_note'] as String?,
      currency: (json['currency'] as String?) ?? 'IDR',
      totalExpenseMinor: (json['total_expense_minor'] as int?) ?? 0,
      previousTotalExpenseMinor: json['previous_total_expense_minor'] as int?,
      largestCategory: largest is Map<String, dynamic>
          ? CategorySpendingTrendModel.fromJson(largest)
          : null,
      byCategory: rawCats is List
          ? rawCats
                .whereType<Map<String, dynamic>>()
                .map(CategorySpendingTrendModel.fromJson)
                .toList()
          : const <CategorySpendingTrendModel>[],
      insights: insights != null
          ? InsightsBlockModel.fromJson(insights)
          : const InsightsBlockModel(available: false),
    );
  }
}

class AnomalyItemModel {
  const AnomalyItemModel({
    required this.transactionId,
    required this.occurredAt,
    required this.amountMinor,
    required this.currency,
    required this.categoryName,
    required this.baselineAverageMinor,
    required this.ratioToBaseline,
    required this.explanation,
    required this.basis,
    this.categoryId,
    this.description,
  });

  final String transactionId;
  final DateTime occurredAt;
  final int amountMinor;
  final String currency;
  final String? categoryId;
  final String categoryName;
  final String? description;
  final int baselineAverageMinor;
  final double ratioToBaseline;
  final String explanation;
  final String basis;

  factory AnomalyItemModel.fromJson(Map<String, dynamic> json) {
    return AnomalyItemModel(
      transactionId: (json['transaction_id'] as String?) ?? '',
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      currency: (json['currency'] as String?) ?? 'IDR',
      categoryId: json['category_id'] as String?,
      categoryName: (json['category_name'] as String?) ?? 'Tanpa kategori',
      description: json['description'] as String?,
      baselineAverageMinor: (json['baseline_average_minor'] as int?) ?? 0,
      ratioToBaseline: (json['ratio_to_baseline'] as num?)?.toDouble() ?? 0,
      explanation: (json['explanation'] as String?) ?? '',
      basis: (json['basis'] as String?) ?? 'deterministic',
    );
  }
}

class AnomaliesModel {
  const AnomaliesModel({
    required this.status,
    required this.period,
    required this.currency,
    required this.items,
    required this.insights,
    this.message,
  });

  final String status;
  final PeriodInfoModel period;
  final String currency;
  final List<AnomalyItemModel> items;
  final String? message;
  final InsightsBlockModel insights;

  bool get isInsufficientData => status == 'insufficient_data';

  factory AnomaliesModel.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    final rawItems = json['items'];
    final insights = json['insights'] as Map<String, dynamic>?;

    return AnomaliesModel(
      status: (json['status'] as String?) ?? 'insufficient_data',
      period: period != null
          ? PeriodInfoModel.fromJson(period)
          : const PeriodInfoModel(from: '', to: '', label: ''),
      currency: (json['currency'] as String?) ?? 'IDR',
      items: rawItems is List
          ? rawItems
                .whereType<Map<String, dynamic>>()
                .map(AnomalyItemModel.fromJson)
                .toList()
          : const <AnomalyItemModel>[],
      message: json['message'] as String?,
      insights: insights != null
          ? InsightsBlockModel.fromJson(insights)
          : const InsightsBlockModel(available: false),
    );
  }
}

class SavingOpportunityModel {
  const SavingOpportunityModel({
    required this.categoryName,
    required this.amountMinor,
    required this.reason,
    required this.suggestion,
    required this.basis,
    this.categoryId,
  });

  final String? categoryId;
  final String categoryName;
  final int amountMinor;
  final String reason;
  final String suggestion;
  final String basis;

  factory SavingOpportunityModel.fromJson(Map<String, dynamic> json) {
    return SavingOpportunityModel(
      categoryId: json['category_id'] as String?,
      categoryName: (json['category_name'] as String?) ?? 'Tanpa kategori',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      reason: (json['reason'] as String?) ?? '',
      suggestion: (json['suggestion'] as String?) ?? '',
      basis: (json['basis'] as String?) ?? 'deterministic',
    );
  }
}

class SavingsModel {
  const SavingsModel({
    required this.status,
    required this.period,
    required this.currency,
    required this.items,
    required this.insights,
    this.message,
  });

  final String status;
  final PeriodInfoModel period;
  final String currency;
  final List<SavingOpportunityModel> items;
  final String? message;
  final InsightsBlockModel insights;

  bool get isInsufficientData => status == 'insufficient_data';

  factory SavingsModel.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    final rawItems = json['items'];
    final insights = json['insights'] as Map<String, dynamic>?;

    return SavingsModel(
      status: (json['status'] as String?) ?? 'insufficient_data',
      period: period != null
          ? PeriodInfoModel.fromJson(period)
          : const PeriodInfoModel(from: '', to: '', label: ''),
      currency: (json['currency'] as String?) ?? 'IDR',
      items: rawItems is List
          ? rawItems
                .whereType<Map<String, dynamic>>()
                .map(SavingOpportunityModel.fromJson)
                .toList()
          : const <SavingOpportunityModel>[],
      message: json['message'] as String?,
      insights: insights != null
          ? InsightsBlockModel.fromJson(insights)
          : const InsightsBlockModel(available: false),
    );
  }
}
