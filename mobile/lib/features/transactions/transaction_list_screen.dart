import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/features/transactions/transaction_list_controller.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Layar daftar transaksi dengan filter jenis, status, dan pencarian teks.
class TransactionListScreen extends StatefulWidget {
  const TransactionListScreen({super.key});

  @override
  State<TransactionListScreen> createState() => _TransactionListScreenState();
}

class _TransactionListScreenState extends State<TransactionListScreen> {
  final TextEditingController _searchController = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        context.read<TransactionListController>().load();
      }
    });
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<TransactionListController>();
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Daftar Transaksi'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () => controller.load(),
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              TextField(
                controller: _searchController,
                textInputAction: TextInputAction.search,
                onSubmitted: controller.search,
                decoration: InputDecoration(
                  hintText: 'Cari deskripsi, toko, atau teks asli...',
                  prefixIcon: const Icon(Icons.search),
                  suffixIcon: IconButton(
                    icon: const Icon(Icons.arrow_forward),
                    tooltip: 'Cari',
                    onPressed: () => controller.search(_searchController.text),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    _FilterChipItem(
                      label: 'Semua jenis',
                      selected: controller.typeFilter == null,
                      onSelected: () => controller.setTypeFilter(null),
                    ),
                    const SizedBox(width: 8),
                    _FilterChipItem(
                      label: 'Pemasukan',
                      selected: controller.typeFilter == 'income',
                      onSelected: () => controller.setTypeFilter('income'),
                    ),
                    const SizedBox(width: 8),
                    _FilterChipItem(
                      label: 'Pengeluaran',
                      selected: controller.typeFilter == 'expense',
                      onSelected: () => controller.setTypeFilter('expense'),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 8),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    _FilterChipItem(
                      label: 'Semua status',
                      selected: controller.statusFilter == null,
                      onSelected: () => controller.setStatusFilter(null),
                    ),
                    const SizedBox(width: 8),
                    _FilterChipItem(
                      label: 'Tersimpan',
                      selected: controller.statusFilter == 'saved',
                      onSelected: () => controller.setStatusFilter('saved'),
                    ),
                    const SizedBox(width: 8),
                    _FilterChipItem(
                      label: 'Draf',
                      selected: controller.statusFilter == 'draft',
                      onSelected: () => controller.setStatusFilter('draft'),
                    ),
                    const SizedBox(width: 8),
                    _FilterChipItem(
                      label: 'Perlu jawaban',
                      selected: controller.statusFilter == 'needs_clarification',
                      onSelected: () =>
                          controller.setStatusFilter('needs_clarification'),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 12),
              if (controller.errorMessage != null) ...[
                AppErrorBanner(
                  message: controller.errorMessage!,
                  onRetry: () => controller.load(),
                ),
                const SizedBox(height: 12),
              ],
              if (controller.isLoading && controller.items.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 40),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (controller.items.isEmpty)
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Text(
                      'Tidak ada transaksi yang cocok dengan filter ini.',
                      textAlign: TextAlign.center,
                      style: textTheme.bodyMedium?.copyWith(
                        color: colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ),
                )
              else ...[
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Text(
                    'Menampilkan ${controller.items.length} dari ${controller.total} transaksi',
                    style: textTheme.labelMedium?.copyWith(
                      color: colorScheme.onSurfaceVariant,
                    ),
                  ),
                ),
                for (final tx in controller.items)
                  TransactionTileCard(
                    transaction: tx,
                    isDeleting: controller.isDeleting(tx.id),
                    onDelete: () => _handleDelete(context, controller, tx),
                  ),
                if (controller.items.length < controller.total) ...[
                  const SizedBox(height: 12),
                  OutlinedButton(
                    onPressed: controller.isLoading
                        ? null
                        : () => controller.load(reset: false),
                    child: const Text('Muat lebih banyak'),
                  ),
                ],
              ],
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _handleDelete(
    BuildContext context,
    TransactionListController controller,
    TransactionModel transaction,
  ) async {
    final confirmed = await confirmDeleteTransactionDialog(context, transaction);
    if (!confirmed || !context.mounted) return;

    final deleted = await controller.deleteTransaction(transaction.id);
    if (!context.mounted) return;

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          deleted
              ? 'Transaksi berhasil dihapus.'
              : (controller.errorMessage ?? 'Gagal menghapus transaksi.'),
        ),
      ),
    );
  }
}

