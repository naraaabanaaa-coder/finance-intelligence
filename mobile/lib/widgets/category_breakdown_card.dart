import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:material_ui/material_ui.dart';

/// Kartu rincian jumlah per kategori untuk satu periode.
///
/// Seluruh nominal dan persentase (`sharePercent`) datang dari backend.
class CategoryBreakdownCard extends StatelessWidget {
  const CategoryBreakdownCard({
    required this.breakdown,
    super.key,
  });

  final CategoryBreakdownModelResult breakdown;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final title = breakdown.type == 'income'
        ? 'Rincian Pemasukan per Kategori'
        : 'Rincian Pengeluaran per Kategori';

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              'Total: ${CurrencyFormatter.formatRupiah(breakdown.totalMinor, currency: breakdown.currency)}',
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 12),
            if (breakdown.items.isEmpty)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: Text(
                  'Belum ada transaksi tersimpan pada periode ini.',
                  style: textTheme.bodyMedium?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                  ),
                ),
              )
            else
              Column(
                children: [
                  for (final item in breakdown.items) ...[
                    _CategoryRow(
                      item: item,
                      currency: breakdown.currency,
                    ),
                    const SizedBox(height: 10),
                  ],
                ],
              ),
          ],
        ),
      ),
    );
  }
}

class _CategoryRow extends StatelessWidget {
  const _CategoryRow({
    required this.item,
    required this.currency,
  });

  final CategoryBreakdownModel item;
  final String currency;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final share = (item.sharePercent ?? 0).clamp(0, 100).toDouble();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                item.name,
                style: textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
            const SizedBox(width: 8),
            Text(
              CurrencyFormatter.formatRupiah(
                item.amountMinor,
                currency: currency,
              ),
              style: textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
        const SizedBox(height: 4),
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: LinearProgressIndicator(
            value: share / 100.0,
            minHeight: 7,
            backgroundColor: colorScheme.surfaceContainerHighest,
            valueColor: AlwaysStoppedAnimation<Color>(colorScheme.primary),
          ),
        ),
        const SizedBox(height: 3),
        Text(
          '${item.transactionCount} transaksi'
          '${item.sharePercent != null ? ' • ${item.sharePercent!.toStringAsFixed(1)}%' : ''}',
          style: textTheme.labelSmall?.copyWith(
            color: colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}
