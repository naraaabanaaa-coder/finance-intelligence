import 'package:material_ui/material_ui.dart';

/// Layar pemberitahuan privasi dan kendali data pengguna (Tahap 17).
///
/// Menjelaskan secara jujur apa yang diproses di perangkat dan apa yang
/// dikirim ke layanan AI eksternal sesuai ARCHITECTURE.md bagian 8.4.
class PrivacyScreen extends StatelessWidget {
  const PrivacyScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Privasi & Data'),
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Apa yang dikirim ke layanan AI?',
                      style: textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 10),
                    const _PrivacyRow(
                      icon: Icons.check_circle_outline,
                      title: 'Teks transaksi saat input pintar',
                      description:
                          'Hanya kalimat transaksi yang sedang Anda tulis yang '
                          'dikirim ke backend lalu ke layanan AI untuk ekstraksi. '
                          'Tidak ada nama, email, kata sandi, atau nomor rekening.',
                    ),
                    const Divider(height: 20),
                    const _PrivacyRow(
                      icon: Icons.mic_none,
                      title: 'Rekaman suara',
                      description:
                          'Secara bawaan diproses lokal di server backend '
                          '(faster-whisper, offline). Mode online hanya aktif '
                          'bila dipilih secara sadar oleh pengelola server.',
                    ),
                    const Divider(height: 20),
                    const _PrivacyRow(
                      icon: Icons.key_outlined,
                      title: 'Kunci API AI',
                      description:
                          'Kalau Anda sendiri mengisi kunci API di pengaturan AI, '
                          'kunci itu disimpan terenkripsi di perangkat ini '
                          '(Keystore Android) dan dikirim ke backend hanya saat '
                          'fitur AI dipakai. Backend tidak menyimpannya dan tidak '
                          'menulisnya ke log. Kunci tidak pernah ditanam di '
                          'dalam aplikasi.',
                    ),
                    const Divider(height: 20),
                    const _PrivacyRow(
                      icon: Icons.lock_outline,
                      title: 'Token dan keamanan akun',
                      description:
                          'Token sesi disimpan terenkripsi menggunakan Keystore '
                          'perangkat (flutter_secure_storage).',
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Hak atas data Anda',
                      style: textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      '• Anda dapat selalu memakai input manual tanpa AI.\n'
                      '• Seluruh transaksi dapat diekspor sebagai CSV melalui '
                      'endpoint /api/v1/export/transactions.csv.\n'
                      '• Cadangan penuh JSON tersedia melalui '
                      '/api/v1/export/backup.\n'
                      '• Penghapusan akun beserta seluruh data tersedia melalui '
                      'DELETE /api/v1/account.',
                      style: textTheme.bodyMedium?.copyWith(
                        height: 1.45,
                        color: colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _PrivacyRow extends StatelessWidget {
  const _PrivacyRow({
    required this.icon,
    required this.title,
    required this.description,
  });

  final IconData icon;
  final String title;
  final String description;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, color: colorScheme.primary, size: 22),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                description,
                style: textTheme.bodySmall?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                  height: 1.4,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
