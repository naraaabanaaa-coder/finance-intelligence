/// Rujukan ringkas akun atau kategori.
class TransactionRef {
  const TransactionRef({
    required this.id,
    required this.name,
  });

  final String id;
  final String name;

  factory TransactionRef.fromJson(Map<String, dynamic> json) {
    return TransactionRef(
      id: json['id'] as String,
      name: json['name'] as String,
    );
  }
}

/// Model transaksi yang dikembalikan backend.
class TransactionModel {
  const TransactionModel({
    required this.id,
    required this.status,
    required this.statusLabel,
    required this.type,
    required this.typeLabel,
    required this.amountMinor,
    required this.currency,
    required this.occurredAt,
    required this.timezone,
    required this.inputMethod,
    required this.isCounted,
    required this.account,
    this.category,
    this.description,
    this.merchant,
    this.rawInput,
  });

  final String id;
  final String status;
  final String statusLabel;
  final String type;
  final String typeLabel;
  final int amountMinor;
  final String currency;
  final DateTime occurredAt;
  final String timezone;
  final String? description;
  final String? merchant;
  final String? rawInput;
  final String inputMethod;
  final bool isCounted;
  final TransactionRef account;
  final TransactionRef? category;

  factory TransactionModel.fromJson(Map<String, dynamic> json) {
    final categoryJson = json['category'];
    return TransactionModel(
      id: json['id'] as String,
      status: json['status'] as String,
      statusLabel:
          (json['status_label'] as String?) ?? json['status'] as String,
      type: json['type'] as String,
      typeLabel: (json['type_label'] as String?) ?? json['type'] as String,
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      currency: (json['currency'] as String?) ?? 'IDR',
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      timezone: (json['timezone'] as String?) ?? 'Asia/Jakarta',
      description: json['description'] as String?,
      merchant: json['merchant'] as String?,
      rawInput: json['raw_input'] as String?,
      inputMethod: (json['input_method'] as String?) ?? 'manual',
      isCounted: (json['is_counted'] as bool?) ?? false,
      account: TransactionRef.fromJson(json['account'] as Map<String, dynamic>),
      category: categoryJson is Map<String, dynamic>
          ? TransactionRef.fromJson(categoryJson)
          : null,
    );
  }
}

/// Pilihan jawaban klarifikasi.
class ClarificationOption {
  const ClarificationOption({
    required this.id,
    required this.label,
  });

  final String id;
  final String label;

  factory ClarificationOption.fromJson(Map<String, dynamic> json) {
    return ClarificationOption(
      id: json['id'] as String,
      label: json['label'] as String,
    );
  }
}

/// Satu pertanyaan klarifikasi dari backend.
class ClarificationModel {
  const ClarificationModel({
    required this.id,
    required this.field,
    required this.fieldLabel,
    required this.question,
    required this.isAnswered,
    this.options = const [],
    this.answer,
    this.transactionId,
  });

  final String id;
  final String field;
  final String fieldLabel;
  final String question;
  final List<ClarificationOption> options;
  final String? answer;
  final bool isAnswered;

  /// Diisi di sisi klien saat respons `/from-text` memuat banyak draf.
  final String? transactionId;

  ClarificationModel copyWith({String? transactionId}) {
    return ClarificationModel(
      id: id,
      field: field,
      fieldLabel: fieldLabel,
      question: question,
      options: options,
      answer: answer,
      isAnswered: isAnswered,
      transactionId: transactionId ?? this.transactionId,
    );
  }

  factory ClarificationModel.fromJson(
    Map<String, dynamic> json, {
    String? transactionId,
  }) {
    final rawOptions = json['options'];
    final options = rawOptions is List
        ? rawOptions
            .whereType<Map<String, dynamic>>()
            .map(ClarificationOption.fromJson)
            .toList()
        : const <ClarificationOption>[];
    return ClarificationModel(
      id: json['id'] as String,
      field: json['field'] as String,
      fieldLabel: (json['field_label'] as String?) ?? json['field'] as String,
      question: json['question'] as String,
      options: options,
      answer: json['answer'] as String?,
      isAnswered: (json['is_answered'] as bool?) ?? false,
      transactionId: transactionId,
    );
  }
}

/// Transaksi mirip yang terdeteksi sebagai kemungkinan duplikat.
class DuplicateMatch {
  const DuplicateMatch({
    required this.id,
    required this.occurredAt,
    required this.amountMinor,
    required this.type,
    required this.typeLabel,
    required this.status,
    this.description,
  });

  final String id;
  final DateTime occurredAt;
  final int amountMinor;
  final String type;
  final String typeLabel;
  final String? description;
  final String status;

  factory DuplicateMatch.fromJson(Map<String, dynamic> json) {
    return DuplicateMatch(
      id: json['id'] as String,
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      type: json['type'] as String,
      typeLabel: (json['type_label'] as String?) ?? json['type'] as String,
      description: json['description'] as String?,
      status: (json['status'] as String?) ?? 'saved',
    );
  }
}

/// Peringatan kemungkinan duplikat (bukan penolakan).
class DuplicateWarning {
  const DuplicateWarning({
    required this.hasDuplicate,
    this.message,
    this.matches = const [],
  });

  final bool hasDuplicate;
  final String? message;
  final List<DuplicateMatch> matches;

  factory DuplicateWarning.fromJson(Map<String, dynamic> json) {
    final rawMatches = json['matches'];
    return DuplicateWarning(
      hasDuplicate: (json['has_duplicate'] as bool?) ?? false,
      message: json['message'] as String?,
      matches: rawMatches is List
          ? rawMatches
              .whereType<Map<String, dynamic>>()
              .map(DuplicateMatch.fromJson)
              .toList()
          : const [],
    );
  }
}

