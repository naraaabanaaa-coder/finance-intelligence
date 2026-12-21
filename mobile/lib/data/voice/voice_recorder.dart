import 'dart:io';

import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:record/record.dart';

/// Status izin mikrofon.
enum MicPermissionState {
  granted,
  denied,
  permanentlyDenied,
}

/// Abstraksi perekam suara agar mudah di-mock di dalam pengujian.
abstract class VoiceRecorder {
  Future<MicPermissionState> requestPermission();
  Future<void> startRecording();
  Future<String?> stopRecording();
  Future<void> cancelRecording();
  Future<void> dispose();
}

/// Implementasi perekam suara perangkat menggunakan `record` & `permission_handler`.
class DeviceVoiceRecorder implements VoiceRecorder {
  DeviceVoiceRecorder({AudioRecorder? recorder})
      : _recorder = recorder ?? AudioRecorder();

  final AudioRecorder _recorder;
  String? _currentPath;

  @override
  Future<MicPermissionState> requestPermission() async {
    final status = await Permission.microphone.request();
    if (status.isGranted) return MicPermissionState.granted;
    if (status.isPermanentlyDenied) {
      return MicPermissionState.permanentlyDenied;
    }
    return MicPermissionState.denied;
  }

  @override
  Future<void> startRecording() async {
    final tempDir = await getTemporaryDirectory();
    final timestamp = DateTime.now().millisecondsSinceEpoch;
    final path = '${tempDir.path}/rekaman_$timestamp.wav';
    _currentPath = path;

    await _recorder.start(
      const RecordConfig(
        encoder: AudioEncoder.wav,
        sampleRate: 16000,
        numChannels: 1,
      ),
      path: path,
    );
  }

  @override
  Future<String?> stopRecording() async {
    final resultPath = await _recorder.stop();
    final path = resultPath ?? _currentPath;
    _currentPath = null;
    if (path == null || path.isEmpty) return null;
    return path;
  }

  @override
  Future<void> cancelRecording() async {
    final path = await _recorder.stop();
    final target = path ?? _currentPath;
    _currentPath = null;
    if (target != null) {
      final file = File(target);
      if (file.existsSync()) {
        try {
          await file.delete();
        } catch (_) {
          // Abaikan gagal hapus file sementara.
        }
      }
    }
  }

  @override
  Future<void> dispose() => _recorder.dispose();
}
