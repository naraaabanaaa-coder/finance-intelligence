/// Model akun (wadah uang) dari backend.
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
  });

  final String id;
  final String name;
  final String type;
  final String typeLabel;
  final String currency;
  final int openingBalanceMinor;
  final int balanceMinor;
  final bool isArchived;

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
    );
  }
}
