import 'package:finance_intelligence/core/router/app_router.dart';
import 'package:finance_intelligence/core/theme/app_theme.dart';
import 'package:finance_intelligence/data/account/account_data_repository.dart';
import 'package:finance_intelligence/data/analysis/analysis_repository.dart';
import 'package:finance_intelligence/data/forecast/forecast_repository.dart';
import 'package:finance_intelligence/data/plans/monthly_plan_repository.dart';
import 'package:finance_intelligence/data/storage/ai_settings_storage.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Widget akar aplikasi Finance Intelligence AI.
class FinanceIntelligenceApp extends StatefulWidget {
  const FinanceIntelligenceApp({
    required this.authController,
    required this.transactionRepository,
    required this.refreshNotifier,
    required this.voiceRecorderFactory,
    this.aiSettingsStorage,
    this.dashboardRepository,
    this.analysisRepository,
    this.forecastRepository,
    this.accountDataRepository,
    this.monthlyPlanRepository,
    super.key,
  });

  final AuthController authController;

  /// Repositori transaksi dipakai layar input (Tahap 13).
  final TransactionRepository transactionRepository;

  /// Sinyal penyegaran beranda setelah transaksi tersimpan.
  final DashboardRefreshNotifier refreshNotifier;

  /// Pabrik perekam suara. Dibuat per layar supaya perekam bisa dibuang
  /// bersama layarnya.
  final VoiceRecorder Function() voiceRecorderFactory;

  /// Penyimpanan pengaturan AI (penyedia + kunci API milik pengguna).
  final AISettingsStorage? aiSettingsStorage;

  /// Repositori opsional untuk layar Tahap 14–17.
  final DashboardRepository? dashboardRepository;
  final AnalysisRepository? analysisRepository;
  final ForecastRepository? forecastRepository;
  final AccountDataRepository? accountDataRepository;
  final MonthlyPlanRepository? monthlyPlanRepository;

  @override
  State<FinanceIntelligenceApp> createState() => _FinanceIntelligenceAppState();
}

class _FinanceIntelligenceAppState extends State<FinanceIntelligenceApp> {
  late final GoRouter _router;

  @override
  void initState() {
    super.initState();
    _router = createAppRouter(
      widget.authController,
      transactionRepository: widget.transactionRepository,
      refreshNotifier: widget.refreshNotifier,
      voiceRecorderFactory: widget.voiceRecorderFactory,
      aiSettingsStorage: widget.aiSettingsStorage,
      dashboardRepository: widget.dashboardRepository,
      analysisRepository: widget.analysisRepository,
      forecastRepository: widget.forecastRepository,
      accountDataRepository: widget.accountDataRepository,
      monthlyPlanRepository: widget.monthlyPlanRepository,
    );
  }

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<AuthController>.value(
      value: widget.authController,
      child: MaterialApp.router(
        title: 'Finance Intelligence',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light(),
        routerConfig: _router,
      ),
    );
  }
}
