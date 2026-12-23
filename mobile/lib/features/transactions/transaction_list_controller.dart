import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:flutter/foundation.dart';

/// Pengelolaan keadaan daftar transaksi dengan filter dan pencarian.
class TransactionListController extends ChangeNotifier {
  TransactionListController({
    required this._repository,
    this._refreshNotifier,
  });

  final DashboardRepository _repository;
  final DashboardRefreshNotifier? _refreshNotifier;

  List<TransactionModel> _items = const [];
  int _total = 0;
  bool _isLoading = false;
  final Set<String> _deletingIds = <String>{};
  String? _errorMessage;

  String _searchQuery = '';
  String? _typeFilter;
  String? _statusFilter;
  String? _fromDate;
  String? _toDate;

  List<TransactionModel> get items => _items;
  int get total => _total;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;
  String get searchQuery => _searchQuery;
  String? get typeFilter => _typeFilter;
  String? get statusFilter => _statusFilter;
  String? get fromDate => _fromDate;
  String? get toDate => _toDate;

  bool isDeleting(String transactionId) => _deletingIds.contains(transactionId);

  Future<void> load({bool reset = true}) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final page = await _repository.fetchTransactions(
        from: _fromDate,
        to: _toDate,
        type: _typeFilter,
        status: _statusFilter,
        query: _searchQuery.trim().isEmpty ? null : _searchQuery.trim(),
        limit: 50,
        offset: reset ? 0 : _items.length,
      );
      _items = reset ? page.items : [..._items, ...page.items];
      _total = page.total;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat daftar transaksi.';
    } finally {
      _isLoading = false;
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

  Future<void> setDateRange({String? from, String? to}) async {
    _fromDate = from;
    _toDate = to;
    await load();
  }
}
