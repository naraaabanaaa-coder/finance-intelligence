/// Model perencanaan bulanan dan realisasi uang masuk/keluar.
class PlanSummaryModel {
  const PlanSummaryModel({
    required this.plannedIncomeMinor,
    required this.actualIncomeMinor,
    required this.incomeDiffMinor,
    required this.plannedExpenseMinor,
    required this.actualExpenseMinor,
    required this.expenseDiffMinor,
    required this.expenseRemainingMinor,
    required this.plannedNetMinor,
    required this.actualNetMinor,
    required this.unplannedIncomeMinor,
    required this.unplannedExpenseMinor,
    required this.itemCount,
    required this.realizationCount,
    this.incomeProgressPercent,
    this.expenseProgressPercent,
  });

  final int plannedIncomeMinor;
  final int actualIncomeMinor;
  final int incomeDiffMinor;
  final double? incomeProgressPercent;
  final int plannedExpenseMinor;
  final int actualExpenseMinor;
  final int expenseDiffMinor;
  final int expenseRemainingMinor;
  final double? expenseProgressPercent;
  final int plannedNetMinor;
  final int actualNetMinor;
  final int unplannedIncomeMinor;
  final int unplannedExpenseMinor;
  final int itemCount;
  final int realizationCount;

  factory PlanSummaryModel.fromJson(Map<String, dynamic> json) {
    final incPct = json['income_progress_percent'];
    final expPct = json['expense_progress_percent'];
    return PlanSummaryModel(
      plannedIncomeMinor: (json['planned_income_minor'] as int?) ?? 0,
      actualIncomeMinor: (json['actual_income_minor'] as int?) ?? 0,
      incomeDiffMinor: (json['income_diff_minor'] as int?) ?? 0,
      incomeProgressPercent: incPct is num ? incPct.toDouble() : null,
      plannedExpenseMinor: (json['planned_expense_minor'] as int?) ?? 0,
      actualExpenseMinor: (json['actual_expense_minor'] as int?) ?? 0,
      expenseDiffMinor: (json['expense_diff_minor'] as int?) ?? 0,
      expenseRemainingMinor: (json['expense_remaining_minor'] as int?) ?? 0,
      expenseProgressPercent: expPct is num ? expPct.toDouble() : null,
      plannedNetMinor: (json['planned_net_minor'] as int?) ?? 0,
      actualNetMinor: (json['actual_net_minor'] as int?) ?? 0,
      unplannedIncomeMinor: (json['unplanned_income_minor'] as int?) ?? 0,
      unplannedExpenseMinor: (json['unplanned_expense_minor'] as int?) ?? 0,
      itemCount: (json['item_count'] as int?) ?? 0,
      realizationCount: (json['realization_count'] as int?) ?? 0,
    );
  }
}

class MonthlyPlanItemModel {
  const MonthlyPlanItemModel({
    required this.id,
    required this.planId,
    required this.accountId,
    required this.accountName,
    required this.accountType,
    required this.type,
    required this.typeLabel,
    required this.name,
    required this.plannedAmountMinor,
    required this.actualAmountMinor,
    required this.remainingAmountMinor,
    required this.realizationCount,
    required this.isOverBudget,
    required this.isAchieved,
    required this.sortOrder,
    this.accountColor,
    this.categoryId,
    this.categoryName,
    this.progressPercent,
    this.notes,
  });

  final String id;
  final String planId;
  final String accountId;
  final String accountName;
  final String accountType;
  final String? accountColor;
  final String? categoryId;
  final String? categoryName;
  final String type;
  final String typeLabel;
  final String name;
  final int plannedAmountMinor;
  final int actualAmountMinor;
  final int remainingAmountMinor;
  final double? progressPercent;
  final int realizationCount;
  final bool isOverBudget;
  final bool isAchieved;
  final String? notes;
  final int sortOrder;

  bool get isIncome => type == 'income';

