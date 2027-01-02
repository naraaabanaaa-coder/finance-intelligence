import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/monthly_plan.dart';
import 'package:finance_intelligence/features/plans/monthly_plan_controller.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

enum _BudgetTab { plan, analysis, history }

/// Dashboard Budgeting Bulanan (TERPISAH dari Dashboard Keuangan Utama).
///
/// Menyimpan rencana keuangan bulanan saja. Angka aktual pada tab Analisis
/// diambil read-only dari transaksi aktual berstatus `saved`.
class MonthlyPlanScreen extends StatefulWidget {
  const MonthlyPlanScreen({super.key});

  @override
  State<MonthlyPlanScreen> createState() => _MonthlyPlanScreenState();
}

class _MonthlyPlanScreenState extends State<MonthlyPlanScreen> {
  _BudgetTab _tab = _BudgetTab.plan;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        context.read<MonthlyPlanController>().load();
      }
    });
  }

  Future<void> _showCreatePlanDialog() async {
    final controller = context.read<MonthlyPlanController>();
    final created = await showDialog<bool>(
      context: context,
      builder: (context) => _CreatePlanDialog(
        monthLabel: controller.monthLabel,
        onCreate: ({title, notes}) => controller.createPlan(
          title: title,
          notes: notes,
        ),
      ),
    );
    if (created == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Budgeting bulanan berhasil dibuat.')),
      );
    }
  }

  Future<void> _showItemSheet({MonthlyPlanItemModel? existing}) async {
    final controller = context.read<MonthlyPlanController>();
    if (controller.accounts.isEmpty) {
      final goPockets = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Belum Ada Kantong'),
          content: const Text(
            'Buat minimal satu kantong terlebih dahulu sebelum menambah pos anggaran.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(false),
              child: const Text('Nanti'),
            ),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(true),
              child: const Text('Buka Kantong'),
            ),
          ],
        ),
      );
      if (goPockets == true && mounted) {
        await context.push('/pockets');
        if (mounted) await controller.load();
      }
      return;
    }

    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => _PlanItemSheet(
        accounts: controller.accounts,
        categories: controller.categories,
        existing: existing,
        onSave: ({
          required accountId,
          categoryId,
          required type,
          required name,
          required plannedAmountMinor,
          notes,
        }) =>
            controller.addOrUpdateItem(
          existingItemId: existing?.id,
          accountId: accountId,
          categoryId: categoryId,
          type: type,
          name: name,
          plannedAmountMinor: plannedAmountMinor,
          notes: notes,
        ),
      ),
    );
    if (saved == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            existing == null
                ? 'Pos anggaran ditambahkan.'
                : 'Pos anggaran diperbarui.',
          ),
        ),
      );
    }
  }

  Future<void> _showAIBudgetSheet() async {
    final controller = context.read<MonthlyPlanController>();
    if (controller.plan == null) return;
    if (controller.accounts.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Siapkan minimal satu kantong sebelum memakai AI Budgeting.'),
        ),
      );
      return;
    }

    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => _AIBudgetInputSheet(
        controller: controller,
      ),
    );
    if (saved == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Rencana anggaran AI berhasil disimpan.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<MonthlyPlanController>();
    final plan = controller.plan;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Budgeting Bulanan'),
        actions: [
          IconButton(
            onPressed: () async {
              await context.push('/pockets');
              if (mounted) await controller.load();
            },
            icon: const Icon(Icons.account_balance_wallet_outlined),
            tooltip: 'Kelola Kantong',
          ),
          IconButton(
            onPressed: controller.isLoading ? null : controller.load,
            icon: const Icon(Icons.refresh),
            tooltip: 'Muat ulang',
          ),
        ],
      ),
      floatingActionButton: plan == null || _tab == _BudgetTab.history
          ? null
          : FloatingActionButton.extended(
              onPressed: controller.isBusy ? null : () => _showItemSheet(),
              icon: const Icon(Icons.add),
              label: const Text('Tambah Anggaran'),
            ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            children: [
              // Pemilih bulan & tahun
              Card(
                child: Padding(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                  child: Row(
                    children: [
                      IconButton(
                        onPressed: controller.isLoading
                            ? null
                            : () => controller.changeMonth(-1),
                        icon: const Icon(Icons.chevron_left),
                        tooltip: 'Bulan sebelumnya',
                      ),
                      Expanded(
                        child: Text(
                          controller.monthLabel,
                          textAlign: TextAlign.center,
                          style: textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      IconButton(
                        onPressed: controller.isLoading
                            ? null
                            : () => controller.changeMonth(1),
                        icon: const Icon(Icons.chevron_right),
                        tooltip: 'Bulan berikutnya',
                      ),
                    ],
                  ),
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
              if (controller.isLoading && plan == null)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else ...[
                SegmentedButton<_BudgetTab>(
                  segments: [
                    const ButtonSegment(
                      value: _BudgetTab.plan,
                      label: Text('Anggaran'),
                      icon: Icon(Icons.event_note_outlined, size: 18),
                    ),
                    const ButtonSegment(
                      value: _BudgetTab.analysis,
                      label: Text('Analisis'),
                      icon: Icon(Icons.analytics_outlined, size: 18),
                    ),
                    ButtonSegment(
                      value: _BudgetTab.history,
                      label: Text('Histori (${controller.history.length})'),
                      icon: const Icon(Icons.history, size: 18),
                    ),
                  ],
                  selected: {_tab},
                  onSelectionChanged: (s) => setState(() => _tab = s.first),
                ),
                const SizedBox(height: 12),
                if (_tab == _BudgetTab.history)
                  _HistorySection(
                    history: controller.history,
                    selectedYear: controller.year,
                    selectedMonth: controller.month,
                    onSelect: (y, m) async {
                      await controller.selectMonth(y, m);
                      if (mounted) {
                        setState(() => _tab = _BudgetTab.plan);
                      }
                    },
                  )
                else if (plan == null)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        children: [
                          Icon(
                            Icons.event_note_outlined,
                            size: 48,
                            color: colorScheme.primary,
                          ),
                          const SizedBox(height: 12),
                          Text(
                            'Belum ada budgeting untuk ${controller.monthLabel}',
                            textAlign: TextAlign.center,
                            style: textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            'Budgeting adalah rencana pemasukan dan alokasi '
                            'pengeluaran bulanan. Transaksi aktual dicatat di '
                            'Dashboard Keuangan Utama dan tidak mengubah angka budget.',
                            textAlign: TextAlign.center,
                            style: textTheme.bodySmall?.copyWith(
                              color: colorScheme.onSurfaceVariant,
                            ),
                          ),
                          const SizedBox(height: 16),
                          FilledButton.icon(
                            onPressed:
                                controller.isBusy ? null : _showCreatePlanDialog,
                            icon: const Icon(Icons.add),
                            label: Text('Buat Budgeting ${controller.monthLabel}'),
                          ),
                        ],
                      ),
                    ),
                  )
                else if (_tab == _BudgetTab.plan) ...[
                  _BudgetSummaryCard(plan: plan),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      FilledButton.icon(
                        onPressed:
                            controller.isBusy ? null : _showAIBudgetSheet,
                        icon: const Icon(Icons.auto_awesome, size: 18),
                        label: const Text('Input AI Budgeting'),
                      ),
                      OutlinedButton.icon(
                        onPressed: controller.isBusy
                            ? null
                            : () async {
                                final (count, err) =
                                    await controller.copyFromPreviousMonth();
                                if (!context.mounted) return;
                                ScaffoldMessenger.of(context).showSnackBar(
                                  SnackBar(
                                    content: Text(
                                      err ??
                                          '$count pos anggaran disalin dari bulan lalu.',
                                    ),
                                  ),
                                );
                              },
                        icon: const Icon(Icons.copy_outlined, size: 18),
                        label: const Text('Salin Bulan Lalu'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  _BudgetItemsSection(
                    plan: plan,
                    onEdit: (item) => _showItemSheet(existing: item),
                    onDelete: (item) async {
                      final err = await controller.deleteItem(item.id);
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(err ?? 'Pos anggaran dihapus.'),
                        ),
                      );
                    },
                  ),
                ] else ...[
                  _BudgetVsActualAnalysisSection(
                    plan: plan,
                    onOpenActualInput: () => context.push('/input'),
                  ),
                ],
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _BudgetSummaryCard extends StatelessWidget {
  const _BudgetSummaryCard({required this.plan});

  final MonthlyPlanDetailModel plan;

  @override
  Widget build(BuildContext context) {
    final s = plan.summary;
    final c = plan.currency;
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
                Expanded(
                  child: Text(
                    plan.title?.isNotEmpty == true
                        ? plan.title!
                        : 'Rencana ${plan.monthLabel}',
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
                    'Hanya Rencana',
                    style: textTheme.labelSmall?.copyWith(
                      color: colorScheme.onSecondaryContainer,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: _PlanStatTile(
                    label: 'Target Pemasukan',
                    value: CurrencyFormatter.formatRupiah(
                      s.plannedIncomeMinor,
                      currency: c,
                    ),
                    color: const Color(0xFF0F766E),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _PlanStatTile(
                    label: 'Rencana Pengeluaran',
                    value: CurrencyFormatter.formatRupiah(
                      s.plannedExpenseMinor,
                      currency: c,
                    ),
                    color: const Color(0xFFEA580C),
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
                      'Estimasi Sisa Uang',
                      style: textTheme.bodyMedium?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  Text(
                    CurrencyFormatter.formatRupiah(
                      s.plannedNetMinor,
                      currency: c,
                    ),
                    style: textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w800,
                      color: s.plannedNetMinor >= 0
                          ? const Color(0xFF0F766E)
                          : colorScheme.error,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Angka ini tidak mengubah saldo kantong maupun laporan transaksi aktual.',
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

class _PlanStatTile extends StatelessWidget {
  const _PlanStatTile({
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
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: textTheme.labelSmall?.copyWith(color: color)),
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

class _BudgetItemsSection extends StatelessWidget {
  const _BudgetItemsSection({
    required this.plan,
    required this.onEdit,
    required this.onDelete,
  });

  final MonthlyPlanDetailModel plan;
  final void Function(MonthlyPlanItemModel) onEdit;
  final void Function(MonthlyPlanItemModel) onDelete;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (plan.items.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Text(
            'Belum ada pos anggaran. Gunakan "Input AI Budgeting" atau tekan '
            '"Tambah Anggaran" untuk menyusun rencana bulan ini.',
            textAlign: TextAlign.center,
            style: textTheme.bodyMedium?.copyWith(
              color: colorScheme.onSurfaceVariant,
            ),
          ),
        ),
      );
    }

    final incomes = plan.items.where((i) => i.isIncome).toList();
    final expenses = plan.items.where((i) => !i.isIncome).toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (incomes.isNotEmpty) ...[
          Text(
            'Target Pemasukan',
            style: textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          for (final item in incomes)
            _PlanOnlyItemCard(
              item: item,
              currency: plan.currency,
              onEdit: () => onEdit(item),
              onDelete: () => onDelete(item),
            ),
          const SizedBox(height: 12),
        ],
        if (expenses.isNotEmpty) ...[
          Text(
            'Alokasi Pengeluaran',
            style: textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          for (final item in expenses)
            _PlanOnlyItemCard(
              item: item,
              currency: plan.currency,
              onEdit: () => onEdit(item),
              onDelete: () => onDelete(item),
            ),
        ],
      ],
    );
  }
}

class _PlanOnlyItemCard extends StatelessWidget {
  const _PlanOnlyItemCard({
    required this.item,
    required this.currency,
    required this.onEdit,
    required this.onDelete,
  });

  final MonthlyPlanItemModel item;
  final String currency;
  final VoidCallback onEdit;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final accent =
        item.isIncome ? const Color(0xFF0F766E) : const Color(0xFFEA580C);

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: accent.withValues(alpha: 0.12),
          child: Icon(
            item.isIncome ? Icons.trending_up : Icons.category_outlined,
            color: accent,
            size: 20,
          ),
        ),
        title: Text(
          item.name,
          style: textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
        ),
        subtitle: Text(
          [
            if (item.categoryName != null) 'Kategori: ${item.categoryName}',
            'Kantong: ${item.accountName}',
            if (item.notes != null && item.notes!.isNotEmpty) item.notes!,
          ].join(' • '),
          style: textTheme.labelSmall?.copyWith(
            color: colorScheme.onSurfaceVariant,
          ),
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              CurrencyFormatter.formatRupiah(
                item.plannedAmountMinor,
                currency: currency,
              ),
              style: textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w700,
                color: accent,
              ),
            ),
            PopupMenuButton<String>(
              onSelected: (v) {
                if (v == 'edit') onEdit();
                if (v == 'delete') onDelete();
              },
              itemBuilder: (_) => const [
                PopupMenuItem(value: 'edit', child: Text('Ubah')),
                PopupMenuItem(value: 'delete', child: Text('Hapus')),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _BudgetVsActualAnalysisSection extends StatelessWidget {
  const _BudgetVsActualAnalysisSection({
    required this.plan,
    required this.onOpenActualInput,
  });

  final MonthlyPlanDetailModel plan;
  final VoidCallback onOpenActualInput;

  @override
  Widget build(BuildContext context) {
    final s = plan.summary;
    final c = plan.currency;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final expenses = plan.items.where((i) => !i.isIncome).toList();
    final incomes = plan.items.where((i) => i.isIncome).toList();

    final ratio = s.plannedExpenseMinor > 0
        ? (s.actualExpenseMinor / s.plannedExpenseMinor).clamp(0.0, 1.0)
        : 0.0;
    final overAll =
        s.plannedExpenseMinor > 0 && s.actualExpenseMinor > s.plannedExpenseMinor;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Ringkasan Budget vs Actual
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        'Analisis Budget vs Realisasi',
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
                        color: colorScheme.surfaceContainerHighest,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        'Data Aktual (Read-only)',
                        style: textTheme.labelSmall,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      'Penggunaan Anggaran Pengeluaran',
                      style: textTheme.bodySmall?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    Text(
                      s.expenseProgressPercent == null
                          ? '-'
                          : '${s.expenseProgressPercent!.toStringAsFixed(1)}%',
                      style: textTheme.labelLarge?.copyWith(
                        fontWeight: FontWeight.w800,
                        color: overAll
                            ? colorScheme.error
                            : const Color(0xFF0F766E),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                ClipRRect(
                  borderRadius: BorderRadius.circular(6),
                  child: LinearProgressIndicator(
                    value: ratio,
                    minHeight: 10,
                    color: overAll
                        ? colorScheme.error
                        : const Color(0xFF0F766E),
                    backgroundColor: (overAll
                            ? colorScheme.error
                            : const Color(0xFF0F766E))
                        .withValues(alpha: 0.14),
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  'Aktual ${CurrencyFormatter.formatRupiah(s.actualExpenseMinor, currency: c)} '
                  'dari Budget ${CurrencyFormatter.formatRupiah(s.plannedExpenseMinor, currency: c)}',
                  style: textTheme.bodySmall,
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    _AnalysisChip(
                      label: 'Over Budget (${s.overBudgetCount})',
                      value: CurrencyFormatter.formatRupiah(
                        s.totalOverBudgetMinor,
                        currency: c,
                      ),
                      color: colorScheme.error,
                    ),
                    _AnalysisChip(
                      label: 'Penghematan (${s.underBudgetCount})',
                      value: CurrencyFormatter.formatRupiah(
                        s.totalUnderBudgetMinor,
                        currency: c,
                      ),
                      color: const Color(0xFF16A34A),
                    ),
                    if (s.topExpenseCategoryName != null &&
                        s.topExpenseCategoryAmountMinor > 0)
                      _AnalysisChip(
                        label: 'Terbesar: ${s.topExpenseCategoryName}',
                        value: CurrencyFormatter.formatRupiah(
                          s.topExpenseCategoryAmountMinor,
                          currency: c,
                        ),
                        color: const Color(0xFF2563EB),
                      ),
                    if (s.dailyAverageExpenseMinor > 0)
                      _AnalysisChip(
                        label: 'Rata-rata / hari',
                        value: CurrencyFormatter.formatRupiah(
                          s.dailyAverageExpenseMinor,
                          currency: c,
                        ),
                        color: const Color(0xFF7C3AED),
                      ),
                  ],
                ),
                if (s.spendingInsights.isNotEmpty) ...[
                  const Divider(height: 22),
                  Text(
                    'Analisis Kebiasaan Pengeluaran',
                    style: textTheme.labelLarge?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 6),
                  for (final insight in s.spendingInsights)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 4),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(
                            Icons.insights,
                            size: 16,
                            color: colorScheme.primary,
                          ),
                          const SizedBox(width: 6),
                          Expanded(
                            child: Text(insight, style: textTheme.bodySmall),
                          ),
                        ],
                      ),
                    ),
                ],
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: onOpenActualInput,
                  icon: const Icon(Icons.add_card, size: 18),
                  label: const Text('Catat Transaksi Aktual (Dashboard Utama)'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),

        // Perbandingan per kategori pengeluaran
        if (expenses.isNotEmpty) ...[
          Text(
            'Perbandingan Pengeluaran per Kategori',
            style: textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          for (final item in expenses)
            _ComparisonCard(item: item, currency: c),
          const SizedBox(height: 12),
        ],

        // Perbandingan target pemasukan
        if (incomes.isNotEmpty) ...[
          Text(
            'Target vs Realisasi Pemasukan',
            style: textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          for (final item in incomes)
            _ComparisonCard(item: item, currency: c),
          const SizedBox(height: 12),
        ],

        // Daftar transaksi aktual terkait (read-only)
        Text(
          'Transaksi Aktual Bulan Ini (${plan.linkedTransactions.length})',
          style: textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 8),
        if (plan.linkedTransactions.isEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(
                'Belum ada transaksi aktual tersimpan pada ${plan.monthLabel}.',
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ),
          )
        else
          for (final tx in plan.linkedTransactions)
            Card(
              margin: const EdgeInsets.only(bottom: 6),
              child: ListTile(
                dense: true,
                title: Text(
                  tx.description?.isNotEmpty == true
                      ? tx.description!
                      : (tx.categoryName ?? tx.typeLabel),
                  style: textTheme.bodyMedium?.copyWith(
                    fontWeight: FontWeight.w600,
                  ),
                ),
                subtitle: Text(
                  '${CurrencyFormatter.formatDateShort(tx.occurredOn)} • '
                  '${tx.accountName}'
                  '${tx.categoryName != null ? ' • ${tx.categoryName}' : ''}'
                  '${tx.matchedPlanItemName != null ? ' • Pos: ${tx.matchedPlanItemName}' : ' • Di luar budget'}',
                  style: textTheme.labelSmall,
                ),
                trailing: Text(
                  '${tx.isIncome ? '+' : '-'}${CurrencyFormatter.formatRupiah(tx.amountMinor, currency: c)}',
                  style: textTheme.bodySmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: tx.isIncome
                        ? const Color(0xFF0F766E)
                        : colorScheme.error,
                  ),
                ),
              ),
            ),

        // Data realisasi lama (kompatibilitas mundur, read-only)
        if (plan.realizations.isNotEmpty) ...[
          const SizedBox(height: 12),
          Card(
            child: ExpansionTile(
              title: Text(
                'Catatan Realisasi Lama (${plan.realizations.length})',
                style: textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              children: [
                for (final real in plan.realizations)
                  ListTile(
                    dense: true,
                    title: Text(
                      real.description?.isNotEmpty == true
                          ? real.description!
                          : (real.planItemName ?? real.typeLabel),
                    ),
                    subtitle: Text(
                      '${CurrencyFormatter.formatDateShort(real.occurredOn)} • ${real.accountName}',
                    ),
                    trailing: Text(
                      CurrencyFormatter.formatRupiah(
                        real.amountMinor,
                        currency: c,
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ],
    );
  }
}

class _AnalysisChip extends StatelessWidget {
  const _AnalysisChip({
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
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.09),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(label, style: textTheme.labelSmall?.copyWith(color: color)),
          Text(
            value,
            style: textTheme.labelMedium?.copyWith(
              color: color,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class _ComparisonCard extends StatelessWidget {
  const _ComparisonCard({
    required this.item,
    required this.currency,
  });

  final MonthlyPlanItemModel item;
  final String currency;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final ratio = item.plannedAmountMinor > 0
        ? (item.actualAmountMinor / item.plannedAmountMinor).clamp(0.0, 1.0)
        : 0.0;

    final (Color badgeColor, String badgeLabel) = switch (item.budgetStatus) {
      'over_budget' => (colorScheme.error, 'Over Budget'),
      'near_limit' => (const Color(0xFFD97706), 'Hampir Habis'),
      'achieved' => (const Color(0xFF0F766E), 'Tercapai'),
      'in_progress' => (const Color(0xFF2563EB), 'Proses'),
      _ => (const Color(0xFF16A34A), 'Under Budget'),
    };

    final diff = item.remainingAmountMinor;
    final diffText = item.isIncome
        ? (diff <= 0
            ? '+${CurrencyFormatter.formatRupiah(-diff, currency: currency)}'
            : 'Kurang ${CurrencyFormatter.formatRupiah(diff, currency: currency)}')
        : (diff >= 0
            ? '+${CurrencyFormatter.formatRupiah(diff, currency: currency)} (hemat)'
            : '-${CurrencyFormatter.formatRupiah(-diff, currency: currency)} (lebih)');

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        item.name,
                        style: textTheme.titleSmall?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        item.categoryName != null
                            ? 'Kategori: ${item.categoryName}'
                            : 'Kantong: ${item.accountName}',
                        style: textTheme.labelSmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 3,
                  ),
                  decoration: BoxDecoration(
                    color: badgeColor.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    badgeLabel,
                    style: textTheme.labelSmall?.copyWith(
                      color: badgeColor,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            ClipRRect(
              borderRadius: BorderRadius.circular(5),
              child: LinearProgressIndicator(
                value: ratio,
                minHeight: 8,
                color: badgeColor,
                backgroundColor: badgeColor.withValues(alpha: 0.14),
              ),
            ),
            const SizedBox(height: 6),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  'Budget: ${CurrencyFormatter.formatRupiah(item.plannedAmountMinor, currency: currency)}',
                  style: textTheme.bodySmall,
                ),
                Text(
                  item.progressPercent == null
                      ? '-'
                      : '${item.progressPercent!.toStringAsFixed(0)}%',
                  style: textTheme.labelMedium?.copyWith(
                    color: badgeColor,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  'Realisasi: ${CurrencyFormatter.formatRupiah(item.actualAmountMinor, currency: currency)}',
                  style: textTheme.bodySmall?.copyWith(
                    fontWeight: FontWeight.w600,
                  ),
                ),
                Text(
                  'Selisih: $diffText',
                  style: textTheme.labelSmall?.copyWith(
                    color: badgeColor,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _HistorySection extends StatelessWidget {
  const _HistorySection({
    required this.history,
    required this.selectedYear,
    required this.selectedMonth,
    required this.onSelect,
  });

  final List<MonthlyPlanOverviewModel> history;
  final int selectedYear;
  final int selectedMonth;
  final void Function(int year, int month) onSelect;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (history.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(
            'Belum ada histori budgeting bulanan.',
            textAlign: TextAlign.center,
            style: textTheme.bodyMedium?.copyWith(
              color: colorScheme.onSurfaceVariant,
            ),
          ),
        ),
      );
    }

    return Column(
      children: [
        for (final h in history)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              selected: h.year == selectedYear && h.month == selectedMonth,
              leading: CircleAvatar(
                backgroundColor: colorScheme.primaryContainer,
                child: Icon(
                  Icons.calendar_month,
                  color: colorScheme.onPrimaryContainer,
                  size: 20,
                ),
              ),
              title: Text(
                h.monthLabel,
                style: textTheme.titleSmall?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              subtitle: Text(
                'Target masuk: ${CurrencyFormatter.formatRupiah(h.summary.plannedIncomeMinor, currency: h.currency)} • '
                'Rencana keluar: ${CurrencyFormatter.formatRupiah(h.summary.plannedExpenseMinor, currency: h.currency)}\n'
                'Estimasi sisa: ${CurrencyFormatter.formatRupiah(h.summary.plannedNetMinor, currency: h.currency)}',
                style: textTheme.labelSmall,
              ),
              isThreeLine: true,
              trailing: const Icon(Icons.chevron_right),
              onTap: () => onSelect(h.year, h.month),
            ),
          ),
      ],
    );
  }
}

class _DraftBudgetRow {
  _DraftBudgetRow({
    required this.selected,
    required this.type,
    required this.name,
    required this.amountText,
    required this.accountId,
    this.categoryId,
    this.reason,
  });

  bool selected;
  String type;
  String name;
  String amountText;
  String accountId;
  String? categoryId;
  String? reason;
}

class _AIBudgetInputSheet extends StatefulWidget {
  const _AIBudgetInputSheet({required this.controller});

  final MonthlyPlanController controller;

  @override
  State<_AIBudgetInputSheet> createState() => _AIBudgetInputSheetState();
}

class _AIBudgetInputSheetState extends State<_AIBudgetInputSheet> {
  final _textController = TextEditingController();
  bool _parsing = false;
  bool _saving = false;
  String? _error;
  String? _message;
  List<String> _warnings = const [];
  List<_DraftBudgetRow> _rows = [];

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _analyze() async {
    final text = _textController.text.trim();
    if (text.isEmpty) {
      setState(() => _error = 'Tuliskan rencana anggaran terlebih dahulu.');
      return;
    }
    setState(() {
      _parsing = true;
      _error = null;
      _message = null;
    });
    final (result, err) = await widget.controller.parseBudgetWithAI(text);
    if (!mounted) return;
    if (err != null || result == null) {
      setState(() {
        _parsing = false;
        _error = err ?? 'Gagal menganalisis teks budget.';
      });
      return;
    }
    final defaultAccId = widget.controller.accounts.first.id;
    setState(() {
      _parsing = false;
      _message = result.message;
      _warnings = result.warnings;
      _rows = [
        for (final item in result.items)
          _DraftBudgetRow(
            selected: true,
            type: item.type == 'income' ? 'income' : 'expense',
            name: item.name,
            amountText: item.plannedAmountMinor?.toString() ?? '',
            accountId: item.accountId ?? defaultAccId,
            categoryId: item.categoryId,
            reason: item.reason,
          ),
      ];
    });
  }

  Future<void> _confirmSave() async {
    final chosen = _rows.where((r) => r.selected).toList();
    if (chosen.isEmpty) {
      setState(() => _error = 'Pilih minimal satu pos anggaran untuk disimpan.');
      return;
    }
    final payload = <Map<String, dynamic>>[];
    for (final row in chosen) {
      final cleanName = row.name.trim();
      final digits = row.amountText.replaceAll(RegExp(r'[^0-9]'), '');
      final amount = int.tryParse(digits);
      if (cleanName.isEmpty || amount == null || amount <= 0) {
        setState(() => _error =
            'Pastikan nama dan nominal (> 0) semua pos terpilih sudah terisi.');
        return;
      }
      payload.add({
        'account_id': row.accountId,
        if (row.categoryId != null && row.categoryId!.isNotEmpty)
          'category_id': row.categoryId,
        'type': row.type,
        'name': cleanName,
        'planned_amount_minor': amount,
      });
    }

    setState(() {
      _saving = true;
      _error = null;
    });
    final err = await widget.controller.saveBudgetBatch(payload);
    if (!mounted) return;
    if (err != null) {
      setState(() {
        _saving = false;
        _error = err;
      });
      return;
    }
    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Icon(Icons.auto_awesome, color: colorScheme.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Input AI Budgeting',
                    style: textTheme.titleLarge?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                IconButton(
                  onPressed: () => Navigator.of(context).pop(false),
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            Text(
              'Hanya disimpan sebagai RENCANA anggaran setelah Anda memeriksa dan menekan Konfirmasi.',
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _textController,
              maxLines: 3,
              minLines: 2,
              decoration: const InputDecoration(
                labelText: 'Tulis rencana bulanan',
                hintText:
                    'Contoh: Makan 3 juta, bayar hutang 2 juta, jalan-jalan 1 juta, transportasi 500 ribu dan pemasukan 10 juta',
              ),
            ),
            const SizedBox(height: 10),
            FilledButton.tonalIcon(
              onPressed: _parsing || _saving ? null : _analyze,
              icon: _parsing
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.auto_awesome, size: 18),
              label: Text(_parsing ? 'Menganalisis...' : 'Analisis Rencana'),
            ),
            if (_message != null) ...[
              const SizedBox(height: 10),
              Text(
                _message!,
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.primary,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
            for (final w in _warnings) ...[
              const SizedBox(height: 4),
              Text(
                w,
                style: textTheme.labelSmall?.copyWith(color: colorScheme.error),
              ),
            ],
            if (_rows.isNotEmpty) ...[
              const Divider(height: 22),
              Text(
                'Periksa & Konfirmasi (${_rows.where((r) => r.selected).length} dipilih)',
                style: textTheme.titleSmall?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 8),
              for (var i = 0; i < _rows.length; i++)
                _buildReviewRow(i, _rows[i]),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: _saving ? null : _confirmSave,
                child: Text(
                  _saving
                      ? 'Menyimpan...'
                      : 'Konfirmasi & Simpan ke Budgeting',
                ),
              ),
            ],
            if (_error != null) ...[
              const SizedBox(height: 10),
              Text(
                _error!,
                style: TextStyle(color: colorScheme.error),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildReviewRow(int index, _DraftBudgetRow row) {
    final matchingCats = widget.controller.categories
        .where((c) => c.kind == row.type && !c.isArchived)
        .toList();
    final validCat =
        matchingCats.any((c) => c.id == row.categoryId) ? row.categoryId : null;

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Column(
          children: [
            Row(
              children: [
                Checkbox(
                  value: row.selected,
                  onChanged: (v) =>
                      setState(() => row.selected = v ?? false),
                ),
                Expanded(
                  child: TextFormField(
                    initialValue: row.name,
                    decoration: const InputDecoration(
                      labelText: 'Pos',
                      isDense: true,
                    ),
                    onChanged: (v) => row.name = v,
                  ),
                ),
                const SizedBox(width: 8),
                DropdownButton<String>(
                  value: row.type,
                  items: const [
                    DropdownMenuItem(value: 'expense', child: Text('Keluar')),
                    DropdownMenuItem(value: 'income', child: Text('Masuk')),
                  ],
                  onChanged: (v) {
                    if (v != null) {
                      setState(() {
                        row.type = v;
                        row.categoryId = null;
                      });
                    }
                  },
                ),
              ],
            ),
            const SizedBox(height: 6),
            Row(
              children: [
                Expanded(
                  child: TextFormField(
                    initialValue: row.amountText,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                      labelText: 'Nominal (Rp)',
                      isDense: true,
                    ),
                    onChanged: (v) => row.amountText = v,
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: DropdownButtonFormField<String?>(
                    key: ValueKey('ai-cat-$index-${row.type}-$validCat'),
                    initialValue: validCat,
                    isExpanded: true,
                    decoration: const InputDecoration(
                      labelText: 'Kategori',
                      isDense: true,
                    ),
                    items: [
                      const DropdownMenuItem<String?>(
                        value: null,
                        child: Text('Pilih kategori'),
                      ),
                      for (final cat in matchingCats)
                        DropdownMenuItem<String?>(
                          value: cat.id,
                          child: Text(cat.name, overflow: TextOverflow.ellipsis),
                        ),
                    ],
                    onChanged: (v) => setState(() => row.categoryId = v),
                  ),
                ),
              ],
            ),
            if (row.reason != null && row.reason!.isNotEmpty) ...[
              const SizedBox(height: 4),
              Align(
                alignment: Alignment.centerLeft,
                child: Text(
                  row.reason!,
                  style: Theme.of(context).textTheme.labelSmall?.copyWith(
                        color: const Color(0xFFD97706),
                      ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _PlanItemSheet extends StatefulWidget {
  const _PlanItemSheet({
    required this.accounts,
    required this.categories,
    required this.onSave,
    this.existing,
  });

  final List<AccountModel> accounts;
  final List<CategoryModel> categories;
  final MonthlyPlanItemModel? existing;
  final Future<String?> Function({
    required String accountId,
    String? categoryId,
    required String type,
    required String name,
    required int plannedAmountMinor,
    String? notes,
  }) onSave;

  @override
  State<_PlanItemSheet> createState() => _PlanItemSheetState();
}

class _PlanItemSheetState extends State<_PlanItemSheet> {
  late final TextEditingController _nameController;
  late final TextEditingController _amountController;
  late final TextEditingController _notesController;
  late String _accountId;
  String? _categoryId;
  late String _type;
  bool _saving = false;
  String? _formError;

  @override
  void initState() {
    super.initState();
    final e = widget.existing;
    _nameController = TextEditingController(text: e?.name ?? '');
    _amountController = TextEditingController(
      text: e != null ? e.plannedAmountMinor.toString() : '',
    );
    _notesController = TextEditingController(text: e?.notes ?? '');
    _accountId = e?.accountId ?? widget.accounts.first.id;
    _categoryId = e?.categoryId;
    _type = e?.type ?? 'expense';
  }

  @override
  void dispose() {
    _nameController.dispose();
    _amountController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  List<CategoryModel> get _matchingCategories =>
      widget.categories.where((c) => c.kind == _type && !c.isArchived).toList();

  Future<void> _submit() async {
    final name = _nameController.text.trim();
    final cleaned = _amountController.text
        .replaceAll('.', '')
        .replaceAll(',', '')
        .trim();
    final amount = int.tryParse(cleaned);

    if (name.isEmpty) {
      setState(() => _formError = 'Nama pos anggaran wajib diisi.');
      return;
    }
    if (amount == null || amount <= 0) {
      setState(() => _formError = 'Nominal anggaran harus lebih dari nol.');
      return;
    }

    setState(() {
      _saving = true;
      _formError = null;
    });
    final err = await widget.onSave(
      accountId: _accountId,
      categoryId: _categoryId,
      type: _type,
      name: name,
      plannedAmountMinor: amount,
      notes: _notesController.text.trim(),
    );
    if (!mounted) return;
    if (err != null) {
      setState(() {
        _saving = false;
        _formError = err;
      });
      return;
    }
    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final matchingCats = _matchingCategories;
    final validCat =
        matchingCats.any((c) => c.id == _categoryId) ? _categoryId : null;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              widget.existing == null
                  ? 'Tambah Pos Anggaran'
                  : 'Ubah Pos Anggaran',
              style: Theme.of(context)
                  .textTheme
                  .titleLarge
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 14),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'expense', label: Text('Pengeluaran')),
                ButtonSegment(value: 'income', label: Text('Target Pemasukan')),
              ],
              selected: {_type},
              onSelectionChanged: (s) {
                setState(() {
                  _type = s.first;
                  if (!_matchingCategories.any((c) => c.id == _categoryId)) {
                    _categoryId = null;
                  }
                });
              },
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _nameController,
              decoration: const InputDecoration(
                labelText: 'Nama pos',
                hintText: 'Contoh: Makan, Bayar Hutang, Transportasi, Gaji',
              ),
              textCapitalization: TextCapitalization.sentences,
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String?>(
              key: ValueKey('item-cat-$_type-$validCat'),
              initialValue: validCat,
              decoration: const InputDecoration(
                labelText: 'Kategori (agar otomatis terhubung ke transaksi aktual)',
              ),
              items: [
                const DropdownMenuItem<String?>(
                  value: null,
                  child: Text('Pilih kategori'),
                ),
                for (final cat in matchingCats)
                  DropdownMenuItem<String?>(
                    value: cat.id,
                    child: Text(cat.name),
                  ),
              ],
              onChanged: (v) => setState(() => _categoryId = v),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _amountController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'Nominal rencana (Rp)',
              ),
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              initialValue: _accountId,
              decoration: const InputDecoration(labelText: 'Kantong / Akun'),
              items: [
                for (final acc in widget.accounts)
                  DropdownMenuItem(value: acc.id, child: Text(acc.name)),
              ],
              onChanged: (v) {
                if (v != null) setState(() => _accountId = v);
              },
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _notesController,
              decoration: const InputDecoration(
                labelText: 'Catatan (opsional)',
              ),
            ),
            if (_formError != null) ...[
              const SizedBox(height: 10),
              Text(
                _formError!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 18),
            ElevatedButton(
              onPressed: _saving ? null : _submit,
              child: Text(_saving ? 'Menyimpan...' : 'Simpan Anggaran'),
            ),
          ],
        ),
      ),
    );
  }
}

class _CreatePlanDialog extends StatefulWidget {
  const _CreatePlanDialog({
    required this.monthLabel,
    required this.onCreate,
  });

  final String monthLabel;
  final Future<String?> Function({String? title, String? notes}) onCreate;

  @override
  State<_CreatePlanDialog> createState() => _CreatePlanDialogState();
}

class _CreatePlanDialogState extends State<_CreatePlanDialog> {
  final _titleController = TextEditingController();
  final _notesController = TextEditingController();
  bool _saving = false;
  String? _formError;

  @override
  void dispose() {
    _titleController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() {
      _saving = true;
      _formError = null;
    });
    final err = await widget.onCreate(
      title: _titleController.text,
      notes: _notesController.text,
    );
    if (!mounted) return;
    if (err != null) {
      setState(() {
        _saving = false;
        _formError = err;
      });
      return;
    }
    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text('Buat Budgeting ${widget.monthLabel}'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(
            controller: _titleController,
            enabled: !_saving,
            decoration: const InputDecoration(
              labelText: 'Judul (opsional)',
              hintText: 'Contoh: Anggaran Januari',
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _notesController,
            enabled: !_saving,
            maxLines: 2,
            decoration: const InputDecoration(
              labelText: 'Catatan (opsional)',
            ),
          ),
          if (_formError != null) ...[
            const SizedBox(height: 10),
            Text(
              _formError!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ],
        ],
      ),
      actions: [
        TextButton(
          onPressed: _saving ? null : () => Navigator.of(context).pop(false),
          child: const Text('Batal'),
        ),
        FilledButton(
          onPressed: _saving ? null : _submit,
          child: Text(_saving ? 'Menyimpan...' : 'Buat'),
        ),
      ],
    );
  }
}
