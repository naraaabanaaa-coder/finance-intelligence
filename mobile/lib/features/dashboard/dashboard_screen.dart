import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:finance_intelligence/features/dashboard/dashboard_controller.dart';
import 'package:finance_intelligence/features/transactions/transaction_list_screen.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:finance_intelligence/widgets/category_breakdown_card.dart';
import 'package:finance_intelligence/widgets/trend_chart.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Layar dashboard keuangan utama (Tahap 14).
///
/// Seluruh angka berasal langsung dari backend (`DashboardSummaryModel`,
/// `CategoryBreakdownModelResult`, `TrendModel`) tanpa dihitung ulang di
/// sisi aplikasi.
class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  final TextEditingController _searchController = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final controller = context.read<DashboardController>();
      controller.listenForSaves();
      controller.load();
    });
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<DashboardController>();
    final summary = controller.summary;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Dashboard Keuangan'),
        actions: [
          IconButton(
            onPressed: controller.isLoading ? null : controller.load,
            icon: const Icon(Icons.refresh),
            tooltip: 'Muat ulang',
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => context.push('/input'),
        icon: const Icon(Icons.add),
        label: const Text('Catat'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 88),
            children: [
              // Pemilih periode.
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    for (final period in dashboardPeriods) ...[
                      ChoiceChip(
                        label: Text(period.label),
                        selected: controller.period.key == period.key,
                        onSelected: (_) => controller.selectPeriod(period),
                      ),
                      const SizedBox(width: 8),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 12),
              if (controller.infoMessage != null) ...[
                Card(
                  color: colorScheme.primaryContainer,
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Text(
                      controller.infoMessage!,
                      style: textTheme.bodySmall?.copyWith(
                        color: colorScheme.onPrimaryContainer,
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
              ],
              if (controller.errorMessage != null) ...[
                AppErrorBanner(
                  message: controller.errorMessage!,
                  onRetry: controller.load,
                ),
                const SizedBox(height: 12),
              ],
              if (controller.isLoading && summary == null)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (summary != null) ...[
                _SummaryCard(summary: summary),
                const SizedBox(height: 12),
                if (summary.pocketSummary != null) ...[
                  _PocketSummaryCard(pocketSummary: summary.pocketSummary!, currency: summary.currency),
                  const SizedBox(height: 12),
                ],
                _ComparisonCard(
                  summary: summary,
                  unavailableMessage: controller.comparisonMessage,
                ),
                const SizedBox(height: 12),
                _NarrativeCard(narrative: summary.narrative),
                const SizedBox(height: 12),
                if (controller.trend != null) ...[
                  TrendChartCard(trend: controller.trend!),
                  const SizedBox(height: 12),
                ],
                if (controller.categories != null) ...[
                  CategoryBreakdownCard(breakdown: controller.categories!),
                  const SizedBox(height: 12),
                ],
                _QuickNavigationRow(),
                const SizedBox(height: 16),
                _TransactionsSection(
                  controller: controller,
                  searchController: _searchController,
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _SummaryCard extends StatelessWidget {
  const _SummaryCard({required this.summary});

  final DashboardSummaryModel summary;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final currency = summary.currency;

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
                    summary.period.label.isNotEmpty
                        ? summary.period.label
                        : 'Ringkasan Periode',
                    style: textTheme.labelLarge?.copyWith(
                      color: colorScheme.onSurfaceVariant,
                    ),
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 3,
                  ),
                  decoration: BoxDecoration(
                    color: colorScheme.surfaceContainerHighest,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    'Dihitung aplikasi',
                    style: textTheme.labelSmall?.copyWith(
                      color: colorScheme.onSurfaceVariant,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              'Saldo seluruh akun',
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 2),
            FittedBox(
              fit: BoxFit.scaleDown,
              alignment: Alignment.centerLeft,
              child: Text(
                CurrencyFormatter.formatRupiah(
                  summary.totalBalanceMinor,
                  currency: currency,
                ),
                style: textTheme.headlineSmall?.copyWith(
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
            const SizedBox(height: 14),
            Row(
              children: [
                Expanded(
                  child: _MetricBox(
                    label: 'Pemasukan',
                    value: CurrencyFormatter.formatRupiah(
                      summary.incomeMinor,
                      currency: currency,
                    ),
                    color: const Color(0xFF0F766E),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _MetricBox(
                    label: 'Pengeluaran',
                    value: CurrencyFormatter.formatRupiah(
                      summary.expenseMinor,
                      currency: currency,
                    ),
                    color: colorScheme.error,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: colorScheme.surfaceContainerLowest,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: colorScheme.outlineVariant),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      'Arus kas bersih',
                      style: textTheme.bodyMedium?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  Text(
                    CurrencyFormatter.formatRupiah(
                      summary.netMinor,
                      currency: currency,
                    ),
                    style: textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                      color: summary.netMinor >= 0
                          ? const Color(0xFF0F766E)
                          : colorScheme.error,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Text(
              '${summary.transactionCount} transaksi tersimpan pada periode ini',
              style: textTheme.labelSmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MetricBox extends StatelessWidget {
  const _MetricBox({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: textTheme.labelSmall?.copyWith(color: color),
          ),
          const SizedBox(height: 4),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              value,
              style: textTheme.titleSmall?.copyWith(
                fontWeight: FontWeight.w700,
                color: color,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ComparisonCard extends StatelessWidget {
  const _ComparisonCard({
    required this.summary,
    required this.unavailableMessage,
  });

  final DashboardSummaryModel summary;
  final String? unavailableMessage;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final comparison = summary.comparison;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  comparison.available
                      ? Icons.compare_arrows
                      : Icons.info_outline,
                  size: 18,
                  color: colorScheme.primary,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Perbandingan Periode',
                    style: textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            if (!comparison.available) ...[
              Text(
                'Data belum cukup',
                style: textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                unavailableMessage ??
                    'Belum ada data pembanding untuk periode sebelumnya.',
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ] else ...[
              if (comparison.previousPeriod != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Text(
                    'Dibanding ${comparison.previousPeriod!.label}',
                    style: textTheme.bodySmall?.copyWith(
                      color: colorScheme.onSurfaceVariant,
                    ),
                  ),
                ),
              Wrap(
                spacing: 12,
                runSpacing: 8,
                children: [
                  _DeltaPill(
                    label: 'Pemasukan',
                    percent: comparison.incomeChangePercent,
                  ),
                  _DeltaPill(
                    label: 'Pengeluaran',
                    percent: comparison.expenseChangePercent,
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _DeltaPill extends StatelessWidget {
  const _DeltaPill({
    required this.label,
    required this.percent,
  });

  final String label;
  final double? percent;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final text = percent == null
        ? '$label: data belum cukup'
        : '$label: ${percent! >= 0 ? '+' : ''}${percent!.toStringAsFixed(1)}%';

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(10),
      ),
      child: Text(text, style: textTheme.labelMedium),
    );
  }
}

class _NarrativeCard extends StatelessWidget {
  const _NarrativeCard({required this.narrative});

  final NarrativeModel narrative;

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
            Row(
              children: [
                Icon(
                  Icons.auto_awesome_outlined,
                  size: 18,
                  color: colorScheme.primary,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Ringkasan Naratif AI',
                    style: textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 3,
                  ),
                  decoration: BoxDecoration(
                    color: colorScheme.secondaryContainer,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    'Buatan AI',
                    style: textTheme.labelSmall?.copyWith(
                      color: colorScheme.onSecondaryContainer,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            if (narrative.available && (narrative.text?.isNotEmpty ?? false)) ...[
              Text(
                narrative.text!,
                style: textTheme.bodyMedium?.copyWith(height: 1.4),
              ),
              const SizedBox(height: 8),
              Text(
                narrative.disclaimer ??
                    'Ringkasan ini dibuat AI dari angka yang sudah dihitung aplikasi.',
                style: textTheme.labelSmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                  fontStyle: FontStyle.italic,
                ),
              ),
            ] else
              Text(
                narrative.reason ??
                    'Ringkasan AI sedang tidak tersedia. Angka di atas tetap akurat '
                        'karena dihitung aplikasi.',
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _PocketSummaryCard extends StatelessWidget {
  const _PocketSummaryCard({
    required this.pocketSummary,
    required this.currency,
  });

  final PocketSummaryModel pocketSummary;
  final String currency;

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
            Row(
              children: [
                Icon(
                  Icons.account_balance_wallet_outlined,
                  size: 18,
                  color: colorScheme.primary,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Saldo Kantong',
                    style: textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                TextButton(
                  onPressed: () => context.push('/pockets'),
                  child: const Text('Tarik Tunai / Kelola'),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Row(
              children: [
                Expanded(
                  child: _MetricBox(
                    label: 'Kantong Utama',
                    value: CurrencyFormatter.formatRupiah(
                      pocketSummary.mainPocketBalanceMinor,
                      currency: currency,
                    ),
                    color: const Color(0xFF2563EB),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _MetricBox(
                    label: 'Kantong Cash',
                    value: CurrencyFormatter.formatRupiah(
                      pocketSummary.cashPocketBalanceMinor,
                      currency: currency,
                    ),
                    color: const Color(0xFF16A34A),
                  ),
                ),
              ],
            ),
            if (pocketSummary.pockets.isEmpty) ...[
              const SizedBox(height: 8),
              Text(
                'Belum ada kantong aktif. Buka menu Kantong untuk membuat Kantong Utama & Kantong Cash.',
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ] else if (pocketSummary.pockets.length > 2) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  for (final pocket in pocketSummary.pockets)
                    Chip(
                      label: Text(
                        '${pocket.name}: ${CurrencyFormatter.formatRupiah(pocket.balanceMinor, currency: pocket.currency)}',
                        style: textTheme.labelSmall,
                      ),
                      visualDensity: VisualDensity.compact,
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _QuickNavigationRow extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        OutlinedButton.icon(
          onPressed: () => context.push('/pockets'),
          icon: const Icon(Icons.swap_horiz, size: 18),
          label: const Text('Kantong & Tarik Tunai'),
        ),
        OutlinedButton.icon(
          onPressed: () => context.push('/plans'),
          icon: const Icon(Icons.event_note_outlined, size: 18),
          label: const Text('Budgeting'),
        ),
        OutlinedButton.icon(
          onPressed: () => context.push('/analysis'),
          icon: const Icon(Icons.analytics_outlined, size: 18),
          label: const Text('Analisis'),
        ),
        OutlinedButton.icon(
          onPressed: () => context.push('/forecast'),
          icon: const Icon(Icons.trending_up, size: 18),
          label: const Text('Prediksi'),
        ),
        OutlinedButton.icon(
          onPressed: () => context.push('/transactions'),
          icon: const Icon(Icons.list_alt, size: 18),
          label: const Text('Semua Transaksi'),
        ),
      ],
    );
  }
}

class _TransactionsSection extends StatelessWidget {
  const _TransactionsSection({
    required this.controller,
    required this.searchController,
  });

  final DashboardController controller;
  final TextEditingController searchController;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                'Transaksi Periode Ini',
                style: textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            TextButton(
              onPressed: () => context.push('/transactions'),
              child: const Text('Filter & semua'),
            ),
          ],
        ),
        const SizedBox(height: 8),
        TextField(
          controller: searchController,
          textInputAction: TextInputAction.search,
          onSubmitted: controller.search,
          decoration: InputDecoration(
            hintText: 'Cari transaksi...',
            prefixIcon: const Icon(Icons.search),
            suffixIcon: IconButton(
              icon: const Icon(Icons.arrow_forward),
              tooltip: 'Cari',
              onPressed: () => controller.search(searchController.text),
            ),
          ),
        ),
        const SizedBox(height: 12),
        if (controller.transactions.isEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Text(
                'Belum ada transaksi yang cocok pada periode ini.',
                textAlign: TextAlign.center,
                style: textTheme.bodyMedium?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ),
          )
        else
          for (final tx in controller.transactions)
            TransactionTileCard(
              transaction: tx,
              isDeleting: controller.isDeleting(tx.id),
              onDelete: () async {
                final confirmed =
                    await confirmDeleteTransactionDialog(context, tx);
                if (!confirmed || !context.mounted) return;
                final deleted = await controller.deleteTransaction(tx.id);
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(
                      deleted
                          ? 'Transaksi berhasil dihapus.'
                          : (controller.errorMessage ??
                              'Gagal menghapus transaksi.'),
                    ),
                  ),
                );
              },
            ),
      ],
    );
  }
}
