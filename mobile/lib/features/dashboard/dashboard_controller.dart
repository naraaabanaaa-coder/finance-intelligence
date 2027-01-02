import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/dashboard.dart';
import 'package:finance_intelligence/data/models/monthly_plan.dart';
import 'package:finance_intelligence/data/models/transaction.dart';
import 'package:finance_intelligence/data/plans/monthly_plan_repository.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:flutter/foundation.dart';

/// Periode yang bisa dipilih pengguna di dashboard.
///
/// Nilainya memakai nama periode yang dipahami backend, jadi tidak ada
/// perhitungan periode di sisi aplikasi.
class DashboardPeriod {
  const DashboardPeriod(this.key, this.label);

  /// Kode periode untuk backend, contoh `bulan-ini`.
  final String key;

  /// Label yang ditampilkan ke pengguna.
  final String label;
}

const List<DashboardPeriod> dashboardPeriods = [
  DashboardPeriod('7-hari', '7 hari'),
  DashboardPeriod('minggu-ini', 'Minggu ini'),
  DashboardPeriod('bulan-ini', 'Bulan ini'),
  DashboardPeriod('bulan-lalu', 'Bulan lalu'),
  DashboardPeriod('3-bulan', '3 bulan'),
  DashboardPeriod('tahun-ini', 'Tahun ini'),
];

/// Pengelolaan keadaan layar dashboard.
///
/// Prinsip: angka **tidak pernah** dihitung di sini. Semua angka datang dari
/// backend dan hanya ditampilkan. Kalau backend tidak bisa mengirim
/// perbandingan (misalnya periode sebelumnya belum ada datanya), layar
/// menampilkan "data belum cukup" — bukan angka nol yang menyesatkan.
class DashboardController extends ChangeNotifier {
  DashboardController({
    required this._repository,
    required this._refreshNotifier,
    this._monthlyPlanRepository,
  });

  final DashboardRepository _repository;
  final DashboardRefreshNotifier _refreshNotifier;
  final MonthlyPlanRepository? _monthlyPlanRepository;

  DashboardSummaryModel? _summary;
  CategoryBreakdownModelResult? _categories;
  TrendModel? _trend;
  MonthlyPlanDetailModel? _budgetPlan;
  List<TransactionModel> _transactions = const [];

  DashboardPeriod _period = dashboardPeriods[2];
  bool _isLoading = false;
  final Set<String> _deletingIds = <String>{};
  String? _errorMessage;
  String? _infoMessage;
  String _searchQuery = '';

  // --- Getter ---
  DashboardSummaryModel? get summary => _summary;
  CategoryBreakdownModelResult? get categories => _categories;
  TrendModel? get trend => _trend;
  MonthlyPlanDetailModel? get budgetPlan => _budgetPlan;
  List<TransactionModel> get transactions => _transactions;
  DashboardPeriod get period => _period;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;
  String? get infoMessage => _infoMessage;
  String get searchQuery => _searchQuery;

  bool isDeleting(String transactionId) => _deletingIds.contains(transactionId);

  /// True kalau periode sebelumnya belum punya data untuk dibandingkan.
  bool get comparisonUnavailable =>
      _summary != null && !_summary!.comparison.available;

  /// Pesan jujur saat perbandingan tidak bisa dilakukan.
  String? get comparisonMessage {
    final comparison = _summary?.comparison;
    if (comparison == null || comparison.available) return null;
    return comparison.reason ??
        'Belum ada data pembanding untuk periode sebelumnya. '
            'Data bulan ini tetap bisa dilihat.';
  }

  void selectPeriod(DashboardPeriod period) {
    if (_period.key == period.key) return;
    _period = period;
    load();
  }

  void setSearchQuery(String query) {
    _searchQuery = query;
  }

  /// Muat semua bagian dashboard untuk periode terpilih.
  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      // Ringkasan, kategori, dan tren diambil bersamaan; kalau salah satu
      // gagal, bagian lain tetap tampil.
      final results = await Future.wait([
        _repository.fetchSummary(period: _period.key),
        _repository.fetchByCategory(period: _period.key),
        _repository.fetchTrend(period: _period.key),
      ]);

      _summary = results[0] as DashboardSummaryModel;
      _categories = results[1] as CategoryBreakdownModelResult;
      _trend = results[2] as TrendModel;
      await Future.wait([
        _loadTransactions(),
        _loadBudgetPlan(),
      ]);
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat data dashboard. Mohon coba lagi.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  /// Muat budget bulan berjalan (atau bulan lalu bila dipilih) agar realisasi
  /// tampil langsung di dashboard utama.
  Future<void> _loadBudgetPlan() async {
    final planRepo = _monthlyPlanRepository;
    if (planRepo == null) return;
    final now = DateTime.now();
    int year = now.year;
    int month = now.month;
    if (_period.key == 'bulan-lalu') {
      final prev = DateTime(now.year, now.month - 1, 1);
      year = prev.year;
      month = prev.month;
    }
    try {
      _budgetPlan = await planRepo.getPlanByMonth(year: year, month: month);
    } catch (_) {
      // Jangan gagalkan dashboard utama jika data budget gagal dimuat.
      _budgetPlan = null;
    }
  }

  /// Muat daftar transaksi sesuai pencarian dan filter periode.
  Future<void> _loadTransactions() async {
    final period = _summary?.period;
    try {
      final page = await _repository.fetchTransactions(
        from: period?.from,
        to: period?.to,
        query: _searchQuery,
      );
      _transactions = page.items;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat daftar transaksi.';
    }
  }

  /// Cari transaksi dengan kata kunci.
  Future<void> search(String query) async {
    _searchQuery = query;
    await _loadTransactions();
    notifyListeners();
  }

  /// Hapus satu transaksi lalu muat ulang dashboard agar saldo/ringkasan akurat.
  Future<bool> deleteTransaction(String transactionId) async {
    if (_deletingIds.contains(transactionId)) return false;

    _deletingIds.add(transactionId);
    _errorMessage = null;
    notifyListeners();

    try {
      await _repository.deleteTransaction(transactionId);
      _infoMessage = 'Transaksi berhasil dihapus.';
      await load();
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

  /// Muat ulang setelah transaksi baru tersimpan.
  Future<void> refreshAfterSave() async {
    _infoMessage = 'Transaksi tersimpan. Angka dashboard diperbarui.';
    await load();
  }

  @override
  void dispose() {
    _refreshNotifier.removeListener(_onRefresh);
    super.dispose();
  }

  void listenForSaves() {
    _refreshNotifier.addListener(_onRefresh);
  }

  void _onRefresh() {
    load();
  }
}
