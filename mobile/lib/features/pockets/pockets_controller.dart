import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:material_ui/material_ui.dart';

/// Pengelola state untuk kantong (akun), tarik tunai, dan transfer antar-kantong.
class PocketsController extends ChangeNotifier {
  PocketsController({
    required this._repository,
    this._refreshNotifier,
  });

  final TransactionRepository _repository;
  final DashboardRefreshNotifier? _refreshNotifier;

  List<AccountModel> _accounts = const [];
  List<AccountTransferModel> _transfers = const [];
  bool _includeArchived = false;
  bool _isLoading = false;
  bool _isBusy = false;
  String? _errorMessage;

  List<AccountModel> get accounts => _accounts;
  List<AccountTransferModel> get transfers => _transfers;
  bool get includeArchived => _includeArchived;
  bool get isLoading => _isLoading;
  bool get isBusy => _isBusy;
  String? get errorMessage => _errorMessage;

  List<AccountModel> get activeAccounts =>
      _accounts.where((a) => !a.isArchived).toList();

  bool _isCash(AccountModel a) {
    final lower = a.name.toLowerCase();
    return a.type == 'cash' || lower.contains('cash') || lower.contains('tunai');
  }

  bool _isMain(AccountModel a) {
    final lower = a.name.toLowerCase();
    return lower.contains('utama') ||
        lower.contains('main') ||
        (a.type == 'bank' && !_isCash(a));
  }

  bool get hasMainPocket => activeAccounts.any(_isMain);
  bool get hasCashPocket => activeAccounts.any(_isCash);

  int get totalBalanceMinor =>
      _accounts.fold<int>(0, (sum, a) => sum + a.balanceMinor);

  int get mainPocketBalanceMinor => activeAccounts
      .where((a) => _isMain(a) && !_isCash(a))
      .fold<int>(0, (sum, a) => sum + a.balanceMinor);

  int get cashPocketBalanceMinor => activeAccounts
      .where(_isCash)
      .fold<int>(0, (sum, a) => sum + a.balanceMinor);

  AccountModel? get defaultMainPocket {
    for (final a in activeAccounts) {
      if (_isMain(a) && !_isCash(a)) return a;
    }
    return activeAccounts.isNotEmpty ? activeAccounts.first : null;
  }

  AccountModel? get defaultCashPocket {
    for (final a in activeAccounts) {
      if (_isCash(a)) return a;
    }
    return activeAccounts.length > 1 ? activeAccounts[1] : null;
  }

  void _notifyDashboard() {
    _refreshNotifier?.notifyTransactionSaved();
  }

  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final results = await Future.wait([
        _repository.fetchAccounts(includeArchived: _includeArchived),
        _repository.fetchTransfers(),
      ]);
      _accounts = results[0] as List<AccountModel>;
      _transfers = results[1] as List<AccountTransferModel>;
    } on ApiException catch (e) {
      _errorMessage = e.message;
    } catch (_) {
      _errorMessage = 'Gagal memuat daftar kantong.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> setIncludeArchived(bool value) async {
    if (_includeArchived == value) return;
    _includeArchived = value;
    await load();
  }

  Future<String?> ensureDefaultPockets() async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await _repository.ensureDefaultPockets();
      await load();
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal menyiapkan Kantong Utama & Kantong Cash.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<(AccountActivityModel?, String?)> loadActivity(String accountId) async {
    try {
      final activity = await _repository.fetchAccountActivity(accountId);
      return (activity, null);
    } on ApiException catch (e) {
      return (null, e.message);
    } catch (_) {
      return (null, 'Gagal memuat riwayat kantong.');
    }
  }

  Future<String?> createPocket({
    required String name,
    required String type,
    int openingBalanceMinor = 0,
    String? icon,
    String? color,
    String? description,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await _repository.createAccount(
        name: name,
        type: type,
        openingBalanceMinor: openingBalanceMinor,
        icon: icon,
        color: color,
        description: description,
      );
      await load();
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      notifyListeners();
      return e.message;
    } catch (_) {
      const msg = 'Gagal membuat kantong.';
      _errorMessage = msg;
      notifyListeners();
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> updatePocket({
    required String accountId,
    required String name,
    required String type,
    required int openingBalanceMinor,
    String? icon,
    String? color,
    String? description,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await _repository.updateAccount(
        accountId: accountId,
        name: name,
        type: type,
        openingBalanceMinor: openingBalanceMinor,
        icon: icon,
        updateIcon: true,
        color: color,
        updateColor: true,
        description: description,
        updateDescription: true,
      );
      await load();
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      notifyListeners();
      return e.message;
    } catch (_) {
      const msg = 'Gagal memperbarui kantong.';
      _errorMessage = msg;
      notifyListeners();
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> toggleArchive(AccountModel account) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      if (account.isArchived) {
        await _repository.unarchiveAccount(account.id);
      } else {
        await _repository.archiveAccount(account.id);
      }
      await load();
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      notifyListeners();
      return e.message;
    } catch (_) {
      const msg = 'Gagal mengubah status arsip kantong.';
      _errorMessage = msg;
      notifyListeners();
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> createOrUpdateTransfer({
    String? existingTransferId,
    required String fromAccountId,
    required String toAccountId,
    required int amountMinor,
    required DateTime occurredAt,
    String transferType = 'transfer',
    String? description,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      if (existingTransferId == null) {
        await _repository.createTransfer(
          fromAccountId: fromAccountId,
          toAccountId: toAccountId,
          amountMinor: amountMinor,
          transferType: transferType,
          occurredAt: occurredAt,
          description: description,
        );
      } else {
        await _repository.updateTransfer(
          transferId: existingTransferId,
          fromAccountId: fromAccountId,
          toAccountId: toAccountId,
          amountMinor: amountMinor,
          transferType: transferType,
          occurredAt: occurredAt,
          description: description,
          updateDescription: true,
        );
      }
      await load();
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      notifyListeners();
      return e.message;
    } catch (_) {
      const msg = 'Gagal menyimpan transfer antar-kantong.';
      _errorMessage = msg;
      notifyListeners();
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> deleteTransfer(String transferId) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await _repository.deleteTransfer(transferId);
      await load();
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      notifyListeners();
      return e.message;
    } catch (_) {
      const msg = 'Gagal menghapus transfer.';
      _errorMessage = msg;
      notifyListeners();
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }
}
