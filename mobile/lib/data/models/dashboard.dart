import 'package:finance_intelligence/data/models/transaction.dart';

/// Periode laporan yang sedang ditampilkan.
class PeriodInfoModel {
  const PeriodInfoModel({
    required this.from,
    required this.to,
    required this.label,
  });

  final String from;
  final String to;
  final String label;

  factory PeriodInfoModel.fromJson(Map<String, dynamic> json) {
    return PeriodInfoModel(
      from: (json['from'] as String?) ?? '',
      to: (json['to'] as String?) ?? '',
      label: (json['label'] as String?) ?? '',
    );
  }
}

/// Perbandingan dengan periode sebelumnya.
///
/// Kalau `available` false, berarti belum ada data pembanding — angka nol di
/// sini berarti "belum bisa dibandingkan", bukan "tidak ada perubahan".
class ComparisonModel {
  const ComparisonModel({
    required this.available,
    this.previousPeriod,
    this.incomeChangePercent,
    this.expenseChangePercent,
    this.reason,
  });

  final bool available;
  final PeriodInfoModel? previousPeriod;
  final double? incomeChangePercent;
  final double? expenseChangePercent;
  final String? reason;

  factory ComparisonModel.fromJson(Map<String, dynamic> json) {
    final previous = json['previous_period'];
    return ComparisonModel(
      available: (json['available'] as bool?) ?? false,
      previousPeriod: previous is Map<String, dynamic>
          ? PeriodInfoModel.fromJson(previous)
          : null,
      incomeChangePercent: (json['income_change_percent'] as num?)?.toDouble(),
      expenseChangePercent: (json['expense_change_percent'] as num?)?.toDouble(),
      reason: json['reason'] as String?,
    );
  }
}

/// Ringkasan naratif (dibuat AI).
///
/// Diberi penanda jelas di layar: ringkasan ini dibuat AI, dan angkanya
/// dihitung aplikasi.
class NarrativeModel {
  const NarrativeModel({
    required this.available,
    this.text,
    this.generatedBy,
    this.disclaimer,
    this.reason,
  });

  final bool available;
  final String? text;
  final String? generatedBy;
  final String? disclaimer;
  final String? reason;

  factory NarrativeModel.fromJson(Map<String, dynamic> json) {
    return NarrativeModel(
      available: (json['available'] as bool?) ?? false,
      text: json['text'] as String?,
      generatedBy: json['generated_by'] as String?,
      disclaimer: json['disclaimer'] as String?,
      reason: json['reason'] as String?,
    );
  }
}

/// Ringkasan keuangan untuk satu periode.
///
/// Semua angka di sini dihitung backend. Aplikasi **tidak** menghitung ulang.
class PocketBalanceItemModel {
  const PocketBalanceItemModel({
    required this.id,
    required this.name,
    required this.type,
    required this.typeLabel,
    required this.currency,
    required this.balanceMinor,
    this.icon,
    this.color,
  });

  final String id;
  final String name;
  final String type;
  final String typeLabel;
  final String currency;
  final int balanceMinor;
  final String? icon;
  final String? color;

  factory PocketBalanceItemModel.fromJson(Map<String, dynamic> json) {
    return PocketBalanceItemModel(
      id: json['id'] as String,
      name: (json['name'] as String?) ?? '-',
      type: (json['type'] as String?) ?? 'pocket',
      typeLabel: (json['type_label'] as String?) ?? 'Kantong',
      currency: (json['currency'] as String?) ?? 'IDR',
      balanceMinor: (json['balance_minor'] as int?) ?? 0,
      icon: json['icon'] as String?,
      color: json['color'] as String?,
    );
  }
}

class PocketSummaryModel {
  const PocketSummaryModel({
    required this.totalBalanceMinor,
    required this.mainPocketBalanceMinor,
    required this.cashPocketBalanceMinor,
    required this.hasMainPocket,
    required this.hasCashPocket,
    required this.pockets,
  });

  final int totalBalanceMinor;
  final int mainPocketBalanceMinor;
  final int cashPocketBalanceMinor;
  final bool hasMainPocket;
  final bool hasCashPocket;
  final List<PocketBalanceItemModel> pockets;

  factory PocketSummaryModel.fromJson(Map<String, dynamic> json) {
    final raw = json['pockets'];
    return PocketSummaryModel(
      totalBalanceMinor: (json['total_balance_minor'] as int?) ?? 0,
      mainPocketBalanceMinor: (json['main_pocket_balance_minor'] as int?) ?? 0,
      cashPocketBalanceMinor: (json['cash_pocket_balance_minor'] as int?) ?? 0,
      hasMainPocket: (json['has_main_pocket'] as bool?) ?? false,
      hasCashPocket: (json['has_cash_pocket'] as bool?) ?? false,
      pockets: raw is List
          ? raw
              .whereType<Map<String, dynamic>>()
              .map(PocketBalanceItemModel.fromJson)
              .toList()
          : const [],
    );
  }
}

class DashboardSummaryModel {
  const DashboardSummaryModel({
    required this.period,
    required this.currency,
    required this.incomeMinor,
    required this.expenseMinor,
    required this.netMinor,
    required this.totalBalanceMinor,
    required this.transactionCount,
    required this.comparison,
    required this.narrative,
    required this.calculatedBy,
    this.pocketSummary,
  });

  final PeriodInfoModel period;
  final String currency;
  final int incomeMinor;
  final int expenseMinor;
  final int netMinor;
  final int totalBalanceMinor;
  final PocketSummaryModel? pocketSummary;
  final int transactionCount;
  final ComparisonModel comparison;
  final NarrativeModel narrative;
  final String calculatedBy;

