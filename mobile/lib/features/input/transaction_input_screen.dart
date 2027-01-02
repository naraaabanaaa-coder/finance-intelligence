import 'package:finance_intelligence/core/format/currency_formatter.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/features/input/transaction_input_controller.dart';
import 'package:finance_intelligence/widgets/app_button.dart';
import 'package:finance_intelligence/widgets/app_error_banner.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Layar input transaksi pintar (teks, suara, klarifikasi, konfirmasi, manual).
class TransactionInputScreen extends StatefulWidget {
  const TransactionInputScreen({super.key});

  @override
  State<TransactionInputScreen> createState() => _TransactionInputScreenState();
}

class _TransactionInputScreenState extends State<TransactionInputScreen> {
  final _textController = TextEditingController();
  final _voiceController = TextEditingController();
  final _clarificationController = TextEditingController();
  final _manualAmountController = TextEditingController();
  final _manualDescController = TextEditingController();
  final _manualMerchantController = TextEditingController();
  final _quickAccountController = TextEditingController();

  InputStep? _lastSyncedStep;
  String? _lastClarificationId;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        context.read<TransactionInputController>().loadMetadata();
      }
    });
  }

  @override
  void dispose() {
    _textController.dispose();
    _voiceController.dispose();
    _clarificationController.dispose();
    _manualAmountController.dispose();
    _manualDescController.dispose();
    _manualMerchantController.dispose();
    _quickAccountController.dispose();
    super.dispose();
  }

  void _syncControllers(TransactionInputController controller) {
    if (_lastSyncedStep != controller.step) {
      _lastSyncedStep = controller.step;
      if (controller.step == InputStep.voiceReview) {
        _voiceController.text = controller.voiceText;
      } else if (controller.step == InputStep.manualForm) {
        if (_manualDescController.text != controller.manualDescription) {
          _manualDescController.text = controller.manualDescription;
        }
        if (_manualAmountController.text != controller.manualAmountText) {
          _manualAmountController.text = controller.manualAmountText;
        }
      } else if (controller.step == InputStep.entry &&
          controller.rawText.isEmpty &&
          _textController.text.isNotEmpty) {
        _textController.clear();
        _manualAmountController.clear();
        _manualDescController.clear();
        _manualMerchantController.clear();
      }
    }

    final currentClId = controller.currentClarification?.id;
    if (_lastClarificationId != currentClId) {
      _lastClarificationId = currentClId;
      _clarificationController.clear();
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<TransactionInputController>();
    _syncControllers(controller);

    final title = switch (controller.step) {
      InputStep.entry => 'Catat Transaksi',
      InputStep.voiceReview => 'Periksa Hasil Suara',
      InputStep.splitPrompt => 'Pisahkan Transaksi',
      InputStep.clarification => 'Klarifikasi',
      InputStep.confirm => 'Konfirmasi Transaksi',
      InputStep.manualForm => 'Input Manual',
      InputStep.success => 'Tersimpan',
    };

    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        leading: IconButton(
          icon: const Icon(Icons.close),
          tooltip: 'Tutup',
          onPressed: controller.isBusy
              ? null
              : () async {
                  if (controller.isRecording) {
                    await controller.cancelRecording();
                  }
                  if (context.mounted) {
                    context.go('/home');
                  }
                },
        ),
      ),
      body: SafeArea(
        child: controller.isLoadingMeta
            ? const Center(child: CircularProgressIndicator())
            : SingleChildScrollView(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (controller.errorMessage != null) ...[
                      AppErrorBanner(message: controller.errorMessage!),
                      const SizedBox(height: 12),
                    ],
                    if (controller.aiUnavailableOffer) ...[
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Row(
                            children: [
                              const Icon(Icons.edit_note),
                              const SizedBox(width: 10),
                              const Expanded(
                                child: Text(
                                  'AI sedang tidak tersedia. Anda tetap bisa mencatat transaksi secara manual.',
                                ),
                              ),
                              TextButton(
                                onPressed: () =>
                                    controller.openManualFallback(),
                                child: const Text('Input manual'),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                    ],
                    if (controller.infoMessage != null &&
                        controller.errorMessage == null &&
                        controller.step != InputStep.success) ...[
                      _InfoBanner(message: controller.infoMessage!),
                      const SizedBox(height: 12),
                    ],
                    if (controller.accounts.isEmpty &&
                        controller.step != InputStep.success)
                      _buildNoAccountCard(controller)
                    else
                      switch (controller.step) {
                        InputStep.entry => _buildEntryStep(context, controller),
                        InputStep.voiceReview =>
                          _buildVoiceReviewStep(context, controller),
                        InputStep.splitPrompt =>
                          _buildSplitPromptStep(context, controller),
                        InputStep.clarification =>
                          _buildClarificationStep(context, controller),
                        InputStep.confirm =>
                          _buildConfirmStep(context, controller),
                        InputStep.manualForm =>
                          _buildManualFormStep(context, controller),
                        InputStep.success =>
                          _buildSuccessStep(context, controller),
                      },
                  ],
                ),
              ),
      ),
    );
  }

  Widget _buildNoAccountCard(TransactionInputController controller) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Buat akun pertama dulu',
              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
            ),
            const SizedBox(height: 6),
            const Text(
              'Sebelum mencatat transaksi, siapkan minimal satu wadah uang (misalnya Dompet atau Rekening BCA).',
            ),
            const SizedBox(height: 14),
            TextField(
              controller: _quickAccountController,
              decoration: const InputDecoration(
                labelText: 'Nama akun',
                hintText: 'Contoh: Dompet',
              ),
            ),
            const SizedBox(height: 14),
            AppButton(
              label: 'Buat akun',
              isLoading: controller.isBusy,
              onPressed: () async {
                final name = _quickAccountController.text.trim();
                if (name.isEmpty) return;
                final ok = await controller.createQuickAccount(name: name);
                if (ok) {
                  _quickAccountController.clear();
                }
              },
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildEntryStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    final colorScheme = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _buildAccountDropdown(controller),
        const SizedBox(height: 14),
        TextField(
          controller: _textController,
          maxLines: 5,
          minLines: 2,
          keyboardType: TextInputType.multiline,
          textInputAction: TextInputAction.newline,
          onChanged: controller.updateRawText,
          decoration: const InputDecoration(
            labelText: 'Tulis transaksi Anda',
            hintText:
                'Contoh:\nbaso 5000, jalan jalan 80000, hadiah 70000\natau pisahkan dengan Enter',
            helperText:
                'Bisa memasukkan beberapa data sekaligus, pisahkan dengan tanda koma (,) atau Enter.',
            helperMaxLines: 2,
          ),
        ),
        const SizedBox(height: 16),
        AppButton(
          label: 'Analisis transaksi',
          isLoading: controller.isBusy,
          onPressed: controller.isRecording
              ? null
              : () => controller.submitText(_textController.text),
        ),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          onPressed: controller.isBusy ? null : controller.toggleRecording,
          style: OutlinedButton.styleFrom(
            minimumSize: const Size.fromHeight(48),
            foregroundColor:
                controller.isRecording ? colorScheme.error : colorScheme.primary,
            side: BorderSide(
              color: controller.isRecording
                  ? colorScheme.error
                  : colorScheme.primary,
            ),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
            ),
          ),
          icon: Icon(
            controller.isRecording ? Icons.stop_circle_outlined : Icons.mic,
          ),
          label: Text(
            controller.isRecording ? 'Hentikan rekaman' : 'Rekam suara',
          ),
        ),
        const SizedBox(height: 12),
        TextButton.icon(
          onPressed: controller.isBusy || controller.isRecording
              ? null
              : () => controller.openManualFallback(),
          icon: const Icon(Icons.edit_outlined),
          label: const Text('Catat lewat formulir manual'),
        ),
      ],
    );
  }

  Widget _buildVoiceReviewStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Koreksi teks hasil suara',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                ),
                const SizedBox(height: 6),
                Text(
                  controller.voiceMessage ??
                      'Periksa angka dan kalimatnya dulu sebelum diproses (misalnya lima puluh ribu vs lima ribu).',
                  style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                ),
                if (controller.voiceProvider != null) ...[
                  const SizedBox(height: 10),
                  Chip(
                    avatar: const Icon(Icons.graphic_eq, size: 16),
                    label: Text(
                      controller.voiceProvider == 'local'
                          ? 'Diproses lokal di perangkat/server'
                          : 'Diproses online (${controller.voiceProvider})',
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        TextField(
          controller: _voiceController,
          maxLines: 4,
          minLines: 2,
          onChanged: controller.updateVoiceText,
          decoration: const InputDecoration(
            labelText: 'Teks hasil transkripsi (wajib diperiksa)',
          ),
        ),
        const SizedBox(height: 16),
        AppButton(
          label: 'Proses teks ini',
          isLoading: controller.isBusy,
          onPressed: () =>
              controller.submitReviewedVoiceText(_voiceController.text),
        ),
        const SizedBox(height: 10),
        TextButton(
          onPressed: controller.isBusy ? null : controller.backToEntry,
          child: const Text('Kembali'),
        ),
      ],
    );
  }

  Widget _buildSplitPromptStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Ditemukan beberapa transaksi',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                ),
                const SizedBox(height: 8),
                const Text(
                  'Supaya pencatatan tetap akurat, setiap transaksi sebaiknya dicatat terpisah:',
                ),
                const SizedBox(height: 12),
                for (final part in controller.splitParts)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.subdirectory_arrow_right, size: 18),
                        const SizedBox(width: 6),
                        Expanded(child: Text(part)),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        AppButton(
          label: 'Pisahkan jadi beberapa transaksi',
          isLoading: controller.isBusy,
          onPressed: () =>
              controller.submitText(controller.rawText, split: true),
        ),
        const SizedBox(height: 10),
        TextButton(
          onPressed: controller.isBusy ? null : controller.backToEntry,
          child: const Text('Ubah teks'),
        ),
      ],
    );
  }

  Widget _buildClarificationStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    final question = controller.currentClarification;
    if (question == null) {
      return _buildConfirmStep(context, controller);
    }

    final remaining = controller.openClarifications.length;
    final targetDraft = controller.draftTransactions.isEmpty
        ? null
        : controller.draftTransactions.firstWhere(
            (tx) => tx.id == question.transactionId,
            orElse: () => controller.draftTransactions.first,
          );
    final draftIndex = targetDraft == null
        ? -1
        : controller.draftTransactions
            .indexWhere((tx) => tx.id == targetDraft.id);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (targetDraft != null) ...[
          if (controller.draftTransactions.length > 1 && draftIndex >= 0)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Text(
                'Transaksi ${draftIndex + 1} dari ${controller.draftTransactions.length}',
                style: Theme.of(context).textTheme.labelMedium?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
              ),
            ),
          _DraftSummaryCard(transaction: targetDraft),
          const SizedBox(height: 16),
        ],
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Pertanyaan ($remaining tersisa) • ${question.fieldLabel}',
                  style: Theme.of(context).textTheme.labelLarge?.copyWith(
                        color: Theme.of(context).colorScheme.primary,
                      ),
                ),
                const SizedBox(height: 8),
                Text(
                  question.question,
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                ),
                const SizedBox(height: 16),
                if (question.field == 'type')
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [
                      FilledButton.tonal(
                        onPressed: controller.isBusy
                            ? null
                            : () => controller
                                .answerCurrentClarification('expense'),
                        child: const Text('Pengeluaran'),
                      ),
                      FilledButton.tonal(
                        onPressed: controller.isBusy
                            ? null
                            : () =>
                                controller.answerCurrentClarification('income'),
                        child: const Text('Pemasukan'),
                      ),
                    ],
                  )
                else if (question.field == 'duplicate')
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [
                      FilledButton.tonal(
                        onPressed: controller.isBusy
                            ? null
                            : () => controller.answerCurrentClarification('ya'),
                        child: const Text('Ya, transaksi baru'),
                      ),
                      OutlinedButton(
                        onPressed: controller.isBusy
                            ? null
                            : () =>
                                controller.answerCurrentClarification('tidak'),
                        child: const Text('Tidak, ini duplikat'),
                      ),
                    ],
                  )
                else if (question.options.isNotEmpty)
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      for (final option in question.options)
                        ActionChip(
                          label: Text(option.label),
                          onPressed: controller.isBusy
                              ? null
                              : () => controller
                                  .answerCurrentClarification(option.id),
                        ),
                    ],
                  )
                else ...[
                  TextField(
                    controller: _clarificationController,
                    keyboardType: question.field == 'amount'
                        ? TextInputType.text
                        : TextInputType.text,
                    decoration: InputDecoration(
                      labelText: question.field == 'amount'
                          ? 'Jumlah (contoh: 25000 atau 25rb)'
                          : question.field == 'date'
                              ? 'Tanggal (contoh: 14/03/2025 atau kemarin)'
                              : 'Jawaban Anda',
                    ),
                  ),
                  const SizedBox(height: 14),
                  AppButton(
                    label: 'Kirim jawaban',
                    isLoading: controller.isBusy,
                    onPressed: () => controller.answerCurrentClarification(
                      _clarificationController.text,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        TextButton(
          onPressed: controller.isBusy ? null : controller.discardDrafts,
          child: const Text('Batalkan draf'),
        ),
      ],
    );
  }

  Widget _buildConfirmStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    final warning = controller.duplicateWarning;
    final colorScheme = Theme.of(context).colorScheme;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (warning != null && warning.hasDuplicate) ...[
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: colorScheme.tertiaryContainer,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      Icons.warning_amber_rounded,
                      color: colorScheme.onTertiaryContainer,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Peringatan kemungkinan duplikat',
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                          color: colorScheme.onTertiaryContainer,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  warning.message ??
                      'Ada transaksi serupa dalam 24 jam terakhir. Anda tetap boleh melanjutkan jika memang transaksi baru.',
                  style: TextStyle(color: colorScheme.onTertiaryContainer),
                ),
                for (final match in warning.matches) ...[
                  const SizedBox(height: 6),
                  Text(
                    '• ${CurrencyFormatter.formatRupiah(match.amountMinor)} '
                    '(${match.typeLabel}) — '
                    '${CurrencyFormatter.formatDateShort(match.occurredAt)}',
                    style: TextStyle(
                      fontSize: 13,
                      color: colorScheme.onTertiaryContainer,
                    ),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 14),
        ],
        if (controller.draftTransactions.length > 1)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              '${controller.draftTransactions.length} transaksi siap disimpan',
              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
            ),
          ),
        for (final tx in controller.draftTransactions) ...[
          _DraftSummaryCard(
            transaction: tx,
            accounts: controller.accounts,
            onAccountChanged: controller.isBusy
                ? null
                : (accountId) =>
                    controller.updateDraftAccount(tx.id, accountId),
            onDelete: controller.isBusy
                ? null
                : () => controller.removeDraft(tx.id),
          ),
          const SizedBox(height: 12),
        ],
        const SizedBox(height: 8),
        if (controller.duplicateRejected)
          AppButton(
            label: 'Hapus draf duplikat',
            isLoading: controller.isBusy,
            onPressed: controller.discardDrafts,
          )
        else ...[
          AppButton(
            label: controller.draftTransactions.length > 1
                ? 'Konfirmasi & simpan semua'
                : 'Konfirmasi & simpan',
            isLoading: controller.isBusy,
            onPressed: controller.confirmDrafts,
          ),
          const SizedBox(height: 10),
          TextButton(
            onPressed: controller.isBusy ? null : controller.discardDrafts,
            child: const Text('Batalkan draf'),
          ),
        ],
      ],
    );
  }

  Widget _buildManualFormStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    final categories = controller.manualCategoriesForType;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SegmentedButton<String>(
          segments: const [
            ButtonSegment(value: 'expense', label: Text('Pengeluaran')),
            ButtonSegment(value: 'income', label: Text('Pemasukan')),
          ],
          selected: {controller.manualType},
          onSelectionChanged: (selection) {
            if (selection.isNotEmpty) {
              controller.setManualType(selection.first);
            }
          },
        ),
        const SizedBox(height: 14),
        _buildAccountDropdown(controller),
        const SizedBox(height: 14),
        TextField(
          controller: _manualAmountController,
          keyboardType: TextInputType.number,
          onChanged: controller.setManualAmountText,
          decoration: const InputDecoration(
            labelText: 'Jumlah (Rupiah)',
            prefixText: 'Rp ',
            hintText: 'Contoh: 25000',
          ),
        ),
        const SizedBox(height: 14),
        DropdownButtonFormField<String?>(
          initialValue: controller.manualCategoryId,
          decoration: const InputDecoration(
            labelText: 'Kategori (opsional)',
          ),
          items: [
            const DropdownMenuItem<String?>(
              value: null,
              child: Text('Pilih kategori'),
            ),
            for (final category in categories)
              DropdownMenuItem<String?>(
                value: category.id,
                child: Text(category.name),
              ),
          ],
          onChanged: controller.setManualCategoryId,
        ),
        const SizedBox(height: 14),
        OutlinedButton.icon(
          onPressed: () async {
            final picked = await showDatePicker(
              context: context,
              initialDate: controller.manualDate,
              firstDate: DateTime(2020),
              lastDate: DateTime.now().add(const Duration(days: 1)),
            );
            if (picked != null) {
              controller.setManualDate(picked);
            }
          },
          icon: const Icon(Icons.calendar_today_outlined, size: 18),
          label: Text(
            'Tanggal: ${CurrencyFormatter.formatDateShort(controller.manualDate)}',
          ),
        ),
        const SizedBox(height: 14),
        TextField(
          controller: _manualDescController,
          onChanged: controller.setManualDescription,
          decoration: const InputDecoration(
            labelText: 'Keterangan (opsional)',
            hintText: 'Contoh: beli bakso',
          ),
        ),
        const SizedBox(height: 14),
        TextField(
          controller: _manualMerchantController,
          onChanged: controller.setManualMerchant,
          decoration: const InputDecoration(
            labelText: 'Toko / penerima (opsional)',
          ),
        ),
        const SizedBox(height: 20),
        AppButton(
          label: 'Konfirmasi & simpan',
          isLoading: controller.isBusy,
          onPressed: controller.submitManual,
        ),
        const SizedBox(height: 10),
        TextButton(
          onPressed: controller.isBusy ? null : controller.backToEntry,
          child: const Text('Kembali ke input teks'),
        ),
      ],
    );
  }

  Widget _buildSuccessStep(
    BuildContext context,
    TransactionInputController controller,
  ) {
    final colorScheme = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              children: [
                Icon(
                  Icons.check_circle_outline,
                  color: colorScheme.primary,
                  size: 52,
                ),
                const SizedBox(height: 12),
                Text(
                  controller.infoMessage ?? 'Transaksi berhasil disimpan.',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        for (final tx in controller.savedTransactions) ...[
          _DraftSummaryCard(transaction: tx),
          const SizedBox(height: 10),
        ],
        const SizedBox(height: 10),
        AppButton(
          label: 'Catat transaksi lain',
          onPressed: controller.startNew,
        ),
        const SizedBox(height: 10),
        OutlinedButton(
          onPressed: () {
            controller.startNew();
            context.go('/home');
          },
          style: OutlinedButton.styleFrom(
            minimumSize: const Size.fromHeight(48),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
            ),
          ),
          child: const Text('Kembali ke beranda'),
        ),
      ],
    );
  }

  Widget _buildAccountDropdown(TransactionInputController controller) {
    return DropdownButtonFormField<String>(
      initialValue: controller.selectedAccountId,
      decoration: const InputDecoration(
        labelText: 'Akun / dompet',
        prefixIcon: Icon(Icons.account_balance_wallet_outlined),
      ),
      items: [
        for (final account in controller.accounts)
          DropdownMenuItem<String>(
            value: account.id,
            child: Text(
              '${account.name} (${CurrencyFormatter.formatRupiah(account.balanceMinor, currency: account.currency)})',
            ),
          ),
      ],
      onChanged: controller.setSelectedAccountId,
    );
  }
}

