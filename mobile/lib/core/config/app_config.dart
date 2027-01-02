/// Konfigurasi aplikasi Flutter.
///
/// Tidak ada kunci API atau rahasia di dalam kode aplikasi. Alamat backend
/// dapat diatur saat menjalankan atau membangun aplikasi lewat `--dart-define`:
///
/// ```bash
/// flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
/// ```
class AppConfig {
  const AppConfig._();

  /// Alamat dasar backend FastAPI.
  ///
  /// Nilai bawaan `http://10.0.2.2:8000` adalah alamat localhost komputer host
  /// dari dalam emulator Android.
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );

  /// Awalan rute API versi 1.
  static const String apiV1Path = '/api/v1';

  /// Batas waktu koneksi HTTP dalam detik (cukup longgar untuk cold start Render).
  static const Duration connectTimeout = Duration(seconds: 30);

  /// Batas waktu menerima jawaban HTTP dalam detik (cukup longgar untuk cold start Render).
  static const Duration receiveTimeout = Duration(seconds: 60);
}