  factory DashboardSummaryModel.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    final comparison = json['comparison'] as Map<String, dynamic>?;
    final narrative = json['narrative'] as Map<String, dynamic>?;
    final pocketSummary = json['pocket_summary'] as Map<String, dynamic>?;
    return DashboardSummaryModel(
      period: period != null
          ? PeriodInfoModel.fromJson(period)
          : const PeriodInfoModel(from: '', to: '', label: ''),
      currency: (json['currency'] as String?) ?? 'IDR',
      incomeMinor: (json['income_minor'] as int?) ?? 0,
      expenseMinor: (json['expense_minor'] as int?) ?? 0,
      netMinor: (json['net_minor'] as int?) ?? 0,
      totalBalanceMinor: (json['total_balance_minor'] as int?) ?? 0,
      pocketSummary: pocketSummary != null
          ? PocketSummaryModel.fromJson(pocketSummary)
          : null,
      transactionCount: (json['transaction_count'] as int?) ?? 0,
      comparison: comparison != null
          ? ComparisonModel.fromJson(comparison)
          : const ComparisonModel(available: false),
      narrative: narrative != null
          ? NarrativeModel.fromJson(narrative)
          : const NarrativeModel(available: false),
      calculatedBy: (json['calculated_by'] as String?) ?? 'app',
    );
  }
}

/// Satu kategori dalam rincian pengeluaran atau pemasukan.
class CategoryBreakdownModel {
  const CategoryBreakdownModel({
    required this.categoryId,
    required this.name,
    required this.amountMinor,
    required this.transactionCount,
    this.sharePercent,
  });

  final String? categoryId;
  final String name;
  final int amountMinor;
  final int transactionCount;
  final double? sharePercent;

  factory CategoryBreakdownModel.fromJson(Map<String, dynamic> json) {
    return CategoryBreakdownModel(
      categoryId: json['category_id'] as String?,
      name: (json['name'] as String?) ?? 'Tanpa kategori',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      transactionCount: (json['transaction_count'] as int?) ?? 0,
      sharePercent: (json['share_percent'] as num?)?.toDouble(),
    );
  }
}

/// Rincian per kategori untuk satu periode.
class CategoryBreakdownModelResult {
  const CategoryBreakdownModelResult({
    required this.period,
    required this.currency,
    required this.type,
    required this.totalMinor,
    required this.items,
    required this.calculatedBy,
  });

  final PeriodInfoModel period;
  final String currency;
  final String type;
  final int totalMinor;
  final List<CategoryBreakdownModel> items;
  final String calculatedBy;

  factory CategoryBreakdownModelResult.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    final rawItems = json['items'];
    return CategoryBreakdownModelResult(
      period: period != null
          ? PeriodInfoModel.fromJson(period)
          : const PeriodInfoModel(from: '', to: '', label: ''),
      currency: (json['currency'] as String?) ?? 'IDR',
      type: (json['type'] as String?) ?? 'expense',
      totalMinor: (json['total_minor'] as int?) ?? 0,
      items: rawItems is List
          ? rawItems
                .whereType<Map<String, dynamic>>()
                .map(CategoryBreakdownModel.fromJson)
                .toList()
          : const <CategoryBreakdownModel>[],
      calculatedBy: (json['calculated_by'] as String?) ?? 'app',
    );
  }
}

/// Satu titik dalam deret waktu.
class TrendPointModel {
  const TrendPointModel({
    required this.date,
    required this.label,
    required this.incomeMinor,
    required this.expenseMinor,
    required this.netMinor,
  });

  final String date;
  final String label;
  final int incomeMinor;
  final int expenseMinor;
  final int netMinor;

  factory TrendPointModel.fromJson(Map<String, dynamic> json) {
    return TrendPointModel(
      date: (json['date'] as String?) ?? '',
      label: (json['label'] as String?) ?? '',
      incomeMinor: (json['income_minor'] as int?) ?? 0,
      expenseMinor: (json['expense_minor'] as int?) ?? 0,
      netMinor: (json['net_minor'] as int?) ?? 0,
    );
  }
}

/// Deret waktu untuk digambar di grafik.
class TrendModel {
  const TrendModel({
    required this.period,
    required this.currency,
    required this.granularity,
    required this.points,
    required this.calculatedBy,
  });

  final PeriodInfoModel period;
  final String currency;
  final String granularity;
  final List<TrendPointModel> points;
  final String calculatedBy;

  factory TrendModel.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    final rawPoints = json['points'];
    return TrendModel(
      period: period != null
          ? PeriodInfoModel.fromJson(period)
          : const PeriodInfoModel(from: '', to: '', label: ''),
      currency: (json['currency'] as String?) ?? 'IDR',
      granularity: (json['granularity'] as String?) ?? 'day',
      points: rawPoints is List
          ? rawPoints
                .whereType<Map<String, dynamic>>()
                .map(TrendPointModel.fromJson)
                .toList()
          : const <TrendPointModel>[],
      calculatedBy: (json['calculated_by'] as String?) ?? 'app',
    );
  }
}

/// Satu halaman daftar transaksi dari backend.
class TransactionPageModel {
  const TransactionPageModel({
    required this.items,
    required this.total,
    required this.limit,
    required this.offset,
  });

  final List<TransactionModel> items;
  final int total;
  final int limit;
  final int offset;

  factory TransactionPageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'];
    return TransactionPageModel(
      items: rawItems is List
          ? rawItems
                .whereType<Map<String, dynamic>>()
                .map(TransactionModel.fromJson)
                .toList()
          : const <TransactionModel>[],
      total: (json['total'] as int?) ?? 0,
      limit: (json['limit'] as int?) ?? 50,
      offset: (json['offset'] as int?) ?? 0,
    );
  }
}
