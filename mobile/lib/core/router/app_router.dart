import 'package:finance_intelligence/data/account/account_data_repository.dart';
import 'package:finance_intelligence/data/analysis/analysis_repository.dart';
import 'package:finance_intelligence/data/forecast/forecast_repository.dart';
import 'package:finance_intelligence/data/plans/monthly_plan_repository.dart';
import 'package:finance_intelligence/data/transactions/dashboard_repository.dart';
import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/data/storage/ai_settings_storage.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:finance_intelligence/features/analysis/analysis_controller.dart';
import 'package:finance_intelligence/features/analysis/analysis_screen.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:finance_intelligence/features/auth/login_screen.dart';
import 'package:finance_intelligence/features/auth/register_screen.dart';
import 'package:finance_intelligence/features/dashboard/dashboard_controller.dart';
import 'package:finance_intelligence/features/dashboard/dashboard_screen.dart';
import 'package:finance_intelligence/features/forecast/forecast_controller.dart';
import 'package:finance_intelligence/features/forecast/forecast_screen.dart';
import 'package:finance_intelligence/features/home/home_screen.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:finance_intelligence/features/input/transaction_input_controller.dart';
import 'package:finance_intelligence/features/input/transaction_input_screen.dart';
import 'package:finance_intelligence/features/plans/monthly_plan_controller.dart';
import 'package:finance_intelligence/features/plans/monthly_plan_screen.dart';
import 'package:finance_intelligence/features/pockets/pockets_controller.dart';
import 'package:finance_intelligence/features/pockets/pockets_screen.dart';
import 'package:finance_intelligence/features/privacy/privacy_screen.dart';
import 'package:finance_intelligence/features/settings/ai_settings_controller.dart';
import 'package:finance_intelligence/features/settings/ai_settings_screen.dart';
import 'package:finance_intelligence/features/transactions/transaction_list_controller.dart';
import 'package:finance_intelligence/features/transactions/transaction_list_screen.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Konfigurasi navigasi `go_router` dengan redirect otomatis berbasis sesi.
GoRouter createAppRouter(
  AuthController authController, {
  required TransactionRepository transactionRepository,
  required DashboardRefreshNotifier refreshNotifier,
  required VoiceRecorder Function() voiceRecorderFactory,
  AISettingsStorage? aiSettingsStorage,
  DashboardRepository? dashboardRepository,
  AnalysisRepository? analysisRepository,
  ForecastRepository? forecastRepository,
  AccountDataRepository? accountDataRepository,
  MonthlyPlanRepository? monthlyPlanRepository,
}) {
  return GoRouter(
    initialLocation: '/splash',
    refreshListenable: authController,
    redirect: (context, state) {
      final location = state.matchedLocation;
      final status = authController.status;

      if (status == AuthStatus.checking) {
        return location == '/splash' ? null : '/splash';
      }

      final onAuthPage = location == '/login' || location == '/register';

      if (status == AuthStatus.unauthenticated) {
        return onAuthPage ? null : '/login';
      }

      if (status == AuthStatus.authenticated &&
          (onAuthPage || location == '/splash')) {
        return '/home';
      }

      return null;
    },
    routes: [
      GoRoute(
        path: '/splash',
        builder: (context, state) => const _SplashScreen(),
      ),
      GoRoute(
        path: '/login',
        builder: (context, state) => const LoginScreen(),
      ),
      GoRoute(
        path: '/register',
        builder: (context, state) => const RegisterScreen(),
      ),
      GoRoute(
        path: '/home',
        builder: (context, state) => const HomeScreen(),
      ),
      GoRoute(
        path: '/input',
        builder: (context, state) => ChangeNotifierProvider<TransactionInputController>(
          create: (_) => TransactionInputController(
            repository: transactionRepository,
            voiceRecorder: voiceRecorderFactory(),
            refreshNotifier: refreshNotifier,
          ),
          child: const TransactionInputScreen(),
        ),
      ),
      if (dashboardRepository != null) ...[
        GoRoute(
          path: '/dashboard',
          builder: (context, state) => ChangeNotifierProvider<DashboardController>(
            create: (_) => DashboardController(
              repository: dashboardRepository,
              refreshNotifier: refreshNotifier,
              monthlyPlanRepository: monthlyPlanRepository,
            ),
            child: const DashboardScreen(),
          ),
        ),
        GoRoute(
          path: '/transactions',
          builder: (context, state) =>
              ChangeNotifierProvider<TransactionListController>(
            create: (_) => TransactionListController(
              repository: dashboardRepository,
              refreshNotifier: refreshNotifier,
              transactionRepository: transactionRepository,
            ),
            child: const TransactionListScreen(),
          ),
        ),
      ],
      if (analysisRepository != null)
        GoRoute(
          path: '/analysis',
          builder: (context, state) => ChangeNotifierProvider<AnalysisController>(
            create: (_) => AnalysisController(repository: analysisRepository),
            child: const AnalysisScreen(),
          ),
        ),
      if (forecastRepository != null)
        GoRoute(
          path: '/forecast',
          builder: (context, state) => ChangeNotifierProvider<ForecastController>(
            create: (_) => ForecastController(repository: forecastRepository),
            child: const ForecastScreen(),
          ),
        ),
      GoRoute(
        path: '/pockets',
        builder: (context, state) => ChangeNotifierProvider<PocketsController>(
          create: (_) => PocketsController(
            repository: transactionRepository,
            refreshNotifier: refreshNotifier,
          ),
          child: const PocketsScreen(),
        ),
      ),
      if (monthlyPlanRepository != null)
        GoRoute(
          path: '/plans',
          builder: (context, state) =>
              ChangeNotifierProvider<MonthlyPlanController>(
            create: (_) => MonthlyPlanController(
              planRepository: monthlyPlanRepository,
              transactionRepository: transactionRepository,
              refreshNotifier: refreshNotifier,
            ),
            child: const MonthlyPlanScreen(),
          ),
        ),
      GoRoute(
        path: '/privacy',
        builder: (context, state) => const PrivacyScreen(),
      ),
      if (aiSettingsStorage != null)
        GoRoute(
          path: '/settings/ai',
          builder: (context, state) =>
              ChangeNotifierProvider<AISettingsController>(
            create: (_) => AISettingsController(storage: aiSettingsStorage),
            child: const AISettingsScreen(),
          ),
        ),
    ],
  );
}

class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.account_balance_wallet_outlined,
              size: 56,
              color: colorScheme.primary,
            ),
            const SizedBox(height: 16),
            const CircularProgressIndicator(),
            const SizedBox(height: 12),
            Text(
              'Memeriksa sesi...',
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                    color: colorScheme.onSurfaceVariant,
                  ),
            ),
          ],
        ),
      ),
    );
  }
}
