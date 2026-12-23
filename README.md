# Finance Intelligence AI

Aplikasi keuangan pribadi **Android-first** dengan kecerdasan buatan: dashboard keuangan pintar, prediksi arus kas, analisis pengeluaran, dan input transaksi lewat teks atau suara bahasa Indonesia.

> **Status:** Tahap 11 — input suara selesai. Rekaman berbahasa Indonesia bisa diubah menjadi teks **di komputer sendiri** (faster-whisper, tanpa internet dan tanpa biaya), lalu teksnya dikoreksi pengguna sebelum jadi transaksi. Belum ada ringkasan naratif AI, prediksi, analisis, atau aplikasi Android.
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
| AI | Gemini, Claude, atau ChatGPT — hanya ekstraksi & ringkasan |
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
| `GET` | `/api/v1/accounts` | Daftar akun |
| `POST` | `/api/v1/accounts` | Buat akun |
| `GET` | `/api/v1/accounts/{id}` | Detail satu akun |
| `PATCH` | `/api/v1/accounts/{id}` | Ubah akun |
| `POST` | `/api/v1/accounts/{id}/archive` | Arsipkan akun |
| `POST` | `/api/v1/accounts/{id}/unarchive` | Kembalikan akun dari arsip |
| `GET` | `/api/v1/categories` | Daftar kategori |
| `POST` | `/api/v1/categories` | Buat kategori |
| `POST` | `/api/v1/categories/defaults` | Muat kategori bawaan |
| `GET` | `/api/v1/categories/{id}` | Detail satu kategori |
| `PATCH` | `/api/v1/categories/{id}` | Ubah kategori |
| `POST` | `/api/v1/categories/{id}/archive` | Arsipkan kategori |
| `POST` | `/api/v1/categories/{id}/unarchive` | Kembalikan kategori dari arsip |
| `POST` | `/api/v1/transactions/parse` | Ubah teks bebas jadi kandidat transaksi (AI) |
| `POST` | `/api/v1/transactions/transcribe` | Ubah rekaman suara jadi teks (faster-whisper lokal, belum disimpan) |
| `POST` | `/api/v1/transactions/from-text` | Catat transaksi dari teks: buat draf, lalu tanyakan yang ambigu |
| `POST` | `/api/v1/transactions` | Buat transaksi (manual) |
| `GET` | `/api/v1/transactions` | Daftar transaksi |
| `GET` | `/api/v1/transactions/{id}` | Detail satu transaksi |
| `PATCH` | `/api/v1/transactions/{id}` | Ubah transaksi |
| `POST` | `/api/v1/transactions/{id}/confirm` | Konfirmasi lalu simpan transaksi |
| `GET` | `/api/v1/transactions/{id}/clarifications` | Daftar pertanyaan klarifikasi satu transaksi |
| `POST` | `/api/v1/transactions/{id}/clarifications/{id}/answer` | Jawab satu pertanyaan klarifikasi |
| `POST` | `/api/v1/transactions/drafts/cleanup` | Bersihkan draf yang tidak pernah dikonfirmasi |
| `DELETE` | `/api/v1/transactions/{id}` | Hapus transaksi |
| `GET` | `/api/v1/dashboard/summary` | Ringkasan keuangan |
| `GET` | `/api/v1/dashboard/by-category` | Rincian per kategori |
| `GET` | `/api/v1/dashboard/trend` | Tren keuangan |

### Memakai ekstraksi AI

