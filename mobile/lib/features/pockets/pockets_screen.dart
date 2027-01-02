import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/features/pockets/pockets_controller.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

const Map<String, String> _accountTypeOptions = {
  'pocket': 'Kantong',
  'bank': 'Rekening Bank',
  'ewallet': 'Dompet Digital',
  'cash': 'Uang Tunai',
  'credit_card': 'Kartu Kredit',
  'other': 'Lain-lain',
};

const List<String> _presetColors = [
  '#0F766E',
  '#2563EB',
  '#7C3AED',
  '#DB2777',
  '#EA580C',
  '#16A34A',
  '#475569',
];

const Map<String, IconData> _presetIcons = {
  'wallet': Icons.account_balance_wallet_outlined,
  'savings': Icons.savings_outlined,
  'restaurant': Icons.restaurant_outlined,
  'directions_car': Icons.directions_car_outlined,
  'home': Icons.home_outlined,
  'shopping_bag': Icons.shopping_bag_outlined,
  'flight': Icons.flight_outlined,
  'medical_services': Icons.medical_services_outlined,
  'school': Icons.school_outlined,
  'celebration': Icons.celebration_outlined,
};

Color parsePocketColor(String? hex, Color fallback) {
  if (hex == null || hex.isEmpty) return fallback;
  final cleaned = hex.replaceFirst('#', '');
  if (cleaned.length == 6) {
    final value = int.tryParse('FF$cleaned', radix: 16);
    if (value != null) return Color(value);
  }
  if (cleaned.length == 8) {
    final value = int.tryParse(cleaned, radix: 16);
    if (value != null) return Color(value);
  }
  return fallback;
}

IconData resolvePocketIcon(String? iconName) {
  return _presetIcons[iconName] ?? Icons.account_balance_wallet_outlined;
}

enum _PocketTab { pockets, transfers }

/// Layar pengelolaan Kantong Utama, Kantong Cash, tarik tunai, dan transfer antar-kantong.
class PocketsScreen extends StatefulWidget {
  const PocketsScreen({super.key});

  @override
  State<PocketsScreen> createState() => _PocketsScreenState();
}

