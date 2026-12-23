import 'dart:math' as math;

import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:material_ui/material_ui.dart';

/// Grafik tren pemasukan dan pengeluaran berbasis `CustomPainter`.
///
/// Seluruh angka datang langsung dari backend (`TrendModel.points`).
/// Widget ini hanya menggambar perbandingan visual tanpa menghitung ulang
/// saldo atau total.
class TrendChartCard extends StatelessWidget {
  const TrendChartCard({
    required this.trend,
    super.key,
  });

  final TrendModel trend;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final points = trend.points;
    final hasAnyData = points.any(
      (p) => p.incomeMinor > 0 || p.expenseMinor > 0,
    );

    final granularityLabel = switch (trend.granularity) {
      'day' => 'Harian',
      'week' => 'Mingguan',
      'month' => 'Bulanan',
      _ => trend.granularity,
    };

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
                    'Tren Arus Kas',
                    style: textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                Chip(
                  visualDensity: VisualDensity.compact,
                  label: Text(
                    granularityLabel,
                    style: textTheme.labelSmall,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 16,
              runSpacing: 6,
              children: [
                _LegendItem(
                  color: const Color(0xFF0F766E),
                  label: 'Pemasukan',
                ),
                _LegendItem(
                  color: colorScheme.error,
                  label: 'Pengeluaran',
                ),
              ],
            ),
            const SizedBox(height: 16),
            if (points.isEmpty || !hasAnyData)
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(
                  vertical: 28,
                  horizontal: 16,
                ),
                decoration: BoxDecoration(
                  color: colorScheme.surfaceContainerLowest,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Text(
                  'Belum ada transaksi tersimpan pada periode ini untuk '
                  'digambar menjadi grafik.',
                  textAlign: TextAlign.center,
                  style: textTheme.bodyMedium?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                  ),
                ),
              )
            else ...[
              SizedBox(
                height: 180,
                width: double.infinity,
                child: CustomPaint(
                  painter: _TrendBarPainter(
                    points: points,
                    incomeColor: const Color(0xFF0F766E),
                    expenseColor: colorScheme.error,
                    gridColor: colorScheme.outlineVariant,
                  ),
                ),
              ),
              const SizedBox(height: 8),
              _TrendAxisLabels(points: points),
              const SizedBox(height: 8),
              _PeakSummary(points: points, currency: trend.currency),
            ],
          ],
        ),
      ),
    );
  }
}

class _LegendItem extends StatelessWidget {
  const _LegendItem({
    required this.color,
    required this.label,
  });

  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(3),
          ),
        ),
        const SizedBox(width: 6),
        Text(
          label,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}

class _TrendAxisLabels extends StatelessWidget {
  const _TrendAxisLabels({required this.points});

  final List<TrendPointModel> points;

  @override
  Widget build(BuildContext context) {
    if (points.isEmpty) return const SizedBox.shrink();
    final style = Theme.of(context).textTheme.labelSmall?.copyWith(
          color: Theme.of(context).colorScheme.onSurfaceVariant,
        );
    final first = points.first.label;
    final middle = points.length > 2 ? points[points.length ~/ 2].label : null;
    final last = points.length > 1 ? points.last.label : null;

    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Flexible(
          child: Text(first, style: style, overflow: TextOverflow.ellipsis),
        ),
        if (middle != null)
          Flexible(
            child: Text(
              middle,
              style: style,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
            ),
          ),
        if (last != null)
          Flexible(
            child: Text(
              last,
              style: style,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.end,
            ),
          ),
      ],
    );
  }
}

class _PeakSummary extends StatelessWidget {
  const _PeakSummary({
    required this.points,
    required this.currency,
  });

  final List<TrendPointModel> points;
  final String currency;

  @override
  Widget build(BuildContext context) {
    var maxIncome = 0;
    var maxExpense = 0;
    for (final point in points) {
      if (point.incomeMinor > maxIncome) maxIncome = point.incomeMinor;
      if (point.expenseMinor > maxExpense) maxExpense = point.expenseMinor;
    }

    final style = Theme.of(context).textTheme.labelSmall?.copyWith(
          color: Theme.of(context).colorScheme.onSurfaceVariant,
        );

    return Wrap(
      spacing: 12,
      runSpacing: 4,
      children: [
        Text(
          'Puncak masuk: ${CurrencyFormatter.formatRupiah(maxIncome, currency: currency)}',
          style: style,
        ),
        Text(
          'Puncak keluar: ${CurrencyFormatter.formatRupiah(maxExpense, currency: currency)}',
          style: style,
        ),
      ],
    );
  }
}

class _TrendBarPainter extends CustomPainter {
  _TrendBarPainter({
    required this.points,
    required this.incomeColor,
    required this.expenseColor,
    required this.gridColor,
  });

  final List<TrendPointModel> points;
  final Color incomeColor;
  final Color expenseColor;
  final Color gridColor;

  @override
  void paint(Canvas canvas, Size size) {
    if (points.isEmpty) return;

    var maxValue = 0;
    for (final point in points) {
      maxValue = math.max(maxValue, math.max(point.incomeMinor, point.expenseMinor));
    }
    if (maxValue <= 0) return;

    final gridPaint = Paint()
      ..color = gridColor.withValues(alpha: 0.5)
      ..strokeWidth = 1;

    // Garis panduan horizontal (0%, 50%, 100%).
    for (final ratio in const [0.0, 0.5, 1.0]) {
      final y = size.height - (size.height * ratio);
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }

    final groupWidth = size.width / points.length;
    final barSpacing = math.min(2.0, groupWidth * 0.08);
    final barWidth = math.max(
      1.5,
      math.min(14.0, (groupWidth - barSpacing * 3) / 2),
    );

    final incomePaint = Paint()..color = incomeColor;
    final expensePaint = Paint()..color = expenseColor;

    for (var i = 0; i < points.length; i++) {
      final point = points[i];
      final centerX = (i + 0.5) * groupWidth;

      final incomeHeight = (point.incomeMinor / maxValue) * (size.height - 4);
      final expenseHeight = (point.expenseMinor / maxValue) * (size.height - 4);

      if (incomeHeight > 0) {
        final rect = RRect.fromRectAndCorners(
          Rect.fromLTWH(
            centerX - barWidth - barSpacing / 2,
            size.height - incomeHeight,
            barWidth,
            incomeHeight,
          ),
          topLeft: const Radius.circular(3),
          topRight: const Radius.circular(3),
        );
        canvas.drawRRect(rect, incomePaint);
      }

      if (expenseHeight > 0) {
        final rect = RRect.fromRectAndCorners(
          Rect.fromLTWH(
            centerX + barSpacing / 2,
            size.height - expenseHeight,
            barWidth,
            expenseHeight,
          ),
          topLeft: const Radius.circular(3),
          topRight: const Radius.circular(3),
        );
        canvas.drawRRect(rect, expensePaint);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _TrendBarPainter oldDelegate) {
    return oldDelegate.points != points ||
        oldDelegate.incomeColor != incomeColor ||
        oldDelegate.expenseColor != expenseColor ||
        oldDelegate.gridColor != gridColor;
  }
}
