import 'dart:async';

import 'package:finance_intelligence/app.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/auth/auth_repository.dart';
import 'package:finance_intelligence/data/storage/token_storage.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();

  final tokenStorage = SecureTokenStorage();
  final apiClient = ApiClient(tokenStorage: tokenStorage);
  final authRepository = AuthRepository(
    apiClient: apiClient,
    tokenStorage: tokenStorage,
  );
  final authController = AuthController(authRepository: authRepository);
  apiClient.onSessionExpired = authController.handleSessionExpired;

  final transactionRepository = TransactionRepository(apiClient: apiClient);
  final refreshNotifier = DashboardRefreshNotifier();

  unawaited(authController.restoreSession());

  runApp(
    FinanceIntelligenceApp(
      authController: authController,
      transactionRepository: transactionRepository,
      refreshNotifier: refreshNotifier,
      voiceRecorderFactory: DeviceVoiceRecorder.new,
    ),
  );
}