/// Jawaban endpoint `POST /api/v1/transactions/from-text`.
class FromTextResult {
  const FromTextResult({
    required this.status,
    required this.statusLabel,
    this.message,
    this.transaction,
    this.transactions = const [],
    this.clarifications = const [],
    this.duplicateWarning,
    this.parts = const [],
  });

  final String status;
  final String statusLabel;
  final String? message;
  final TransactionModel? transaction;
  final List<TransactionModel> transactions;
  final List<ClarificationModel> clarifications;
  final DuplicateWarning? duplicateWarning;
  final List<String> parts;

  factory FromTextResult.fromJson(Map<String, dynamic> json) {
    final txJson = json['transaction'];
    final txsJson = json['transactions'];
    final parsedTx = txJson is Map<String, dynamic>
        ? TransactionModel.fromJson(txJson)
        : null;
    final parsedTxs = txsJson is List
        ? txsJson
            .whereType<Map<String, dynamic>>()
            .map(TransactionModel.fromJson)
            .toList()
        : (parsedTx != null ? [parsedTx] : <TransactionModel>[]);

    final defaultTxId = parsedTx?.id ?? (parsedTxs.isNotEmpty ? parsedTxs.first.id : null);
    final rawClarifications = json['clarifications'];
    final clarifications = rawClarifications is List
        ? rawClarifications
            .whereType<Map<String, dynamic>>()
            .map(
              (item) => ClarificationModel.fromJson(
                item,
                transactionId: defaultTxId,
              ),
            )
            .toList()
        : const <ClarificationModel>[];

    final dupJson = json['duplicate_warning'];
    final rawParts = json['parts'];

    return FromTextResult(
      status: json['status'] as String,
      statusLabel:
          (json['status_label'] as String?) ?? json['status'] as String,
      message: json['message'] as String?,
      transaction: parsedTx,
      transactions: parsedTxs,
      clarifications: clarifications,
      duplicateWarning: dupJson is Map<String, dynamic>
          ? DuplicateWarning.fromJson(dupJson)
          : null,
      parts: rawParts is List ? rawParts.map((e) => e.toString()).toList() : const [],
    );
  }
}

/// Jawaban endpoint `POST /api/v1/transactions/{id}/clarifications/{cid}/answer`.
class ClarificationAnswerResult {
  const ClarificationAnswerResult({
    required this.clarification,
    required this.transaction,
    required this.openCount,
    required this.message,
  });

  final ClarificationModel clarification;
  final TransactionModel transaction;
  final int openCount;
  final String message;

  factory ClarificationAnswerResult.fromJson(Map<String, dynamic> json) {
    final tx = TransactionModel.fromJson(
      json['transaction'] as Map<String, dynamic>,
    );
    return ClarificationAnswerResult(
      clarification: ClarificationModel.fromJson(
        json['clarification'] as Map<String, dynamic>,
        transactionId: tx.id,
      ),
      transaction: tx,
      openCount: (json['open_count'] as int?) ?? 0,
      message: (json['message'] as String?) ?? 'Jawaban tersimpan.',
    );
  }
}

/// Jawaban endpoint `POST /api/v1/transactions/transcribe`.
class TranscriptionModel {
  const TranscriptionModel({
    required this.text,
    required this.provider,
    required this.model,
    required this.language,
    required this.filename,
    required this.saved,
    required this.message,
    this.durationSeconds,
  });

  final String text;
  final String provider;
  final String model;
  final String language;
  final double? durationSeconds;
  final String filename;
  final bool saved;
  final String message;

  factory TranscriptionModel.fromJson(Map<String, dynamic> json) {
    final duration = json['duration_seconds'];
    return TranscriptionModel(
      text: (json['text'] as String?) ?? '',
      provider: (json['provider'] as String?) ?? 'local',
      model: (json['model'] as String?) ?? '',
      language: (json['language'] as String?) ?? 'id',
      durationSeconds: duration is num ? duration.toDouble() : null,
      filename: (json['filename'] as String?) ?? 'rekaman.wav',
      saved: (json['saved'] as bool?) ?? false,
      message: (json['message'] as String?) ??
          'Mohon periksa dan koreksi teks ini sebelum disimpan sebagai transaksi.',
    );
  }
}

/// Ringkasan ringan dashboard untuk penyegaran layar beranda setelah menyimpan.
class DashboardSummarySnapshot {
  const DashboardSummarySnapshot({
    required this.periodLabel,
    required this.currency,
    required this.incomeMinor,
    required this.expenseMinor,
    required this.netMinor,
    required this.totalBalanceMinor,
    required this.transactionCount,
  });

  final String periodLabel;
  final String currency;
  final int incomeMinor;
  final int expenseMinor;
  final int netMinor;
  final int totalBalanceMinor;
  final int transactionCount;

  factory DashboardSummarySnapshot.fromJson(Map<String, dynamic> json) {
    final period = json['period'] as Map<String, dynamic>?;
    return DashboardSummarySnapshot(
      periodLabel: (period?['label'] as String?) ?? 'Bulan ini',
      currency: (json['currency'] as String?) ?? 'IDR',
      incomeMinor: (json['income_minor'] as int?) ?? 0,
      expenseMinor: (json['expense_minor'] as int?) ?? 0,
      netMinor: (json['net_minor'] as int?) ?? 0,
      totalBalanceMinor: (json['total_balance_minor'] as int?) ?? 0,
      transactionCount: (json['transaction_count'] as int?) ?? 0,
    );
  }
}