`POST /api/v1/transactions/parse` mengubah kalimat bebas menjadi **kandidat**
transaksi. Endpoint ini tidak menyimpan apa pun — hasilnya harus dikonfirmasi
pengguna dulu.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/transactions/parse \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"text": "beli bakso 5000"}'
```

Kalau `GEMINI_API_KEY` belum diisi, endpoint membalas `AI_UNAVAILABLE` dan
menyarankan input manual. Batas pemakaian harian diatur lewat
`LLM_MAX_REQUESTS_PER_DAY`.

### Memilih penyedia AI sendiri (Gemini, Claude, atau ChatGPT)

Aplikasi Android punya layar **Pengaturan AI**. Di sana pengguna memilih
penyedia yang mau dipakai — Google Gemini, Claude (Anthropic), atau ChatGPT
(OpenAI) — lalu memasukkan kunci API miliknya sendiri.

Kunci disimpan **di perangkat** (Keystore Android, `flutter_secure_storage`),
bukan di server. Saat ada permintaan yang memang butuh AI, kunci itu dikirim
saja sebagai header dan dipakai untuk satu permintaan itu:

```
X-AI-Provider: gemini | claude | openai
X-AI-Key: <kunci API pengguna>
```

Backend **tidak pernah** menyimpan kunci itu di database dan tidak pernah
menulisnya ke log. Kalau header tidak ada, backend memakai `GEMINI_API_KEY`
miliknya sendiri seperti biasa — jadi kedua cara ini bisa dipakai bersamaan.

Ini juga yang membuat kunci AI bisa dipakai di HP: kunci **tidak pernah**
ditanam di dalam APK. Kalau backend memakai kunci bawaannya, HP harus bisa
menjangkau server itu (lihat cara menjalankan backend di bagian aplikasi
Android).

### Mencatat transaksi dari teks, lalu menjawab pertanyaannya

`POST /api/v1/transactions/from-text` adalah jalur lengkap: teks diubah jadi
**draf**, dan kalau ada yang ambigu aplikasi **bertanya** (jumlah, jenis,
kategori, tanggal). Draf yang masih ada pertanyaannya berstatus
`needs_clarification` dan **tidak pernah** ikut dihitung di dashboard.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/transactions/from-text \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"text": "beli bakso 5000"}'
```

Jawab pertanyaannya, lalu simpan:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/transactions/<id>/clarifications/<id>/answer \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"answer": "25000"}'

curl -X POST http://127.0.0.1:8000/api/v1/transactions/<id>/confirm \
  -H "Authorization: Bearer <access_token>"
```

Kalau teksnya memuat beberapa transaksi (misalnya `"beli bakso 5000 dan bensin
50rb"`), jawabannya `needs_split` — kirim ulang dengan `{"split": true}` untuk
memecahnya jadi beberapa transaksi. Dua transaksi yang mirip (jumlah dan jenis
sama dalam 24 jam) hanya memunculkan **peringatan**, tidak diblokir: keputusan
ada di pengguna.

> ⚠️ **Soal data yang dikirim ke Gemini:** hanya kalimat transaksi yang
> dikirim — bukan riwayat transaksi, nama, email, atau nomor rekening. Pada
> **tier gratis**, isi yang dikirim dan jawaban yang dihasilkan boleh dipakai
> Google untuk pengembangan produk dan kadang dibaca pemeriksa manusia. Untuk
> data keuangan pribadi yang sungguhan, disarankan memakai **tier berbayar**
> (biayanya sangat kecil: satu permintaan ekstraksi di bawah satu sen).

Pemeriksaan manual tanpa server:

```bash
python -m app.ai.check --text "beli bakso 5000"
```

Endpoint yang butuh login memakai header:

```
Authorization: Bearer <access_token>
```

### Mencatat transaksi lewat suara

`POST /api/v1/transactions/transcribe` menerima berkas rekaman dan
mengembalikan **teksnya saja**. Endpoint ini tidak menyimpan apa pun — field
`saved` selalu `false`, karena teks hasil transkripsi bisa salah dengar
(lima puluh ribu jadi lima ribu). Teksnya ditampilkan ke pengguna untuk
dikoreksi dulu, lalu dikirim ulang ke `POST /api/v1/transactions/from-text`.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/transactions/transcribe \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@rekaman.wav"
```

Mode bawaan adalah **lokal**: faster-whisper berjalan di komputer sendiri.
Model diunduh sekali dari Hugging Face (`STT_MODEL=small`, sekitar 484 MB),
lalu di-cache — sesudah itu tidak butuh internet dan tidak ada biaya.

Batas masukannya: format berkas harus salah satu dari WAV/MP3/M4A/OGG/OPUS/
WEBM/FLAC (`STT_ALLOWED_EXTENSIONS`), dan ukuran maksimal 15 MB
(`STT_MAX_UPLOAD_BYTES`). Format salah dijawab **415**, terlalu besar **413**.

Mode online (`STT_PROVIDER=gemini`) tersedia sebagai pilihan, tapi berkasnya
dikirim ke layanan Google — pakai hanya kalau pengguna menyetujuinya.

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
