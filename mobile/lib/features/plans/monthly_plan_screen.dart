import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/monthly_plan.dart';
import 'package:finance_intelligence/features/plans/monthly_plan_controller.dart';
import 'package:finance_intelligence/features/pockets/pockets_screen.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

enum _PlanSection { items, realizations, pockets }

/// Layar perencanaan keuangan satu bulan dan pencatatan realisasi terpisah.
class MonthlyPlanScreen extends StatefulWidget {
  const MonthlyPlanScreen({super.key});

  @override
  State<MonthlyPlanScreen> createState() => _MonthlyPlanScreenState();
}

class _MonthlyPlanScreenState extends State<MonthlyPlanScreen> {
  _PlanSection _section = _PlanSection.items;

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
        const SnackBar(content: Text('Rencana bulanan berhasil dibuat.')),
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
            'Buat minimal satu kantong terlebih dahulu sebelum menambah pos rencana.',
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
        existing: existing,
        onSave: ({
          required accountId,
          required type,
          required name,
          required plannedAmountMinor,
          notes,
        }) =>
            controller.addOrUpdateItem(
          existingItemId: existing?.id,
          accountId: accountId,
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
                ? 'Pos rencana ditambahkan.'
                : 'Pos rencana diperbarui.',
          ),
        ),
      );
    }
  }

  Future<void> _showRealizationSheet({
    MonthlyPlanItemModel? presetItem,
    MonthlyPlanRealizationModel? existing,
  }) async {
    final controller = context.read<MonthlyPlanController>();
    final plan = controller.plan;
    if (plan == null) return;

    if (controller.accounts.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Tambahkan kantong terlebih dahulu.')),
      );
      return;
    }

    final now = DateTime.now();
    final defaultDate = (now.year == plan.year && now.month == plan.month)
        ? now
        : DateTime(plan.year, plan.month, 1);

    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => _RealizationSheet(
        accounts: controller.accounts,
        items: plan.items,
        presetItem: presetItem,
        existing: existing,
        defaultDate: defaultDate,
        onSave: ({
          required amountMinor,
          planItemId,
          accountId,
          type,
          occurredOn,
          description,
        }) =>
            controller.addOrUpdateRealization(
          existingRealizationId: existing?.id,
          amountMinor: amountMinor,
          planItemId: planItemId,
          accountId: accountId,
          type: type,
          occurredOn: occurredOn,
          description: description,
        ),
      ),
    );
    if (saved == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            existing == null
                ? 'Realisasi berhasil dicatat.'
                : 'Realisasi berhasil diperbarui.',
          ),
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
        title: const Text('Rencana & Realisasi'),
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
      floatingActionButton: plan == null
          ? null
          : FloatingActionButton.extended(
              onPressed: controller.isBusy
                  ? null
                  : () {
                      if (_section == _PlanSection.realizations) {
                        _showRealizationSheet();
                      } else {
                        _showItemSheet();
                      }
                    },
              icon: const Icon(Icons.add),
              label: Text(
                _section == _PlanSection.realizations
                    ? 'Catat Realisasi'
                    : 'Tambah Pos',
              ),
            ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            children: [
              // Pemilih bulan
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
                          'Belum ada rencana untuk ${controller.monthLabel}',
                          textAlign: TextAlign.center,
                          style: textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          'Susun rencana uang masuk dan keluar terlebih dahulu, '
                          'lalu catat realisasinya sepanjang bulan. Data ini terpisah '
                          'dari transaksi dashboard.',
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
                          label: Text('Buat Rencana ${controller.monthLabel}'),
                        ),
                      ],
                    ),
                  ),
                )
              else ...[
                _PlanSummaryCard(plan: plan),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    OutlinedButton.icon(
                      onPressed:
                          controller.isBusy ? null : () => _showRealizationSheet(),
                      icon: const Icon(Icons.payments_outlined, size: 18),
                      label: const Text('Catat Realisasi'),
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
                                        '$count pos disalin dari bulan sebelumnya.',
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
                SegmentedButton<_PlanSection>(
                  segments: const [
                    ButtonSegment(
                      value: _PlanSection.items,
                      label: Text('Rencana'),
                      icon: Icon(Icons.list_alt, size: 18),
                    ),
                    ButtonSegment(
                      value: _PlanSection.realizations,
                      label: Text('Realisasi'),
                      icon: Icon(Icons.receipt_long, size: 18),
                    ),
                    ButtonSegment(
                      value: _PlanSection.pockets,
                      label: Text('Kantong'),
                      icon: Icon(Icons.account_balance_wallet_outlined, size: 18),
                    ),
                  ],
                  selected: {_section},
                  onSelectionChanged: (selected) {
                    setState(() => _section = selected.first);
                  },
                ),
                const SizedBox(height: 14),
                if (_section == _PlanSection.items)
                  _ItemsSection(
                    plan: plan,
                    onAddRealization: (item) =>
                        _showRealizationSheet(presetItem: item),
                    onEdit: (item) => _showItemSheet(existing: item),
                    onDelete: (item) async {
                      final err = await controller.deleteItem(item.id);
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(err ?? 'Pos rencana dihapus.'),
                        ),
                      );
                    },
                  )
                else if (_section == _PlanSection.realizations)
                  _RealizationsSection(
                    plan: plan,
                    onEdit: (real) => _showRealizationSheet(existing: real),
                    onDelete: (real) async {
                      final err = await controller.deleteRealization(real.id);
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(err ?? 'Catatan realisasi dihapus.'),
                        ),
                      );
                    },
                  )
                else
                  _PocketBreakdownSection(plan: plan),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _PlanSummaryCard extends StatelessWidget {
  const _PlanSummaryCard({required this.plan});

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
                        : 'Ringkasan ${plan.monthLabel}',
                    style: textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 3,
                  ),
                  decoration: BoxDecoration(
                    color: colorScheme.surfaceContainerHighest,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text('Terpisah dari dashboard',
                      style: textTheme.labelSmall),
                ),
              ],
            ),
            const SizedBox(height: 12),
            _ProgressRow(
              label: 'Pemasukan',
              planned: s.plannedIncomeMinor,
              actual: s.actualIncomeMinor,
              percent: s.incomeProgressPercent,
              currency: c,
              color: const Color(0xFF0F766E),
            ),
            const SizedBox(height: 12),
            _ProgressRow(
              label: 'Pengeluaran',
              planned: s.plannedExpenseMinor,
              actual: s.actualExpenseMinor,
              percent: s.expenseProgressPercent,
              currency: c,
              color: s.actualExpenseMinor > s.plannedExpenseMinor &&
                      s.plannedExpenseMinor > 0
                  ? colorScheme.error
                  : const Color(0xFFEA580C),
            ),
            const Divider(height: 24),
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Selisih Rencana',
                          style: textTheme.labelSmall?.copyWith(
                              color: colorScheme.onSurfaceVariant)),
                      Text(
                        CurrencyFormatter.formatRupiah(s.plannedNetMinor,
                            currency: c),
                        style: textTheme.titleSmall
                            ?.copyWith(fontWeight: FontWeight.w700),
                      ),
                    ],
                  ),
                ),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Text('Realisasi Bersih',
                          style: textTheme.labelSmall?.copyWith(
                              color: colorScheme.onSurfaceVariant)),
                      Text(
                        CurrencyFormatter.formatRupiah(s.actualNetMinor,
                            currency: c),
                        style: textTheme.titleSmall?.copyWith(
                          fontWeight: FontWeight.w700,
                          color: s.actualNetMinor >= 0
                              ? const Color(0xFF0F766E)
                              : colorScheme.error,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            if (s.unplannedIncomeMinor > 0 || s.unplannedExpenseMinor > 0) ...[
              const SizedBox(height: 10),
              Text(
                'Di luar rencana: '
                'masuk ${CurrencyFormatter.formatRupiah(s.unplannedIncomeMinor, currency: c)} • '
                'keluar ${CurrencyFormatter.formatRupiah(s.unplannedExpenseMinor, currency: c)}',
                style: textTheme.labelSmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _ProgressRow extends StatelessWidget {
  const _ProgressRow({
    required this.label,
    required this.planned,
    required this.actual,
    required this.percent,
    required this.currency,
    required this.color,
  });

  final String label;
  final int planned;
  final int actual;
  final double? percent;
  final String currency;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final ratio = planned > 0 ? (actual / planned).clamp(0.0, 1.0) : 0.0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                label,
                style:
                    textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
              ),
            ),
            Text(
              percent == null ? '-' : '${percent!.toStringAsFixed(0)}%',
              style: textTheme.labelMedium?.copyWith(
                color: color,
                fontWeight: FontWeight.w700,
              ),
            ),
          ],
        ),
        const SizedBox(height: 4),
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: LinearProgressIndicator(
            value: ratio,
            minHeight: 8,
            color: color,
            backgroundColor: color.withValues(alpha: 0.14),
          ),
        ),
        const SizedBox(height: 4),
        Text(
          'Realisasi ${CurrencyFormatter.formatRupiah(actual, currency: currency)} '
          'dari ${CurrencyFormatter.formatRupiah(planned, currency: currency)}',
          style: textTheme.labelSmall?.copyWith(
            color: Theme.of(context).colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}

class _ItemsSection extends StatelessWidget {
  const _ItemsSection({
    required this.plan,
    required this.onAddRealization,
    required this.onEdit,
    required this.onDelete,
  });

  final MonthlyPlanDetailModel plan;
  final void Function(MonthlyPlanItemModel) onAddRealization;
  final void Function(MonthlyPlanItemModel) onEdit;
  final void Function(MonthlyPlanItemModel) onDelete;

  @override
  Widget build(BuildContext context) {
    if (plan.items.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Text(
            'Belum ada pos rencana. Tekan "Tambah Pos" atau "Salin Bulan Lalu" '
            'untuk menyusun rencana uang masuk dan keluar.',
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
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
            'Rencana Pemasukan',
            style: Theme.of(context)
                .textTheme
                .titleSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          for (final item in incomes)
            _PlanItemCard(
              item: item,
              currency: plan.currency,
              onAddRealization: () => onAddRealization(item),
              onEdit: () => onEdit(item),
              onDelete: () => onDelete(item),
            ),
          const SizedBox(height: 12),
        ],
        if (expenses.isNotEmpty) ...[
          Text(
            'Rencana Pengeluaran',
            style: Theme.of(context)
                .textTheme
                .titleSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          for (final item in expenses)
            _PlanItemCard(
              item: item,
              currency: plan.currency,
              onAddRealization: () => onAddRealization(item),
              onEdit: () => onEdit(item),
              onDelete: () => onDelete(item),
            ),
        ],
      ],
    );
  }
}

class _PlanItemCard extends StatelessWidget {
  const _PlanItemCard({
    required this.item,
    required this.currency,
    required this.onAddRealization,
    required this.onEdit,
    required this.onDelete,
  });

  final MonthlyPlanItemModel item;
  final String currency;
  final VoidCallback onAddRealization;
  final VoidCallback onEdit;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final baseColor = item.isIncome
        ? const Color(0xFF0F766E)
        : (item.isOverBudget ? colorScheme.error : const Color(0xFFEA580C));
    final ratio = item.plannedAmountMinor > 0
        ? (item.actualAmountMinor / item.plannedAmountMinor).clamp(0.0, 1.0)
        : 0.0;

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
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
                        style: textTheme.titleSmall
                            ?.copyWith(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Kantong: ${item.accountName}',
                        style: textTheme.labelSmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
                PopupMenuButton<String>(
                  onSelected: (v) {
                    if (v == 'edit') onEdit();
                    if (v == 'delete') onDelete();
                  },
                  itemBuilder: (context) => const [
                    PopupMenuItem(value: 'edit', child: Text('Ubah')),
                    PopupMenuItem(value: 'delete', child: Text('Hapus')),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 8),
            ClipRRect(
              borderRadius: BorderRadius.circular(5),
              child: LinearProgressIndicator(
                value: ratio,
                minHeight: 7,
                color: baseColor,
                backgroundColor: baseColor.withValues(alpha: 0.14),
              ),
            ),
            const SizedBox(height: 6),
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${CurrencyFormatter.formatRupiah(item.actualAmountMinor, currency: currency)} '
                    '/ ${CurrencyFormatter.formatRupiah(item.plannedAmountMinor, currency: currency)}',
                    style: textTheme.bodySmall
                        ?.copyWith(fontWeight: FontWeight.w600),
                  ),
                ),
                TextButton.icon(
                  onPressed: onAddRealization,
                  icon: const Icon(Icons.add_circle_outline, size: 16),
                  label: const Text('Realisasi'),
                ),
              ],
            ),
            Text(
              item.isIncome
                  ? (item.isAchieved
                      ? 'Target tercapai (+${CurrencyFormatter.formatRupiah(item.actualAmountMinor - item.plannedAmountMinor, currency: currency)})'
                      : 'Kurang ${CurrencyFormatter.formatRupiah(item.remainingAmountMinor, currency: currency)}')
                  : (item.isOverBudget
                      ? 'Melebihi rencana ${CurrencyFormatter.formatRupiah(item.actualAmountMinor - item.plannedAmountMinor, currency: currency)}'
                      : 'Sisa anggaran ${CurrencyFormatter.formatRupiah(item.remainingAmountMinor, currency: currency)}'),
              style: textTheme.labelSmall?.copyWith(color: baseColor),
            ),
          ],
        ),
      ),
    );
  }
}

