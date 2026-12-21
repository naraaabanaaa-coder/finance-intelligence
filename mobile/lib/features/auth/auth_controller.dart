import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/auth/auth_repository.dart';
import 'package:finance_intelligence/data/models/user.dart';
import 'package:flutter/foundation.dart';

/// Keadaan sesi autentikasi aplikasi.
enum AuthStatus {
  /// Sedang memeriksa apakah ada token tersimpan saat aplikasi baru dibuka.
  checking,

  /// Pengguna belum masuk.
  unauthenticated,

  /// Pengguna sudah masuk dan profil tersedia.
  authenticated,
}

/// Pengelolaan keadaan autentikasi berbasis `ChangeNotifier` (`provider`).
class AuthController extends ChangeNotifier {
  AuthController({required this._authRepository});

  final AuthRepository _authRepository;

  AuthStatus _status = AuthStatus.checking;
  UserProfile? _user;
  bool _isBusy = false;
  String? _errorMessage;

  AuthStatus get status => _status;
  UserProfile? get user => _user;
  bool get isBusy => _isBusy;
  String? get errorMessage => _errorMessage;
  bool get isAuthenticated => _status == AuthStatus.authenticated;

  void clearError() {
    if (_errorMessage != null) {
      _errorMessage = null;
      notifyListeners();
    }
  }

  /// Pulihkan sesi saat aplikasi mulai.
  ///
  /// Jika token tidak valid atau backend membalas error autentikasi, pengguna
  /// diarahkan ke layar masuk. Jika backend sedang mati, pesan error tetap
  /// disimpan supaya pengguna tahu masalahnya (bukan layar putih).
  Future<void> restoreSession() async {
    _status = AuthStatus.checking;
    _errorMessage = null;
    notifyListeners();

    final hasSession = await _authRepository.hasStoredSession();
    if (!hasSession) {
      _user = null;
      _status = AuthStatus.unauthenticated;
      notifyListeners();
      return;
    }

    try {
      _user = await _authRepository.fetchCurrentUser();
      _status = AuthStatus.authenticated;
    } on ApiException catch (error) {
      _user = null;
      _status = AuthStatus.unauthenticated;
      if (!error.isUnauthorized) {
        _errorMessage = error.message;
      }
    } catch (_) {
      _user = null;
      _status = AuthStatus.unauthenticated;
      _errorMessage =
          'Tidak dapat memeriksa sesi Anda. Mohon coba masuk kembali.';
    }
    notifyListeners();
  }

  Future<bool> login({
    required String email,
    required String password,
  }) async {
    _setBusy(true);
    try {
      final session = await _authRepository.login(
        email: email,
        password: password,
      );
      _user = session.user;
      _status = AuthStatus.authenticated;
      _errorMessage = null;
      return true;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      return false;
    } catch (_) {
      _errorMessage = 'Gagal masuk. Mohon periksa koneksi Anda lalu coba lagi.';
      return false;
    } finally {
      _setBusy(false);
    }
  }

  Future<bool> register({
    required String email,
    required String password,
    String? displayName,
  }) async {
    _setBusy(true);
    try {
      final session = await _authRepository.register(
        email: email,
        password: password,
        displayName: displayName,
      );
      _user = session.user;
      _status = AuthStatus.authenticated;
      _errorMessage = null;
      return true;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      return false;
    } catch (_) {
      _errorMessage =
          'Gagal mendaftar. Mohon periksa koneksi Anda lalu coba lagi.';
      return false;
    } finally {
      _setBusy(false);
    }
  }

  Future<void> logout() async {
    _setBusy(true);
    try {
      await _authRepository.logout();
    } finally {
      _user = null;
      _status = AuthStatus.unauthenticated;
      _errorMessage = null;
      _setBusy(false);
    }
  }

  /// Dipanggil otomatis oleh `ApiClient` saat refresh token gagal.
  void handleSessionExpired() {
    _user = null;
    _status = AuthStatus.unauthenticated;
    _errorMessage = 'Sesi Anda sudah berakhir. Mohon masuk kembali.';
    notifyListeners();
  }

  void _setBusy(bool value) {
    _isBusy = value;
    notifyListeners();
  }
}
