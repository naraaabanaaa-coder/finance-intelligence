/// Model kategori pemasukan/pengeluaran dari backend.
class CategoryModel {
  const CategoryModel({
    required this.id,
    required this.name,
    required this.kind,
    required this.kindLabel,
    required this.isSystem,
    required this.isArchived,
    this.icon,
    this.color,
  });

  final String id;
  final String name;
  final String kind;
  final String kindLabel;
  final String? icon;
  final String? color;
  final bool isSystem;
  final bool isArchived;

  factory CategoryModel.fromJson(Map<String, dynamic> json) {
    return CategoryModel(
      id: json['id'] as String,
      name: json['name'] as String,
      kind: json['kind'] as String,
      kindLabel: (json['kind_label'] as String?) ?? json['kind'] as String,
      icon: json['icon'] as String?,
      color: json['color'] as String?,
      isSystem: (json['is_system'] as bool?) ?? false,
      isArchived: (json['is_archived'] as bool?) ?? false,
    );
  }
}
