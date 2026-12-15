# Finance Intelligence AI

Aplikasi keuangan pribadi **Android-first** dengan kecerdasan buatan: dashboard keuangan pintar, prediksi arus kas, analisis pengeluaran, dan input transaksi lewat teks atau suara bahasa Indonesia.

> **Status:** Tahap 0 — fondasi proyek. Belum ada kode aplikasi.

## Empat modul inti

1. **Dashboard Keuangan Pintar** — saldo, pemasukan, pengeluaran, posisi kas, ringkasan transaksi, rincian kategori, grafik, perbandingan periode, ringkasan AI.
2. **Prediksi Arus Kas** — perkiraan mingguan/bulanan, proyeksi saldo akhir, pemasukan/pengeluaran berulang, peringatan defisit, simulasi skenario. Selalu menampilkan asumsi dan ketidakpastian.
3. **Analisis Pengeluaran** — kategorisasi otomatis, tren belanja, transaksi tidak wajar, perbandingan kategori, peluang penghematan, wawasan AI yang bisa dijelaskan.
4. **Input Transaksi Pintar** — teks dan suara bahasa Indonesia (`beli bakso 5000`, `bensin 50rb`, `gaji masuk 5 juta`).

## Aturan yang tidak bisa ditawar

- **AI tidak pernah menulis ke database.** AI hanya mengubah teks menjadi *kandidat* terstruktur; aplikasi yang memvalidasi dan menyimpan.
- **Semua angka uang dihitung di kode** dengan `Decimal` dan punya tes. AI tidak pernah menghitung saldo, total, atau prediksi.
- **Tidak pernah menebak.** Kalau kategori, jenis, jumlah, atau tanggal ambigu, aplikasi bertanya dulu.
- **Tidak ada transaksi tersimpan tanpa konfirmasi pengguna.**
- **Tidak mengarang data.** Kalau data kurang, tampilkan "data belum cukup", bukan angka karangan.

## Rencana teknologi

| Bagian | Teknologi |
|---|---|
| Aplikasi Android | Flutter (Dart) |
| Backend | Python + FastAPI |
| Database | SQLite (tahap awal) → PostgreSQL (saat rilis) |
| AI | Gemini API — hanya ekstraksi & ringkasan |
| Suara ke teks | faster-whisper (lokal, gratis) |
| Tes | pytest |

## Cara menjalankan

Belum tersedia. Akan diisi pada tahap fondasi backend.

## Struktur proyek

Belum ada. Akan diisi seiring tahap berjalan.

## Dokumen

- `ARCHITECTURE.md` — arsitektur lengkap *(belum dibuat)*
- `ROADMAP.md` — peta jalan bertahap *(belum dibuat)*
- `.env.example` — contoh konfigurasi

## Konfigurasi

Salin `.env.example` menjadi `.env`, lalu isi nilainya:

```bash
cp .env.example .env
```

Jangan pernah meng-commit file `.env`.
