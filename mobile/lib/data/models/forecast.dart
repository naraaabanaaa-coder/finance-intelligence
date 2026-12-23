/// Satu pola transaksi berulang dari backend (Tahap 16).
class RecurringRuleModel {
  const RecurringRuleModel({
    required this.id,
    required this.accountId,
    required this.type,
    required this.amountMinor,
    required this.currency,
    required this.frequency,
    required this.interval,
    required this.startDate,
    required this.isConfirmed,
    this.categoryId,
    this.categoryName,
    this.description,
    this.dayOfMonth,
    this.endDate,
    this.lastSeenAt,
  });

  final String id;
  final String accountId;
  final String? categoryId;
  final String? categoryName;
  final String type;
  final int amountMinor;
  final String currency;
  final String? description;
  final String frequency;
  final int interval;
  final int? dayOfMonth;
  final String startDate;
  final String? endDate;
  final String? lastSeenAt;
  final bool isConfirmed;

  factory RecurringRuleModel.fromJson(Map<String, dynamic> json) {
    return RecurringRuleModel(
      id: (json['id'] as String?) ?? '',
      accountId: (json['account_id'] as String?) ?? '',
      categoryId: json['category_id'] as String?,
      categoryName: json['category_name'] as String?,
      type: (json['type'] as String?) ?? 'expense',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      currency: (json['currency'] as String?) ?? 'IDR',
      description: json['description'] as String?,
      frequency: (json['frequency'] as String?) ?? 'monthly',
      interval: (json['interval'] as int?) ?? 1,
      dayOfMonth: json['day_of_month'] as int?,
      startDate: (json['start_date'] as String?) ?? '',
      endDate: json['end_date'] as String?,
      lastSeenAt: json['last_seen_at'] as String?,
      isConfirmed: (json['is_confirmed'] as bool?) ?? false,
    );
  }
}

class RecurringListModel {
  const RecurringListModel({
    required this.items,
    required this.confirmedCount,
    required this.pendingConfirmationCount,
    required this.note,
  });

  final List<RecurringRuleModel> items;
  final int confirmedCount;
  final int pendingConfirmationCount;
  final String note;

  factory RecurringListModel.fromJson(Map<String, dynamic> json) {
    final raw = json['items'];
    return RecurringListModel(
      items: raw is List
          ? raw
                .whereType<Map<String, dynamic>>()
                .map(RecurringRuleModel.fromJson)
                .toList()
          : const <RecurringRuleModel>[],
      confirmedCount: (json['confirmed_count'] as int?) ?? 0,
      pendingConfirmationCount:
          (json['pending_confirmation_count'] as int?) ?? 0,
      note: (json['note'] as String?) ?? '',
    );
  }
}

class ForecastScenarioModel {
  const ForecastScenarioModel({
    required this.netMinor,
    required this.endBalanceMinor,
  });

  final int netMinor;
  final int endBalanceMinor;

  factory ForecastScenarioModel.fromJson(Map<String, dynamic> json) {
    return ForecastScenarioModel(
      netMinor: (json['net_minor'] as int?) ?? 0,
      endBalanceMinor: (json['end_balance_minor'] as int?) ?? 0,
    );
  }
}

class ForecastScenariosModel {
  const ForecastScenariosModel({
    required this.pessimistic,
    required this.expected,
    required this.optimistic,
  });

  final ForecastScenarioModel pessimistic;
  final ForecastScenarioModel expected;
  final ForecastScenarioModel optimistic;

  factory ForecastScenariosModel.fromJson(Map<String, dynamic> json) {
    return ForecastScenariosModel(
      pessimistic: ForecastScenarioModel.fromJson(
        json['pessimistic'] as Map<String, dynamic>,
      ),
      expected: ForecastScenarioModel.fromJson(
        json['expected'] as Map<String, dynamic>,
      ),
      optimistic: ForecastScenarioModel.fromJson(
        json['optimistic'] as Map<String, dynamic>,
      ),
    );
  }
}

/// Jawaban prediksi arus kas (`ok` atau `insufficient_data`).
class CashflowForecastModel {
  const CashflowForecastModel({
    required this.status,
    this.message,
    this.dataMonthsAvailable,
    this.dataMonthsRequired,
    this.estimatedReadyDate,
    this.forecastId,
    this.horizonFrom,
    this.horizonTo,
    this.horizonDays,
    this.currency = 'IDR',
    this.currentBalanceMinor,
    this.dataMonthsUsed,
    this.scenarios,
    this.assumptions = const [],
    this.warnings = const [],
    this.narrativeText,
    this.narrativeAvailable = false,
    this.narrativeDisclaimer,
    this.narrativeReason,
    this.method,
  });