class _DraftSummaryCard extends StatelessWidget {
  const _DraftSummaryCard({
    required this.transaction,
    this.accounts = const [],
    this.onAccountChanged,
    this.onDelete,
  });

  final TransactionModel transaction;
  final List<dynamic> accounts;
  final void Function(String accountId)? onAccountChanged;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;
    final formattedAmount = transaction.amountMinor > 0
        ? CurrencyFormatter.formatRupiah(
            transaction.amountMinor,
            currency: transaction.currency,
          )
        : 'Belum diisi';

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Chip(
                  label: Text(transaction.typeLabel),
                  visualDensity: VisualDensity.compact,
                ),
                const Spacer(),
                Text(
                  transaction.statusLabel,
                  style: textTheme.labelMedium?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                  ),
                ),
                if (onDelete != null) ...[
                  const SizedBox(width: 4),
                  IconButton(
                    onPressed: onDelete,
                    icon: Icon(
                      Icons.delete_outline,
                      size: 20,
                      color: colorScheme.error,
                    ),
                    tooltip: 'Hapus draf ini',
                    visualDensity: VisualDensity.compact,
                  ),
                ],
              ],
            ),
            const SizedBox(height: 8),
            Text(
              formattedAmount,
              style: textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 10),
            _MetaRow(
              label: 'Kategori',
              value: transaction.category?.name ?? 'Belum dipilih',
            ),
            if (onAccountChanged != null && accounts.length > 1)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: DropdownButtonFormField<String>(
                  key: ValueKey('draft-acc-${transaction.id}-${transaction.account.id}'),
                  initialValue: transaction.account.id,
                  isDense: true,
                  decoration: const InputDecoration(
                    labelText: 'Sumber kantong',
                    contentPadding: EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 8,
                    ),
                  ),
                  items: [
                    for (final acc in accounts)
                      DropdownMenuItem<String>(
                        value: acc.id as String,
                        child: Text(acc.name as String),
                      ),
                  ],
                  onChanged: (v) {
                    if (v != null && v != transaction.account.id) {
                      onAccountChanged!(v);
                    }
                  },
                ),
              )
            else
              _MetaRow(label: 'Kantong', value: transaction.account.name),
            _MetaRow(
              label: 'Tanggal',
              value: CurrencyFormatter.formatDateShort(transaction.occurredAt),
            ),
            if (transaction.description != null &&
                transaction.description!.isNotEmpty)
              _MetaRow(label: 'Keterangan', value: transaction.description!),
            if (transaction.merchant != null &&
                transaction.merchant!.isNotEmpty)
              _MetaRow(label: 'Toko/Penerima', value: transaction.merchant!),
          ],
        ),
      ),
    );
  }
}

class _MetaRow extends StatelessWidget {
  const _MetaRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 108,
            child: Text(
              label,
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          ),
        ],
      ),
    );
  }
}

class _InfoBanner extends StatelessWidget {
  const _InfoBanner({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: colorScheme.primaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.info_outline, size: 18, color: colorScheme.onPrimaryContainer),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message,
              style: TextStyle(color: colorScheme.onPrimaryContainer),
            ),
          ),
        ],
      ),
    );
  }
}
