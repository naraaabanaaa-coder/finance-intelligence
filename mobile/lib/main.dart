import 'dart:async';

import 'package:finance_intelligence/app.dart';
import 'package:finance_intelligence/data/account/account_data_repository.dart';
import 'package:finance_intelligence/data/analysis/analysis_repository.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/auth/auth_repository.dart';
import 'package:finance_intelligence/data/forecast/forecast_repository.dart';
import 'package:finance_intelligence/data/plans/monthly_plan_repository.dart';
import 'package:finance_intelligence/data/storage/ai_settings_storage.dart';
import 'package:finance_intelligence/data/storage/token_storage.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();

  final tokenStorage = SecureTokenStorage();
  final aiSettingsStorage = SecureAISettingsStorage();
  final apiClient = ApiClient(
    tokenStorage: tokenStorage,
    aiSettingsStorage: aiSettingsStorage,
  );
  final authRepository = AuthRepository(
    apiClient: apiClient,
    tokenStorage: tokenStorage,
  );
  final authController = AuthController(authRepository: authRepository);
  apiClient.onSessionExpired = authController.handleSessionExpired;

  final transactionRepository = TransactionRepository(apiClient: apiClient);
  final dashboardRepository = DashboardRepository(apiClient: apiClient);
  final analysisRepository = AnalysisRepository(apiClient: apiClient);
  final forecastRepository = ForecastRepository(apiClient: apiClient);
  final accountDataRepository = AccountDataRepository(apiClient: apiClient);
  final monthlyPlanRepository = MonthlyPlanRepository(apiClient: apiClient);
  final refreshNotifier = DashboardRefreshNotifier();

  unawaited(authController.restoreSession());

  runApp(
    FinanceIntelligenceApp(
      authController: authController,
      transactionRepository: transactionRepository,
      refreshNotifier: refreshNotifier,
      voiceRecorderFactory: DeviceVoiceRecorder.new,
      aiSettingsStorage: aiSettingsStorage,
      dashboardRepository: dashboardRepository,
      analysisRepository: analysisRepository,
      forecastRepository: forecastRepository,
      accountDataRepository: accountDataRepository,
      monthlyPlanRepository: monthlyPlanRepository,
    ),
  );
}
