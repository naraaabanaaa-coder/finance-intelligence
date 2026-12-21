import 'package:finance_intelligence/data/transactions/transaction_repository.dart';
import 'package:finance_intelligence/data/voice/voice_recorder.dart';
import 'package:mocktail/mocktail.dart';

/// Repositori transaksi tiruan untuk tes.
///
/// Dipakai sebagai `Mock` mocktail supaya tiap tes hanya perlu menata
/// panggilan yang memang dipakai.
class FakeTransactionRepository extends Mock implements TransactionRepository {}

/// Perekam suara tiruan: tidak menyentuh mikrofon sungguhan.
class FakeVoiceRecorder implements VoiceRecorder {
  FakeVoiceRecorder({
    this.permission = MicPermissionState.granted,
    this.audioPath,
  });

  MicPermissionState permission;

  /// Path berkas audio yang dikembalikan saat rekaman dihentikan.
  String? audioPath;

  bool isRecording = false;
  int disposeCalls = 0;

  @override
  Future<MicPermissionState> requestPermission() async => permission;

  @override
  Future<void> startRecording() async {
    isRecording = true;
  }

  @override
  Future<String?> stopRecording() async {
    isRecording = false;
    return audioPath;
  }

  @override
  Future<void> cancelRecording() async {
    isRecording = false;
  }

  @override
  Future<void> dispose() async {
    disposeCalls += 1;
  }
}