  factory MonthlyPlanItemModel.fromJson(Map<String, dynamic> json) {
    final pct = json['progress_percent'];
    return MonthlyPlanItemModel(
      id: json['id'] as String,
      planId: json['plan_id'] as String,
      accountId: json['account_id'] as String,
      accountName: (json['account_name'] as String?) ?? '-',
      accountType: (json['account_type'] as String?) ?? 'pocket',
      accountColor: json['account_color'] as String?,
      categoryId: json['category_id'] as String?,
      categoryName: json['category_name'] as String?,
      type: json['type'] as String,
      typeLabel: (json['type_label'] as String?) ?? json['type'] as String,
      name: json['name'] as String,
      plannedAmountMinor: (json['planned_amount_minor'] as int?) ?? 0,
      actualAmountMinor: (json['actual_amount_minor'] as int?) ?? 0,
      remainingAmountMinor: (json['remaining_amount_minor'] as int?) ?? 0,
      progressPercent: pct is num ? pct.toDouble() : null,
      realizationCount: (json['realization_count'] as int?) ?? 0,
      isOverBudget: (json['is_over_budget'] as bool?) ?? false,
      isAchieved: (json['is_achieved'] as bool?) ?? false,
      notes: json['notes'] as String?,
      sortOrder: (json['sort_order'] as int?) ?? 0,
    );
  }
}

class MonthlyPlanRealizationModel {
  const MonthlyPlanRealizationModel({
    required this.id,
    required this.planId,
    required this.accountId,
    required this.accountName,
    required this.type,
    required this.typeLabel,
    required this.amountMinor,
    required this.occurredOn,
    this.planItemId,
    this.planItemName,
    this.accountColor,
    this.description,
  });

  final String id;
  final String planId;
  final String? planItemId;
  final String? planItemName;
  final String accountId;
  final String accountName;
  final String? accountColor;
  final String type;
  final String typeLabel;
  final int amountMinor;
  final DateTime occurredOn;
  final String? description;

  bool get isIncome => type == 'income';

  factory MonthlyPlanRealizationModel.fromJson(Map<String, dynamic> json) {
    return MonthlyPlanRealizationModel(
      id: json['id'] as String,
      planId: json['plan_id'] as String,
      planItemId: json['plan_item_id'] as String?,
      planItemName: json['plan_item_name'] as String?,
      accountId: json['account_id'] as String,
      accountName: (json['account_name'] as String?) ?? '-',
      accountColor: json['account_color'] as String?,
      type: json['type'] as String,
      typeLabel: (json['type_label'] as String?) ?? json['type'] as String,
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      occurredOn: DateTime.parse(json['occurred_on'] as String),
      description: json['description'] as String?,
    );
  }
}

class PocketPlanBreakdownModel {
  const PocketPlanBreakdownModel({
    required this.accountId,
    required this.accountName,
    required this.accountType,
    required this.accountTypeLabel,
    required this.plannedIncomeMinor,
    required this.plannedExpenseMinor,
    required this.plannedNetMinor,
    required this.actualIncomeMinor,
    required this.actualExpenseMinor,
    required this.actualNetMinor,
    required this.expenseRemainingMinor,
    this.accountIcon,
    this.accountColor,
  });

  final String accountId;
  final String accountName;
  final String accountType;
  final String accountTypeLabel;
  final String? accountIcon;
  final String? accountColor;
  final int plannedIncomeMinor;
  final int plannedExpenseMinor;
  final int plannedNetMinor;
  final int actualIncomeMinor;
  final int actualExpenseMinor;
  final int actualNetMinor;
  final int expenseRemainingMinor;

