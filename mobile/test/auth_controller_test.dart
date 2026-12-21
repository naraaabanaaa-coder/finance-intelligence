import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/auth/auth_repository.dart';
import 'package:finance_intelligence/data/models/user.dart';
import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';

class _MockAuthRepository extends Mock implements AuthRepository {}

UserProfile _sampleUser() {
  return UserProfile(
    id: 'u_123',
    email: 'budi@contoh.com',
    displayName: 'Budi',
    timezone: 'Asia/Jakarta',
    currency: 'IDR',
    isActive: true,
    createdAt: DateTime.utc(2026, 12, 1),
  );
}

AuthSession _sampleSession() {
  return AuthSession(
    user: _sampleUser(),
    tokens: const TokenPair(
      accessToken: 'acc_1',
      refreshToken: 'ref_1',
      expiresIn: 1800,
    ),
  );
}

void main() {
  late _MockAuthRepository repository;
  late AuthController controller;

  setUp(() {
    repository = _MockAuthRepository();
    controller = AuthController(authRepository: repository);
  });

  test('restoreSession tanpa token mengarah ke unauthenticated', () async {
    when(() => repository.hasStoredSession()).thenAnswer((_) async => false);

    await controller.restoreSession();

    expect(controller.status, AuthStatus.unauthenticated);
    expect(controller.user, isNull);
    expect(controller.errorMessage, isNull);
  });

  test('restoreSession saat backend mati tetap menampilkan pesan ramah', () async {
    when(() => repository.hasStoredSession()).thenAnswer((_) async => true);
    when(() => repository.fetchCurrentUser()).thenThrow(
      const ApiException(
        code: 'NETWORK_ERROR',
        message: 'Tidak dapat terhubung ke server.',
      ),
    );

    await controller.restoreSession();

    expect(controller.status, AuthStatus.unauthenticated);
    expect(controller.errorMessage, 'Tidak dapat terhubung ke server.');
  });

  test('login sukses mengubah status menjadi authenticated', () async {
    when(
      () => repository.login(
        email: 'budi@contoh.com',
        password: 'sandi-panjang-123',
      ),
    ).thenAnswer((_) async => _sampleSession());

    final ok = await controller.login(
      email: 'budi@contoh.com',
      password: 'sandi-panjang-123',
    );

    expect(ok, isTrue);
    expect(controller.status, AuthStatus.authenticated);
    expect(controller.user?.greetingName, 'Budi');
    expect(controller.errorMessage, isNull);
  });

  test('login gagal menyimpan pesan error dari backend', () async {
    when(
      () => repository.login(
        email: 'budi@contoh.com',
        password: 'salah',
      ),
    ).thenThrow(
      const ApiException(
        code: 'UNAUTHORIZED',
        message: 'Email atau kata sandi tidak cocok.',
        statusCode: 401,
      ),
    );

    final ok = await controller.login(
      email: 'budi@contoh.com',
      password: 'salah',
    );

    expect(ok, isFalse);
    expect(controller.status, AuthStatus.checking);
    expect(controller.errorMessage, 'Email atau kata sandi tidak cocok.');
  });

  test('register dan logout berjalan dengan benar', () async {
    when(
      () => repository.register(
        email: 'budi@contoh.com',
        password: 'sandi-panjang-123',
        displayName: 'Budi',
      ),
    ).thenAnswer((_) async => _sampleSession());
    when(() => repository.logout()).thenAnswer((_) async {});

    final registered = await controller.register(
      email: 'budi@contoh.com',
      password: 'sandi-panjang-123',
      displayName: 'Budi',
    );
    expect(registered, isTrue);
    expect(controller.isAuthenticated, isTrue);

    await controller.logout();
    expect(controller.status, AuthStatus.unauthenticated);
    expect(controller.user, isNull);
  });
}
