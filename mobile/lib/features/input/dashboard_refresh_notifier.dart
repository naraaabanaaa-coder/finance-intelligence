import 'package:flutter/foundation.dart';

/// Sinyal sederhana untuk memberi tahu layar dashboard/beranda bahwa ada
/// transaksi baru yang tersimpan dan angkanya perlu dimuat ulang.
class DashboardRefreshNotifier extends ChangeNotifier {
  int _revision = 0;

  int get revision => _revision;

  void notifyTransactionSaved() {
    _revision += 1;
    notifyListeners();
  }
}