  factory PocketPlanBreakdownModel.fromJson(Map<String, dynamic> json) {
    return PocketPlanBreakdownModel(
      accountId: json['account_id'] as String,
      accountName: (json['account_name'] as String?) ?? '-',
      accountType: (json['account_type'] as String?) ?? 'pocket',
      accountTypeLabel: (json['account_type_label'] as String?) ?? 'Kantong',
      accountIcon: json['account_icon'] as String?,
      accountColor: json['account_color'] as String?,
      plannedIncomeMinor: (json['planned_income_minor'] as int?) ?? 0,
      plannedExpenseMinor: (json['planned_expense_minor'] as int?) ?? 0,
      plannedNetMinor: (json['planned_net_minor'] as int?) ?? 0,
      actualIncomeMinor: (json['actual_income_minor'] as int?) ?? 0,
      actualExpenseMinor: (json['actual_expense_minor'] as int?) ?? 0,
      actualNetMinor: (json['actual_net_minor'] as int?) ?? 0,
      expenseRemainingMinor: (json['expense_remaining_minor'] as int?) ?? 0,
    );
  }
}

class MonthlyPlanOverviewModel {
  const MonthlyPlanOverviewModel({
    required this.id,
    required this.year,
    required this.month,
    required this.monthLabel,
    required this.currency,
    required this.summary,
    this.title,
    this.notes,
  });

  final String id;
  final int year;
  final int month;
  final String monthLabel;
  final String? title;
  final String? notes;
  final String currency;
  final PlanSummaryModel summary;

  factory MonthlyPlanOverviewModel.fromJson(Map<String, dynamic> json) {
    return MonthlyPlanOverviewModel(
      id: json['id'] as String,
      year: json['year'] as int,
      month: json['month'] as int,
      monthLabel: (json['month_label'] as String?) ??
          '${json['month']}/${json['year']}',
      title: json['title'] as String?,
      notes: json['notes'] as String?,
      currency: (json['currency'] as String?) ?? 'IDR',
      summary: PlanSummaryModel.fromJson(
        (json['summary'] as Map<String, dynamic>?) ?? const {},
      ),
    );
  }
}

class MonthlyPlanDetailModel {
  const MonthlyPlanDetailModel({
    required this.id,
    required this.year,
    required this.month,
    required this.monthLabel,
    required this.currency,
    required this.summary,
    required this.items,
    required this.pocketBreakdown,
    required this.realizations,
    this.title,
    this.notes,
  });

  final String id;
  final int year;
  final int month;
  final String monthLabel;
  final String? title;
  final String? notes;
  final String currency;
  final PlanSummaryModel summary;
  final List<MonthlyPlanItemModel> items;
  final List<PocketPlanBreakdownModel> pocketBreakdown;
  final List<MonthlyPlanRealizationModel> realizations;

  factory MonthlyPlanDetailModel.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'];
    final rawPockets = json['pocket_breakdown'];
    final rawReals = json['realizations'];

    return MonthlyPlanDetailModel(
      id: json['id'] as String,
      year: json['year'] as int,
      month: json['month'] as int,
      monthLabel: (json['month_label'] as String?) ??
          '${json['month']}/${json['year']}',
      title: json['title'] as String?,
      notes: json['notes'] as String?,
      currency: (json['currency'] as String?) ?? 'IDR',
      summary: PlanSummaryModel.fromJson(
        (json['summary'] as Map<String, dynamic>?) ?? const {},
      ),
      items: rawItems is List
          ? rawItems
              .whereType<Map<String, dynamic>>()
              .map(MonthlyPlanItemModel.fromJson)
              .toList()
          : const [],
      pocketBreakdown: rawPockets is List
          ? rawPockets
              .whereType<Map<String, dynamic>>()
              .map(PocketPlanBreakdownModel.fromJson)
              .toList()
          : const [],
      realizations: rawReals is List
          ? rawReals
              .whereType<Map<String, dynamic>>()
              .map(MonthlyPlanRealizationModel.fromJson)
              .toList()
          : const [],
    );
  }
}

class CopyItemsResult {
  const CopyItemsResult({
    required this.copiedCount,
    required this.plan,
  });

  final int copiedCount;
  final MonthlyPlanDetailModel plan;

  factory CopyItemsResult.fromJson(Map<String, dynamic> json) {
    return CopyItemsResult(
      copiedCount: (json['copied_count'] as int?) ?? 0,
      plan: MonthlyPlanDetailModel.fromJson(
        json['plan'] as Map<String, dynamic>,
      ),
    );
  }
}
