import 'package:finance_intelligence/features/auth/auth_controller.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// Kerangka beranda setelah pengguna berhasil masuk.
///
/// Layar dashboard & input transaksi lengkap akan ditambahkan pada Tahap 13–14.
class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthController>();
    final user = auth.user;
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Finance Intelligence'),
        actions: [
          IconButton(
            onPressed: auth.isBusy ? null : () => auth.logout(),
            icon: const Icon(Icons.logout),
            tooltip: 'Keluar',
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Halo, ${user?.greetingName ?? 'Pengguna'}',
                      style: textTheme.titleLarge?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      user?.email ?? '',
                      style: textTheme.bodyMedium?.copyWith(
                        color: colorScheme.onSurfaceVariant,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        Chip(
                          avatar: const Icon(Icons.public, size: 16),
                          label: Text(user?.timezone ?? 'Asia/Jakarta'),
                        ),
                        Chip(
                          avatar: const Icon(Icons.payments_outlined, size: 16),
                          label: Text(user?.currency ?? 'IDR'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: () => context.push('/input'),
              icon: const Icon(Icons.add),
              label: const Text('Catat Transaksi / Realisasi (AI)'),
            ),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              onPressed: () => context.push('/dashboard'),
              icon: const Icon(Icons.dashboard_outlined),
              label: const Text('Dashboard Keuangan'),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                OutlinedButton.icon(
                  onPressed: () => context.push('/pockets'),
                  icon: const Icon(Icons.account_balance_wallet_outlined, size: 18),
                  label: const Text('Kantong & Tarik Tunai'),
                ),
                OutlinedButton.icon(
                  onPressed: () => context.push('/plans'),
                  icon: const Icon(Icons.event_note_outlined, size: 18),
                  label: const Text('Budgeting Bulanan'),
                ),
                OutlinedButton.icon(
                  onPressed: () => context.push('/transactions'),
                  icon: const Icon(Icons.list_alt, size: 18),
                  label: const Text('Transaksi'),
                ),
                OutlinedButton.icon(
                  onPressed: () => context.push('/analysis'),
                  icon: const Icon(Icons.analytics_outlined, size: 18),
                  label: const Text('Analisis'),
                ),
                OutlinedButton.icon(
                  onPressed: () => context.push('/forecast'),
                  icon: const Icon(Icons.trending_up, size: 18),
                  label: const Text('Prediksi'),
                ),
                OutlinedButton.icon(
                  onPressed: () => context.push('/privacy'),
                  icon: const Icon(Icons.privacy_tip_outlined, size: 18),
                  label: const Text('Privasi & Data'),
                ),
                OutlinedButton.icon(
                  onPressed: () => context.push('/settings/ai'),
                  icon: const Icon(Icons.auto_awesome_outlined, size: 18),
                  label: const Text('Pengaturan AI'),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Icon(
                          Icons.check_circle_outline,
                          color: colorScheme.primary,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            'Kerangka aplikasi siap',
                            style: textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      'Sesi Anda tersimpan dengan aman di perangkat. '
                      'Catat transaksi lewat teks atau suara, lalu konfirmasi '
                      'sebelum disimpan. Dashboard & grafik hadir pada Tahap 14.',
                      style: textTheme.bodyMedium?.copyWith(
                        color: colorScheme.onSurfaceVariant,
                        height: 1.4,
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
