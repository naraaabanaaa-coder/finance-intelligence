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

/// Layar untuk membuat dan mengelola kantong (akun) sebanyak apa pun.
class PocketsScreen extends StatefulWidget {
  const PocketsScreen({super.key});

  @override
  State<PocketsScreen> createState() => _PocketsScreenState();
}

class _PocketsScreenState extends State<PocketsScreen> {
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

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<PocketsController>();
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Kantong & Akun'),
        actions: [
          IconButton(
            onPressed: controller.isLoading ? null : controller.load,
            icon: const Icon(Icons.refresh),
            tooltip: 'Muat ulang',
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: controller.isBusy ? null : () => _showPocketSheet(),
        icon: const Icon(Icons.add),
        label: const Text('Tambah Kantong'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      '${controller.accounts.length} kantong/akun ditampilkan',
                      style: textTheme.bodySmall?.copyWith(
                        color: colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ),
                  FilterChip(
                    label: const Text('Tampilkan arsip'),
                    selected: controller.includeArchived,
                    onSelected: controller.setIncludeArchived,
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
              if (controller.isLoading && controller.accounts.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (controller.accounts.isEmpty)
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
                          'Belum ada kantong',
                          style: textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          'Tambahkan kantong sebanyak yang Anda butuhkan — '
                          'misalnya Kantong Utama, Makan, Transport, Tabungan, atau Dana Darurat.',
                          textAlign: TextAlign.center,
                          style: textTheme.bodySmall?.copyWith(
                            color: colorScheme.onSurfaceVariant,
                          ),
                        ),
                        const SizedBox(height: 16),
                        FilledButton.icon(
                          onPressed: () => _showPocketSheet(),
                          icon: const Icon(Icons.add),
                          label: const Text('Buat Kantong Pertama'),
                        ),
                      ],
                    ),
                  ),
                )
              else
                for (final account in controller.accounts)
                  _PocketCard(
                    account: account,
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
            ],
          ),
        ),
      ),
    );
  }
}

class _PocketCard extends StatelessWidget {
  const _PocketCard({
    required this.account,
    required this.onEdit,
    required this.onToggleArchive,
  });

  final AccountModel account;
  final VoidCallback onEdit;
  final VoidCallback onToggleArchive;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final accent = parsePocketColor(account.color, colorScheme.primary);

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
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
                          child: Text(
                            'Arsip',
                            style: textTheme.labelSmall,
                          ),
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
                    'Saldo akun: ${CurrencyFormatter.formatRupiah(account.balanceMinor, currency: account.currency)}',
                    style: textTheme.bodySmall?.copyWith(
                      fontWeight: FontWeight.w600,
                      color: accent,
                    ),
                  ),
                ],
              ),
            ),
            PopupMenuButton<String>(
              onSelected: (value) {
                if (value == 'edit') onEdit();
                if (value == 'archive') onToggleArchive();
              },
              itemBuilder: (context) => [
                const PopupMenuItem(
                  value: 'edit',
                  child: Text('Ubah'),
                ),
                PopupMenuItem(
                  value: 'archive',
                  child: Text(account.isArchived ? 'Aktifkan kembali' : 'Arsipkan'),
                ),
              ],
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
                hintText: 'Contoh: Kantong Makan, Tabungan Liburan',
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
                helperText: 'Dipakai untuk saldo akun dashboard; boleh 0.',
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _descController,
              decoration: const InputDecoration(
                labelText: 'Catatan (opsional)',
                hintText: 'Contoh: Untuk makan siang dan belanja dapur',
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