/// Dialog konfirmasi bersama sebelum menghapus transaksi.
Future<bool> confirmDeleteTransactionDialog(
  BuildContext context,
  TransactionModel transaction,
) async {
  final label = (transaction.description?.trim().isNotEmpty ?? false)
      ? transaction.description!.trim()
      : (transaction.category?.name ?? transaction.typeLabel);
  final amount = CurrencyFormatter.formatRupiah(
    transaction.amountMinor,
    currency: transaction.currency,
  );
  final colorScheme = Theme.of(context).colorScheme;

  final result = await showDialog<bool>(
    context: context,
    builder: (dialogContext) => AlertDialog(
      title: const Text('Hapus transaksi?'),
      content: Text(
        transaction.isCounted
            ? 'Yakin ingin menghapus "$label" ($amount)? '
                'Angka saldo dan ringkasan akan diperbarui.'
            : 'Yakin ingin menghapus draf "$label" ($amount)?',
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(dialogContext).pop(false),
          child: const Text('Batal'),
        ),
        FilledButton(
          style: FilledButton.styleFrom(
            backgroundColor: colorScheme.error,
            foregroundColor: colorScheme.onError,
          ),
          onPressed: () => Navigator.of(dialogContext).pop(true),
          child: const Text('Hapus'),
        ),
      ],
    ),
  );
  return result ?? false;
}

class _FilterChipItem extends StatelessWidget {
  const _FilterChipItem({
    required this.label,
    required this.selected,
    required this.onSelected,
  });

  final String label;
  final bool selected;
  final VoidCallback onSelected;

  @override
  Widget build(BuildContext context) {
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      onSelected: (_) => onSelected(),
    );
  }
}

/// Kartu satu baris transaksi yang dipakai bersama di dashboard dan daftar.
class TransactionTileCard extends StatelessWidget {
  const TransactionTileCard({
    required this.transaction,
    this.onDelete,
    this.isDeleting = false,
    super.key,
  });

  final TransactionModel transaction;
  final VoidCallback? onDelete;
  final bool isDeleting;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final isIncome = transaction.type == 'income';
    final amountColor =
        isIncome ? const Color(0xFF0F766E) : colorScheme.error;
    final prefix = isIncome ? '+' : '-';
    final title = (transaction.description?.trim().isNotEmpty ?? false)
        ? transaction.description!.trim()
        : (transaction.category?.name ?? transaction.typeLabel);

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        child: Row(
          children: [
            CircleAvatar(
              radius: 18,
              backgroundColor: amountColor.withValues(alpha: 0.12),
              child: Icon(
                isIncome ? Icons.arrow_downward : Icons.arrow_upward,
                size: 18,
                color: amountColor,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: textTheme.bodyMedium?.copyWith(
                      fontWeight: FontWeight.w600,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '${transaction.category?.name ?? 'Tanpa kategori'} • '
                    '${transaction.account.name} • '
                    '${CurrencyFormatter.formatDateShort(transaction.occurredAt)}',
                    style: textTheme.labelSmall?.copyWith(
                      color: colorScheme.onSurfaceVariant,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  if (!transaction.isCounted)
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Text(
                        '${transaction.statusLabel} (belum dihitung di saldo)',
                        style: textTheme.labelSmall?.copyWith(
                          color: colorScheme.tertiary,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            Text(
              '$prefix${CurrencyFormatter.formatRupiah(transaction.amountMinor, currency: transaction.currency)}',
              style: textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w700,
                color: amountColor,
              ),
            ),
            if (onDelete != null) ...[
              const SizedBox(width: 4),
              if (isDeleting)
                const Padding(
                  padding: EdgeInsets.all(8),
                  child: SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                )
              else
                IconButton(
                  onPressed: onDelete,
                  icon: Icon(
                    Icons.delete_outline,
                    size: 20,
                    color: colorScheme.error,
                  ),
                  tooltip: 'Hapus transaksi',
                  visualDensity: VisualDensity.compact,
                ),
            ],
          ],
        ),
      ),
    );
  }
}
