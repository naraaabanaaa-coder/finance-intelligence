import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/forecast.dart';
import 'package:finance_intelligence/features/forecast/forecast_controller.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Layar prediksi arus kas dengan asumsi, tiga skenario, dan konfirmasi pola
/// transaksi berulang (Tahap 16).
class ForecastScreen extends StatefulWidget {
  const ForecastScreen({super.key});

  @override
  State<ForecastScreen> createState() => _ForecastScreenState();
}

class _ForecastScreenState extends State<ForecastScreen> {
  static const _horizons = <(String, String)>[
    ('30d', '30 hari'),
    ('60d', '60 hari'),
    ('90d', '90 hari'),
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        context.read<ForecastController>().load();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<ForecastController>();
    final forecast = controller.forecast;
    final recurring = controller.recurring;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Prediksi Arus Kas'),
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
              Wrap(
                spacing: 8,
                children: [
                  for (final item in _horizons)
                    ChoiceChip(
                      label: Text(item.$2),
                      selected: controller.horizon == item.$1,
                      onSelected: (_) => controller.selectHorizon(item.$1),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              if (controller.errorMessage != null) ...[
                AppErrorBanner(
                  message: controller.errorMessage!,
                  onRetry: controller.load,
                ),
                const SizedBox(height: 12),
              ],
              if (controller.isLoading && forecast == null)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else ...[
                if (forecast != null) _ForecastResultCard(forecast: forecast),
                const SizedBox(height: 12),
                if (recurring != null)
                  _RecurringRulesCard(
                    recurring: recurring,
                    isConfirming: controller.isConfirming,
                    onConfirm: controller.confirmRule,
                  ),
                const SizedBox(height: 12),
                if (controller.history.isNotEmpty)
                  _ForecastHistoryCard(items: controller.history),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _ForecastResultCard extends StatelessWidget {
  const _ForecastResultCard({required this.forecast});

  final CashflowForecastModel forecast;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (forecast.isInsufficientData) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(Icons.hourglass_empty, color: colorScheme.primary),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Data belum cukup',
                      style: textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                forecast.message ??
                    'Data belum cukup untuk membuat prediksi arus kas.',
                style: textTheme.bodyMedium?.copyWith(height: 1.4),
              ),
              if (forecast.estimatedReadyDate != null) ...[
                const SizedBox(height: 8),
                Text(
                  'Perkiraan siap digunakan: ${forecast.estimatedReadyDate}',
                  style: textTheme.labelMedium?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
            ],
          ),
        ),
      );
    }

    final scenarios = forecast.scenarios;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Perkiraan ${forecast.horizonDays ?? 30} Hari ke Depan',
                    style: textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                Chip(
                  visualDensity: VisualDensity.compact,
                  label: Text(
                    'Dihitung aplikasi',
                    style: textTheme.labelSmall,
                  ),
                ),
              ],
            ),
            if (forecast.horizonFrom != null && forecast.horizonTo != null)
              Text(
                '${forecast.horizonFrom} s.d. ${forecast.horizonTo}',
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            const SizedBox(height: 12),
            if (forecast.warnings.isNotEmpty) ...[
              for (final warning in forecast.warnings)
                Container(
                  width: double.infinity,
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: colorScheme.errorContainer,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    warning,
                    style: textTheme.bodySmall?.copyWith(
                      color: colorScheme.onErrorContainer,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
            ],
            if (scenarios != null) ...[
              _ScenarioRow(
                label: 'Pesimis',
                scenario: scenarios.pessimistic,
                currency: forecast.currency,
                color: colorScheme.error,
              ),
              const SizedBox(height: 8),
              _ScenarioRow(
                label: 'Wajar',
                scenario: scenarios.expected,
                currency: forecast.currency,
                color: colorScheme.primary,
              ),
              const SizedBox(height: 8),
              _ScenarioRow(
                label: 'Optimis',
                scenario: scenarios.optimistic,
                currency: forecast.currency,
                color: const Color(0xFF0F766E),
              ),
            ],
            const SizedBox(height: 14),
            Text(
              'Asumsi yang dipakai',
              style: textTheme.titleSmall?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 6),
            for (final assumption in forecast.assumptions)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('• '),
                    Expanded(
                      child: Text(assumption, style: textTheme.bodySmall),
                    ),
                  ],
                ),
              ),
            if (forecast.narrativeAvailable &&
                (forecast.narrativeText?.isNotEmpty ?? false)) ...[
              const Divider(height: 20),
              Text(
                'Ringkasan AI',
                style: textTheme.labelLarge?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 4),
              Text(forecast.narrativeText!, style: textTheme.bodyMedium),
              if (forecast.narrativeDisclaimer != null)
                Text(
                  forecast.narrativeDisclaimer!,
                  style: textTheme.labelSmall?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                    fontStyle: FontStyle.italic,
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }
}

class _ScenarioRow extends StatelessWidget {
  const _ScenarioRow({
    required this.label,
    required this.scenario,
    required this.currency,
    required this.color,
  });

