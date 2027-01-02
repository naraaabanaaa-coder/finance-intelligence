import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/account.dart';
import 'package:finance_intelligence/data/models/category.dart';
import 'package:finance_intelligence/data/models/monthly_plan.dart';
import 'package:finance_intelligence/data/plans/monthly_plan_repository.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:material_ui/material_ui.dart';

const List<String> _monthNamesId = [
  '',
  'Januari',
  'Februari',
  'Maret',
  'April',
  'Mei',
  'Juni',
  'Juli',
  'Agustus',
  'September',
  'Oktober',
  'November',
  'Desember',
];

String formatMonthYearId(int year, int month) {
  if (month >= 1 && month <= 12) {
    return '${_monthNamesId[month]} $year';
  }
  return '$month/$year';
}

/// Pengelola state untuk perencanaan bulanan dan realisasi uang masuk/keluar.
class MonthlyPlanController extends ChangeNotifier {
  MonthlyPlanController({
    required this._planRepository,
    required this._transactionRepository,
    this._refreshNotifier,
    DateTime? initialMonth,
  }) {
    final now = initialMonth ?? DateTime.now();
    _year = now.year;
    _month = now.month;
  }

  final MonthlyPlanRepository _planRepository;
  final TransactionRepository _transactionRepository;
  final DashboardRefreshNotifier? _refreshNotifier;

  late int _year;
  late int _month;

  MonthlyPlanDetailModel? _plan;
  List<MonthlyPlanOverviewModel> _history = const [];
  List<AccountModel> _accounts = const [];
  List<CategoryModel> _categories = const [];
  bool _isLoading = false;
  bool _isBusy = false;
  bool _isParsingAI = false;
  String? _errorMessage;

  int get year => _year;
  int get month => _month;
  String get monthLabel => formatMonthYearId(_year, _month);
  MonthlyPlanDetailModel? get plan => _plan;
  List<MonthlyPlanOverviewModel> get history => _history;
  List<AccountModel> get accounts => _accounts;
  List<CategoryModel> get categories => _categories;
  bool get isLoading => _isLoading;
  bool get isBusy => _isBusy;
  bool get isParsingAI => _isParsingAI;
  String? get errorMessage => _errorMessage;

  void _notifyDashboard() {
    _refreshNotifier?.notifyTransactionSaved();
  }

  (int, int) get previousMonth {
    if (_month == 1) return (_year - 1, 12);
    return (_year, _month - 1);
  }

  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final results = await Future.wait([
        _planRepository.getPlanByMonth(year: _year, month: _month),
        _planRepository.listPlans(),
        _transactionRepository.fetchAccounts(),
        _transactionRepository.fetchCategories(),
      ]);
      _plan = results[0] as MonthlyPlanDetailModel?;
      _history = results[1] as List<MonthlyPlanOverviewModel>;
      _accounts = results[2] as List<AccountModel>;
      _categories = results[3] as List<CategoryModel>;
    } on ApiException catch (e) {
      _errorMessage = e.message;
    } catch (_) {
      _errorMessage = 'Gagal memuat rencana bulanan.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> selectMonth(int year, int month) async {
    _year = year;
    _month = month;
    await load();
  }

  Future<void> changeMonth(int deltaMonths) async {
    final shifted = DateTime(_year, _month + deltaMonths, 1);
    _year = shifted.year;
    _month = shifted.month;
    await load();
  }

  Future<String?> createPlan({String? title, String? notes}) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      _plan = await _planRepository.createPlan(
        year: _year,
        month: _month,
        title: title,
        notes: notes,
      );
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal membuat rencana bulanan.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<(int?, String?)> copyFromPreviousMonth() async {
    final current = _plan;
    if (current == null) return (null, 'Buat rencana bulan ini terlebih dahulu.');
    final (prevYear, prevMonth) = previousMonth;
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final result = await _planRepository.copyFromMonth(
        planId: current.id,
        sourceYear: prevYear,
        sourceMonth: prevMonth,
      );
      _plan = result.plan;
      return (result.copiedCount, null);
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return (null, e.message);
    } catch (_) {
      const msg = 'Gagal menyalin pos dari bulan lalu.';
      _errorMessage = msg;
      return (null, msg);
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> addOrUpdateItem({
    String? existingItemId,
    required String accountId,
    String? categoryId,
    required String type,
    required String name,
    required int plannedAmountMinor,
    String? notes,
  }) async {
    final current = _plan;
    if (current == null) return 'Budget belum dibuat.';
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      if (existingItemId == null) {
        _plan = await _planRepository.addItem(
          planId: current.id,
          accountId: accountId,
          categoryId: categoryId,
          type: type,
          name: name,
          plannedAmountMinor: plannedAmountMinor,
          notes: notes,
        );
      } else {
        _plan = await _planRepository.updateItem(
          planId: current.id,
          itemId: existingItemId,
          accountId: accountId,
          categoryId: categoryId,
          updateCategory: true,
          type: type,
          name: name,
          plannedAmountMinor: plannedAmountMinor,
          notes: notes,
          updateNotes: true,
        );
      }
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal menyimpan pos budget.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<(PlanParseAIResult?, String?)> parseBudgetWithAI(String text) async {
    final current = _plan;
    if (current == null) return (null, 'Buat budget bulan ini terlebih dahulu.');
    _isParsingAI = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final result = await _planRepository.parseBudgetWithAI(
        planId: current.id,
        text: text,
      );
      return (result, null);
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return (null, e.message);
    } catch (_) {
      const msg = 'AI sedang tidak dapat memproses teks budget. Coba tambah manual.';
      _errorMessage = msg;
      return (null, msg);
    } finally {
      _isParsingAI = false;
      notifyListeners();
    }
  }

  Future<String?> saveBudgetBatch(List<Map<String, dynamic>> items) async {
    final current = _plan;
    if (current == null) return 'Budget belum dibuat.';
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      _plan = await _planRepository.addItemsBatch(
        planId: current.id,
        items: items,
      );
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal menyimpan daftar pos budget.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> deleteItem(String itemId) async {
    final current = _plan;
    if (current == null) return 'Rencana belum dibuat.';
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      _plan = await _planRepository.deleteItem(
        planId: current.id,
        itemId: itemId,
      );
      _notifyDashboard();
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal menghapus pos rencana.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> addOrUpdateRealization({
    String? existingRealizationId,
    required int amountMinor,
    String? planItemId,
    String? accountId,
    String? type,
    DateTime? occurredOn,
    String? description,
  }) async {
    final current = _plan;
    if (current == null) return 'Rencana belum dibuat.';
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      if (existingRealizationId == null) {
        _plan = await _planRepository.addRealization(
          planId: current.id,
          amountMinor: amountMinor,
          planItemId: planItemId,
          accountId: accountId,
          type: type,
          occurredOn: occurredOn,
          description: description,
        );
      } else {
        _plan = await _planRepository.updateRealization(
          planId: current.id,
          realizationId: existingRealizationId,
          planItemId: planItemId,
          updatePlanItem: true,
          accountId: accountId,
          type: type,
          amountMinor: amountMinor,
          occurredOn: occurredOn,
          description: description,
          updateDescription: true,
        );
      }
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal menyimpan realisasi.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  Future<String?> deleteRealization(String realizationId) async {
    final current = _plan;
    if (current == null) return 'Rencana belum dibuat.';
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      _plan = await _planRepository.deleteRealization(
        planId: current.id,
        realizationId: realizationId,
      );
      return null;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return e.message;
    } catch (_) {
      const msg = 'Gagal menghapus realisasi.';
      _errorMessage = msg;
      return msg;
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }
}
