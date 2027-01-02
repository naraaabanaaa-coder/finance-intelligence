/// Model akun / kantong (wadah uang) dari backend.
class AccountModel {
  const AccountModel({
    required this.id,
    required this.name,
    required this.type,
    required this.typeLabel,
    required this.currency,
    required this.openingBalanceMinor,
    required this.balanceMinor,
    required this.isArchived,
    this.icon,
    this.color,
    this.description,
  });

  final String id;
  final String name;
  final String type;
  final String typeLabel;
  final String currency;
  final int openingBalanceMinor;
  final int balanceMinor;
  final bool isArchived;
  final String? icon;
  final String? color;
  final String? description;

  factory AccountModel.fromJson(Map<String, dynamic> json) {
    return AccountModel(
      id: json['id'] as String,
      name: json['name'] as String,
      type: json['type'] as String,
      typeLabel: (json['type_label'] as String?) ?? json['type'] as String,
      currency: (json['currency'] as String?) ?? 'IDR',
      openingBalanceMinor: (json['opening_balance_minor'] as int?) ?? 0,
      balanceMinor: (json['balance_minor'] as int?) ?? 0,
      isArchived: (json['is_archived'] as bool?) ?? false,
      icon: json['icon'] as String?,
      color: json['color'] as String?,
      description: json['description'] as String?,
    );
  }
}

class TransferAccountRefModel {
  const TransferAccountRefModel({
    required this.id,
    required this.name,
    required this.type,
    required this.balanceMinor,
    this.color,
    this.icon,
  });

  final String id;
  final String name;
  final String type;
  final int balanceMinor;
  final String? color;
  final String? icon;

  factory TransferAccountRefModel.fromJson(Map<String, dynamic> json) {
    return TransferAccountRefModel(
      id: json['id'] as String,
      name: (json['name'] as String?) ?? '-',
      type: (json['type'] as String?) ?? 'pocket',
      balanceMinor: (json['balance_minor'] as int?) ?? 0,
      color: json['color'] as String?,
      icon: json['icon'] as String?,
    );
  }
}

class AccountTransferModel {
  const AccountTransferModel({
    required this.id,
    required this.transferType,
    required this.transferTypeLabel,
    required this.amountMinor,
    required this.currency,
    required this.occurredAt,
    required this.fromAccount,
    required this.toAccount,
    this.description,
  });

  final String id;
  final String transferType;
  final String transferTypeLabel;
  final int amountMinor;
  final String currency;
  final DateTime occurredAt;
  final TransferAccountRefModel fromAccount;
  final TransferAccountRefModel toAccount;
  final String? description;

  factory AccountTransferModel.fromJson(Map<String, dynamic> json) {
    return AccountTransferModel(
      id: json['id'] as String,
      transferType: (json['transfer_type'] as String?) ?? 'transfer',
      transferTypeLabel:
          (json['transfer_type_label'] as String?) ?? 'Transfer Antar-Kantong',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      currency: (json['currency'] as String?) ?? 'IDR',
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      description: json['description'] as String?,
      fromAccount: TransferAccountRefModel.fromJson(
        json['from_account'] as Map<String, dynamic>,
      ),
      toAccount: TransferAccountRefModel.fromJson(
        json['to_account'] as Map<String, dynamic>,
      ),
    );
  }
}

class AccountActivityItemModel {
  const AccountActivityItemModel({
    required this.id,
    required this.kind,
    required this.title,
    required this.subtitle,
    required this.amountMinor,
    required this.signedAmountMinor,
    required this.currency,
    required this.occurredAt,
    this.transferType,
    this.counterpartyAccountName,
    this.categoryName,
  });

  final String id;
  final String kind;
  final String title;
  final String subtitle;
  final int amountMinor;
  final int signedAmountMinor;
  final String currency;
  final DateTime occurredAt;
  final String? transferType;
  final String? counterpartyAccountName;
  final String? categoryName;

  bool get isTransfer => kind == 'transfer_in' || kind == 'transfer_out';

  factory AccountActivityItemModel.fromJson(Map<String, dynamic> json) {
    return AccountActivityItemModel(
      id: json['id'] as String,
      kind: (json['kind'] as String?) ?? 'transaction',
      title: (json['title'] as String?) ?? '-',
      subtitle: (json['subtitle'] as String?) ?? '',
      amountMinor: (json['amount_minor'] as int?) ?? 0,
      signedAmountMinor: (json['signed_amount_minor'] as int?) ?? 0,
      currency: (json['currency'] as String?) ?? 'IDR',
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      transferType: json['transfer_type'] as String?,
      counterpartyAccountName: json['counterparty_account_name'] as String?,
      categoryName: json['category_name'] as String?,
    );
  }
}

class AccountActivityModel {
  const AccountActivityModel({
    required this.account,
    required this.items,
    required this.total,
  });

  final AccountModel account;
  final List<AccountActivityItemModel> items;
  final int total;

  factory AccountActivityModel.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'];
    return AccountActivityModel(
      account: AccountModel.fromJson(json['account'] as Map<String, dynamic>),
      items: rawItems is List
          ? rawItems
              .whereType<Map<String, dynamic>>()
              .map(AccountActivityItemModel.fromJson)
              .toList()
          : const [],
      total: (json['total'] as int?) ?? 0,
    );
  }
}
