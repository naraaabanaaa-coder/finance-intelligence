import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:finance_intelligence/core/errors/api_error.dart';
import 'package:finance_intelligence/data/api/api_client.dart';
import 'package:finance_intelligence/data/storage/token_storage.dart';
import 'package:flutter_test/flutter_test.dart';

class _InMemoryTokenStorage implements TokenStorage {
  String? accessToken;
  String? refreshToken;
  int clearCalls = 0;

  @override
  Future<void> clearTokens() async {
    clearCalls += 1;
    accessToken = null;
    refreshToken = null;
  }

  @override
  Future<String?> getAccessToken() async => accessToken;

  @override
  Future<String?> getRefreshToken() async => refreshToken;

  @override
  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    this.accessToken = accessToken;
    this.refreshToken = refreshToken;
  }
}

typedef _AdapterHandler = Future<ResponseBody> Function(RequestOptions options);

class _FakeAdapter implements HttpClientAdapter {
  _FakeAdapter(this.handler);

  final _AdapterHandler handler;

  @override
  void close({bool force = false}) {}

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) {
    return handler(options);
  }
}

ResponseBody _jsonResponse(Map<String, dynamic> body, int statusCode) {
  return ResponseBody.fromString(
    jsonEncode(body),
    statusCode,
    headers: const {
      Headers.contentTypeHeader: [Headers.jsonContentType],
    },
  );
}

void main() {
  test('menyegarkan token otomatis saat 401 dan mengulang permintaan', () async {
    final storage = _InMemoryTokenStorage()
      ..accessToken = 'token-lama'
      ..refreshToken = 'refresh-lama';

    final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1'));
    final refreshDio = Dio(BaseOptions(baseUrl: 'http://test/api/v1'));

    var meCalls = 0;
    var refreshCalls = 0;

    dio.httpClientAdapter = _FakeAdapter((options) async {
      meCalls += 1;
      final authHeader = options.headers['Authorization'];
      if (authHeader == 'Bearer token-lama') {
        return _jsonResponse(
          {
            'error': {
              'code': 'UNAUTHORIZED',
              'message': 'Sesi Anda sudah berakhir.',
              'request_id': 'req_1',
            },
          },
          401,
        );
      }
      expect(authHeader, 'Bearer token-baru');
      return _jsonResponse({'ok': true}, 200);
    });

    refreshDio.httpClientAdapter = _FakeAdapter((options) async {
      refreshCalls += 1;
      expect(options.path, '/auth/refresh');
      return _jsonResponse(
        {
          'access_token': 'token-baru',
          'refresh_token': 'refresh-baru',
          'expires_in': 1800,
        },
        200,
      );
    });

    final client = ApiClient(
      tokenStorage: storage,
      dio: dio,
      refreshDio: refreshDio,
    );

    final response = await client.dio.get<Map<String, dynamic>>('/auth/me');
    expect(response.statusCode, 200);
    expect(response.data?['ok'], isTrue);
    expect(meCalls, 2);
    expect(refreshCalls, 1);
    expect(storage.accessToken, 'token-baru');
    expect(storage.refreshToken, 'refresh-baru');
  });

  test('membersihkan token dan memanggil callback saat refresh gagal', () async {
    final storage = _InMemoryTokenStorage()
      ..accessToken = 'token-lama'
      ..refreshToken = 'refresh-rusak';

    final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1'));
    final refreshDio = Dio(BaseOptions(baseUrl: 'http://test/api/v1'));

    dio.httpClientAdapter = _FakeAdapter(
      (_) async => _jsonResponse(
        {
          'error': {
            'code': 'UNAUTHORIZED',
            'message': 'Token tidak sah.',
            'request_id': 'req_2',
          },
        },
        401,
      ),
    );
    refreshDio.httpClientAdapter = _FakeAdapter(
      (_) async => _jsonResponse(
        {
          'error': {
            'code': 'UNAUTHORIZED',
            'message': 'Refresh token dicabut.',
            'request_id': 'req_3',
          },
        },
        401,
      ),
    );

    var expiredCalled = false;
    final client = ApiClient(
      tokenStorage: storage,
      dio: dio,
      refreshDio: refreshDio,
      onSessionExpired: () => expiredCalled = true,
    );

    await expectLater(
      client.dio.get<Map<String, dynamic>>('/auth/me'),
      throwsA(isA<DioException>()),
    );
    expect(expiredCalled, isTrue);
    expect(storage.clearCalls, 1);
    expect(storage.accessToken, isNull);
    expect(storage.refreshToken, isNull);
  });

  test('error koneksi backend mati diubah menjadi pesan ramah Indonesia', () {
    final err = DioException(
      requestOptions: RequestOptions(path: '/auth/login'),
      type: DioExceptionType.connectionError,
    );

    final mapped = ApiException.fromDioException(err);
    expect(mapped.isNetworkError, isTrue);
    expect(mapped.message, contains('Tidak dapat terhubung ke server'));
  });
}