  final String label;
  final ForecastScenarioModel scenario;
  final String currency;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: textTheme.labelLarge?.copyWith(
                    color: color,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                Text(
                  'Saldo akhir: ${CurrencyFormatter.formatRupiah(scenario.endBalanceMinor, currency: currency)}',
                  style: textTheme.labelSmall,
                ),
              ],
            ),
          ),
          Text(
            CurrencyFormatter.formatRupiah(
              scenario.netMinor,
              currency: currency,
            ),
            style: textTheme.titleSmall?.copyWith(
              color: color,
              fontWeight: FontWeight.w800,
            ),
          ),
        ],
      ),
    );
  }
}

class _RecurringRulesCard extends StatelessWidget {
  const _RecurringRulesCard({
    required this.recurring,
    required this.isConfirming,
    required this.onConfirm,
  });

  final RecurringListModel recurring;
  final bool isConfirming;
  final Future<void> Function(String ruleId) onConfirm;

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
              'Pola Transaksi Berulang',
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              recurring.note,
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 10),
            if (recurring.items.isEmpty)
              Text(
                'Belum ada pola berulang yang terdeteksi dari transaksi Anda.',
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              )
            else
              for (final rule in recurring.items)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              rule.description ?? rule.categoryName ?? 'Pola berulang',
                              style: textTheme.bodyMedium?.copyWith(
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            Text(
                              '${CurrencyFormatter.formatRupiah(rule.amountMinor, currency: rule.currency)} • '
                              '${rule.frequency} • '
                              '${rule.isConfirmed ? 'Terkonfirmasi' : 'Menunggu konfirmasi'}',
                              style: textTheme.labelSmall?.copyWith(
                                color: colorScheme.onSurfaceVariant,
                              ),
                            ),
                          ],
                        ),
                      ),
                      if (!rule.isConfirmed)
                        OutlinedButton(
                          onPressed: isConfirming ? null : () => onConfirm(rule.id),
                          child: const Text('Konfirmasi'),
                        )
                      else
                        Icon(
                          Icons.verified_outlined,
                          color: colorScheme.primary,
                          size: 20,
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

class _ForecastHistoryCard extends StatelessWidget {
  const _ForecastHistoryCard({required this.items});

  final List<ForecastHistoryItemModel> items;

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
              'Riwayat Prediksi',
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 8),
            for (final item in items.take(10))
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '${item.horizonStart} s.d. ${item.horizonEnd}',
                      style: textTheme.bodySmall?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    Text(
                      'Perkiraan wajar: ${CurrencyFormatter.formatRupiah(item.predictedNetMinor, currency: item.currency)}'
                      '${item.actualNetMinor != null ? ' • Aktual: ${CurrencyFormatter.formatRupiah(item.actualNetMinor!, currency: item.currency)}' : ' • Menunggu periode selesai'}',
                      style: textTheme.labelSmall?.copyWith(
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
