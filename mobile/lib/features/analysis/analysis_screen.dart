import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/analysis.dart';
import 'package:finance_intelligence/features/analysis/analysis_controller.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Layar analisis pengeluaran (Tahap 15).
class AnalysisScreen extends StatefulWidget {
  const AnalysisScreen({super.key});

  @override
  State<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends State<AnalysisScreen> {
  static const _periods = <(String, String)>[
    ('bulan-ini', 'Bulan ini'),
    ('bulan-lalu', 'Bulan lalu'),
    ('3-bulan', '3 bulan'),
    ('6-bulan', '6 bulan'),
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        context.read<AnalysisController>().load();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AnalysisController>();
    final spending = controller.spending;
    final anomalies = controller.anomalies;
    final savings = controller.savings;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Analisis Pengeluaran'),
        actions: [
          IconButton(
            onPressed: controller.isLoading ? null : controller.load,
            icon: const Icon(Icons.refresh),
            tooltip: 'Muat ulang',
          ),
        ],
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    for (final item in _periods) ...[
                      ChoiceChip(
                        label: Text(item.$2),
                        selected: controller.period == item.$1,
                        onSelected: (_) => controller.selectPeriod(item.$1),
                      ),
                      const SizedBox(width: 8),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 12),
              if (controller.errorMessage != null) ...[
                AppErrorBanner(
                  message: controller.errorMessage!,
                  onRetry: controller.load,
                ),
                const SizedBox(height: 12),
              ],
              if (controller.isLoading && spending == null)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else ...[
                if (spending != null) _SpendingSection(spending: spending),
                const SizedBox(height: 12),
                if (anomalies != null) _AnomaliesSection(anomalies: anomalies),
                const SizedBox(height: 12),
                if (savings != null) _SavingsSection(savings: savings),
                if (spending == null && anomalies == null && savings == null)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(20),
                      child: Text(
                        'Belum ada data analisis untuk ditampilkan.',
                        style: textTheme.bodyMedium?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ),
                  ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _BasisBadge extends StatelessWidget {
  const _BasisBadge({required this.basis});

  final String basis;

  @override
  Widget build(BuildContext context) {
    final isAi = basis == 'ai';
    final colorScheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: isAi
            ? colorScheme.secondaryContainer
            : colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(
        isAi ? 'Narasi AI' : 'Dihitung kode',
        style: Theme.of(context).textTheme.labelSmall?.copyWith(
              color: isAi
                  ? colorScheme.onSecondaryContainer
                  : colorScheme.onSurfaceVariant,
            ),
      ),
    );
  }
}

class _SpendingSection extends StatelessWidget {
  const _SpendingSection({required this.spending});

  final SpendingAnalysisModel spending;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Tren per Kategori',
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              spending.period.label,
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 10),
            if (spending.isInsufficientData)
              Text(
                spending.insights.reason ??
                    'Data belum cukup untuk menampilkan analisis pengeluaran.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              )
            else ...[
              Text(
                'Total pengeluaran: ${CurrencyFormatter.formatRupiah(spending.totalExpenseMinor, currency: spending.currency)}',
                style: textTheme.titleSmall?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              if (!spending.isComparable && spending.comparisonNote != null) ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: colorScheme.surfaceContainerHighest,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    spending.comparisonNote!,
                    style: textTheme.bodySmall,
                  ),
                ),
              ],
              const SizedBox(height: 12),
              for (final cat in spending.byCategory) ...[
                _CategoryTrendTile(item: cat, currency: spending.currency),
                const Divider(height: 16),
              ],
              if (spending.insights.items.isNotEmpty) ...[
                const SizedBox(height: 6),
                Text(
                  'Wawasan',
                  style: textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 8),
                for (final insight in spending.insights.items)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _BasisBadge(basis: insight.basis),
                        const SizedBox(height: 4),
                        Text(insight.text, style: textTheme.bodyMedium),
                        if (insight.disclaimer != null)
                          Text(
                            insight.disclaimer!,
                            style: textTheme.labelSmall?.copyWith(
                              color: colorScheme.onSurfaceVariant,
                              fontStyle: FontStyle.italic,
                            ),
                          ),
                      ],
                    ),
                  ),
              ],
            ],
          ],
        ),
      ),
    );
  }
}

class _CategoryTrendTile extends StatelessWidget {
  const _CategoryTrendTile({
    required this.item,
    required this.currency,
  });

  final CategorySpendingTrendModel item;
  final String currency;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final trendText = switch (item.trend) {
      'up' => item.changePercent != null
          ? 'Naik ${item.changePercent!.toStringAsFixed(1)}%'
          : 'Naik',
      'down' => item.changePercent != null
          ? 'Turun ${item.changePercent!.abs().toStringAsFixed(1)}%'
          : 'Turun',
      'flat' => 'Stabil',
      _ => 'Data pembanding belum cukup',
    };

    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                item.name,
                style: textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              Text(
                '$trendText • ${item.transactionCount} transaksi',
                style: textTheme.labelSmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
        Text(
          CurrencyFormatter.formatRupiah(item.amountMinor, currency: currency),
          style: textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w700),
        ),
      ],
    );
  }
}

class _AnomaliesSection extends StatelessWidget {
  const _AnomaliesSection({required this.anomalies});

  final AnomaliesModel anomalies;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Transaksi Tidak Wajar',
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 8),
            if (anomalies.isInsufficientData)
              Text(
                anomalies.message ?? 'Data belum cukup untuk menilai kebiasaan Anda.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              )
            else if (anomalies.items.isEmpty)
              Text(
                'Tidak ada transaksi yang menyimpang jauh dari kebiasaan Anda.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              )
            else
              for (final item in anomalies.items)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              item.description?.trim().isNotEmpty == true
                                  ? item.description!
                                  : item.categoryName,
                              style: textTheme.bodyMedium?.copyWith(
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                          _BasisBadge(basis: item.basis),
                        ],
                      ),
                      const SizedBox(height: 2),
                      Text(
                        item.explanation,
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
          ],
        ),
      ),
    );
  }
}

class _SavingsSection extends StatelessWidget {
  const _SavingsSection({required this.savings});

  final SavingsModel savings;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Peluang Penghematan',
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 8),
            if (savings.isInsufficientData)
              Text(
                savings.message ?? 'Data belum cukup untuk menyarankan penghematan.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              )
            else if (savings.items.isEmpty)
              Text(
                'Pola pengeluaran periode ini terlihat cukup seimbang.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              )
            else
              for (final item in savings.items)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              item.categoryName,
                              style: textTheme.bodyMedium?.copyWith(
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                          _BasisBadge(basis: item.basis),
                        ],
                      ),
                      const SizedBox(height: 2),
                      Text(item.reason, style: textTheme.bodySmall),
                      const SizedBox(height: 2),
                      Text(
                        item.suggestion,
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
          ],
        ),
      ),
    );
  }
}
