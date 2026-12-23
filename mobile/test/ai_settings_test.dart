import 'package:finance_intelligence/data/storage/ai_settings_storage.dart';
import 'package:finance_intelligence/features/settings/ai_settings_controller.dart';
import 'package:finance_intelligence/features/settings/ai_settings_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Penyimpanan palsu untuk pengaturan AI.
class _InMemoryAISettingsStorage implements AISettingsStorage {
  String? providerId;
  String? apiKey;
  int clearCalls = 0;

  @override
  Future<void> clear() async {
    clearCalls += 1;
    providerId = null;
    apiKey = null;
  }

  @override
  Future<String?> getApiKey() async => apiKey;

  @override
  Future<String?> getProviderId() async => providerId;

  @override
  Future<void> saveApiKey(String value) async {
    apiKey = value;
  }

  @override
  Future<void> saveProvider(String value) async {
    providerId = value;
  }
}

void main() {
  late _InMemoryAISettingsStorage storage;
  late AISettingsController controller;

  setUp(() {
    storage = _InMemoryAISettingsStorage();
    controller = AISettingsController(storage: storage);
  });

  test('Daftar penyedia memuat Gemini, Claude, dan ChatGPT', () {
    final ids = aiProviderOptions.map((option) => option.id).toList();
    expect(ids, ['gemini', 'claude', 'openai']);
  });

  test('Penyedia tak dikenal jatuh ke pilihan pertama', () {
    expect(aiProviderById('entah').id, 'gemini');
    expect(aiProviderById(null).id, 'gemini');
    expect(aiProviderById('claude').id, 'claude');
  });

  test('Kontroler memuat penyedia dan kunci tersimpan', () async {
    storage.providerId = 'claude';
    storage.apiKey = 'kunci-tersimpan';

    await controller.load();

    expect(controller.selectedProviderId, 'claude');
    expect(controller.hasSavedKey, isTrue);
    expect(controller.isLoading, isFalse);
  });

  test('Mengganti penyedia menghapus kunci yang tersimpan', () async {
    storage.providerId = 'gemini';
    storage.apiKey = 'kunci-tersimpan';
    await controller.load();

    controller.selectProvider('openai');

    expect(controller.selectedProviderId, 'openai');
    expect(controller.hasSavedKey, isFalse);
    expect(controller.apiKey, isEmpty);
  });

  test('Menyimpan menyimpan penyedia dan kunci ke perangkat', () async {
    controller.selectProvider('claude');
    controller.updateApiKey('kunci-baru');
    await controller.save();

    expect(storage.providerId, 'claude');
    expect(storage.apiKey, 'kunci-baru');
    expect(controller.hasSavedKey, isTrue);
    expect(controller.message, contains('tersimpan'));
  });

  test('Menyimpan tanpa kunci ditolak dengan pesan jelas', () async {
    controller.selectProvider('gemini');
    await controller.save();

    expect(storage.apiKey, isNull);
    expect(controller.errorMessage, isNotNull);
  });

  test('Menghapus mengosongkan pengaturan di perangkat', () async {
    storage.providerId = 'gemini';
    storage.apiKey = 'kunci-tersimpan';
    await controller.load();

    await controller.clear();

    expect(storage.clearCalls, 1);
    expect(storage.apiKey, isNull);
    expect(controller.hasSavedKey, isFalse);
  });

  testWidgets('Layar menampilkan pilihan penyedia sebelum kolom kunci', (
    tester,
  ) async {
    await tester.pumpWidget(
      ChangeNotifierProvider<AISettingsController>.value(
        value: controller,
        child: const MaterialApp(home: AISettingsScreen()),
      ),
    );
    await tester.pumpAndSettle();

    // Ketiga penyedia tampil sebagai pilihan.
    expect(find.text('Google Gemini'), findsOneWidget);
    expect(find.text('Claude (Anthropic)'), findsOneWidget);
    expect(find.text('ChatGPT (OpenAI)'), findsOneWidget);

    // Kolom kunci API juga ada.
    expect(find.byType(TextField), findsOneWidget);
  });

  testWidgets('Memilih penyedia mengubah judul kolom kunci', (tester) async {
    await tester.pumpWidget(
      ChangeNotifierProvider<AISettingsController>.value(
        value: controller,
        child: const MaterialApp(home: AISettingsScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Kunci API Google Gemini'), findsOneWidget);

    await tester.tap(find.text('Claude (Anthropic)'));
    await tester.pumpAndSettle();

    expect(find.text('Kunci API Claude (Anthropic)'), findsOneWidget);
  });

  testWidgets('Menyimpan kunci lewat layar menandai kunci tersimpan', (
    tester,
  ) async {
    await tester.pumpWidget(
      ChangeNotifierProvider<AISettingsController>.value(
        value: controller,
        child: const MaterialApp(home: AISettingsScreen()),
      ),
    );
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField), 'kunci-uji');
    await tester.ensureVisible(find.text('Simpan Kunci'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Simpan Kunci'));
    await tester.pumpAndSettle();

    expect(storage.apiKey, 'kunci-uji');
    expect(find.textContaining('sudah tersimpan di perangkat'), findsOneWidget);
  });
}