class _RealizationsSection extends StatelessWidget {
  const _RealizationsSection({
    required this.plan,
    required this.onEdit,
    required this.onDelete,
  });

  final MonthlyPlanDetailModel plan;
  final void Function(MonthlyPlanRealizationModel) onEdit;
  final void Function(MonthlyPlanRealizationModel) onDelete;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (plan.realizations.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Text(
            'Belum ada realisasi uang masuk atau keluar di bulan ini.',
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
        for (final real in plan.realizations)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              leading: CircleAvatar(
                backgroundColor: real.isIncome
                    ? const Color(0xFF0F766E).withValues(alpha: 0.14)
                    : colorScheme.error.withValues(alpha: 0.12),
                child: Icon(
                  real.isIncome ? Icons.arrow_downward : Icons.arrow_upward,
                  color: real.isIncome
                      ? const Color(0xFF0F766E)
                      : colorScheme.error,
                  size: 18,
                ),
              ),
              title: Text(
                real.description?.isNotEmpty == true
                    ? real.description!
                    : (real.planItemName ?? real.typeLabel),
                style: textTheme.bodyMedium
                    ?.copyWith(fontWeight: FontWeight.w600),
              ),
              subtitle: Text(
                '${CurrencyFormatter.formatDateShort(real.occurredOn)} • '
                '${real.accountName}'
                '${real.planItemName == null ? ' • Di luar rencana' : ' • ${real.planItemName}'}',
                style: textTheme.labelSmall,
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    CurrencyFormatter.formatRupiah(
                      real.isIncome ? real.amountMinor : -real.amountMinor,
                      currency: plan.currency,
                    ),
                    style: textTheme.bodyMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                      color: real.isIncome
                          ? const Color(0xFF0F766E)
                          : colorScheme.error,
                    ),
                  ),
                  PopupMenuButton<String>(
                    onSelected: (v) {
                      if (v == 'edit') onEdit(real);
                      if (v == 'delete') onDelete(real);
                    },
                    itemBuilder: (context) => const [
                      PopupMenuItem(value: 'edit', child: Text('Ubah')),
                      PopupMenuItem(value: 'delete', child: Text('Hapus')),
                    ],
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

class _PocketBreakdownSection extends StatelessWidget {
  const _PocketBreakdownSection({required this.plan});

  final MonthlyPlanDetailModel plan;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    if (plan.pocketBreakdown.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Text(
            'Belum ada kantong yang dipakai pada rencana bulan ini.',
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
        for (final pocket in plan.pocketBreakdown)
          Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(
                        resolvePocketIcon(pocket.accountIcon),
                        color: parsePocketColor(
                            pocket.accountColor, colorScheme.primary),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          pocket.accountName,
                          style: textTheme.titleSmall
                              ?.copyWith(fontWeight: FontWeight.w700),
                        ),
                      ),
                      Text(
                        pocket.accountTypeLabel,
                        style: textTheme.labelSmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(
                    'Masuk: ${CurrencyFormatter.formatRupiah(pocket.actualIncomeMinor, currency: plan.currency)} '
                    '/ ${CurrencyFormatter.formatRupiah(pocket.plannedIncomeMinor, currency: plan.currency)}',
                    style: textTheme.bodySmall,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Keluar: ${CurrencyFormatter.formatRupiah(pocket.actualExpenseMinor, currency: plan.currency)} '
                    '/ ${CurrencyFormatter.formatRupiah(pocket.plannedExpenseMinor, currency: plan.currency)}',
                    style: textTheme.bodySmall,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Sisa anggaran keluar: ${CurrencyFormatter.formatRupiah(pocket.expenseRemainingMinor, currency: plan.currency)}',
                    style: textTheme.labelSmall?.copyWith(
                      fontWeight: FontWeight.w600,
                      color: pocket.expenseRemainingMinor >= 0
                          ? const Color(0xFF0F766E)
                          : colorScheme.error,
                    ),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

class _PlanItemSheet extends StatefulWidget {
  const _PlanItemSheet({
    required this.accounts,
    required this.onSave,
    this.existing,
  });

  final List<AccountModel> accounts;
  final MonthlyPlanItemModel? existing;
  final Future<String?> Function({
    required String accountId,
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
    _type = e?.type ?? 'expense';
  }

  @override
  void dispose() {
    _nameController.dispose();
    _amountController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final name = _nameController.text.trim();
    final cleaned = _amountController.text
        .replaceAll('.', '')
        .replaceAll(',', '')
        .trim();
    final amount = int.tryParse(cleaned);

    if (name.isEmpty) {
      setState(() => _formError = 'Nama pos rencana wajib diisi.');
      return;
    }
    if (amount == null || amount <= 0) {
      setState(() => _formError = 'Nominal rencana harus lebih dari nol.');
      return;
    }

    setState(() {
      _saving = true;
      _formError = null;
    });
    final err = await widget.onSave(
      accountId: _accountId,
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
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              widget.existing == null
                  ? 'Tambah Pos Rencana'
                  : 'Ubah Pos Rencana',
              style: Theme.of(context)
                  .textTheme
                  .titleLarge
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 14),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'income', label: Text('Pemasukan')),
                ButtonSegment(value: 'expense', label: Text('Pengeluaran')),
              ],
              selected: {_type},
              onSelectionChanged: (s) => setState(() => _type = s.first),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _nameController,
              decoration: const InputDecoration(
                labelText: 'Nama pos',
                hintText: 'Contoh: Gaji, Belanja Dapur, Cicilan',
              ),
              textCapitalization: TextCapitalization.sentences,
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
              child: Text(_saving ? 'Menyimpan...' : 'Simpan Pos'),
            ),
          ],
        ),
      ),
    );
  }
}

class _RealizationSheet extends StatefulWidget {
  const _RealizationSheet({
    required this.accounts,
    required this.items,
    required this.defaultDate,
    required this.onSave,
    this.presetItem,
    this.existing,
  });

