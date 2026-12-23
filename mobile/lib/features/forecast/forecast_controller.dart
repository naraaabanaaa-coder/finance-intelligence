import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/forecast/forecast_repository.dart';
import 'package:finance_intelligence/data/models/forecast.dart';
import 'package:flutter/foundation.dart';

/// Pengelolaan keadaan layar prediksi arus kas (Tahap 16).
class ForecastController extends ChangeNotifier {
  ForecastController({required this._repository});

  final ForecastRepository _repository;

  CashflowForecastModel? _forecast;
  RecurringListModel? _recurring;
  List<ForecastHistoryItemModel> _history = const [];
  String _horizon = '30d';
  bool _isLoading = false;
  bool _isConfirming = false;
  String? _errorMessage;

  CashflowForecastModel? get forecast => _forecast;
  RecurringListModel? get recurring => _recurring;
  List<ForecastHistoryItemModel> get history => _history;
  String get horizon => _horizon;
  bool get isLoading => _isLoading;
  bool get isConfirming => _isConfirming;
  String? get errorMessage => _errorMessage;

  Future<void> selectHorizon(String horizon) async {
    if (_horizon == horizon) return;
    _horizon = horizon;
    await load();
  }

  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final results = await Future.wait([
        _repository.fetchCashflow(horizon: _horizon),
        _repository.fetchRecurring(),
        _repository.fetchHistory(),
      ]);
      _forecast = results[0] as CashflowForecastModel;
      _recurring = results[1] as RecurringListModel;
      _history = results[2] as List<ForecastHistoryItemModel>;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat prediksi arus kas. Mohon coba lagi.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> confirmRule(String ruleId) async {
    _isConfirming = true;
    _errorMessage = null;
    notifyListeners();

    try {
      await _repository.confirmRecurring(ruleId);
      await load();
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Gagal mengonfirmasi pola berulang.';
    } finally {
      _isConfirming = false;
      notifyListeners();
    }
  }
}