class _PocketsScreenState extends State<PocketsScreen> {
  _PocketTab _tab = _PocketTab.pockets;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        context.read<PocketsController>().load();
      }
    });
  }

  Future<void> _showPocketSheet({AccountModel? existing}) async {
    final controller = context.read<PocketsController>();
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => _PocketFormSheet(
        existing: existing,
        onSave: ({
          required name,
          required type,
          required openingBalanceMinor,
          icon,
          color,
          description,
        }) {
          if (existing == null) {
            return controller.createPocket(
              name: name,
              type: type,
              openingBalanceMinor: openingBalanceMinor,
              icon: icon,
              color: color,
              description: description,
            );
          }
          return controller.updatePocket(
            accountId: existing.id,
            name: name,
            type: type,
            openingBalanceMinor: openingBalanceMinor,
            icon: icon,
            color: color,
            description: description,
          );
        },
      ),
    );
    if (saved == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            existing == null
                ? 'Kantong berhasil ditambahkan.'
                : 'Kantong berhasil diperbarui.',
          ),
        ),
      );
    }
  }

  Future<void> _showTransferSheet({
    AccountTransferModel? existing,
    bool cashWithdrawalPreset = false,
  }) async {
    final controller = context.read<PocketsController>();
    final active = controller.activeAccounts;
    if (active.length < 2) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Minimal butuh 2 kantong aktif (misalnya Kantong Utama & Kantong Cash) untuk transfer/tarik tunai.',
          ),
        ),
      );
      return;
    }

    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => _TransferFormSheet(
        accounts: active,
        defaultFrom: controller.defaultMainPocket,
        defaultTo: controller.defaultCashPocket,
        existing: existing,
        cashWithdrawalPreset: cashWithdrawalPreset,
        onSave: ({
          required fromAccountId,
          required toAccountId,
          required amountMinor,
          required transferType,
          required occurredAt,
          description,
        }) =>
            controller.createOrUpdateTransfer(
          existingTransferId: existing?.id,
          fromAccountId: fromAccountId,
          toAccountId: toAccountId,
          amountMinor: amountMinor,
          transferType: transferType,
          occurredAt: occurredAt,
          description: description,
        ),
      ),
    );
    if (saved == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            existing == null
                ? 'Saldo kantong berhasil dipindahkan (tidak dihitung sebagai pengeluaran).'
                : 'Transfer diperbarui & saldo dihitung ulang.',
          ),
        ),
      );
    }
  }

  Future<void> _showActivitySheet(AccountModel account) async {
    final controller = context.read<PocketsController>();
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => _PocketActivitySheet(
        account: account,
        loadActivity: () => controller.loadActivity(account.id),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<PocketsController>();
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final missingDefault = !controller.hasMainPocket || !controller.hasCashPocket;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Kantong & Tarik Tunai'),
        actions: [
          IconButton(
            onPressed: controller.isLoading ? null : controller.load,
            icon: const Icon(Icons.refresh),
            tooltip: 'Muat ulang',
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: controller.isBusy
            ? null
            : () {
                if (_tab == _PocketTab.transfers) {
                  _showTransferSheet(cashWithdrawalPreset: true);
                } else {
                  _showPocketSheet();
                }
              },
        icon: Icon(_tab == _PocketTab.transfers ? Icons.swap_horiz : Icons.add),
        label: Text(
          _tab == _PocketTab.transfers ? 'Tarik Tunai / Transfer' : 'Tambah Kantong',
        ),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            children: [
              _BalanceSummaryCard(
                totalBalanceMinor: controller.totalBalanceMinor,
                mainPocketBalanceMinor: controller.mainPocketBalanceMinor,
                cashPocketBalanceMinor: controller.cashPocketBalanceMinor,
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  FilledButton.icon(
                    onPressed: controller.isBusy
                        ? null
                        : () => _showTransferSheet(cashWithdrawalPreset: true),
                    icon: const Icon(Icons.atm, size: 18),
                    label: const Text('Tarik Tunai'),
                  ),
                  OutlinedButton.icon(
                    onPressed: controller.isBusy
                        ? null
                        : () => _showTransferSheet(),
                    icon: const Icon(Icons.swap_horiz, size: 18),
                    label: const Text('Transfer Kantong'),
                  ),
                  if (missingDefault)
                    OutlinedButton.icon(
                      onPressed: controller.isBusy
                          ? null
                          : () async {
                              final err =
                                  await controller.ensureDefaultPockets();
                              if (!context.mounted) return;
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(
                                  content: Text(
                                    err ??
                                        'Kantong Utama & Kantong Cash siap digunakan.',
                                  ),
                                ),
                              );
                            },
                      icon: const Icon(Icons.auto_fix_high, size: 18),
                      label: const Text('Siapkan Utama & Cash'),
                    ),
                ],
              ),
              const SizedBox(height: 14),
              SegmentedButton<_PocketTab>(
                segments: [
                  const ButtonSegment(
                    value: _PocketTab.pockets,
                    label: Text('Kantong'),
                    icon: Icon(Icons.account_balance_wallet_outlined, size: 18),
                  ),
                  ButtonSegment(
                    value: _PocketTab.transfers,
                    label: Text('Transfer (${controller.transfers.length})'),
                    icon: const Icon(Icons.swap_horiz, size: 18),
                  ),
                ],
                selected: {_tab},
                onSelectionChanged: (s) => setState(() => _tab = s.first),
              ),
              const SizedBox(height: 12),
              if (controller.errorMessage != null) ...[
                AppErrorBanner(
                  message: controller.errorMessage!,
                  onRetry: controller.load,
                ),
                const SizedBox(height: 12),
              ],
              if (controller.isLoading && controller.accounts.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (_tab == _PocketTab.pockets) ...[
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        '${controller.accounts.length} kantong/akun ditampilkan • ketuk untuk riwayat',
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ),
                    FilterChip(
                      label: const Text('Arsip'),
                      selected: controller.includeArchived,
                      onSelected: controller.setIncludeArchived,
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                if (controller.accounts.isEmpty)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        children: [
                          Icon(
                            Icons.account_balance_wallet_outlined,
                            size: 48,
                            color: colorScheme.primary,
                          ),
                          const SizedBox(height: 12),
                          Text(
                            'Belum ada kantong uang',
                            style: textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            'Siapkan Kantong Utama (rekening bank) dan Kantong Cash (uang tunai) untuk melacak saldo dan tarik tunai.',
                            textAlign: TextAlign.center,
                            style: textTheme.bodySmall?.copyWith(
                              color: colorScheme.onSurfaceVariant,
                            ),
                          ),
                          const SizedBox(height: 16),
                          FilledButton.icon(
                            onPressed: () async {
                              await controller.ensureDefaultPockets();
                            },
                            icon: const Icon(Icons.auto_fix_high),
                            label: const Text('Siapkan Kantong Utama & Cash'),
                          ),
                        ],
                      ),
                    ),
                  )
                else
                  for (final account in controller.accounts)
                    _PocketCard(
                      account: account,
                      onTap: () => _showActivitySheet(account),
                      onEdit: () => _showPocketSheet(existing: account),
                      onToggleArchive: () async {
                        final err = await controller.toggleArchive(account);
                        if (!context.mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(
                            content: Text(
                              err ??
                                  (account.isArchived
                                      ? 'Kantong dikembalikan dari arsip.'
                                      : 'Kantong diarsipkan.'),
                            ),
                          ),
                        );
                      },
                    ),
              ] else ...[
                if (controller.transfers.isEmpty)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        children: [
                          Icon(
                            Icons.swap_horiz,
                            size: 44,
                            color: colorScheme.primary,
                          ),
                          const SizedBox(height: 10),
                          Text(
                            'Belum ada riwayat transfer',
                            style: textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'Tarik tunai dan pindah saldo antar-kantong tidak dihitung sebagai pengeluaran dan tidak mengubah total aset.',
                            textAlign: TextAlign.center,
                            style: textTheme.bodySmall?.copyWith(
                              color: colorScheme.onSurfaceVariant,
                            ),
                          ),
                        ],
                      ),
                    ),
                  )
                else
                  for (final tr in controller.transfers)
                    _TransferCard(
                      transfer: tr,
                      onEdit: () => _showTransferSheet(existing: tr),
                      onDelete: () async {
                        final ok = await showDialog<bool>(
                          context: context,
                          builder: (ctx) => AlertDialog(
                            title: const Text('Hapus transfer?'),
                            content: Text(
                              'Saldo ${tr.fromAccount.name} dan ${tr.toAccount.name} akan dihitung ulang otomatis.',
                            ),
                            actions: [
                              TextButton(
                                onPressed: () => Navigator.of(ctx).pop(false),
                                child: const Text('Batal'),
                              ),
                              FilledButton(
                                style: FilledButton.styleFrom(
                                  backgroundColor: colorScheme.error,
                                  foregroundColor: colorScheme.onError,
                                ),
                                onPressed: () => Navigator.of(ctx).pop(true),
                                child: const Text('Hapus'),
                              ),
                            ],
                          ),
                        );
                        if (ok != true || !context.mounted) return;
                        final err = await controller.deleteTransfer(tr.id);
                        if (!context.mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(
                            content: Text(
                              err ?? 'Transfer dihapus & saldo dihitung ulang.',
                            ),
                          ),
                        );
                      },
                    ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _BalanceSummaryCard extends StatelessWidget {
  const _BalanceSummaryCard({
    required this.totalBalanceMinor,
    required this.mainPocketBalanceMinor,
    required this.cashPocketBalanceMinor,
  });

  final int totalBalanceMinor;
  final int mainPocketBalanceMinor;
  final int cashPocketBalanceMinor;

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
              'Total keseluruhan saldo',
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              CurrencyFormatter.formatRupiah(totalBalanceMinor),
              style: textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.w800,
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: _MiniBalanceBox(
                    label: 'Kantong Utama',
                    amountMinor: mainPocketBalanceMinor,
                    color: const Color(0xFF2563EB),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _MiniBalanceBox(
                    label: 'Kantong Cash',
                    amountMinor: cashPocketBalanceMinor,
                    color: const Color(0xFF16A34A),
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

class _MiniBalanceBox extends StatelessWidget {
  const _MiniBalanceBox({
    required this.label,
    required this.amountMinor,
    required this.color,
  });

  final String label;
  final int amountMinor;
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
          const SizedBox(height: 2),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              CurrencyFormatter.formatRupiah(amountMinor),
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

class _PocketCard extends StatelessWidget {
  const _PocketCard({
    required this.account,
    required this.onTap,
    required this.onEdit,
    required this.onToggleArchive,
  });

  final AccountModel account;
  final VoidCallback onTap;
  final VoidCallback onEdit;
  final VoidCallback onToggleArchive;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final accent = parsePocketColor(account.color, colorScheme.primary);

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: accent.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(resolvePocketIcon(account.icon), color: accent),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Flexible(
                          child: Text(
                            account.name,
                            style: textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                        if (account.isArchived) ...[
                          const SizedBox(width: 6),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 6,
                              vertical: 2,
                            ),
                            decoration: BoxDecoration(
                              color: colorScheme.surfaceContainerHighest,
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text('Arsip', style: textTheme.labelSmall),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 2),
                    Text(
                      account.typeLabel,
                      style: textTheme.labelSmall?.copyWith(
                        color: colorScheme.onSurfaceVariant,
                      ),
                    ),
                    if (account.description != null &&
                        account.description!.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        account.description!,
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.onSurfaceVariant,
                        ),
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                    const SizedBox(height: 6),
                    Text(
                      'Saldo: ${CurrencyFormatter.formatRupiah(account.balanceMinor, currency: account.currency)}',
                      style: textTheme.bodySmall?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: accent,
                      ),
                    ),
                  ],
                ),
              ),
              PopupMenuButton<String>(
                onSelected: (value) {
                  if (value == 'history') onTap();
                  if (value == 'edit') onEdit();
                  if (value == 'archive') onToggleArchive();
                },
                itemBuilder: (context) => [
                  const PopupMenuItem(
                    value: 'history',
                    child: Text('Riwayat kantong'),
                  ),
                  const PopupMenuItem(
                    value: 'edit',
                    child: Text('Ubah'),
                  ),
                  PopupMenuItem(
                    value: 'archive',
                    child: Text(
                      account.isArchived ? 'Aktifkan kembali' : 'Arsipkan',
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TransferCard extends StatelessWidget {
  const _TransferCard({
    required this.transfer,
    required this.onEdit,
    required this.onDelete,
  });

  final AccountTransferModel transfer;
  final VoidCallback onEdit;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final isWithdraw = transfer.transferType == 'cash_withdrawal';

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: (isWithdraw
                  ? const Color(0xFF16A34A)
                  : colorScheme.primary)
              .withValues(alpha: 0.14),
          child: Icon(
            isWithdraw ? Icons.atm : Icons.swap_horiz,
            color: isWithdraw ? const Color(0xFF16A34A) : colorScheme.primary,
            size: 20,
          ),
        ),
        title: Text(
          transfer.description?.isNotEmpty == true
              ? transfer.description!
              : transfer.transferTypeLabel,
          style: textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
        ),
        subtitle: Text(
          '${transfer.fromAccount.name} → ${transfer.toAccount.name} • '
          '${CurrencyFormatter.formatDateShort(transfer.occurredAt)}',
          style: textTheme.labelSmall,
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              CurrencyFormatter.formatRupiah(
                transfer.amountMinor,
                currency: transfer.currency,
              ),
              style: textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w700,
                color: colorScheme.primary,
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

class _TransferFormSheet extends StatefulWidget {
  const _TransferFormSheet({
    required this.accounts,
    required this.onSave,
    this.defaultFrom,
    this.defaultTo,
    this.existing,
    this.cashWithdrawalPreset = false,
  });

  final List<AccountModel> accounts;
  final AccountModel? defaultFrom;
  final AccountModel? defaultTo;
  final AccountTransferModel? existing;
  final bool cashWithdrawalPreset;
  final Future<String?> Function({
    required String fromAccountId,
    required String toAccountId,
    required int amountMinor,
    required String transferType,
    required DateTime occurredAt,
    String? description,
  }) onSave;

  @override
  State<_TransferFormSheet> createState() => _TransferFormSheetState();
}

class _TransferFormSheetState extends State<_TransferFormSheet> {
  late final TextEditingController _amountController;
  late final TextEditingController _descController;
  late String _fromId;
  late String _toId;
  late String _transferType;
  late DateTime _occurredAt;
  bool _saving = false;
  String? _formError;

  @override
  void initState() {
    super.initState();
    final e = widget.existing;
    if (e != null) {
      _fromId = e.fromAccount.id;
      _toId = e.toAccount.id;
      _transferType = e.transferType;
      _occurredAt = e.occurredAt;
      _amountController = TextEditingController(text: e.amountMinor.toString());
      _descController = TextEditingController(text: e.description ?? '');
    } else {
      final first = widget.defaultFrom ?? widget.accounts.first;
      final second = widget.defaultTo != null && widget.defaultTo!.id != first.id
          ? widget.defaultTo!
          : widget.accounts.firstWhere((a) => a.id != first.id);
      _fromId = first.id;
      _toId = second.id;
      _transferType =
          widget.cashWithdrawalPreset ? 'cash_withdrawal' : 'transfer';
      _occurredAt = DateTime.now();
      _amountController = TextEditingController();
      _descController = TextEditingController(
        text: widget.cashWithdrawalPreset ? 'Tarik tunai' : '',
      );
    }
    _amountController.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _amountController.dispose();
    _descController.dispose();
    super.dispose();
  }

  int get _parsedAmount {
    final cleaned = _amountController.text.replaceAll(RegExp(r'[^0-9]'), '');
    return int.tryParse(cleaned) ?? 0;
  }

  AccountModel _findAcc(String id) =>
      widget.accounts.firstWhere((a) => a.id == id, orElse: () => widget.accounts.first);

  Future<void> _submit() async {
    final amount = _parsedAmount;
    if (_fromId == _toId) {
      setState(() => _formError = 'Kantong asal dan tujuan tidak boleh sama.');
      return;
    }
    if (amount <= 0) {
      setState(() => _formError = 'Nominal transfer harus lebih dari nol.');
      return;
    }

    setState(() {
      _saving = true;
      _formError = null;
    });

    final err = await widget.onSave(
      fromAccountId: _fromId,
      toAccountId: _toId,
      amountMinor: amount,
      transferType: _transferType,
      occurredAt: _occurredAt,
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
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final fromAcc = _findAcc(_fromId);
    final toAcc = _findAcc(_toId);
    final refund = widget.existing != null && widget.existing!.fromAccount.id == _fromId
        ? widget.existing!.amountMinor
        : 0;
    final previewFrom = fromAcc.balanceMinor + refund - _parsedAmount;
    final previewTo = toAcc.balanceMinor -
        (widget.existing != null && widget.existing!.toAccount.id == _toId
            ? widget.existing!.amountMinor
            : 0) +
        _parsedAmount;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              widget.existing == null
                  ? (_transferType == 'cash_withdrawal'
                      ? 'Tarik Tunai'
                      : 'Transfer Antar-Kantong')
                  : 'Ubah Transfer',
              style: textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 6),
            Text(
              'Perpindahan saldo tidak dicatat sebagai pengeluaran dan tidak mengubah total aset.',
              style: textTheme.bodySmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 14),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(
                  value: 'cash_withdrawal',
                  label: Text('Tarik Tunai'),
                ),
                ButtonSegment(
                  value: 'transfer',
                  label: Text('Transfer'),
                ),
                ButtonSegment(
                  value: 'cash_deposit',
                  label: Text('Setor Tunai'),
                ),
              ],
              selected: {_transferType},
              onSelectionChanged: (s) =>
                  setState(() => _transferType = s.first),
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              key: ValueKey('from-$_fromId'),
              initialValue: _fromId,
              decoration: const InputDecoration(labelText: 'Dari Kantong (Asal)'),
              items: [
                for (final acc in widget.accounts)
                  DropdownMenuItem(
                    value: acc.id,
                    child: Text(
                      '${acc.name} (${CurrencyFormatter.formatRupiah(acc.balanceMinor)})',
                    ),
                  ),
              ],
              onChanged: (v) {
                if (v != null) setState(() => _fromId = v);
              },
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              key: ValueKey('to-$_toId'),
              initialValue: _toId,
              decoration: const InputDecoration(labelText: 'Ke Kantong (Tujuan)'),
              items: [
                for (final acc in widget.accounts)
                  DropdownMenuItem(
                    value: acc.id,
                    child: Text(
                      '${acc.name} (${CurrencyFormatter.formatRupiah(acc.balanceMinor)})',
                    ),
                  ),
              ],
              onChanged: (v) {
                if (v != null) setState(() => _toId = v);
              },
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _amountController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'Nominal (Rp)',
                prefixText: 'Rp ',
                hintText: 'Contoh: 1000000',
              ),
            ),
            if (_parsedAmount > 0 && _fromId != _toId) ...[
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: colorScheme.surfaceContainerHighest,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Simulasi saldo setelah transfer:',
                      style: textTheme.labelSmall?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      '${fromAcc.name}: ${CurrencyFormatter.formatRupiah(previewFrom)}',
                      style: textTheme.bodySmall?.copyWith(
                        color: previewFrom < 0 && fromAcc.type != 'credit_card'
                            ? colorScheme.error
                            : null,
                      ),
                    ),
                    Text(
                      '${toAcc.name}: ${CurrencyFormatter.formatRupiah(previewTo)}',
                      style: textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 12),
            InkWell(
              onTap: () async {
                final picked = await showDatePicker(
                  context: context,
                  initialDate: _occurredAt,
                  firstDate: DateTime(2020),
                  lastDate: DateTime.now().add(const Duration(days: 1)),
                );
                if (picked != null) {
                  setState(() => _occurredAt = picked);
                }
              },
              borderRadius: BorderRadius.circular(12),
              child: InputDecorator(
                decoration: const InputDecoration(
                  labelText: 'Tanggal',
                  suffixIcon: Icon(Icons.calendar_today, size: 18),
                ),
                child: Text(CurrencyFormatter.formatDateShort(_occurredAt)),
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _descController,
              decoration: const InputDecoration(
                labelText: 'Keterangan (opsional)',
                hintText: 'Contoh: Tarik tunai ATM',
              ),
            ),
            if (_formError != null) ...[
              const SizedBox(height: 10),
              Text(
                _formError!,
                style: TextStyle(color: colorScheme.error),
              ),
            ],
            const SizedBox(height: 18),
            ElevatedButton(
              onPressed: _saving ? null : _submit,
              child: Text(_saving ? 'Menyimpan...' : 'Simpan Transfer'),
            ),
          ],
        ),
      ),
    );
  }
}

class _PocketActivitySheet extends StatefulWidget {
  const _PocketActivitySheet({
    required this.account,
    required this.loadActivity,
  });

  final AccountModel account;
  final Future<(AccountActivityModel?, String?)> Function() loadActivity;

  @override
  State<_PocketActivitySheet> createState() => _PocketActivitySheetState();
}

class _PocketActivitySheetState extends State<_PocketActivitySheet> {
  AccountActivityModel? _activity;
  String? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _fetch();
  }

  Future<void> _fetch() async {
    final (data, err) = await widget.loadActivity();
    if (!mounted) return;
    setState(() {
      _activity = data;
      _error = err;
      _loading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final acc = _activity?.account ?? widget.account;

    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.7,
      minChildSize: 0.4,
      maxChildSize: 0.92,
      builder: (context, scrollController) => Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  resolvePocketIcon(acc.icon),
                  color: parsePocketColor(acc.color, colorScheme.primary),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        acc.name,
                        style: textTheme.titleLarge?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        'Saldo: ${CurrencyFormatter.formatRupiah(acc.balanceMinor, currency: acc.currency)}',
                        style: textTheme.bodySmall?.copyWith(
                          color: colorScheme.primary,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
                IconButton(
                  onPressed: () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            const Divider(height: 20),
            if (_loading)
              const Expanded(child: Center(child: CircularProgressIndicator()))
            else if (_error != null)
              Expanded(child: Center(child: Text(_error!)))
            else if (_activity == null || _activity!.items.isEmpty)
              const Expanded(
                child: Center(
                  child: Text('Belum ada aktivitas transaksi atau transfer di kantong ini.'),
                ),
              )
            else
              Expanded(
                child: ListView.builder(
                  controller: scrollController,
                  itemCount: _activity!.items.length,
                  itemBuilder: (context, idx) {
                    final item = _activity!.items[idx];
                    final isPositive = item.signedAmountMinor >= 0;
                    final color = item.isTransfer
                        ? colorScheme.primary
                        : (isPositive
                            ? const Color(0xFF0F766E)
                            : colorScheme.error);
                    return ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: CircleAvatar(
                        radius: 18,
                        backgroundColor: color.withValues(alpha: 0.12),
                        child: Icon(
                          item.isTransfer
                              ? Icons.swap_horiz
                              : (isPositive
                                  ? Icons.arrow_downward
                                  : Icons.arrow_upward),
                          size: 18,
                          color: color,
                        ),
                      ),
                      title: Text(
                        item.title,
                        style: textTheme.bodyMedium?.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      subtitle: Text(
                        '${item.subtitle} • ${CurrencyFormatter.formatDateShort(item.occurredAt)}',
                        style: textTheme.labelSmall,
                      ),
                      trailing: Text(
                        '${isPositive ? '+' : '-'}${CurrencyFormatter.formatRupiah(item.amountMinor, currency: item.currency)}',
                        style: textTheme.bodyMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                          color: color,
                        ),
                      ),
                    );
                  },
                ),
              ),
          ],
        ),
      ),
    );
  }
}

typedef _SavePocketCallback = Future<String?> Function({
  required String name,
  required String type,
  required int openingBalanceMinor,
  String? icon,
  String? color,
  String? description,
});

class _PocketFormSheet extends StatefulWidget {
  const _PocketFormSheet({
    required this.onSave,
    this.existing,
  });

  final AccountModel? existing;
  final _SavePocketCallback onSave;

  @override
  State<_PocketFormSheet> createState() => _PocketFormSheetState();
}

class _PocketFormSheetState extends State<_PocketFormSheet> {
  late final TextEditingController _nameController;
  late final TextEditingController _balanceController;
  late final TextEditingController _descController;
  late String _type;
  late String _color;
  late String _icon;
  bool _saving = false;
  String? _formError;

  @override
  void initState() {
    super.initState();
    final existing = widget.existing;
    _nameController = TextEditingController(text: existing?.name ?? '');
    _balanceController = TextEditingController(
      text: existing != null ? existing.openingBalanceMinor.toString() : '0',
    );
    _descController = TextEditingController(text: existing?.description ?? '');
    _type = existing?.type ?? 'pocket';
    _color = existing?.color ?? _presetColors.first;
    _icon = existing?.icon ?? 'wallet';
  }

  @override
  void dispose() {
    _nameController.dispose();
    _balanceController.dispose();
    _descController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final name = _nameController.text.trim();
    if (name.isEmpty) {
      setState(() => _formError = 'Nama kantong wajib diisi.');
      return;
    }
    final cleanedBalance = _balanceController.text
        .replaceAll('.', '')
        .replaceAll(',', '')
        .trim();
    final balance = cleanedBalance.isEmpty ? 0 : int.tryParse(cleanedBalance);
    if (balance == null) {
      setState(() => _formError = 'Saldo awal harus berupa angka bulat.');
      return;
    }

    setState(() {
      _saving = true;
      _formError = null;
    });

    final error = await widget.onSave(
      name: name,
      type: _type,
      openingBalanceMinor: balance,
      icon: _icon,
      color: _color,
      description: _descController.text.trim(),
    );

    if (!mounted) return;
    if (error != null) {
      setState(() {
        _saving = false;
        _formError = error;
      });
      return;
    }
    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              widget.existing == null ? 'Tambah Kantong Baru' : 'Ubah Kantong',
              style: textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _nameController,
              decoration: const InputDecoration(
                labelText: 'Nama kantong',
                hintText: 'Contoh: Kantong Utama, Kantong Cash',
              ),
              textCapitalization: TextCapitalization.words,
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              initialValue: _type,
              decoration: const InputDecoration(labelText: 'Jenis'),
              items: [
                for (final entry in _accountTypeOptions.entries)
                  DropdownMenuItem(value: entry.key, child: Text(entry.value)),
              ],
              onChanged: (value) {
                if (value != null) setState(() => _type = value);
              },
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _balanceController,
              keyboardType: const TextInputType.numberWithOptions(signed: true),
              decoration: const InputDecoration(
                labelText: 'Saldo awal akun (Rp)',
                helperText: 'Saldo dihitung otomatis dari saldo awal + transaksi + transfer.',
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _descController,
              decoration: const InputDecoration(
                labelText: 'Catatan (opsional)',
                hintText: 'Contoh: Rekening bank utama atau uang tunai dompet',
              ),
            ),
            const SizedBox(height: 14),
            Text('Warna', style: textTheme.labelLarge),
            const SizedBox(height: 8),
            Wrap(
              spacing: 10,
              runSpacing: 8,
              children: [
                for (final hex in _presetColors)
                  InkWell(
                    onTap: () => setState(() => _color = hex),
                    borderRadius: BorderRadius.circular(20),
                    child: Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: parsePocketColor(hex, Colors.teal),
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: _color.toUpperCase() == hex.toUpperCase()
                              ? Colors.black87
                              : Colors.transparent,
                          width: 2.5,
                        ),
                      ),
                      child: _color.toUpperCase() == hex.toUpperCase()
                          ? const Icon(Icons.check, color: Colors.white, size: 18)
                          : null,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 14),
            Text('Ikon', style: textTheme.labelLarge),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final entry in _presetIcons.entries)
                  ChoiceChip(
                    selected: _icon == entry.key,
                    label: Icon(entry.value, size: 20),
                    onSelected: (_) => setState(() => _icon = entry.key),
                  ),
              ],
            ),
            if (_formError != null) ...[
              const SizedBox(height: 12),
              Text(
                _formError!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 20),
            ElevatedButton(
              onPressed: _saving ? null : _submit,
              child: Text(_saving ? 'Menyimpan...' : 'Simpan Kantong'),
            ),
          ],
        ),
      ),
    );
  }
}
