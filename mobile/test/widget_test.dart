import 'package:finance_intelligence/app.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/auth/auth_repository.dart';
import 'package:finance_intelligence/data/models/user.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:finance_intelligence/features/input/dashboard_refresh_notifier.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';

import 'support/fakes.dart';

class _MockAuthRepository extends Mock implements AuthRepository {}

FinanceIntelligenceApp _buildApp(AuthController controller) {
  return FinanceIntelligenceApp(
    authController: controller,
    transactionRepository: FakeTransactionRepository(),
    refreshNotifier: DashboardRefreshNotifier(),
    voiceRecorderFactory: FakeVoiceRecorder.new,
  );
}

void main() {
  late _MockAuthRepository repository;
  late AuthController controller;

  setUp(() {
    repository = _MockAuthRepository();
    controller = AuthController(authRepository: repository);
  });

  testWidgets('menampilkan layar masuk dan navigasi ke layar daftar', (
    tester,
  ) async {
    when(() => repository.hasStoredSession()).thenAnswer((_) async => false);
    await controller.restoreSession();

    await tester.pumpWidget(_buildApp(controller));
    await tester.pumpAndSettle();

    expect(find.text('Finance Intelligence'), findsOneWidget);
    expect(find.text('Masuk'), findsOneWidget);

    await tester.tap(find.text('Daftar'));
    await tester.pumpAndSettle();

    expect(find.text('Buat akun baru'), findsOneWidget);
  });

  testWidgets('menampilkan pesan error ramah saat backend mati', (
    tester,
  ) async {
    when(() => repository.hasStoredSession()).thenAnswer((_) async => true);
    when(() => repository.fetchCurrentUser()).thenThrow(
      const ApiException(
        code: 'NETWORK_ERROR',
        message: 'Tidak dapat terhubung ke server.',
      ),
    );
    await controller.restoreSession();

    await tester.pumpWidget(_buildApp(controller));
    await tester.pumpAndSettle();

    expect(find.text('Tidak dapat terhubung ke server.'), findsOneWidget);
    expect(find.text('Masuk'), findsOneWidget);
  });

  testWidgets('menampilkan layar beranda setelah login berhasil', (
    tester,
  ) async {
    when(
      () => repository.login(
        email: 'budi@contoh.com',
        password: 'sandi-panjang-123',
      ),
    ).thenAnswer(
      (_) async => AuthSession(
        user: UserProfile(
          id: 'u_1',
          email: 'budi@contoh.com',
          displayName: 'Budi',
          timezone: 'Asia/Jakarta',
          currency: 'IDR',
          isActive: true,
          createdAt: DateTime.utc(2026, 12, 1),
        ),
        tokens: const TokenPair(
          accessToken: 'acc',
          refreshToken: 'ref',
          expiresIn: 1800,
        ),
      ),
    );

    await controller.login(
      email: 'budi@contoh.com',
      password: 'sandi-panjang-123',
    );

    await tester.pumpWidget(_buildApp(controller));
    await tester.pumpAndSettle();

    expect(find.text('Halo, Budi'), findsOneWidget);
    expect(find.text('Kerangka aplikasi siap'), findsOneWidget);
  });
}
