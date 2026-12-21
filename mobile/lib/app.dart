import 'package:finance_intelligence/core/router/app_router.dart';
import 'package:finance_intelligence/core/theme/app_theme.dart';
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
