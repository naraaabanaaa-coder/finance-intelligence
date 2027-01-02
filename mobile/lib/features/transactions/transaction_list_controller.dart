import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:flutter/foundation.dart';

/// Pengelolaan keadaan daftar transaksi dengan filter, pencarian, edit, dan hapus.
class TransactionListController extends ChangeNotifier {
  TransactionListController({
    required this._repository,
    this._refreshNotifier,
    this._transactionRepository,
  });

  final DashboardRepository _repository;
  final DashboardRefreshNotifier? _refreshNotifier;
  final TransactionRepository? _transactionRepository;

  List<TransactionModel> _items = const [];
  List<AccountModel> _accounts = const [];
  List<CategoryModel> _categories = const [];
  int _total = 0;
  bool _isLoading = false;
  bool _isSaving = false;
  final Set<String> _deletingIds = <String>{};
  String? _errorMessage;

  String _searchQuery = '';
  String? _typeFilter;
  String? _statusFilter;
  String? _accountFilter;
  String? _fromDate;
  String? _toDate;

  List<TransactionModel> get items => _items;
  List<AccountModel> get accounts => _accounts;
  List<CategoryModel> get categories => _categories;
  int get total => _total;
  bool get isLoading => _isLoading;
  bool get isSaving => _isSaving;
  bool get canEdit => _transactionRepository != null;
  String? get errorMessage => _errorMessage;
  String get searchQuery => _searchQuery;
  String? get typeFilter => _typeFilter;
  String? get statusFilter => _statusFilter;
  String? get accountFilter => _accountFilter;
  String? get fromDate => _fromDate;
  String? get toDate => _toDate;

  bool isDeleting(String transactionId) => _deletingIds.contains(transactionId);

  Future<void> load({bool reset = true}) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final pageFuture = _repository.fetchTransactions(
        from: _fromDate,
        to: _toDate,
        type: _typeFilter,
        status: _statusFilter,
        accountId: _accountFilter,
        query: _searchQuery.trim().isEmpty ? null : _searchQuery.trim(),
        limit: 50,
        offset: reset ? 0 : _items.length,
      );
      if (reset && _transactionRepository != null) {
        final results = await Future.wait([
          pageFuture,
          _transactionRepository.fetchAccounts(),
          _transactionRepository.fetchCategories(),
        ]);
        final page = results[0] as dynamic;
        _items = page.items as List<TransactionModel>;
        _total = page.total as int;
        _accounts = results[1] as List<AccountModel>;
        _categories = results[2] as List<CategoryModel>;
      } else {
        final page = await pageFuture;
        _items = reset ? page.items : [..._items, ...page.items];
        _total = page.total;
      }
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat daftar transaksi.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  /// Ubah isi transaksi (termasuk kantong/akun, nominal, kategori, tanggal).
  Future<String?> updateTransaction({
    required String transactionId,
    required String accountId,
    String? categoryId,
    required String type,
    required int amountMinor,
    required DateTime occurredAt,
    String? description,
  }) async {
    final txRepo = _transactionRepository;
    if (txRepo == null) return 'Fitur edit belum tersedia.';
    _isSaving = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final updated = await txRepo.updateTransaction(
        transactionId: transactionId,
        accountId: accountId,
        categoryId: categoryId,
        type: type,
        amountMinor: amountMinor,
        occurredAt: occurredAt,
        description: description,
      );
      _items = _items
          .map((item) => item.id == updated.id ? updated : item)
          .toList();
      _refreshNotifier?.notifyTransactionSaved();
      return null;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      return error.message;
    } catch (_) {
      const msg = 'Gagal memperbarui transaksi.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }

  /// Hapus satu transaksi lalu perbarui daftar dan beri tahu dashboard.
  Future<bool> deleteTransaction(String transactionId) async {
    if (_deletingIds.contains(transactionId)) return false;

    _deletingIds.add(transactionId);
    _errorMessage = null;
    notifyListeners();

    try {
      await _repository.deleteTransaction(transactionId);
      _items = _items.where((item) => item.id != transactionId).toList();
      if (_total > 0) {
        _total -= 1;
      }
      _refreshNotifier?.notifyTransactionSaved();
      return true;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      return false;
    } catch (_) {
      _errorMessage = 'Gagal menghapus transaksi. Mohon coba lagi.';
      return false;
    } finally {
      _deletingIds.remove(transactionId);
      notifyListeners();
    }
  }

  Future<void> search(String query) async {
    _searchQuery = query;
    await load();
  }

  Future<void> setTypeFilter(String? type) async {
    if (_typeFilter == type) return;
    _typeFilter = type;
    await load();
  }

  Future<void> setStatusFilter(String? status) async {
    if (_statusFilter == status) return;
    _statusFilter = status;
    await load();
  }

  Future<void> setAccountFilter(String? accountId) async {
    if (_accountFilter == accountId) return;
    _accountFilter = accountId;
    await load();
  }

  Future<void> setDateRange({String? from, String? to}) async {
    _fromDate = from;
    _toDate = to;
    await load();
  }
}