  final String status;
  final String? message;
  final double? dataMonthsAvailable;
  final int? dataMonthsRequired;
  final String? estimatedReadyDate;

  final String? forecastId;
  final String? horizonFrom;
  final String? horizonTo;
  final int? horizonDays;
  final String currency;
  final int? currentBalanceMinor;
  final int? dataMonthsUsed;
  final ForecastScenariosModel? scenarios;
  final List<String> assumptions;
  final List<String> warnings;
  final bool narrativeAvailable;
  final String? narrativeText;
  final String? narrativeDisclaimer;
  final String? narrativeReason;
  final String? method;

  bool get isInsufficientData => status == 'insufficient_data';

  factory CashflowForecastModel.fromJson(Map<String, dynamic> json) {
    final status = (json['status'] as String?) ?? 'insufficient_data';
    if (status == 'insufficient_data') {
      return CashflowForecastModel(
        status: status,
        message: json['message'] as String?,
        dataMonthsAvailable: (json['data_months_available'] as num?)?.toDouble(),
        dataMonthsRequired: json['data_months_required'] as int?,
        estimatedReadyDate: json['estimated_ready_date'] as String?,
      );
    }

    final horizon = json['horizon'] as Map<String, dynamic>?;
    final scenarios = json['scenarios'] as Map<String, dynamic>?;
    final narrative = json['narrative'] as Map<String, dynamic>?;
    final rawAssumptions = json['assumptions'];
    final rawWarnings = json['warnings'];

    return CashflowForecastModel(
      status: status,
      forecastId: json['forecast_id'] as String?,
      horizonFrom: horizon?['from'] as String?,
      horizonTo: horizon?['to'] as String?,
      horizonDays: horizon?['days'] as int?,
      currency: (json['currency'] as String?) ?? 'IDR',
      currentBalanceMinor: json['current_balance_minor'] as int?,
      dataMonthsUsed: json['data_months_used'] as int?,
      scenarios: scenarios != null
          ? ForecastScenariosModel.fromJson(scenarios)
          : null,
      assumptions: rawAssumptions is List
          ? rawAssumptions.map((e) => e.toString()).toList()
          : const <String>[],
      warnings: rawWarnings is List
          ? rawWarnings.map((e) => e.toString()).toList()
          : const <String>[],
      narrativeAvailable: (narrative?['available'] as bool?) ?? false,
      narrativeText: narrative?['text'] as String?,
      narrativeDisclaimer: narrative?['disclaimer'] as String?,
      narrativeReason: narrative?['reason'] as String?,
      method: json['method'] as String?,
    );
  }
}

class ForecastHistoryItemModel {
  const ForecastHistoryItemModel({
    required this.id,
    required this.horizonStart,
    required this.horizonEnd,
    required this.method,
    required this.assumptions,
    required this.dataMonthsUsed,
    required this.predictedNetLowMinor,
    required this.predictedNetMinor,
    required this.predictedNetHighMinor,
    required this.currency,
    this.actualNetMinor,
    this.withinRange,
  });

  final String id;
  final String horizonStart;
  final String horizonEnd;
  final String method;
  final List<String> assumptions;
  final int dataMonthsUsed;
  final int predictedNetLowMinor;
  final int predictedNetMinor;
  final int predictedNetHighMinor;
  final String currency;
  final int? actualNetMinor;
  final bool? withinRange;

  factory ForecastHistoryItemModel.fromJson(Map<String, dynamic> json) {
    final rawAssumptions = json['assumptions'];
    return ForecastHistoryItemModel(
      id: (json['id'] as String?) ?? '',
      horizonStart: (json['horizon_start'] as String?) ?? '',
      horizonEnd: (json['horizon_end'] as String?) ?? '',
      method: (json['method'] as String?) ?? '',
      assumptions: rawAssumptions is List
          ? rawAssumptions.map((e) => e.toString()).toList()
          : const <String>[],
      dataMonthsUsed: (json['data_months_used'] as int?) ?? 0,
      predictedNetLowMinor: (json['predicted_net_low_minor'] as int?) ?? 0,
      predictedNetMinor: (json['predicted_net_minor'] as int?) ?? 0,
      predictedNetHighMinor: (json['predicted_net_high_minor'] as int?) ?? 0,
      currency: (json['currency'] as String?) ?? 'IDR',
      actualNetMinor: json['actual_net_minor'] as int?,
      withinRange: json['within_range'] as bool?,
    );
  }
}
