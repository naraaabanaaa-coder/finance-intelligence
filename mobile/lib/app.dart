import 'package:finance_intelligence/core/router/app_router.dart';
import 'package:finance_intelligence/core/theme/app_theme.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Widget akar aplikasi Finance Intelligence AI.
class FinanceIntelligenceApp extends StatefulWidget {
  const FinanceIntelligenceApp({
    required this.authController,
    super.key,
  });

  final AuthController authController;

  @override
  State<FinanceIntelligenceApp> createState() => _FinanceIntelligenceAppState();
}

class _FinanceIntelligenceAppState extends State<FinanceIntelligenceApp> {
  late final GoRouter _router;

  @override
  void initState() {
    super.initState();
    _router = createAppRouter(widget.authController);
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
