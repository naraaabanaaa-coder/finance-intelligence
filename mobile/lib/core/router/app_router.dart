import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:finance_intelligence/features/auth/login_screen.dart';
import 'package:finance_intelligence/features/auth/register_screen.dart';
import 'package:finance_intelligence/features/home/home_screen.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Konfigurasi navigasi `go_router` dengan redirect otomatis berbasis sesi.
GoRouter createAppRouter(AuthController authController) {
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
