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
    this.overBudgetCount = 0,
    this.totalOverBudgetMinor = 0,
    this.underBudgetCount = 0,
    this.totalUnderBudgetMinor = 0,
    this.topExpenseCategoryName,
    this.topExpenseCategoryAmountMinor = 0,
    this.dailyAverageExpenseMinor = 0,
    this.expenseToIncomePercent,
    this.spendingInsights = const [],
    this.linkedTransactionCount = 0,
    this.linkedTransactionAmountMinor = 0,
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
  final int overBudgetCount;
  final int totalOverBudgetMinor;
  final int underBudgetCount;
  final int totalUnderBudgetMinor;
  final String? topExpenseCategoryName;
  final int topExpenseCategoryAmountMinor;
  final int dailyAverageExpenseMinor;
  final double? expenseToIncomePercent;
  final List<String> spendingInsights;
  final int linkedTransactionCount;
  final int linkedTransactionAmountMinor;

  factory PlanSummaryModel.fromJson(Map<String, dynamic> json) {
    final incPct = json['income_progress_percent'];
    final expPct = json['expense_progress_percent'];
    final etiPct = json['expense_to_income_percent'];
    final rawInsights = json['spending_insights'];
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
      overBudgetCount: (json['over_budget_count'] as int?) ?? 0,
      totalOverBudgetMinor: (json['total_over_budget_minor'] as int?) ?? 0,
      underBudgetCount: (json['under_budget_count'] as int?) ?? 0,
      totalUnderBudgetMinor: (json['total_under_budget_minor'] as int?) ?? 0,
      topExpenseCategoryName: json['top_expense_category_name'] as String?,
      topExpenseCategoryAmountMinor:
          (json['top_expense_category_amount_minor'] as int?) ?? 0,
      dailyAverageExpenseMinor:
          (json['daily_average_expense_minor'] as int?) ?? 0,
      expenseToIncomePercent: etiPct is num ? etiPct.toDouble() : null,
      spendingInsights: rawInsights is List
          ? rawInsights.whereType<String>().toList()
          : const [],
      linkedTransactionCount: (json['linked_transaction_count'] as int?) ?? 0,
      linkedTransactionAmountMinor:
          (json['linked_transaction_amount_minor'] as int?) ?? 0,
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
    this.overBudgetAmountMinor = 0,
    this.budgetStatus = 'safe',
    this.statusLabel = 'Aman',
    this.linkedTransactionCount = 0,
    this.linkedTransactionAmountMinor = 0,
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
  final int overBudgetAmountMinor;
  final String budgetStatus;
  final String statusLabel;
  final double? progressPercent;
  final int realizationCount;
  final int linkedTransactionCount;
  final int linkedTransactionAmountMinor;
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
      overBudgetAmountMinor: (json['over_budget_amount_minor'] as int?) ?? 0,
      budgetStatus: (json['budget_status'] as String?) ?? 'safe',
      statusLabel: (json['status_label'] as String?) ?? 'Aman',
      progressPercent: pct is num ? pct.toDouble() : null,
      realizationCount: (json['realization_count'] as int?) ?? 0,
      linkedTransactionCount: (json['linked_transaction_count'] as int?) ?? 0,
      linkedTransactionAmountMinor:
          (json['linked_transaction_amount_minor'] as int?) ?? 0,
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

class BudgetLinkedTransactionModel {
  const BudgetLinkedTransactionModel({
    required this.id,
    required this.type,
    required this.typeLabel,
    required this.amountMinor,
    required this.occurredOn,
    required this.accountId,
    required this.accountName,
    this.description,
    this.categoryId,
    this.categoryName,
    this.matchedPlanItemId,
    this.matchedPlanItemName,
  });

  final String id;
  final String type;
  final String typeLabel;
  final int amountMinor;
  final DateTime occurredOn;
  final String? description;
  final String? categoryId;
  final String? categoryName;
  final String accountId;
  final String accountName;
  final String? matchedPlanItemId;
  final String? matchedPlanItemName;

  bool get isIncome => type == 'income';

  factory BudgetLinkedTransactionModel.fromJson(Map<String, dynamic> json) {
    return BudgetLinkedTransactionModel(
      id: json['id'] as String,
      type: (json['type'] as String?) ?? 'expense',
      typeLabel: (json['type_label'] as String?) ?? 'Pengeluaran',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      occurredOn: DateTime.parse(json['occurred_on'] as String),
      description: json['description'] as String?,
      categoryId: json['category_id'] as String?,
      categoryName: json['category_name'] as String?,
      accountId: (json['account_id'] as String?) ?? '',
      accountName: (json['account_name'] as String?) ?? '-',
      matchedPlanItemId: json['matched_plan_item_id'] as String?,
      matchedPlanItemName: json['matched_plan_item_name'] as String?,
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
    this.linkedTransactions = const [],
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
  final List<BudgetLinkedTransactionModel> linkedTransactions;

  factory MonthlyPlanDetailModel.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'];
    final rawPockets = json['pocket_breakdown'];
    final rawReals = json['realizations'];
    final rawLinked = json['linked_transactions'];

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
      linkedTransactions: rawLinked is List
          ? rawLinked
              .whereType<Map<String, dynamic>>()
              .map(BudgetLinkedTransactionModel.fromJson)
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

class ParsedBudgetItemModel {
  const ParsedBudgetItemModel({
    required this.type,
    required this.typeLabel,
    required this.name,
    this.plannedAmountMinor,
    this.amountText,
    this.categoryId,
    this.categoryName,
    this.accountId,
    this.accountName,
    this.notes,
    this.needsReview = false,
    this.reason,
  });

  final String type;
  final String typeLabel;
  final String name;
  final int? plannedAmountMinor;
  final String? amountText;
  final String? categoryId;
  final String? categoryName;
  final String? accountId;
  final String? accountName;
  final String? notes;
  final bool needsReview;
  final String? reason;

  bool get isIncome => type == 'income';

  factory ParsedBudgetItemModel.fromJson(Map<String, dynamic> json) {
    return ParsedBudgetItemModel(
      type: (json['type'] as String?) ?? 'expense',
      typeLabel: (json['type_label'] as String?) ?? 'Pengeluaran',
      name: (json['name'] as String?) ?? 'Pos Budget',
      plannedAmountMinor: json['planned_amount_minor'] as int?,
      amountText: json['amount_text'] as String?,
      categoryId: json['category_id'] as String?,
      categoryName: json['category_name'] as String?,
      accountId: json['account_id'] as String?,
      accountName: json['account_name'] as String?,
      notes: json['notes'] as String?,
      needsReview: (json['needs_review'] as bool?) ?? false,
      reason: json['reason'] as String?,
    );
  }
}

class PlanParseAIResult {
  const PlanParseAIResult({
    required this.status,
    required this.message,
    required this.items,
    required this.warnings,
  });

  final String status;
  final String message;
  final List<ParsedBudgetItemModel> items;
  final List<String> warnings;

  factory PlanParseAIResult.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'];
    final rawWarnings = json['warnings'];
    return PlanParseAIResult(
      status: (json['status'] as String?) ?? 'needs_review',
      message: (json['message'] as String?) ?? '',
      items: rawItems is List
          ? rawItems
              .whereType<Map<String, dynamic>>()
              .map(ParsedBudgetItemModel.fromJson)
              .toList()
          : const [],
      warnings: rawWarnings is List
          ? rawWarnings.whereType<String>().toList()
          : const [],
    );
  }
}
