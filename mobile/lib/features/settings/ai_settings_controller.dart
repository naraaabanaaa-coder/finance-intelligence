import 'package:finance_intelligence/data/storage/ai_settings_storage.dart';
import 'package:flutter/foundation.dart';

/// Pengelolaan keadaan layar pengaturan AI.
///
/// Layar ini membiarkan pengguna memilih penyedia AI yang mau dipakai, lalu
/// memasukkan kunci API miliknya sendiri. Kunci disimpan di perangkat
/// (Keystore Android) dan dikirim ke backend hanya saat ada permintaan yang
/// memang membutuhkan AI.
class AISettingsController extends ChangeNotifier {
  AISettingsController({required this._storage});

  final AISettingsStorage _storage;

  final List<AIProviderOption> _providers = aiProviderOptions;
  String _selectedProviderId = defaultAIProviderId;
  String _apiKey = '';
  bool _isLoading = true;
  bool _isSaving = false;
  bool _hasSavedKey = false;
  String? _message;
  String? _errorMessage;

  List<AIProviderOption> get providers => _providers;
  String get selectedProviderId => _selectedProviderId;
  AIProviderOption get selectedProvider => aiProviderById(_selectedProviderId);
  String get apiKey => _apiKey;
  bool get isLoading => _isLoading;
  bool get isSaving => _isSaving;

  /// True kalau sudah ada kunci tersimpan di perangkat.
  ///
  /// Nilainya yang ditampilkan, bukan kunci aslinya — kunci asli tidak pernah
  /// ditampilkan lagi setelah disimpan.
  bool get hasSavedKey => _hasSavedKey;

  String? get message => _message;
  String? get errorMessage => _errorMessage;

  /// Muat pilihan penyedia dan kunci tersimpan.
  Future<void> load() async {
    _isLoading = true;
    notifyListeners();

    try {
      final providerId = await _storage.getProviderId();
      final apiKey = await _storage.getApiKey();

      _selectedProviderId = aiProviderById(providerId).id;
      _apiKey = apiKey ?? '';
      _hasSavedKey = apiKey != null && apiKey.isNotEmpty;
    } catch (_) {
      _errorMessage = 'Tidak dapat memuat pengaturan AI. Mohon coba lagi.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  /// Pilih penyedia AI yang akan dipakai.
  ///
  /// Penyedia bisa diganti kapan saja. Kalau sudah ada kunci tersimpan,
  /// kunci itu **tidak** ikut dibawa ke penyedia lain — tiap penyedia punya
  /// kuncinya sendiri.
  void selectProvider(String providerId) {
    if (_selectedProviderId == providerId) return;
    _selectedProviderId = providerId;
    _apiKey = '';
    _hasSavedKey = false;
    _message = null;
    _errorMessage = null;
    notifyListeners();
  }

  /// Isi kunci API di kolom teks (belum disimpan).
  void updateApiKey(String value) {
    _apiKey = value;
    notifyListeners();
  }

  /// Simpan penyedia dan kunci yang dipilih.
  Future<void> save() async {
    final key = _apiKey.trim();
    if (key.isEmpty) {
      _errorMessage = 'Kunci API belum diisi.';
      notifyListeners();
      return;
    }

    _isSaving = true;
    _errorMessage = null;
    _message = null;
    notifyListeners();

    try {
      await _storage.saveProvider(_selectedProviderId);
      await _storage.saveApiKey(key);
      _hasSavedKey = true;
      _message = 'Kunci API untuk ${selectedProvider.label} tersimpan di perangkat.';
    } catch (_) {
      _errorMessage = 'Kunci API gagal disimpan. Mohon coba lagi.';
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }

  /// Hapus kunci dan pilihan penyedia dari perangkat.
  Future<void> clear() async {
    _isSaving = true;
    _errorMessage = null;
    _message = null;
    notifyListeners();

    try {
      await _storage.clear();
      _apiKey = '';
      _hasSavedKey = false;
      _selectedProviderId = defaultAIProviderId;
      _message = 'Pengaturan AI dikosongkan.';
    } catch (_) {
      _errorMessage = 'Pengaturan AI gagal dikosongkan. Mohon coba lagi.';
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }
}
