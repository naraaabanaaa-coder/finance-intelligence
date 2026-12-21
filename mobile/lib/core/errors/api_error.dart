import 'package:dio/dio.dart';

/// Bentuk error seragam dari backend maupun jaringan.
///
/// Mengikuti format JSON backend:
/// ```json
/// {
///   "error": {
///     "code": "VALIDATION_ERROR",
///     "message": "Pesan bahasa Indonesia.",
///     "fields": {"email": "nilai tidak sesuai"},
///     "request_id": "req_8f3a91"
///   }
/// }
/// ```
class ApiException implements Exception {
  const ApiException({
    required this.code,
    required this.message,
    this.statusCode,
    this.fields,
    this.requestId,
  });

  final String code;
  final String message;
  final int? statusCode;
  final Map<String, dynamic>? fields;
  final String? requestId;

  bool get isUnauthorized => statusCode == 401 || code == 'UNAUTHORIZED';
  bool get isNetworkError => code == 'NETWORK_ERROR';
  bool get isAiUnavailable => statusCode == 503 || code == 'AI_UNAVAILABLE';
  bool get isRateLimited => statusCode == 429 || code == 'RATE_LIMITED';

  factory ApiException.fromDioException(DioException error) {
    final response = error.response;
    final data = response?.data;

    if (data is Map<String, dynamic>) {
      final errObj = data['error'];
      if (errObj is Map<String, dynamic>) {
        final message = errObj['message']?.toString().trim();
        final fields = errObj['fields'];
        return ApiException(
          code: errObj['code']?.toString() ?? 'INTERNAL_ERROR',
          message: (message != null && message.isNotEmpty)
              ? message
              : 'Permintaan tidak bisa diproses. Mohon coba lagi.',
          statusCode: response?.statusCode,
          fields: fields is Map<String, dynamic> ? fields : null,
          requestId: errObj['request_id']?.toString(),
        );
      }
    }

    switch (error.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.transformTimeout:
        return const ApiException(
          code: 'NETWORK_ERROR',
          message:
              'Koneksi ke server terlalu lama. Periksa jaringan atau pastikan server berjalan.',
        );
      case DioExceptionType.connectionError:
        return const ApiException(
          code: 'NETWORK_ERROR',
          message:
              'Tidak dapat terhubung ke server. Pastikan backend sedang berjalan dan perangkat terhubung.',
        );
      case DioExceptionType.cancel:
        return const ApiException(
          code: 'CANCELLED',
          message: 'Permintaan dibatalkan.',
        );
      case DioExceptionType.badResponse:
        return ApiException(
          code: 'INTERNAL_ERROR',
          message: 'Server memberikan jawaban yang tidak terduga.',
          statusCode: response?.statusCode,
        );
      case DioExceptionType.badCertificate:
        return const ApiException(
          code: 'NETWORK_ERROR',
          message: 'Sertifikat keamanan server tidak valid.',
        );
      case DioExceptionType.unknown:
        return const ApiException(
          code: 'NETWORK_ERROR',
          message:
              'Gagal terhubung ke server. Mohon periksa koneksi Anda lalu coba lagi.',
        );
    }
  }

  @override
  String toString() => message;
}
