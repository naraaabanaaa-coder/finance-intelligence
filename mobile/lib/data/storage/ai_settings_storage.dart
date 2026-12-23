import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Penyedia AI yang bisa dipilih pengguna di pengaturan aplikasi.
///
/// Setiap penyedia punya nama tampilan, model bawaan, dan petunjuk di mana
/// pengguna bisa mendapatkan kuncinya.
class AIProviderOption {
  const AIProviderOption({
    required this.id,
    required this.label,
    required this.defaultModel,
    required this.keyUrl,
    required this.keyHint,
  });

  /// Id penyedia. Nilainya dikirim ke backend sebagai header `X-AI-Provider`.
  final String id;

  /// Nama yang tampil di layar.
  final String label;

  /// Model yang dipakai kalau pengguna tidak memilih model lain.
  final String defaultModel;

  /// Halaman tempat pengguna bisa membuat kunci API.
  final String keyUrl;

  /// Petunjuk bentuk kunci, supaya pengguna tidak salah tempel.
  final String keyHint;
}

/// Daftar penyedia AI yang tersedia.
///
/// Backend punya daftar yang sama di `app/ai/registry.py`. Daftar di sini
/// dipakai supaya layar pengaturan bisa langsung menampilkan pilihan
/// walaupun backend sedang tidak bisa dihubungi.
const List<AIProviderOption> aiProviderOptions = [
  AIProviderOption(
    id: 'gemini',
    label: 'Google Gemini',
    defaultModel: 'gemini-3.5-flash-lite',
    keyUrl: 'https://aistudio.google.com/apikey',
    keyHint: 'Salin kunci dari Google AI Studio.',
  ),
  AIProviderOption(
    id: 'claude',
    label: 'Claude (Anthropic)',
    defaultModel: 'claude-sonnet-4-5',
    keyUrl: 'https://console.anthropic.com/settings/keys',
    keyHint: 'Salin kunci dari halaman Anthropic Console.',
  ),
  AIProviderOption(
    id: 'openai',
    label: 'ChatGPT (OpenAI)',
    defaultModel: 'gpt-4o-mini',
    keyUrl: 'https://platform.openai.com/api-keys',
    keyHint: 'Salin kunci dari dashboard API OpenAI.',
  ),
];

/// Id penyedia yang dipakai kalau belum ada pilihan tersimpan.
const String defaultAIProviderId = 'gemini';

/// Temukan penyedia berdasarkan id-nya.
///
/// Kalau id-nya tidak dikenal, pilihan Gemini dikembalikan supaya aplikasi
/// tidak pernah gagal total hanya karena satu nilai yang salah simpan.
AIProviderOption aiProviderById(String? id) {
  final normalized = id?.trim().toLowerCase() ?? '';
  for (final option in aiProviderOptions) {
    if (option.id == normalized) return option;
  }
  return aiProviderOptions.first;
}

/// Kontrak penyimpanan pengaturan AI.
///
/// Dipisah sebagai antarmuka supaya mudah diganti dengan penyimpanan palsu
/// di dalam pengujian otomatis.
abstract class AISettingsStorage {
  Future<void> saveProvider(String providerId);

  Future<void> saveApiKey(String apiKey);

  Future<String?> getProviderId();

  Future<String?> getApiKey();

  Future<void> clear();
}

/// Penyimpanan pengaturan AI memakai `flutter_secure_storage` (Keystore Android).
///
/// Kunci API tidak pernah ditulis ke SharedPreferences biasa atau file teks,
/// dan tidak pernah dikirim ke backend sampai ada permintaan yang memang
/// membutuhkan AI.
class SecureAISettingsStorage implements AISettingsStorage {
  SecureAISettingsStorage({FlutterSecureStorage? storage})
      : _storage = storage ?? const FlutterSecureStorage();

  static const String _providerKey = 'fi_ai_provider';
  static const String _apiKeyKey = 'fi_ai_api_key';

  final FlutterSecureStorage _storage;

  @override
  Future<void> saveProvider(String providerId) =>
      _storage.write(key: _providerKey, value: providerId);

  @override
  Future<void> saveApiKey(String apiKey) =>
      _storage.write(key: _apiKeyKey, value: apiKey);

  @override
  Future<String?> getProviderId() => _storage.read(key: _providerKey);

  @override
  Future<String?> getApiKey() => _storage.read(key: _apiKeyKey);

  @override
  Future<void> clear() async {
    await _storage.delete(key: _providerKey);
    await _storage.delete(key: _apiKeyKey);
  }
}
