# Finance Intelligence AI

Aplikasi keuangan pribadi **Android-first** dengan kecerdasan buatan: dashboard keuangan pintar, prediksi arus kas, analisis pengeluaran, dan input transaksi lewat teks atau suara bahasa Indonesia.

> **Status:** Tahap 4 — autentikasi pengguna selesai. Skema database dan migrasi sudah ada. Belum ada modul keuangan, AI, atau aplikasi Android.
> Lihat [ROADMAP.md](ROADMAP.md) untuk urutan tahap berikutnya.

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

Butuh Python 3.12 atau lebih baru. Diverifikasi pada **Python 3.14.3**.

```bash
# 1. Buat lingkungan Python terpisah
python -m venv .venv

# 2. Aktifkan (Windows PowerShell)
.venv\Scripts\Activate.ps1

# 3. Pasang dependensi
pip install -r requirements.txt

# 4. Siapkan konfigurasi
cp .env.example .env

# 5. Buat tabel database
alembic upgrade head

# 6. Jalankan server
uvicorn app.main:app --reload
```

Server berjalan di `http://127.0.0.1:8000`. Coba:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/v1/health
```

Dokumentasi API otomatis tersedia di `http://127.0.0.1:8000/docs`.

### Endpoint yang sudah ada

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/health` | Pemeriksaan kesehatan |
| `GET` | `/api/v1/health` | Pemeriksaan kesehatan (versi API) |
| `POST` | `/api/v1/auth/register` | Daftar akun baru |
| `POST` | `/api/v1/auth/login` | Masuk |
| `POST` | `/api/v1/auth/refresh` | Perbarui token |
| `POST` | `/api/v1/auth/logout` | Keluar |
| `GET` | `/api/v1/auth/me` | Data pengguna yang sedang masuk |
| `PATCH` | `/api/v1/auth/me` | Ubah profil |
| `POST` | `/api/v1/auth/change-password` | Ganti kata sandi |

Endpoint yang butuh login memakai header:

```
Authorization: Bearer <access_token>
```

### Mengubah bentuk database

Bentuk database diubah lewat **migrasi**, bukan dengan mengedit tabel langsung:

```bash
alembic revision --autogenerate -m "deskripsi perubahan"
alembic upgrade head
```

Migrasi wajib bisa dibatalkan. Uji dengan `alembic downgrade -1` lalu `alembic upgrade head`.

### Menjalankan tes dan pemeriksa kode

```bash
pytest
ruff check .
ruff format --check .
mypy app
```

Belum ada aplikasi Android. Pekerjaan Flutter dimulai pada Tahap 12.

## Struktur proyek

```
finance-intelligence/
├── ARCHITECTURE.md     # arsitektur lengkap
├── ROADMAP.md          # peta jalan Tahap 0–17
├── README.md
├── .env.example        # contoh konfigurasi (tanpa nilai rahasia)
├── requirements.txt    # dependensi Python (versi sudah dipatok)
├── pyproject.toml      # konfigurasi ruff, mypy, pytest
├── alembic.ini         # konfigurasi migrasi database
├── alembic/versions/   # berkas migrasi
├── app/                # backend FastAPI
│   ├── main.py         # titik masuk aplikasi
│   ├── api/v1/         # rute endpoint
│   ├── api/deps.py     # dependency (pengguna yang sedang masuk)
│   ├── core/           # konfigurasi, database, keamanan, logging
│   ├── models/         # tabel database
│   ├── schemas/        # bentuk data JSON
│   ├── services/       # aturan bisnis & perhitungan uang
│   ├── repositories/   # akses database
│   └── seed/           # kategori bawaan bahasa Indonesia
├── tests/              # tes backend
└── data/               # database SQLite (tidak masuk git)
```

Rencana lengkapnya, termasuk folder `mobile/` untuk aplikasi Flutter, ada di [ARCHITECTURE.md](ARCHITECTURE.md) bagian 10.3.

## Dokumen

| Dokumen | Isi |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Arsitektur lengkap: diagram alur, tanggung jawab komponen, alur data, skema database, rancangan API, rancangan AI, keamanan, pengujian, deployment, dependensi, risiko, dan biaya |
| [ROADMAP.md](ROADMAP.md) | Peta jalan Tahap 0–17, masing-masing dengan tujuan, lingkup, file, perintah, hasil yang diharapkan, dan kriteria terima |
| [.env.example](.env.example) | Contoh konfigurasi (tanpa nilai rahasia) |

### Baca mulai dari mana?

- **Baru mengenal proyek ini** → mulai dari [ROADMAP.md](ROADMAP.md) bagian "Ikhtisar seluruh tahap" untuk melihat gambaran besar, lalu [ARCHITECTURE.md](ARCHITECTURE.md) bagian 1–2.
- **Ingin tahu aturan AI-nya** → [ARCHITECTURE.md](ARCHITECTURE.md) bagian 1 (prinsip) dan bagian 7 (rancangan AI).
- **Ingin tahu bentuk database & API** → [ARCHITECTURE.md](ARCHITECTURE.md) bagian 5 dan 6.
- **Ingin tahu apa yang dikerjakan berikutnya** → [ROADMAP.md](ROADMAP.md) tahap pertama yang masih bertanda ⬜.

## Konfigurasi

Salin `.env.example` menjadi `.env`, lalu isi nilainya:

```bash
cp .env.example .env
```

Jangan pernah meng-commit file `.env`.
