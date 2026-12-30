import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:material_ui/material_ui.dart';

/// Pengelola state untuk layar daftar dan pengelolaan kantong (akun).
class PocketsController extends ChangeNotifier {
  PocketsController({required this._repository});

  final TransactionRepository _repository;

  List<AccountModel> _accounts = const [];
  bool _includeArchived = false;
  bool _isLoading = false;
  bool _isBusy = false;
  String? _errorMessage;

  List<AccountModel> get accounts => _accounts;
  bool get includeArchived => _includeArchived;
  bool get isLoading => _isLoading;
  bool get isBusy => _isBusy;
  String? get errorMessage => _errorMessage;

  List<AccountModel> get activeAccounts =>
      _accounts.where((a) => !a.isArchived).toList();

  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    try {
      _accounts = await _repository.fetchAccounts(
        includeArchived: _includeArchived,
      );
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
}
