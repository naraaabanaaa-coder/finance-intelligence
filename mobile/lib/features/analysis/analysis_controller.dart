import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/analysis/analysis_repository.dart';
import 'package:finance_intelligence/data/models/analysis.dart';
import 'package:flutter/foundation.dart';

/// Pengelolaan keadaan layar analisis pengeluaran (Tahap 15).
class AnalysisController extends ChangeNotifier {
  AnalysisController({required this._repository});

  final AnalysisRepository _repository;

  SpendingAnalysisModel? _spending;
  AnomaliesModel? _anomalies;
  SavingsModel? _savings;
  String _period = '3-bulan';
  bool _isLoading = false;
  String? _errorMessage;

  SpendingAnalysisModel? get spending => _spending;
  AnomaliesModel? get anomalies => _anomalies;
  SavingsModel? get savings => _savings;
  String get period => _period;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;

  Future<void> selectPeriod(String period) async {
    if (_period == period) return;
    _period = period;
    await load();
  }

  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final results = await Future.wait([
        _repository.fetchSpending(period: _period),
        _repository.fetchAnomalies(period: _period),
        _repository.fetchSavings(period: _period),
      ]);
      _spending = results[0] as SpendingAnalysisModel;
      _anomalies = results[1] as AnomaliesModel;
      _savings = results[2] as SavingsModel;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat analisis pengeluaran. Mohon coba lagi.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }
}