  final List<AccountModel> accounts;
  final List<MonthlyPlanItemModel> items;
  final MonthlyPlanItemModel? presetItem;
  final MonthlyPlanRealizationModel? existing;
  final DateTime defaultDate;
  final Future<String?> Function({
    required int amountMinor,
    String? planItemId,
    String? accountId,
    String? type,
    DateTime? occurredOn,
    String? description,
  }) onSave;

  @override
  State<_RealizationSheet> createState() => _RealizationSheetState();
}

class _RealizationSheetState extends State<_RealizationSheet> {
  late final TextEditingController _amountController;
  late final TextEditingController _descController;
  String? _planItemId;
  late String _accountId;
  late String _type;
  late DateTime _occurredOn;
  bool _saving = false;
  String? _formError;

  @override
  void initState() {
    super.initState();
    final e = widget.existing;
    final p = widget.presetItem;
    _planItemId = e?.planItemId ?? p?.id;
    _accountId = e?.accountId ?? p?.accountId ?? widget.accounts.first.id;
    _type = e?.type ?? p?.type ?? 'expense';
    _occurredOn = e?.occurredOn ?? widget.defaultDate;
    _amountController = TextEditingController(
      text: e != null ? e.amountMinor.toString() : '',
    );
    _descController = TextEditingController(text: e?.description ?? '');
  }

