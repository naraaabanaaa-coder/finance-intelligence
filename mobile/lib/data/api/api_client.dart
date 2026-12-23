import 'dart:async';

import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/config/app_config.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/models/user.dart';
import 'package:finance_intelligence/data/storage/ai_settings_storage.dart';
import 'package:finance_intelligence/data/storage/token_storage.dart';

/// Callback dipanggil saat refresh token gagal dan sesi harus diakhiri.
typedef OnSessionExpired = void Function();

/// Klien HTTP terpusat untuk memanggil backend FastAPI.
///
/// Menangani tiga hal secara otomatis:
/// 1. Menyisipkan header `Authorization: Bearer <access_token>`.
/// 2. Saat backend membalas `401`, mencoba memperbarui token lewat
///    `POST /api/v1/auth/refresh` lalu mengulang permintaan asli **sekali**.
///    Jika beberapa permintaan mendapat `401` bersamaan, hanya **satu**
///    permintaan refresh yang dikirim.
/// 3. Menyisipkan header `X-AI-Provider` dan `X-AI-Key` kalau pengguna sudah
///    mengisi kunci API miliknya sendiri di pengaturan AI. Backend memakai
///    kunci itu untuk satu permintaan itu saja dan tidak pernah menyimpannya.
class ApiClient {
  ApiClient({
    required this._tokenStorage,
    this._aiSettingsStorage,
    String baseUrl = AppConfig.apiBaseUrl,
    Dio? dio,
    Dio? refreshDio,
    this.onSessionExpired,
  })  : dio = dio ??
            Dio(
              BaseOptions(
                baseUrl: '$baseUrl${AppConfig.apiV1Path}',
                connectTimeout: AppConfig.connectTimeout,
                receiveTimeout: AppConfig.receiveTimeout,
                headers: const {'Content-Type': 'application/json'},
              ),
            ),
        _refreshDio = refreshDio ??
            Dio(
              BaseOptions(
                baseUrl: '$baseUrl${AppConfig.apiV1Path}',
                connectTimeout: AppConfig.connectTimeout,
                receiveTimeout: AppConfig.receiveTimeout,
                headers: const {'Content-Type': 'application/json'},
              ),
            ) {
    this.dio.interceptors.add(_AuthInterceptor(this));
  }

  final TokenStorage _tokenStorage;
  final AISettingsStorage? _aiSettingsStorage;
  final Dio dio;
  final Dio _refreshDio;
  OnSessionExpired? onSessionExpired;

  Completer<bool>? _refreshCompleter;

  static const Set<String> _publicAuthPaths = {
    '/auth/login',
    '/auth/register',
    '/auth/refresh',
    '/auth/logout',
  };

  bool _isPublicAuthPath(String path) {
    return _publicAuthPaths.any((p) => path.endsWith(p));
  }

  /// Tambahkan header penyedia AI dan kunci API kalau pengguna mengisinya.
  ///
  /// Kalau pengguna belum mengisi kunci, tidak ada header yang ditambahkan
  /// dan backend memakai konfigurasi miliknya sendiri seperti biasa.
  Future<void> _tambahHeaderAi(RequestOptions options) async {
    final storage = _aiSettingsStorage;
    if (storage == null) return;

    final apiKey = await storage.getApiKey();
    if (apiKey == null || apiKey.isEmpty) return;

    final providerId = await storage.getProviderId();
    options.headers['X-AI-Key'] = apiKey;
    options.headers['X-AI-Provider'] =
        (providerId != null && providerId.isNotEmpty)
            ? providerId
            : defaultAIProviderId;
  }

  /// Segarkan token satu kali walaupun banyak permintaan gagal bersamaan.
  Future<bool> _refreshTokenSafely() async {
    if (_refreshCompleter != null) {
      return _refreshCompleter!.future;
    }

    final completer = Completer<bool>();
    _refreshCompleter = completer;

    try {
      final refreshToken = await _tokenStorage.getRefreshToken();
      if (refreshToken == null || refreshToken.isEmpty) {
        await _handleSessionExpired();
        completer.complete(false);
        return false;
      }

      final response = await _refreshDio.post<Map<String, dynamic>>(
        '/auth/refresh',
        data: {'refresh_token': refreshToken},
      );
      final data = response.data;
      if (data == null) {
        await _handleSessionExpired();
        completer.complete(false);
        return false;
      }

      final tokens = TokenPair.fromJson(data);
      await _tokenStorage.saveTokens(
        accessToken: tokens.accessToken,
        refreshToken: tokens.refreshToken,
      );
      completer.complete(true);
      return true;
    } on DioException {
      await _handleSessionExpired();
      completer.complete(false);
      return false;
    } catch (_) {
      await _handleSessionExpired();
      completer.complete(false);
      return false;
    } finally {
      _refreshCompleter = null;
    }
  }

  Future<void> _handleSessionExpired() async {
    await _tokenStorage.clearTokens();
    onSessionExpired?.call();
  }

  Future<Response<dynamic>> _retryRequest(RequestOptions original) async {
    final accessToken = await _tokenStorage.getAccessToken();
    final headers = Map<String, dynamic>.from(original.headers);
    if (accessToken != null && accessToken.isNotEmpty) {
      headers['Authorization'] = 'Bearer $accessToken';
    }
    headers['X-Auth-Retry'] = '1';

    return dio.request<dynamic>(
      original.path,
      data: original.data,
      queryParameters: original.queryParameters,
      options: Options(
        method: original.method,
        headers: headers,
        responseType: original.responseType,
        contentType: original.contentType,
      ),
    );
  }
}

class _AuthInterceptor extends Interceptor {
  _AuthInterceptor(this._client);

  final ApiClient _client;

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    if (!_client._isPublicAuthPath(options.path)) {
      final token = await _client._tokenStorage.getAccessToken();
      if (token != null && token.isNotEmpty) {
        options.headers['Authorization'] = 'Bearer $token';
      }
    }
    await _client._tambahHeaderAi(options);
    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final statusCode = err.response?.statusCode;
    final options = err.requestOptions;
    final alreadyRetried = options.headers['X-Auth-Retry'] == '1';

    if (statusCode == 401 &&
        !alreadyRetried &&
        !_client._isPublicAuthPath(options.path)) {
      final refreshed = await _client._refreshTokenSafely();
      if (refreshed) {
        try {
          final retried = await _client._retryRequest(options);
          handler.resolve(retried);
          return;
        } on DioException catch (retryError) {
          handler.next(
            retryError.copyWith(
              error: ApiException.fromDioException(retryError),
            ),
          );
          return;
        }
      }
    }

    handler.next(err.copyWith(error: ApiException.fromDioException(err)));
  }
}