  @override
  void dispose() {
    _amountController.dispose();
    _descController.dispose();
    super.dispose();
  }

  void _onPlanItemChanged(String? newId) {
    setState(() {
      _planItemId = newId;
      if (newId != null) {
        final match = widget.items.where((i) => i.id == newId).firstOrNull;
        if (match != null) {
          _type = match.type;
          _accountId = match.accountId;
        }
      }
    });
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _occurredOn,
      firstDate: DateTime(2000),
      lastDate: DateTime(2100),
    );
    if (picked != null) {
      setState(() => _occurredOn = picked);
    }
  }

  Future<void> _submit() async {
    final cleaned = _amountController.text
        .replaceAll('.', '')
        .replaceAll(',', '')
        .trim();
    final amount = int.tryParse(cleaned);
    if (amount == null || amount <= 0) {
      setState(() => _formError = 'Nominal realisasi harus lebih dari nol.');
      return;
    }

    setState(() {
      _saving = true;
      _formError = null;
    });
    final err = await widget.onSave(
      amountMinor: amount,
      planItemId: _planItemId,
      accountId: _accountId,
      type: _type,
      occurredOn: _occurredOn,
      description: _descController.text.trim(),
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
    final linked = _planItemId != null;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              widget.existing == null
                  ? 'Catat Realisasi'
                  : 'Ubah Realisasi',
              style: Theme.of(context)
                  .textTheme
                  .titleLarge
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 14),
            DropdownButtonFormField<String?>(
              initialValue: _planItemId,
              decoration: const InputDecoration(
                labelText: 'Pos rencana (opsional)',
              ),
              items: [
                const DropdownMenuItem<String?>(
                  value: null,
                  child: Text('Di luar rencana'),
                ),
                for (final item in widget.items)
                  DropdownMenuItem<String?>(
                    value: item.id,
                    child: Text('${item.name} (${item.typeLabel})'),
                  ),
              ],
              onChanged: _onPlanItemChanged,
            ),
            const SizedBox(height: 12),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'income', label: Text('Uang Masuk')),
                ButtonSegment(value: 'expense', label: Text('Uang Keluar')),
              ],
              selected: {_type},
              onSelectionChanged: linked
                  ? null
                  : (s) => setState(() => _type = s.first),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _amountController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'Nominal realisasi (Rp)',
              ),
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              key: ValueKey('realization-account-$_accountId'),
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
            InkWell(
              onTap: _pickDate,
              borderRadius: BorderRadius.circular(12),
              child: InputDecorator(
                decoration: const InputDecoration(
                  labelText: 'Tanggal',
                  suffixIcon: Icon(Icons.calendar_today, size: 18),
                ),
                child: Text(CurrencyFormatter.formatDateShort(_occurredOn)),
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _descController,
              decoration: const InputDecoration(
                labelText: 'Keterangan (opsional)',
                hintText: 'Contoh: Belanja di pasar',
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
              child: Text(_saving ? 'Menyimpan...' : 'Simpan Realisasi'),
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
      title: Text('Buat Rencana ${widget.monthLabel}'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(
            controller: _titleController,
            enabled: !_saving,
            decoration: const InputDecoration(
              labelText: 'Judul (opsional)',
              hintText: 'Contoh: Anggaran Awal Tahun',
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
