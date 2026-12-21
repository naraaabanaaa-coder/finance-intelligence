# Arsitektur — Finance Intelligence AI

Dokumen ini menjelaskan **bagaimana aplikasi ini dibangun**: bagian-bagiannya, tugas masing-masing, cara data mengalir, bentuk database, rancangan API, cara AI dipakai dengan aman, keamanan, pengujian, cara memasang, risiko, dan biaya.

Ditulis dengan bahasa sederhana. Istilah teknis dijelaskan singkat saat pertama muncul.

> **Status dokumen:** Tahap 1. Dokumen ini adalah rancangan. Sebagian isinya bisa berubah saat tahap pembangunan berjalan — setiap perubahan besar harus disetujui pengguna dulu.

---

## 1. Ringkasan dan prinsip yang tidak bisa ditawar

### 1.1 Apa yang dibangun

Aplikasi keuangan pribadi **Android-first** dengan empat modul inti:

1. **Dashboard Keuangan Pintar** — saldo, pemasukan, pengeluaran, grafik, perbandingan periode.
2. **Prediksi Arus Kas** — perkiraan saldo beberapa waktu ke depan, beserta asumsi dan rentangnya.
3. **Analisis Pengeluaran** — kategori otomatis, tren, transaksi tidak wajar, peluang penghematan.
4. **Input Transaksi Pintar** — catat transaksi dengan mengetik atau berbicara dalam bahasa Indonesia.

Pengguna awal adalah **perorangan** yang memakai untuk keperluan pribadi, bukan perusahaan.

### 1.2 Lima prinsip yang tidak bisa ditawar

Ini adalah aturan tertinggi. Kalau ada rancangan yang bertentangan dengan prinsip di bawah, rancangannya yang harus diubah — bukan prinsipnya.

| # | Prinsip | Artinya dalam praktik |
|---|---|---|
| 1 | **AI tidak pernah menulis ke database** | AI hanya mengubah teks menjadi *kandidat* (usulan data). Kode aplikasi yang memvalidasi lalu menyimpan. Tidak ada jalur di mana keluaran AI langsung masuk tabel. |
| 2 | **AI tidak pernah menghitung uang** | Saldo, total, rata-rata, dan prediksi dihitung kode dengan `Decimal`. AI hanya diminta mengekstrak (mengambil angka dari kalimat) dan meringkas dalam bahasa manusia. |
| 3 | **Tidak pernah menebak** | Kalau kategori, jenis, jumlah, atau tanggal ambigu, aplikasi **bertanya dulu**. Kalau tetap tidak jelas, transaksi tidak disimpan. |
| 4 | **Tidak ada transaksi tersimpan tanpa konfirmasi pengguna** | Setiap transaksi melewati status `draft` → `needs_clarification` → `confirmed` → `saved`. Hanya `saved` yang dihitung di dashboard. |
| 5 | **Tidak mengarang data** | Kalau data kurang (misalnya belum 2–3 bulan), tampilkan **"data belum cukup"**. Jangan tampilkan angka yang tidak berdasar. |

### 1.3 Aturan kerja proyek

- Satu langkah roadmap dikerjakan sekali jalan.
- Rencana disajikan dan **persetujuan diminta sebelum mengubah file**.
- Tes/lint dijalankan sebelum commit.
- Setiap langkah selesai di-commit dengan pesan yang bermakna.
- Hasil tes tidak pernah dikarang. Kalau belum dijalankan, tulis "belum dijalankan".
- Tidak ada `force push` dan tidak ada `reset` yang menghapus riwayat.
- Kredensial hanya lewat `.env` (dan contohnya di `.env.example`), tidak pernah ditempel di percakapan.

---

## 2. Diagram alur sistem

### 2.1 Gambaran besar

```
┌──────────────────────────────┐
│   APLIKASI ANDROID (Flutter) │
│                              │
│  • Layar dashboard           │
│  • Layar input (teks/suara)  │
│  • Layar konfirmasi          │
│  • Grafik & analisis         │
│  • Penyimpanan token aman    │
└───────────────┬──────────────┘
                │  HTTPS + JSON (JWT)
                ▼
┌──────────────────────────────────────────────┐
│            BACKEND (FastAPI, Python)         │
│                                              │
│  ┌────────────────┐   ┌───────────────────┐  │
│  │ Lapisan API    │──▶│ Lapisan Layanan   │  │
│  │ (rute, skema,  │   │ (aturan bisnis,   │  │
│  │  auth, validasi│   │  hitung uang)     │  │
│  │  masuk)        │   └─────────┬─────────┘  │
│  └────────────────┘             │            │
│                                 ▼            │
│                    ┌──────────────────────┐  │
│                    │ Lapisan Repositori   │  │
│                    │ (satu-satunya yang   │  │
│                    │  menyentuh DB)       │  │
│                    └──────────┬───────────┘  │
└───────────────────────────────┼──────────────┘
                                │
                                ▼
                 ┌─────────────────────────────┐
                 │  DATABASE                   │
                 │  SQLite (awal)              │
                 │  PostgreSQL (saat rilis)    │
                 └─────────────────────────────┘

   Layanan pendukung (dipanggil backend, tidak pernah dari Flutter):

   ┌────────────────────────┐    ┌──────────────────────────┐
   │  LLM (Gemini API)      │    │  STT (faster-whisper,    │
   │  • ekstraksi teks →    │    │  lokal, offline)         │
   │    kandidat JSON       │    │  • audio → teks          │
   │  • ringkasan naratif   │    │    bahasa Indonesia      │
   │  TIDAK menghitung uang │    │  Gemini opsional (online)│
   └────────────────────────┘    └──────────────────────────┘
```

### 2.2 Aturan penting pada diagram

- **Flutter tidak pernah bicara langsung ke database.** Semua lewat backend.
- **Flutter tidak pernah memegang kunci API LLM.** Kunci hanya ada di backend (`.env`). Kalau kunci ditaruh di aplikasi, siapa pun yang memasang aplikasi bisa mencurinya.
- **LLM dan STT tidak pernah menyentuh database.** Keduanya mengembalikan teks/JSON ke backend, lalu backend yang memutuskan.
- **Hanya lapisan repositori yang menulis ke database.** Ini memudahkan pemeriksaan: kalau ingin tahu semua tempat yang bisa mengubah data, cukup baca satu folder.

### 2.3 Versi teks (kalau diagram tidak tampil)

```
Alur utama:
Pengguna → Flutter → (HTTPS/JWT) → FastAPI
   FastAPI → Layanan → Repositori → Database
   FastAPI → LLM (ekstraksi/ringkasan) → balik ke FastAPI
   FastAPI → STT (audio → teks)        → balik ke FastAPI
   FastAPI → (JSON) → Flutter → Pengguna
```

---

## 3. Tanggung jawab tiap komponen

Tabel ini menyebut apa yang **boleh** dan **tidak boleh** dilakukan setiap bagian. Kolom "tidak boleh" sama pentingnya dengan kolom "boleh".

### 3.1 Aplikasi Android (Flutter)

| Boleh | Tidak boleh |
|---|---|
| Menampilkan layar, form, grafik, dan pesan | Menghitung saldo/total sebagai sumber kebenaran |
| Memvalidasi bentuk input (misalnya jumlah harus angka) untuk kenyamanan | Menyimpan transaksi langsung ke database |
| Menyimpan token di `flutter_secure_storage` | Menyimpan kunci API LLM |
| Merekam suara dan mengirim berkas audio ke backend | Mengirim audio langsung ke layanan AI pihak ketiga |
| Menampilkan kandidat hasil ekstraksi untuk dikonfirmasi | Menandai transaksi "tersimpan" tanpa jawaban pengguna |

Catatan: validasi di Flutter hanya untuk kenyamanan. **Validasi yang mengikat ada di backend**, karena aplikasi bisa dimodifikasi.

### 3.2 Backend (FastAPI)

Backend dibagi tiga lapisan supaya aturan bisnis tidak tercampur dengan urusan HTTP dan SQL.

| Lapisan | Folder | Tugas | Tidak boleh |
|---|---|---|---|
| **API** | `app/api/` | Rute, skema masuk/keluar (Pydantic), cek token, ubah error jadi respons JSON | Mengandung rumus perhitungan uang |
| **Layanan** | `app/services/` | Aturan bisnis: validasi, perhitungan `Decimal`, alur status transaksi, pemanggilan LLM/STT | Menulis SQL langsung |
| **Repositori** | `app/repositories/` | Satu-satunya tempat query dan tulis ke database | Mengandung aturan bisnis |

Tambahan: `app/core/` (konfigurasi, keamanan, logging), `app/models/` (tabel database), `app/schemas/` (bentuk data JSON), `app/ai/` (prompt & pemanggilan LLM), `app/stt/` (transkripsi), `tests/`.

### 3.3 Database

| Boleh | Tidak boleh |
|---|---|
| Menyimpan data transaksi, akun, kategori, aturan berulang, prediksi, log audit | Menyimpan logika bisnis dalam bentuk *stored procedure* (agar logika tetap terlihat di kode Python dan mudah diuji) |
| Menegakkan batasan (kolom wajib, kunci asing, nilai unik) | Menyimpan jumlah uang sebagai bilangan pecahan mengambang |

### 3.4 LLM (Gemini)

| Boleh | Tidak boleh |
|---|---|
| Mengubah kalimat menjadi kandidat terstruktur (JSON) | Menghitung total, saldo, atau prediksi |
| Memilih kategori dari daftar yang **diberikan** backend | Mengarang kategori yang tidak ada di daftar |
| Membuat ringkasan naratif dari angka yang **sudah dihitung** kode | Menerima angka lalu mengubahnya |
| Menjawab dengan format yang sudah ditentukan | Menulis ke database dalam bentuk apa pun |

Batas tegasnya: **LLM adalah penerjemah bahasa, bukan kalkulator dan bukan penyimpan data.**

### 3.5 Speech-to-text (faster-whisper / Gemini)

| Boleh | Tidak boleh |
|---|---|
| Mengubah audio menjadi teks | Menebak angka yang tidak terdengar jelas (harus dikembalikan apa adanya, biar pengguna yang mengoreksi) |
| Berjalan lokal tanpa internet (mode default) | Mengirim audio ke luar perangkat tanpa sepengetahuan pengguna |

---

## 4. Alur data

Setiap alur ditulis langkah demi langkah. Perhatikan **titik di mana AI berhenti dan kode mengambil alih** — itu inti keamanan sistem ini.

### 4.1 Alur A — Input transaksi lewat teks

Contoh masukan: `beli bakso 5000` atau `gaji masuk 5 juta kemarin`.

```
1. Pengguna mengetik di Flutter.
2. Flutter mengirim teks mentah ke POST /api/v1/transactions/parse
   (tanpa mengolah apa pun).
3. Backend menyimpan teks mentah sebagai raw_input.
4. Backend memanggil LLM dengan prompt ekstraksi + daftar kategori pengguna.
5. LLM mengembalikan KANDIDAT dalam bentuk JSON:
     { "type": "expense", "amount_text": "5000", "category_guess": "Makanan",
       "date_text": null, "confidence": 0.92 }
   → Di titik ini AI BERHENTI. Hasilnya belum dipercaya.
6. VALIDASI DETERMINISTIK (kode, bukan AI):
   a. Skema JSON diperiksa. Kalau bentuknya salah → tolak, minta ulang atau
      fallback ke input manual.
   b. Teks jumlah diubah ke angka oleh parser kode sendiri (bukan oleh AI):
      "5rb" → 5000, "5 juta" → 5000000, "50.000" → 50000.
   c. Jenis transaksi harus salah satu dari pemasukan/pengeluaran.
   d. Tanggal diubah ke tanggal nyata memakai zona waktu pengguna.
   e. Kategori dicocokkan ke kategori milik pengguna. Kalau tidak cocok → ambigu.
   f. Jumlah harus > 0 dan di bawah batas wajar.
7. Kalau ada yang ambigu → status needs_clarification, backend membuat daftar
   pertanyaan, dikirim ke Flutter. Pengguna menjawab, kembali ke langkah 6.
8. Kalau semua jelas → status draft, ditampilkan ke pengguna untuk dikonfirmasi.
9. Pengguna menekan "Simpan".
10. Cek duplikat: transaksi serupa (jumlah sama, tanggal sama, jenis sama,
    dalam rentang waktu dekat) → beri peringatan.
11. Backend menyimpan dengan status saved.
12. Dashboard di-refresh; angkanya dihitung ulang oleh kode.
```

Yang penting dari alur ini: **langkah 6 sepenuhnya milik kode.** AI hanya menyumbang langkah 5.

### 4.2 Alur B — Input transaksi lewat suara

Sama seperti Alur A, dengan satu langkah tambahan di depan:

```
1. Pengguna menekan tombol mikrofon di Flutter.
2. Flutter merekam audio (format yang disepakati, misalnya WAV/OGG).
3. Flutter mengirim berkas audio ke POST /api/v1/transactions/transcribe.
4. Backend menjalankan STT:
   - default: faster-whisper lokal (offline, tanpa biaya)
   - opsional: Gemini (online)
5. Hasil transkripsi dikembalikan ke Flutter dan DITAMPILKAN ke pengguna
   supaya bisa dikoreksi sebelum diproses.
6. Setelah pengguna setuju, teks masuk ke Alur A langkah 2 dan seterusnya.
```

Transkripsi selalu ditampilkan dulu. Kalau STT salah dengar ("lima puluh ribu" jadi "lima ribu"), pengguna bisa memperbaiki sebelum data salah tersimpan.

### 4.3 Alur C — Dashboard

```
1. Flutter meminta GET /api/v1/dashboard/summary?period=bulan-ini
2. Backend mengambil transaksi berstatus saved pada periode itu.
3. Backend menghitung dengan Decimal:
   - total pemasukan, total pengeluaran, selisih (arus kas bersih)
   - saldo per akun
   - rincian per kategori
   - perbandingan dengan periode sebelumnya
4. Backend memeriksa: apakah data cukup untuk perbandingan?
   Kalau tidak → kirim penanda "data belum cukup" untuk bagian itu.
5. Backend meminta LLM membuat RINGKASAN NARATIF dari angka yang sudah jadi.
   Angka tidak dikirim untuk dihitung ulang — hanya untuk diceritakan.
6. Flutter menampilkan angka (dari kode) + ringkasan (dari AI), dengan
   penanda jelas mana yang mana.
```

Kalau langkah 5 gagal (internet mati, kuota habis), **dashboard tetap tampil** — hanya bagian ringkasannya yang kosong. Angka tidak pernah bergantung pada AI.

### 4.4 Alur D — Prediksi arus kas

```
1. Flutter meminta GET /api/v1/forecast/cashflow?horizon=30d
2. Backend memeriksa kecukupan data:
   - minimal 2–3 bulan transaksi tersimpan, DAN
   - ada pola yang bisa dipakai (transaksi berulang terdeteksi)
3. Kalau TIDAK cukup → balas { "status": "insufficient_data",
   "message": "Data belum cukup untuk membuat prediksi..." }
   TIDAK ada angka prediksi sama sekali.
4. Kalau cukup → backend menghitung prediksi dengan metode deterministik:
   - transaksi berulang (recurring_rules) diproyeksikan ke depan
   - rata-rata pengeluaran harian/mingguan dari data nyata
   - tiga skenario: pesimis, wajar, optimis
5. Backend menyertakan ASUMSI yang dipakai, dalam bahasa manusia.
6. Hasil disimpan di tabel forecasts supaya bisa dibandingkan dengan kenyataan
   nanti (untuk mengukur akurasi).
7. LLM hanya menceritakan hasilnya; tidak menghitung.
```

### 4.5 Alur E — Analisis pengeluaran

```
1. Flutter meminta GET /api/v1/analysis/spending?period=3-bulan
2. Backend menghitung dengan Decimal:
   - tren per kategori (naik/turun dibanding periode sebelumnya)
   - kategori terbesar
   - transaksi tidak wajar (menyimpang jauh dari kebiasaan pengguna)
3. Backend membandingkan dengan kebiasaan pengguna SENDIRI, bukan dengan
   orang lain — ini aplikasi pribadi, bukan alat perbandingan sosial.
4. LLM menulis wawasan naratif dari angka yang sudah dihitung.
5. Kalau data kurang → tampilkan "data belum cukup", bukan tren karangan.
```

---

## 5. Skema database

### 5.1 Aturan penyimpanan uang (penting)

**Jumlah uang disimpan sebagai bilangan bulat, bukan bilangan pecahan.**

| Aspek | Keputusan |
|---|---|
| Kolom | `amount_minor BIGINT` — jumlah dalam satuan terkecil mata uang |
| Satuan terkecil rupiah | 1 rupiah (rupiah tidak memakai sen dalam praktik sehari-hari) |
| Mata uang | Disimpan eksplisit di kolom `currency` (contoh `IDR`) supaya jelas dan tidak perlu menebak |
| Perhitungan di kode | Tetap memakai `Decimal` (Python), lalu diubah ke bilangan bulat saat disimpan |
| Alasan | Bilangan pecahan mengambang (`float`) bisa menghasilkan galat seperti `0.1 + 0.2 = 0.30000000000000004`. Untuk uang, galat sekecil apa pun tidak boleh terjadi. |

Contoh: `Rp 50.000` disimpan sebagai `amount_minor = 50000`, `currency = "IDR"`.

Kalau nanti perlu mendukung mata uang bersen (misalnya USD), `amount_minor` berarti sen (1 USD = `100`). Kolom `currency` sudah menyiapkan jalan itu; yang berubah hanya angka `minor_unit` per mata uang.

### 5.2 Diagram relasi (ERD)

```
users ──┬──< accounts ──< transactions >── categories
        │                        │
        │                        └──< clarifications
        │
        ├──< categories
        ├──< recurring_rules
        ├──< forecasts
        ├──< refresh_tokens
        └──< audit_log

Keterangan:  ──<  berarti "satu ke banyak" (one-to-many)
```

Versi teks: satu `user` punya banyak `accounts`, banyak `categories`, banyak `transactions`, banyak `clarifications`, banyak `recurring_rules`, banyak `forecasts`, banyak `refresh_tokens`, dan banyak `audit_log`. Satu `transaction` milik satu `account` dan satu `category`, serta bisa punya banyak `clarifications`.

### 5.3 Daftar tabel

#### `users` — pengguna aplikasi

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | INTEGER / UUID (PK) | Kunci utama |
| `email` | VARCHAR(255), UNIQUE, NOT NULL | Untuk masuk. Disimpan huruf kecil semua |
| `password_hash` | VARCHAR(255), NOT NULL | Hash Argon2. **Tidak pernah** menyimpan kata sandi asli |
| `display_name` | VARCHAR(100) | Nama panggilan untuk sapaan |
| `timezone` | VARCHAR(64), NOT NULL, default `Asia/Jakarta` | Zona waktu untuk menentukan "hari ini" |
| `currency` | VARCHAR(3), NOT NULL, default `IDR` | Mata uang utama |
| `is_active` | BOOLEAN, default true | Untuk menonaktifkan akun tanpa menghapus data |
| `created_at` | TIMESTAMP (UTC) | Waktu dibuat |
| `updated_at` | TIMESTAMP (UTC) | Waktu terakhir diubah |

Indeks: `email` (unik).

#### `accounts` — wadah uang (dompet, rekening, uang tunai)

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NOT NULL | Pemilik |
| `name` | VARCHAR(100), NOT NULL | Contoh: "Dompet", "BCA", "OVO" |
| `type` | VARCHAR(20), NOT NULL | `cash`, `bank`, `ewallet`, `credit_card`, `other` |
| `currency` | VARCHAR(3), NOT NULL, default `IDR` | |
| `opening_balance_minor` | BIGINT, default 0 | Saldo awal saat akun dibuat |
| `is_archived` | BOOLEAN, default false | Akun lama disembunyikan, bukan dihapus |
| `created_at` / `updated_at` | TIMESTAMP (UTC) | |

Indeks: `user_id`. Batasan: nama akun unik per pengguna (agar tidak ada dua "Dompet" yang membingungkan).

Catatan: **saldo tidak disimpan sebagai kolom.** Saldo selalu dihitung dari `opening_balance_minor` + seluruh transaksi `saved`. Alasannya: kalau saldo disimpan dan ada satu transaksi yang dihapus, saldo bisa jadi tidak sinkron. Hitung ulang selalu benar.

#### `categories` — kategori pemasukan/pengeluaran

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NOT NULL | Pemilik (kategori bisa dibuat sendiri) |
| `name` | VARCHAR(60), NOT NULL | Contoh: "Makanan", "Transportasi" |
| `kind` | VARCHAR(10), NOT NULL | `income` atau `expense` |
| `parent_id` | FK → `categories.id`, NULL | Untuk sub-kategori (opsional) |
| `icon` | VARCHAR(40) | Nama ikon untuk tampilan |
| `color` | VARCHAR(9) | Warna tampilan (hex) |
| `is_system` | BOOLEAN, default false | Kategori bawaan aplikasi (tidak bisa dihapus pengguna) |
| `is_archived` | BOOLEAN, default false | |
| `created_at` / `updated_at` | TIMESTAMP (UTC) | |

Indeks: `user_id`, `(user_id, kind)`. Batasan: nama unik per pengguna per jenis.

Kategori bawaan yang akan disiapkan (dapat diubah pada tahap implementasi):
- Pengeluaran: Makanan & Minuman, Transportasi, Belanja, Tagihan & Utilitas, Kesehatan, Pendidikan, Hiburan, Rumah Tangga, Cicilan & Utang, Donasi, Lain-lain.
- Pemasukan: Gaji, Bonus, Usaha, Investasi, Hadiah, Lain-lain.

#### `transactions` — tabel inti

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NOT NULL | Pemilik |
| `account_id` | FK → `accounts.id`, NOT NULL | Dari/ke akun mana |
| `category_id` | FK → `categories.id`, NULL | Boleh kosong selama belum pasti |
| `type` | VARCHAR(10), NOT NULL | `income` atau `expense` |
| `amount_minor` | BIGINT, NOT NULL | Harus > 0 |
| `currency` | VARCHAR(3), NOT NULL, default `IDR` | |
| `occurred_at` | TIMESTAMP, NOT NULL | Kapan transaksi terjadi (waktu lokal pengguna) |
| `occurred_at_utc` | TIMESTAMP, NOT NULL | Versi UTC untuk perhitungan lintas zona waktu |
| `timezone` | VARCHAR(64), NOT NULL | Zona waktu saat transaksi dicatat |
| `description` | VARCHAR(255) | Keterangan singkat |
| `merchant` | VARCHAR(120), NULL | Nama toko/tempat, kalau terdeteksi |
| `raw_input` | TEXT, NULL | **Teks/transkripsi asli apa adanya** dari pengguna |
| `input_method` | VARCHAR(10), NOT NULL | `text`, `voice`, atau `manual` |
| `status` | VARCHAR(20), NOT NULL | `draft`, `needs_clarification`, `confirmed`, `saved` |
| `ai_extraction` | JSON/TEXT, NULL | Kandidat mentah dari AI, disimpan untuk penelusuran |
| `confirmed_at` | TIMESTAMP (UTC), NULL | Kapan pengguna menyetujui |
| `idempotency_key` | VARCHAR(64), NULL | Nilai header `Idempotency-Key` (Tahap 6) |
| `idempotency_fingerprint` | VARCHAR(64), NULL | Hash isi permintaan saat kunci dibuat (Tahap 6) |
| `created_at` / `updated_at` | TIMESTAMP (UTC) | |

Indeks: `user_id`, `(user_id, occurred_at)`, `(user_id, status)`, `(user_id, category_id)`, indeks pencarian duplikat `(user_id, amount_minor, occurred_at)`, dan indeks unik `(user_id, idempotency_key)`.

**Mengapa `raw_input` disimpan:** kalau nanti ditemukan kesalahan ekstraksi, teks asli masih ada sehingga bisa diperbaiki tanpa meminta pengguna mengetik ulang. Ini juga bahan untuk memperbaiki prompt AI di masa depan.

**Mengapa `ai_extraction` disimpan:** supaya bisa dibuktikan bahwa angka di database berasal dari validasi kode, bukan dari AI. Berguna saat mencari penyebab kesalahan.

**Aturan status:** hanya `saved` yang dihitung di dashboard, analisis, dan prediksi. Baris `draft` yang telantar (pengguna menutup aplikasi) dibersihkan otomatis setelah jangka waktu tertentu.

#### `clarifications` — pertanyaan & jawaban saat data ambigu

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `transaction_id` | FK → `transactions.id`, NOT NULL | Transaksi yang sedang dibahas |
| `user_id` | FK → `users.id`, NOT NULL | Pemilik |
| `field` | VARCHAR(30), NOT NULL | Bagian yang ambigu: `amount`, `type`, `category`, `date`, `account`, `duplicate` |
| `question` | TEXT, NOT NULL | Pertanyaan yang ditampilkan ke pengguna |
| `options` | JSON/TEXT, NULL | Pilihan jawaban yang disiapkan aplikasi |
| `answer` | TEXT, NULL | Jawaban pengguna (kosong = belum dijawab) |
| `answered_at` | TIMESTAMP (UTC), NULL | |
| `created_at` | TIMESTAMP (UTC) | |

Indeks: `transaction_id`, `(user_id, answered_at)`.

Catatan: `field = "duplicate"` bukan bagian data, tapi **keputusan pengguna**
("ini transaksi baru, bukan duplikat"). Punya jawaban `ya`/`tidak`. Tetap
peringatan, bukan penolakan: transaksi tetap boleh disimpan setelah dijawab.

#### `recurring_rules` — transaksi berulang (gaji, sewa, langganan)

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NOT NULL | |
| `account_id` | FK → `accounts.id`, NOT NULL | |
| `category_id` | FK → `categories.id`, NULL | |
| `type` | VARCHAR(10), NOT NULL | `income` / `expense` |
| `amount_minor` | BIGINT, NOT NULL | Perkiraan jumlah tiap kali |
| `currency` | VARCHAR(3), NOT NULL | |
| `description` | VARCHAR(255) | Contoh: "Gaji bulanan" |
| `frequency` | VARCHAR(20), NOT NULL | `daily`, `weekly`, `monthly`, `yearly` |
| `interval` | INTEGER, default 1 | Contoh: `monthly` + interval 1 = tiap bulan |
| `day_of_month` | INTEGER, NULL | Untuk aturan bulanan (1–31) |
| `start_date` | DATE, NOT NULL | Mulai berlaku |
| `end_date` | DATE, NULL | Berhenti berlaku (kosong = selamanya) |
| `last_seen_at` | DATE, NULL | Terakhir kali terlihat di data nyata |
| `is_confirmed` | BOOLEAN, default false | **Pola yang dideteksi AI/kode harus dikonfirmasi pengguna sebelum dipakai untuk prediksi** |
| `created_at` / `updated_at` | TIMESTAMP (UTC) | |

Indeks: `user_id`, `(user_id, is_confirmed)`.

Catatan: deteksi pola berulang boleh diusulkan otomatis oleh kode (bukan AI), tetapi **tidak boleh dipakai untuk prediksi sebelum pengguna mengonfirmasi**. Kalau salah, prediksi jadi ngawur.

#### `forecasts` — catatan prediksi (untuk mengukur akurasi)

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NOT NULL | |
| `horizon_start` | DATE, NOT NULL | Awal periode prediksi |
| `horizon_end` | DATE, NOT NULL | Akhir periode prediksi |
| `method` | VARCHAR(40), NOT NULL | Metode yang dipakai (misalnya `recurring_plus_average`) |
| `assumptions` | JSON/TEXT, NOT NULL | Asumsi dalam bahasa manusia yang ditampilkan ke pengguna |
| `data_months_used` | INTEGER, NOT NULL | Berapa bulan data nyata yang dipakai |
| `predicted_net_minor` | BIGINT, NOT NULL | Perkiraan arus kas bersih (skenario wajar) |
| `predicted_net_low_minor` | BIGINT, NOT NULL | Skenario pesimis |
| `predicted_net_high_minor` | BIGINT, NOT NULL | Skenario optimis |
| `currency` | VARCHAR(3), NOT NULL | |
| `actual_net_minor` | BIGINT, NULL | Diisi belakangan setelah periode berjalan |
| `created_at` | TIMESTAMP (UTC) | |

Indeks: `user_id`, `(user_id, horizon_start)`.

**Mengapa tabel ini ada:** prediksi keuangan mudah terlihat meyakinkan padahal salah. Dengan menyimpan prediksi dan membandingkannya dengan kenyataan, aplikasi bisa jujur soal akurasinya sendiri.

#### `audit_log` — catatan perubahan penting

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NULL | Kosong untuk kejadian sistem |
| `entity` | VARCHAR(40), NOT NULL | Tabel yang terpengaruh |
| `entity_id` | VARCHAR(64), NULL | Baris yang terpengaruh |
| `action` | VARCHAR(20), NOT NULL | `create`, `update`, `delete`, `login`, `export` |
| `changes` | JSON/TEXT, NULL | Nilai sebelum & sesudah (rahasia disaring keluar) |
| `ip_address` | VARCHAR(45), NULL | Untuk keperluan keamanan |
| `created_at` | TIMESTAMP (UTC) | |

Indeks: `user_id`, `(entity, entity_id)`, `created_at`.

**Yang tidak boleh masuk log:** kata sandi, hash kata sandi, token, kunci API, dan isi transaksi lengkap. Log bukan tempat data rahasia.

#### `refresh_tokens` — daftar refresh token yang bisa dicabut

Ditambahkan pada Tahap 4 (autentikasi).

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | PK | |
| `user_id` | FK → `users.id`, NOT NULL | Pemilik token |
| `jti` | VARCHAR(64), UNIQUE, NOT NULL | Id unik token. **Yang disimpan, bukan tokennya** |
| `expires_at` | TIMESTAMP, NOT NULL | Batas masa berlaku |
| `revoked_at` | TIMESTAMP, NULL | Terisi berarti sudah dicabut (keluar atau ganti kata sandi) |
| `created_at` | TIMESTAMP (UTC) | |

Indeks: `jti` (unik), `user_id`, `(user_id, revoked_at)`.

**Kenapa tabel ini ada:** tanpa daftar refresh token, token yang sudah dicuri tetap berlaku sampai kedaluwarsa sendiri, dan pengguna tidak punya cara untuk keluar paksa.

**Kenapa disimpan `jti`, bukan tokennya:** kalau isi database bocor, penyerang tidak langsung mendapat token yang bisa dipakai. `jti` saja tidak berguna tanpa kunci penandatanganannya.

**Rotasi token:** setiap kali refresh token ditukar, token lama **dicabut** dan yang baru diterbitkan. Jadi token lama hanya bisa dipakai satu kali — kalau bocor, orang yang memegangnya tidak langsung bisa memakainya berulang kali.

### 5.4 Aturan umum tabel

- **Waktu disimpan dalam UTC** di kolom `*_utc`, dengan kolom `timezone` terpisah. Ini menghindari kebingungan saat pengguna pindah zona waktu atau saat pergantian hari.
- **Penghapusan lunak** (`is_archived`) dipakai untuk akun dan kategori, supaya transaksi lama tidak kehilangan rujukan.
- **Kunci asing selalu dinyatakan** agar database ikut menjaga keutuhan data, bukan hanya kode.
- **Nama tabel jamak** (`users`, `transactions`), **nama kolom huruf kecil dengan garis bawah** (`amount_minor`). Konsisten sejak awal supaya tidak perlu diubah di tengah jalan.
- **Migrasi** memakai Alembic, dan setiap perubahan skema adalah satu file migrasi yang bisa ditinjau dan dibatalkan.

---

## 6. Rancangan API

### 6.1 Aturan umum

| Aspek | Keputusan |
|---|---|
| Alamat dasar | `/api/v1` — nomor versi ada di alamat supaya perubahan besar tidak merusak aplikasi lama |
| Format data | JSON, dengan `Content-Type: application/json` |
| Autentikasi | Header `Authorization: Bearer <access_token>` |
| Penamaan | Alamat memakai kata benda jamak: `/transactions`, `/accounts` |
| Waktu | Format ISO 8601 dengan zona waktu, contoh `2025-03-14T19:30:00+07:00` |
| Uang | Dikirim sebagai **bilangan bulat** `amount_minor` + `currency`. Tidak pernah sebagai teks berformat |
| Paginasi | `?limit=50&offset=0`, jawaban memuat `total`, `limit`, `offset` |
| Idempotensi | Endpoint penyimpanan menerima header `Idempotency-Key` supaya klik ganda tidak membuat dua transaksi. Kunci disimpan di `transactions.idempotency_key` beserta hash isinya (`idempotency_fingerprint`): kunci sama + isi sama → transaksi yang sama; kunci sama + isi berbeda → 409 |

### 6.2 Bentuk jawaban error (seragam)

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Jumlah transaksi harus lebih dari nol.",
    "fields": { "amount_minor": "harus > 0" },
    "request_id": "req_8f3a91"
  }
}
```

Kode error yang direncanakan: `VALIDATION_ERROR`, `UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `RATE_LIMITED`, `AI_UNAVAILABLE`, `INSUFFICIENT_DATA`, `INTERNAL_ERROR`.

Pesan `message` ditulis dalam **bahasa Indonesia sederhana** karena langsung ditampilkan ke pengguna.

### 6.3 Autentikasi

| Method | Alamat | Fungsi |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Daftar akun baru |
| `POST` | `/api/v1/auth/login` | Masuk, dapat access token + refresh token |
| `POST` | `/api/v1/auth/refresh` | Tukar refresh token dengan access token baru |
| `POST` | `/api/v1/auth/logout` | Cabut refresh token |
| `GET` | `/api/v1/auth/me` | Data pengguna yang sedang masuk |
| `PATCH` | `/api/v1/auth/me` | Ubah nama panggilan, zona waktu, mata uang |
| `POST` | `/api/v1/auth/change-password` | Ganti kata sandi |

Contoh permintaan daftar:

```json
POST /api/v1/auth/register
{
  "email": "budi@contoh.com",
  "password": "kata-sandi-panjang-123",
  "display_name": "Budi",
  "timezone": "Asia/Jakarta"
}
```

Contoh jawaban:

```json
{
  "user": { "id": "u_01H...", "email": "budi@contoh.com", "display_name": "Budi", "timezone": "Asia/Jakarta", "currency": "IDR" },
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

Contoh jawaban masuk yang salah (sengaja tidak membedakan "email tidak ada" dan "sandi salah", supaya tidak bisa dipakai menebak email terdaftar):

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Email atau kata sandi tidak cocok.",
    "request_id": "req_2b7c10"
  }
}
```

### 6.4 Akun

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/api/v1/accounts` | Daftar akun |
| `POST` | `/api/v1/accounts` | Buat akun baru |
| `GET` | `/api/v1/accounts/{id}` | Detail satu akun (termasuk saldo terhitung) |
| `PATCH` | `/api/v1/accounts/{id}` | Ubah nama/tipe/saldo awal |
| `POST` | `/api/v1/accounts/{id}/archive` | Arsipkan akun |

Contoh jawaban daftar:

```json
{
  "items": [
    { "id": "a_01H...", "name": "Dompet", "type": "cash", "currency": "IDR",
      "opening_balance_minor": 100000, "balance_minor": 325000, "is_archived": false }
  ],
  "total": 1, "limit": 50, "offset": 0
}
```

Perhatikan: `balance_minor` **dihitung backend**, tidak disimpan. Aplikasi tidak boleh menghitung sendiri lalu mempercayainya.

### 6.5 Kategori

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/api/v1/categories` | Daftar kategori (`?kind=expense`) |
| `POST` | `/api/v1/categories` | Buat kategori sendiri |
| `PATCH` | `/api/v1/categories/{id}` | Ubah nama/ikon/warna |
| `POST` | `/api/v1/categories/{id}/archive` | Arsipkan |

### 6.6 Transaksi

| Method | Alamat | Fungsi |
|---|---|---|
| `POST` | `/api/v1/transactions/parse` | **Kirim teks bebas → dapat kandidat** (belum disimpan) |
| `POST` | `/api/v1/transactions/from-text` | **Kirim teks bebas → dapat draf** + daftar pertanyaan klarifikasi (Tahap 10) |
| `POST` | `/api/v1/transactions/transcribe` | **Kirim audio → dapat teks** (belum diproses) |
| `POST` | `/api/v1/transactions` | Simpan transaksi (setelah dikonfirmasi pengguna) |
| `GET` | `/api/v1/transactions` | Daftar transaksi dengan filter & paginasi |
| `GET` | `/api/v1/transactions/{id}` | Detail satu transaksi |
| `PATCH` | `/api/v1/transactions/{id}` | Ubah transaksi yang sudah tersimpan |
| `DELETE` | `/api/v1/transactions/{id}` | Hapus transaksi |
| `POST` | `/api/v1/transactions/{id}/confirm` | Konfirmasi transaksi berstatus `draft` |
| `GET` | `/api/v1/transactions/{id}/clarifications` | Daftar pertanyaan klarifikasi satu transaksi |
| `POST` | `/api/v1/transactions/{id}/clarifications/{clarification_id}/answer` | Jawab satu pertanyaan klarifikasi |
| `POST` | `/api/v1/transactions/drafts/cleanup` | Bersihkan draf yang tidak pernah dikonfirmasi |

Filter yang direncanakan untuk `GET /transactions`: `from`, `to`, `type`, `category_id`, `account_id`, `status`, `q` (pencarian teks), `limit`, `offset`.

#### Contoh: `POST /transactions/transcribe` (Tahap 11)

Permintaan (multipart/form-data, field `file`):

```bash
curl -X POST http://127.0.0.1:8000/api/v1/transactions/transcribe \
  -H "Authorization: Bearer <token>" \
  -F "file=@rekaman.wav"
```

Jawaban:

```json
{
  "text": "makan bakso lima puluh ribu",
  "provider": "local",
  "model": "small",
  "language": "id",
  "duration_seconds": 3.5,
  "filename": "rekaman.wav",
  "saved": false,
  "message": "Mohon periksa dan koreksi teks ini sebelum disimpan sebagai transaksi."
}
```

Endpoint ini **tidak pernah menyimpan apa pun**. Field `saved` selalu `false`: teks yang sudah dikoreksi pengguna dikirim ulang lewat `POST /transactions/from-text`. Batas masukan (format berkas dan ukuran maksimum) ditegakkan backend; format yang tidak didukung dijawab **415**, berkas terlalu besar **413**.

#### Contoh: `POST /transactions/parse`

Permintaan:

```json
{ "text": "beli bakso 5000", "input_method": "text", "occurred_at": "2025-03-14T19:30:00+07:00" }
```

Jawaban — kasus jelas (belum disimpan, hanya kandidat):

```json
{
  "status": "draft",
  "draft_id": "d_01H...",
  "candidate": {
    "type": "expense",
    "amount_minor": 5000,
    "currency": "IDR",
    "category_id": "c_makanan",
    "category_name": "Makanan & Minuman",
    "occurred_at": "2025-03-14T19:30:00+07:00",
    "description": "beli bakso",
    "account_id": "a_dompet"
  },
  "confidence": 0.94,
  "needs_confirmation": true,
  "possible_duplicate": null
}
```

Jawaban — kasus ambigu (aplikasi bertanya, tidak menebak):

```json
{
  "status": "needs_clarification",
  "draft_id": "d_01H...",
  "candidate": {
    "type": "expense",
    "amount_minor": 50000,
    "currency": "IDR",
    "category_id": null,
    "occurred_at": "2025-03-14T19:30:00+07:00",
    "description": "bayar sesuatu",
    "account_id": "a_dompet"
  },
  "clarifications": [
    {
      "field": "category",
      "question": "Transaksi ini masuk kategori apa?",
      "options": [
        { "id": "c_makanan", "label": "Makanan & Minuman" },
        { "id": "c_belanja", "label": "Belanja" },
        { "id": "c_lain", "label": "Lain-lain" }
      ]
    }
  ],
  "needs_confirmation": true
}
```

Jawaban — AI sedang tidak bisa dipakai (aplikasi tetap jalan):

```json
{
  "status": "ai_unavailable",
  "message": "Fitur baca otomatis sedang tidak tersedia. Silakan isi transaksi secara manual.",
  "fallback": "manual_entry"
}
```

#### Contoh: `POST /transactions/from-text`

Permintaan:

```json
{ "text": "beli bakso 5000" }
```

Jawaban — ada yang perlu ditanyakan (draf, **belum** dihitung di dashboard):

```json
{
  "status": "needs_clarification",
  "status_label": "Perlu jawaban",
  "transaction": { "id": "t_01H...", "status": "needs_clarification", "is_counted": false },
  "transactions": [],
  "clarifications": [
    {
      "id": "cl_01H...",
      "field": "category",
      "field_label": "Kategori",
      "question": "Transaksi ini masuk kategori apa?",
      "options": [{ "id": "c_makanan", "label": "Makanan & Minuman" }],
      "answer": null,
      "answered_at": null,
      "is_answered": false
    }
  ],
  "duplicate_warning": null,
  "parts": []
}
```

Catatan: `status` pada endpoint ini adalah **status alur draf** — `ready`,
`needs_clarification`, `needs_split`, atau `not_a_transaction`. Teks yang memuat
lebih dari satu transaksi dijawab `needs_split`; kirim ulang dengan
`{"text": "...", "split": true}` untuk memecahnya.

#### Contoh: `POST /transactions`

```json
{
  "account_id": "a_dompet",
  "category_id": "c_makanan",
  "type": "expense",
  "amount_minor": 5000,
  "currency": "IDR",
  "occurred_at": "2025-03-14T19:30:00+07:00",
  "description": "beli bakso",
  "raw_input": "beli bakso 5000",
  "input_method": "text",
  "draft_id": "d_01H...",
  "confirm": true
}
```

Jawaban:

```json
{
  "id": "t_01H...",
  "status": "saved",
  "amount_minor": 5000,
  "currency": "IDR",
  "occurred_at": "2025-03-14T19:30:00+07:00",
  "category": { "id": "c_makanan", "name": "Makanan & Minuman" },
  "account": { "id": "a_dompet", "name": "Dompet" },
  "created_at": "2025-03-14T12:30:05Z"
}
```

Catatan penting: `confirm: true` **wajib**. Tanpa itu, transaksi hanya berstatus `draft` dan tidak dihitung di mana pun.

### 6.7 Dashboard

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/api/v1/dashboard/summary` | Ringkasan utama (`?period=this_month` atau `?from=&to=`) |
| `GET` | `/api/v1/dashboard/by-category` | Rincian per kategori |
| `GET` | `/api/v1/dashboard/trend` | Tren harian/mingguan/bulanan untuk grafik |

Contoh jawaban `summary`:

```json
{
  "period": { "from": "2025-03-01", "to": "2025-03-31", "label": "Maret 2025" },
  "currency": "IDR",
  "income_minor": 5000000,
  "expense_minor": 3200000,
  "net_minor": 1800000,
  "total_balance_minor": 12500000,
  "transaction_count": 42,
  "comparison": {
    "available": true,
    "previous_period": { "from": "2025-02-01", "to": "2025-02-28" },
    "expense_change_percent": 12.5,
    "note": "Pengeluaran naik 12,5% dibanding bulan lalu."
  },
  "narrative": {
    "available": true,
    "text": "Bulan ini Anda mencatat 42 transaksi. Pengeluaran terbesar ada di kategori Makanan & Minuman.",
    "generated_by": "ai",
    "disclaimer": "Ringkasan ini dibuat AI dari angka yang sudah dihitung aplikasi."
  },
  "calculated_by": "app",
  "generated_at": "2025-03-31T23:59:00+07:00"
}
```

Kalau data tidak cukup, jawabannya jujur:

```json
{
  "period": { "from": "2025-03-01", "to": "2025-03-31", "label": "Maret 2025" },
  "income_minor": 0, "expense_minor": 0, "net_minor": 0,
  "comparison": {
    "available": false,
    "reason": "Belum ada data bulan sebelumnya untuk dibandingkan."
  },
  "narrative": { "available": false, "reason": "Belum ada transaksi untuk diringkas." }
}
```

Catatan implementasi (Tahap 8):

- `total_balance_minor` adalah **saldo seluruh akun** pengguna (saldo awal + semua transaksi tersimpan), bukan hanya saldo periode ini. Jadi angkanya tidak berubah setiap kali pengguna berganti periode.
- Parameter periode: `?period=bulan-ini` (alias: `this_month`, `last_month`, `3_months`, `7_hari`, dan lain-lain) **atau** `?from=YYYY-MM-DD&to=YYYY-MM-DD`. Kalau hanya salah satu dari `from`/`to` diisi, permintaan ditolak.
- `GET /dashboard/by-category` menerima `?type=income|expense` (default `expense`) dan mengembalikan `total_minor` + `items` (terbesar ke terkecil) dengan `share_percent`.
- `GET /dashboard/trend` menerima `?granularity=day|week|month`. Kalau tidak diisi, dipilih otomatis: harian sampai 60 hari, mingguan sampai 365 hari, bulanan di atas itu. Titik tanpa transaksi tetap dikirim dengan angka nol supaya grafiknya tidak bolong.
- Semua angka dihitung oleh mesin perhitungan Tahap 7. Lapisan API tidak punya rumus sendiri. `calculated_by: "app"` menandai bahwa angka berasal dari kode, bukan AI.
- Di Tahap 8, `narrative.available` selalu `false`. Yang mengisinya adalah Tahap 9.

### 6.8 Analisis pengeluaran

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/api/v1/analysis/spending` | Tren per kategori (`?period=3_months`) |
| `GET` | `/api/v1/analysis/anomalies` | Transaksi tidak wajar |
| `GET` | `/api/v1/analysis/savings` | Peluang penghematan |

Contoh jawaban `analysis/spending`:

```json
{
  "period": { "from": "2024-12-01", "to": "2025-02-28" },
  "currency": "IDR",
  "total_expense_minor": 9100000,
  "by_category": [
    { "category_id": "c_makanan", "name": "Makanan & Minuman",
      "amount_minor": 3400000, "share_percent": 37.4,
      "previous_amount_minor": 2900000, "change_percent": 17.2,
      "trend": "up" }
  ],
  "insights": {
    "available": true,
    "items": [
      { "text": "Pengeluaran Makanan & Minuman naik 17,2% dibanding periode sebelumnya.", "basis": "deterministic" }
    ]
  }
}
```

Bidang `basis` membedakan wawasan yang berasal dari perhitungan kode (`deterministic`) dan yang berasal dari narasi AI (`ai`). Ini supaya jelas mana yang boleh dipercaya sebagai angka.

### 6.9 Prediksi arus kas

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/api/v1/forecast/cashflow` | Prediksi (`?horizon=30d` / `60d` / `90d`) |
| `GET` | `/api/v1/forecast/recurring` | Pola berulang yang terdeteksi |
| `POST` | `/api/v1/forecast/recurring/{id}/confirm` | Konfirmasi pola berulang |
| `GET` | `/api/v1/forecast/history` | Prediksi lama vs kenyataan (uji akurasi) |

Contoh jawaban saat data belum cukup:

```json
{
  "status": "insufficient_data",
  "message": "Data belum cukup untuk membuat prediksi. Prediksi memerlukan minimal 2 bulan data transaksi. Saat ini Anda baru memiliki 3 minggu data.",
  "data_months_available": 0.7,
  "data_months_required": 2,
  "estimated_ready_date": "2025-04-20"
}
```

Contoh jawaban saat data cukup:

```json
{
  "status": "ok",
  "horizon": { "from": "2025-03-15", "to": "2025-04-14", "days": 30 },
  "currency": "IDR",
  "data_months_used": 4,
  "scenarios": {
    "pessimistic": { "net_minor": -450000,  "end_balance_minor": 11800000 },
    "expected":    { "net_minor":  750000,  "end_balance_minor": 12950000 },
    "optimistic":  { "net_minor": 2100000,  "end_balance_minor": 14300000 }
  },
  "assumptions": [
    "Gaji bulanan Rp 5.000.000 masuk setiap tanggal 25 (berdasarkan 4 bulan terakhir).",
    "Pengeluaran harian rata-rata Rp 105.000 dihitung dari 120 hari terakhir.",
    "Belum termasuk transaksi tak terduga seperti biaya kesehatan darurat."
  ],
  "warnings": [],
  "narrative": {
    "available": true,
    "text": "Dengan pola saat ini, saldo Anda akhir bulan depan diperkirakan sekitar Rp 12.950.000, dengan rentang antara Rp 11.800.000 dan Rp 14.300.000."
  },
  "calculated_by": "app",
  "method": "recurring_plus_average"
}
```

Bidang `assumptions` **wajib ada** setiap kali `status` bernilai `ok`. Prediksi tanpa asumsi yang jelas adalah prediksi yang menyesatkan.

### 6.10 Ekspor & data pribadi

| Method | Alamat | Fungsi |
|---|---|---|
| `GET` | `/api/v1/export/transactions.csv` | Ekspor transaksi (CSV) |
| `POST` | `/api/v1/export/backup` | Minta berkas cadangan (JSON) |
| `DELETE` | `/api/v1/account` | Hapus akun beserta seluruh datanya |

Hak pengguna atas datanya sendiri adalah bagian dari desain, bukan tambahan belakangan.

---

## 7. Rancangan AI

### 7.1 Peran AI — dan batasnya

AI dipakai untuk **dua hal saja**:

1. **Ekstraksi** — mengubah kalimat bebas menjadi kandidat terstruktur.
2. **Ringkasan naratif** — mengubah angka yang sudah dihitung menjadi kalimat yang enak dibaca.

AI **tidak** dipakai untuk: menghitung saldo, menghitung total, memprediksi arus kas, memilih kategori tanpa daftar, memutuskan kapan transaksi disimpan, atau menulis ke database.

### 7.2 Alur AI dalam satu gambar

```
Teks pengguna
     │
     ▼
┌─────────────────┐
│ 1. PROMPT       │  Kirim: teks + daftar kategori pengguna + tanggal hari ini
│    EKSTRAKSI    │  Minta: JSON dengan bentuk yang sudah ditentukan
└────────┬────────┘
         ▼
┌─────────────────┐
│ 2. KANDIDAT     │  { type, amount_text, category_guess, date_text, confidence }
│    (JSON)       │  ⚠️ BELUM DIPERCAYA — hanya usulan
└────────┬────────┘
         ▼
┌─────────────────────────────────────────────┐
│ 3. VALIDASI DETERMINISTIK (kode, bukan AI)  │
│   • cek skema JSON                          │
│   • parse jumlah dari teks ("5rb" → 5000)   │
│   • cek jenis valid                         │
│   • normalisasi tanggal ke zona waktu       │
│   • cocokkan kategori ke daftar milik user  │
│   • cek batas wajar jumlah                  │
│   • cek duplikat                            │
└────────┬────────────────────────────────────┘
         ▼
    ┌────┴─────┐
    │  Ambigu? │
    └────┬─────┘
     ya  │  tidak
    ┌────┘    └────┐
    ▼              ▼
┌─────────┐   ┌──────────────────────┐
│ KLARIFI-│   │ KONFIRMASI PENGGUNA  │
│ KASI    │   │ (tampilkan kandidat) │
│ (tanya) │   └──────────┬───────────┘
└────┬────┘              │
     │ jawaban            │ setuju
     └──────► ulangi      ▼
              langkah 3  ┌────────────┐
                         │ SIMPAN DB  │  ← hanya kode yang menyimpan
                         └────────────┘
```

### 7.3 Prompt ekstraksi (rancangan)

Prompt ditulis dalam bahasa Inggris untuk kestabilan keluaran model, tetapi **semua contoh isinya bahasa Indonesia** karena itu yang akan dimasukkan pengguna.

**System prompt (rancangan):**

```
You extract structured transaction data from Indonesian free text.
You are a PARSER, not a calculator and not an accountant.

RULES:
- Output ONLY valid JSON matching the schema. No prose, no markdown fences.
- Never compute totals, balances, or conversions. Copy the amount as text.
- Choose category ONLY from the provided list. If nothing fits, use null.
- Never invent a date. If no date is mentioned, return null.
- If the text is not a transaction at all, return {"is_transaction": false}.
- If you are unsure about a field, return null for that field. Do not guess.
- Amount text: return the amount EXACTLY as written ("5rb", "50.000", "5 juta").
```

**User prompt (rancangan):**

```
Today is 2025-03-14 (Asia/Jakarta). User currency: IDR.
Available categories: [{"id":"c_makanan","name":"Makanan & Minuman","kind":"expense"}, ...]

Text: "beli bakso 5000"
```

**Skema keluaran yang diminta:**

```json
{
  "is_transaction": true,
  "type": "expense",
  "amount_text": "5000",
  "currency": "IDR",
  "category_guess": "Makanan & Minuman",
  "date_text": null,
  "merchant": "bakso",
  "description": "beli bakso",
  "confidence": 0.94
}
```

**Mengapa jumlah dikembalikan sebagai teks (`amount_text`), bukan angka:** supaya AI tidak pernah melakukan aritmetika. Kalau AI mengembalikan angka, ada risiko model "membantu" dengan mengubah `5 juta` menjadi `5000000` secara salah, atau mengubah `50.000` menjadi `50`. Parser angka ada di kode, diuji, dan hasilnya bisa diprediksi.

### 7.4 Validasi deterministik (rincian)

Semua ini kode Python biasa, dengan tes. Tidak ada AI di sini.

| Pemeriksaan | Aturan | Kalau gagal |
|---|---|---|
| Skema JSON | Bentuk keluaran AI harus sesuai | Buang kandidat, tawarkan input manual |
| Jumlah | Parser kode: `"5rb"` → 5000, `"5 juta"` → 5.000.000, `"50.000"` → 50.000, `"50,000"` → 50.000 | Tanya jumlah ke pengguna |
| Batas wajar | `0 < amount_minor <= 1.000.000.000.000` (1 triliun) | Tanya konfirmasi, karena kemungkinan salah ketik |
| Jenis | Harus `income` atau `expense` | Tanya |
| Tanggal | Ubah ke tanggal nyata; tidak boleh lebih dari 1 hari di masa depan | Tanya |
| Kategori | Harus ada di daftar kategori milik pengguna | Tanya, atau tawarkan buat kategori baru |
| Akun | Harus milik pengguna dan tidak diarsipkan | Pakai akun default, atau tanya |
| Duplikat | Jumlah sama + tanggal sama + jenis sama dalam rentang 24 jam | Beri peringatan, minta konfirmasi |

**Aturan `confidence`:** angka keyakinan dari AI **hanya dipakai untuk mengurutkan prioritas pertanyaan**, bukan untuk memutuskan otomatis. Transaksi dengan keyakinan 0,99 tetap harus dikonfirmasi pengguna. Ini prinsip nomor 4.

### 7.5 Aturan klarifikasi — kapan bertanya

Aplikasi bertanya kalau **salah satu** kondisi ini benar:

1. `amount_text` kosong atau tidak bisa diuraikan jadi angka.
2. `type` kosong atau bukan pemasukan/pengeluaran.
3. `category_guess` kosong atau tidak ada di daftar kategori pengguna.
4. `date_text` ada tetapi tidak bisa diuraikan.
5. Jumlah mencurigakan (di luar batas wajar, atau jauh di atas kebiasaan pengguna).
6. Teks memuat lebih dari satu transaksi (`"beli bakso 5000 dan bensin 50rb"`) → tawarkan memisah.
7. Terdeteksi kemungkinan duplikat.

Aplikasi **tidak** bertanya kalau semuanya jelas. Terlalu banyak pertanyaan membuat pengguna berhenti memakai aplikasi. Pertanyaan disusun: paling banyak satu pertanyaan per bidang, dan diurutkan dari yang paling penting.

### 7.6 Ringkasan naratif

Untuk ringkasan, prompt berbeda dan masukannya berbeda: **hanya angka yang sudah dihitung kode** yang dikirim.

```
You write short, friendly summaries in simple Indonesian for a personal
finance app user who is not an accountant.

RULES:
- Use ONLY the numbers given below. Never compute new numbers.
- Never invent figures, percentages, or dates.
- Maximum 3 sentences. Plain language, no jargon.
- Use Indonesian number formatting (Rp 1.250.000).
- If a figure is missing, do not mention it at all.
- Do not give investment advice.
```

Kalau ringkasan gagal dibuat, dashboard tetap tampil tanpa ringkasan. **Angka tidak pernah bergantung pada AI.**

### 7.7 Pagar pengaman AI

| Risiko | Pengaman |
|---|---|
| AI mengembalikan JSON rusak | Skema diperiksa; kalau gagal, coba sekali lagi, lalu jatuh ke input manual |
| AI mengarang kategori | Kategori hanya boleh dari daftar yang dikirim backend |
| AI mengarang angka | Jumlah dikirim sebagai teks dan di-parse kode; ringkasan dilarang menghitung |
| AI lambat / kuota habis | Batas waktu (timeout) singkat; aplikasi tetap jalan tanpa fitur AI |
| Biaya membengkak | Batas jumlah permintaan per hari per pengguna (`LLM_MAX_REQUESTS_PER_DAY`) |
| Data pribadi terkirim ke luar | Hanya teks transaksi yang dikirim, bukan seluruh riwayat. Tidak ada nama, email, atau nomor rekening dalam prompt |
| Prompt injection dari teks pengguna | Teks pengguna diperlakukan sebagai data, bukan perintah; keluaran tetap divalidasi skema |
| Perubahan model AI | Versi model dipatok di konfigurasi; ada tes kontrak yang gagal kalau bentuk keluaran berubah |

### 7.8 Pilihan model & penyedia

Model AI yang dipakai: **Gemini**, dengan id model yang dipatok di
`GEMINI_MODEL` (nilai bawaan sekarang: `gemini-3.5-flash-lite`).

Hasil pemeriksaan dokumentasi resmi Google (lihat bagian 13.4 dan Lampiran B):

| Hal | Hasil pemeriksaan |
|---|---|
| Model yang dipakai | `gemini-3.5-flash-lite` — stabil, paling murah di kelas Flash, dan direkomendasikan Google untuk proyek baru menggantikan model Flash lama |
| Model lama | `gemini-2.0-flash` (nilai lama di `.env.example`) **sudah tidak tersedia** untuk panggilan API biasa. `gemini-2.5-flash` sudah deprecated (permintaannya dialihkan ke `gemini-3.5-flash-lite`) |
| Harga | Standar: $0,30 per 1 juta token input dan $2,50 per 1 juta token output. Batch/Flex: $0,15 dan $1,25 |
| Gratis | Tier gratis ada dan tidak mengenakan biaya token (tapi baca catatan penggunaan data di bawah) |
| Terms penggunaan data | **Tier gratis:** isi yang dikirim dan jawaban yang dihasilkan boleh dipakai Google untuk menyediakan layanan, memperbaiki produk, dan mengembangkan ML — kadang juga dibaca pemeriksa manusia. **Tier berbayar:** prompt dan jawaban **tidak** dipakai untuk memperbaiki produk; hanya disimpan untuk jangka waktu terbatas demi keselamatan |
| Batas laju | Batas kuota gratis berlaku per model dan per proyek; angka per model berubah dari waktu ke waktu, jadi batas harian di aplikasi (`LLM_MAX_REQUESTS_PER_DAY`) tetap dipakai sebagai pagar pengaman |

> ⚠️ **Catatan jujur untuk pengguna:** di tier gratis, teks transaksi yang dikirim bisa dibaca pemeriksa manusia Google. Untuk data keuangan pribadi yang sungguhan, disarankan memakai **tier berbayar** (biayanya sangat kecil: satu permintaan ekstraksi berbiaya di bawah satu sen). Hanya kalimat transaksi yang dikirim — bukan riwayat, nama, email, atau nomor rekening.

Rancangan harus tetap bisa jalan **tanpa AI sama sekali** — input manual selalu tersedia sebagai jalan terakhir.

Catatan implementasi (Tahap 9):

- Lapisan AI ada di `app/ai/`: `client.py` (pemanggilan Gemini + penanganan kegagalan), `prompts.py` (prompt ekstraksi dan ringkasan), `schemas.py` (bentuk kandidat + skema Structured Output), `check.py` (pemeriksaan manual dari baris perintah).
- **Tidak ada satu pun angka uang yang diambil dari keluaran AI.** AI mengembalikan `amount_text` sebagai teks, lalu `app/services/money_parser.py` menguraikannya. Kalau uraiannya gagal, aplikasi bertanya — bukan menebak.
- Kategori yang dikembalikan AI **wajib** ada di daftar kategori milik pengguna (dicocokkan di `app/services/extraction_service.py`). Kategori di luar daftar itu tidak pernah lolos ke kandidat akhir.
- `POST /api/v1/transactions/parse` **tidak menyimpan apa pun**. Ia mengembalikan kandidat dan daftar pertanyaan klarifikasi; penyimpanan tetap lewat `POST /api/v1/transactions` setelah pengguna mengonfirmasi.
- Batas harian dihitung dari `audit_log` (entitas `ai_parse`), jadi batasnya berlaku lintas restart aplikasi dan lintas instance. Permintaan yang **gagal** pun tetap terhitung, karena dicatat sebelum AI dipanggil.
- Semua kegagalan AI (kunci ditolak, kuota habis, layanan mati, keluaran rusak) diterjemahkan jadi kode `AI_UNAVAILABLE`, dengan pesan yang selalu menawarkan input manual.
- `app/ai/schemas.py` memuat skema Structured Output untuk Gemini (`responseSchema`), jadi keluaran model bentuknya dijaga dan dicek lagi di kode.
- Ringkasan naratif dashboard (`narrative`) **belum** diisi AI. Prompt ringkasannya sudah ada di `app/ai/prompts.py`, dan isinya akan diisi bersama tahap insight AI (Tahap 14–15), supaya batas pemakaian harian tidak bentrok dengan kuota ekstraksi.

---

## 8. Keamanan dan privasi

Data keuangan adalah data paling pribadi yang dimiliki seseorang. Bagian ini menjelaskan cara melindunginya.

### 8.1 Kata sandi dan token

| Aspek | Keputusan | Alasan |
|---|---|---|
| Hash kata sandi | **Argon2id** | Algoritma modern yang dirancang lambat, sehingga sulit dipecahkan paksa. Lebih baik daripada MD5/SHA yang cepat. |
| Kata sandi asli | **Tidak pernah disimpan** | Hanya hash-nya |
| Access token | JWT, masa berlaku pendek (`ACCESS_TOKEN_EXPIRE_MINUTES`, contoh 30 menit) | Kalau dicuri, masa pakainya singkat |
| Refresh token | Masa berlaku lebih panjang (`REFRESH_TOKEN_EXPIRE_DAYS`, contoh 14 hari), **jti**-nya disimpan di tabel `refresh_tokens` dan **bisa dicabut** | Memungkinkan logout paksa dan pencabutan sesi |
| Penyimpanan token di Android | `flutter_secure_storage` (Keystore Android) | Terenkripsi oleh sistem, tidak bisa dibaca aplikasi lain |
| Algoritma JWT | Ditetapkan di kode (`HS256`), tidak menerima `alg` dari klien | Mencegah serangan yang mengubah algoritma |
| Pustaka JWT | **PyJWT** (dipilih Tahap 4) | Ringkas, tidak butuh pustaka `cryptography` untuk HS256 |
| Klaim token | `sub` (id pengguna), `exp`, `iat`, `jti`, `type` | `jti` memungkinkan pencabutan token tertentu |
| Yang disimpan di database | **hanya `jti`**, bukan tokennya | Kalau isi database bocor, token yang bisa dipakai tidak langsung ikut bocor |
| Rotasi refresh token | Setiap penukaran **mencabut** token lama dan menerbitkan yang baru | Token lama tidak bisa dipakai dua kali; kalau bocor, hanya bisa dipakai sekali |
| Panjang `SECRET_KEY` | Minimal 32 byte (standar HMAC-SHA256) | Kunci pendek membuat token lebih mudah ditebak |
| Sesi setelah ganti kata sandi | **Semua** sesi lain dicabut | Orang mengganti kata sandi justru karena menduga akunnya dibobol — sesi penyerang harus ikut mati |

Aturan penting: **setiap endpoint data wajib memeriksa bahwa data yang diminta milik pengguna yang sedang masuk.** Ini disebut pemeriksaan kepemilikan. Tanpa ini, pengguna A bisa membaca transaksi pengguna B hanya dengan menebak id. Ini kesalahan paling umum pada API dan akan diuji khusus.

### 8.2 Transportasi dan penyimpanan

| Aspek | Keputusan |
|---|---|
| Transportasi | HTTPS wajib. Di pengembangan lokal boleh HTTP, tetapi tidak pernah di perangkat nyata |
| Rahasia | Hanya di `.env` (tidak pernah masuk git). `.env.example` hanya berisi nama variabel tanpa nilai |
| Kunci AI | Hanya di backend. Tidak pernah dikirim ke Flutter |
| Database | SQLite di pengembangan tanpa enkripsi; PostgreSQL saat rilis |
| Enkripsi perangkat | Bergantung pada enkripsi penyimpanan Android bawaan |

**Batasan yang jujur:** SQLite di pengembangan tidak terenkripsi. Kalau nanti aplikasi dipakai di perangkat bersama, perlu dipertimbangkan enkripsi database di sisi server. Ini dicatat sebagai risiko (bagian 12), bukan diabaikan.

### 8.3 Pembatasan akses dan penyalahgunaan

| Mekanisme | Rencana |
|---|---|
| Pembatasan laju (rate limit) | Per pengguna dan per IP, terutama untuk endpoint AI (mahal) dan login (rawan tebakan) |
| Kunci akun sementara | Setelah beberapa kali gagal masuk berturut-turut |
| Validasi masukan | Skema Pydantic menolak data yang tidak sesuai bentuk |
| Batas ukuran berkas audio | Mencegah pengiriman berkas raksasa |
| Batas panjang teks | Mencegah teks sangat panjang yang membengkakkan biaya AI |
| CORS | Hanya mengizinkan asal yang dikenal |
| Pesan error | Tidak membocorkan detail teknis (nama tabel, jejak kode) ke pengguna |

### 8.4 Privasi — apa yang keluar dari perangkat

Ini bagian yang paling sering dilupakan aplikasi keuangan berbasis AI. Karena itu ditulis eksplisit.

| Data | Dikirim ke LLM? | Keterangan |
|---|---|---|
| Teks transaksi yang sedang diinput | **Ya** (hanya kalimat itu) | Perlu untuk ekstraksi |
| Audio suara | **Tidak** (mode lokal) | Diproses offline dengan faster-whisper |
| Audio suara (mode Gemini) | Ya, kalau pengguna memilih mode online | Harus ada pemberitahuan jelas |
| Riwayat transaksi lengkap | **Tidak** | Tidak pernah dikirim ke LLM |
| Angka untuk ringkasan | Ya, **hanya angka yang diperlukan** | Tanpa nama, email, atau identitas |
| Email, kata sandi, token | **Tidak pernah** | |
| Nomor rekening | **Tidak pernah** | Nama akun boleh ("Dompet"), nomor rekening tidak |

Prinsipnya: **kirim sesedikit mungkin, dan beri tahu pengguna.** Aplikasi akan menampilkan pemberitahuan sederhana bahwa input teks diproses oleh layanan AI pihak ketiga, sehingga pengguna bisa memilih input manual kalau tidak nyaman.

### 8.5 Hak pengguna atas datanya

| Hak | Cara |
|---|---|
| Melihat datanya | Dashboard dan daftar transaksi |
| Membawa datanya | Ekspor CSV (`/export/transactions.csv`) |
| Menghapus datanya | `DELETE /api/v1/account` — menghapus akun dan seluruh datanya |
| Memakai tanpa AI | Input manual selalu tersedia |

### 8.6 Catatan audit

Tabel `audit_log` mencatat kejadian penting: masuk, perubahan data, ekspor, penghapusan. Berguna untuk menjawab pertanyaan "kok saldo saya berubah?" dan untuk menyelidiki kalau ada masalah. Isi log disaring — tidak ada kata sandi, token, atau kunci API.

---

## 9. Strategi pengujian

### 9.1 Piramida pengujian

```
        ▲  sedikit, lambat, paling mirip kenyataan
       ╱ ╲
      ╱E2E╲         Uji ujung-ke-ujung: input teks → tersimpan → muncul di dashboard
     ╱─────╲
    ╱ Widget╲       Uji tampilan Flutter: form, tombol, pesan error
   ╱─────────╲
  ╱ Integrasi ╲     Uji API + database nyata (SQLite sementara)
 ╱─────────────╲
╱  Unit (paling  ╲  Uji perhitungan uang, parser angka, validasi — cepat & banyak
╲   banyak)      ╱
 ╲──────────────╱
  ▼
```

Alasannya: perhitungan uang adalah bagian paling berbahaya kalau salah, dan paling murah diuji sebagai unit. Jadi tes unit dibuat paling banyak.

### 9.2 Tes unit — bagian yang wajib ada

**Parser jumlah uang** (ini yang paling penting, karena salah di sini merusak semua angka):

| Masukan | Harapan |
|---|---|
| `"5000"` | `5000` |
| `"5.000"` | `5000` |
| `"50.000"` | `50000` |
| `"5rb"`, `"5 rb"`, `"5ribu"` | `5000` |
| `"50rb"` | `50000` |
| `"5jt"`, `"5 juta"`, `"5juta"` | `5000000` |
| `"1,5 juta"` | `1500000` |
| `"Rp 25.000"` | `25000` |
| `"seribu"`, `"dua ribu"` | `1000`, `2000` |
| `"5.000.000,50"` | perlu keputusan: rupiah tanpa sen → `5000000` dengan catatan pembulatan |
| `"abc"`, `""`, `"0"`, `"-5000"` | ditolak dengan pesan jelas |
| `"9999999999999999"` | ditolak (di luar batas wajar) |

**Perhitungan** (`Decimal`, bukan `float`):
- Penjumlahan dan pengurangan banyak transaksi tidak menghasilkan galat pembulatan.
- Saldo = saldo awal + pemasukan − pengeluaran, diuji dengan angka besar dan banyak baris.
- Total per kategori = jumlah transaksinya.
- Perbandingan periode: pembagian nol ditangani (tidak boleh error).
- Konversi `Decimal` → `amount_minor` (bilangan bulat) tidak kehilangan nilai.

**Validasi**:
- Setiap aturan di tabel 7.4 punya tes benar dan tes salah.
- Tanggal di masa depan ditolak.
- Transaksi milik pengguna lain tidak bisa diakses.

**Keamanan**:
- Hash Argon2 bisa diverifikasi, dan hash berbeda untuk kata sandi yang sama (karena *salt*).
- Token kedaluwarsa ditolak.
- Token dengan tanda tangan salah ditolak.
- Token pengguna A tidak bisa membaca data pengguna B.

### 9.3 Tes kontrak AI

Karena keluaran AI bisa berubah tanpa pemberitahuan (penyedia memperbarui model), perlu tes yang memeriksa **bentuk** keluaran:

- Kandidat yang dikembalikan selalu bisa diuraikan sebagai JSON sesuai skema.
- Kategori yang dikembalikan selalu ada di daftar yang dikirim (atau `null`).
- `amount_text` tidak pernah berupa angka hasil hitungan.
- Kalau model mengembalikan JSON rusak, kode jatuh ke jalur cadangan dengan rapi (tidak error ke pengguna).

Tes ini memakai **contoh keluaran yang disimpan** (bukan memanggil AI sungguhan) supaya bisa dijalankan tanpa internet dan tanpa biaya. Panggilan AI sungguhan hanya untuk pemeriksaan manual, bukan bagian dari tes otomatis.

### 9.4 Tes integrasi API

- Alur lengkap: daftar → masuk → buat akun → parse teks → konfirmasi → tersimpan → muncul di dashboard.
- `POST /transactions` tanpa `confirm: true` **tidak** menyimpan sebagai `saved`.
- Dua permintaan dengan `Idempotency-Key` sama hanya membuat satu transaksi.
- Paginasi dan filter mengembalikan hasil yang benar.
- Pengguna A tidak bisa melihat, mengubah, atau menghapus data pengguna B.
- Database sementara dibersihkan antar tes supaya hasilnya tidak saling mempengaruhi.

### 9.5 Tes Flutter

- Form input menolak masukan kosong atau bukan angka.
- Layar konfirmasi menampilkan jumlah dengan format rupiah yang benar.
- Saat AI tidak tersedia, aplikasi menampilkan pilihan input manual (tidak macet).
- Saat data belum cukup, dashboard menampilkan pesan "data belum cukup" — bukan angka nol yang menyesatkan.
- Token kedaluwarsa memicu penyegaran token, bukan layar error.

### 9.6 Uji ujung-ke-ujung (E2E)

Skenario yang harus lulus sebelum rilis:

1. Pengguna baru mencatat 3 transaksi lewat teks → dashboard menampilkan angka yang benar.
2. Input `"beli bakso 5000"` → kandidat muncul → dikonfirmasi → tersimpan.
3. Input `"bayar 50rb"` (tanpa keterangan) → aplikasi bertanya kategori → dijawab → tersimpan.
4. Input lewat suara → teks muncul → dikoreksi → tersimpan.
5. Prediksi diminta saat data belum cukup → muncul "data belum cukup", bukan angka.
6. Prediksi diminta saat data cukup → muncul asumsi dan tiga skenario.
7. AI dimatikan → input manual tetap bisa menyimpan transaksi.

### 9.7 Cara menjalankan

| Perintah | Fungsi |
|---|---|
| `pytest` | Seluruh tes backend |
| `pytest --cov=app` | Tes beserta cakupan kode |
| `ruff check .` | Pemeriksa gaya dan kesalahan umum Python |
| `mypy app` | Pemeriksa tipe (membantu mencegah bug) |
| `flutter test` | Tes Flutter |
| `flutter analyze` | Pemeriksa kode Dart |

Aturan proyek: **tes dan lint harus lulus sebelum commit.** Kalau ada tes yang gagal, itu dilaporkan apa adanya — tidak disembunyikan dan tidak dikarang lulus.

### 9.8 Target cakupan

| Bagian | Target cakupan tes |
|---|---|
| Perhitungan uang & parser jumlah | **100%** — tidak ada toleransi di sini |
| Validasi & aturan status | ≥ 90% |
| Endpoint API | ≥ 80% |
| Tampilan Flutter | Alur utama saja |

Angka target ini adalah sasaran, bukan janji. Kalau tidak tercapai, dilaporkan apa adanya.

---

## 10. Pendekatan deployment (cara memasang & menjalankan)

### 10.1 Kondisi lingkungan saat ini (hasil pemeriksaan Tahap 0)

Ini fakta yang sudah diperiksa, bukan perkiraan:

| Perangkat | Status |
|---|---|
| Python | 3.14.3 — tersedia |
| Node.js | v24.14.0 — tersedia |
| Flutter | 3.50.3 stable, Dart 3.14.3 — tersedia |
| Git | 2.53 — tersedia |
| Docker | 29.7.2 — tersedia |
| **Java / JDK** | **TIDAK ADA** |
| **PostgreSQL / psql** | **TIDAK ADA** |

**Dampak JDK tidak ada:** build aplikasi Android **akan gagal**. JDK (atau Android Studio yang membawa JDK) harus dipasang sebelum Tahap 12. Ini bukan masalah yang bisa dilewati.

**Dampak PostgreSQL tidak ada:** memakai SQLite untuk sementara memang pilihan yang tepat, dan rencana pindah ke PostgreSQL saat rilis tetap berlaku.

### 10.2 Menjalankan di komputer sendiri (pengembangan)

Rencana langkahnya:

```bash
# 1. Buat lingkungan Python terpisah (venv = kotak terisolasi untuk paket proyek)
python -m venv .venv

# 2. Aktifkan (Windows PowerShell)
.venv\Scripts\Activate.ps1

# 3. Pasang dependensi backend
pip install -r requirements.txt

# 4. Siapkan konfigurasi
cp .env.example .env      # lalu isi nilainya

# 5. Jalankan migrasi database
alembic upgrade head

# 6. Jalankan server
uvicorn app.main:app --reload
```

Backend akan tersedia di `http://127.0.0.1:8000`, dengan dokumentasi API otomatis di `/docs` (disediakan FastAPI).

Untuk Flutter:

```bash
cd mobile
flutter pub get
flutter run
```

Catatan: menjalankan Flutter di emulator Android memerlukan JDK/Android Studio. Untuk sementara, backend bisa diuji tanpa Flutter sama sekali lewat `/docs` atau `pytest`.

### 10.3 Struktur folder yang direncanakan

```
finance-intelligence/
├── .env.example
├── .gitignore
├── README.md
├── ARCHITECTURE.md
├── ROADMAP.md
├── requirements.txt
├── pyproject.toml            # konfigurasi ruff, mypy, pytest
├── alembic.ini
├── app/                      # backend FastAPI
│   ├── main.py               # titik masuk aplikasi
│   ├── core/                 # konfigurasi, keamanan, logging
│   ├── api/v1/               # rute endpoint
│   ├── models/               # tabel database
│   ├── schemas/              # bentuk data JSON
│   ├── services/             # aturan bisnis & perhitungan uang
│   ├── repositories/         # satu-satunya yang menyentuh database
│   ├── ai/                   # prompt & pemanggilan LLM
│   └── stt/                  # transkripsi suara
├── alembic/versions/         # berkas migrasi database
├── tests/                    # tes backend
├── mobile/                   # aplikasi Flutter
│   ├── lib/
│   │   ├── main.dart
│   │   ├── core/             # tema, konfigurasi, penanganan error
│   │   ├── data/             # klien API, model, penyimpanan token
│   │   ├── features/         # per modul: dashboard, input, analisis, prediksi
│   │   └── widgets/          # komponen tampilan bersama
│   └── test/                 # tes Flutter
└── data/                     # berkas database SQLite (tidak masuk git)
```

### 10.4 Rencana rilis

| Tahap | Database | Backend | Aplikasi |
|---|---|---|---|
| Pengembangan | SQLite lokal | Dijalankan di komputer sendiri | Emulator Android |
| Uji coba pribadi | SQLite atau PostgreSQL lokal | Dijalankan sendiri | Perangkat Android sendiri |
| Rilis | PostgreSQL | Hosting (pilihan belum ditentukan) | Play Store |

> ⚠️ **Perlu diverifikasi:** opsi hosting backend (penyedia, harga, wilayah), dan biaya Play Store, **belum diverifikasi**. Angka tidak ditulis sebagai fakta sampai diperiksa langsung. Yang perlu diingat: backend harus berada di wilayah yang memberi latensi wajar untuk pengguna Indonesia, dan biaya hosting bukan nol kalau aplikasi dipakai orang lain.

### 10.5 Pindah dari SQLite ke PostgreSQL

Supaya perpindahan ini murah, aturan berikut berlaku sejak awal:

- Semua query lewat lapisan repositori (tidak ada SQL yang tersebar).
- Memakai ORM (SQLAlchemy) sehingga sintaks tidak terikat satu database.
- Menghindari fitur khusus SQLite.
- Tipe kolom dipilih yang ada di kedua database.
- Migrasi Alembic diuji di kedua database sebelum rilis.

### 10.6 Cadangan

| Data | Cara |
|---|---|
| Database SQLite | Salin berkas `data/finance.db` (dalam keadaan server berhenti) |
| Database PostgreSQL | `pg_dump` terjadwal |
| Data pengguna | Ekspor CSV/JSON dari aplikasi |

**Cadangan belum otomatis pada tahap awal.** Ini keterbatasan yang harus disadari: kalau berkas database hilang sebelum ada pencadangan otomatis, data hilang. Pencadangan otomatis masuk lingkup Tahap 17.

---

## 11. Daftar dependensi

> ⚠️ **Nomor versi paket Python sudah dipatok** di `requirements.txt` — bukan tebakan, melainkan versi yang benar-benar terpasang dan teruji pada Python 3.14.3 (Tahap 2). Nomor versi paket **Flutter** belum dipatok; itu diperiksa di Tahap 12 dengan `flutter pub add`, supaya tidak menuliskan versi yang belum diperiksa.

### 11.1 Backend (Python)

Versi yang sudah terpasang dan teruji ada di `requirements.txt`. Tabel berikut menjelaskan **untuk apa** setiap paket dipakai.

| Paket | Fungsi | Status |
|---|---|---|
| `fastapi` | Kerangka API | ✅ Terpasang (Tahap 2) |
| `uvicorn[standard]` | Server yang menjalankan FastAPI | ✅ Terpasang (Tahap 2) |
| `pydantic` + `pydantic-settings` | Validasi data & pembacaan konfigurasi dari `.env` | ✅ Terpasang (Tahap 2) |
| `sqlalchemy` | ORM — jembatan antara kode Python dan database | ✅ Terpasang (Tahap 3) |
| `alembic` | Migrasi database (perubahan skema yang terkendali) | ✅ Terpasang (Tahap 3) |
| `argon2-cffi` | Hash kata sandi Argon2id | ✅ Terpasang (Tahap 4) |
| `pyjwt` | Membuat & memeriksa JWT — **dipilih** pada Tahap 4 (ringkas, tanpa butuh `cryptography` untuk HS256) | ✅ Terpasang (Tahap 4) |
| `email-validator` | Validasi alamat email untuk Pydantic | ✅ Terpasang (Tahap 4) |
| `python-multipart` | Menerima unggahan berkas (audio) | ✅ Terpasang (Tahap 11) |
| `httpx` | Memanggil API Gemini | ✅ Terpasang (Tahap 2, dipakai juga oleh TestClient) |
| `faster-whisper` | Transkripsi suara lokal | ✅ Terpasang (Tahap 11) |
| `python-dateutil` | Penguraian tanggal dalam bahasa alami | Belum (Tahap 9) |
| `pytest`, `pytest-cov` | Pengujian | ✅ Terpasang (Tahap 2) |
| `ruff` | Lint & format | ✅ Terpasang (Tahap 2) |
| `mypy` | Pemeriksa tipe | ✅ Terpasang (Tahap 2) |
| `psycopg[binary]` | Driver PostgreSQL (untuk saat rilis) | Belum (Tahap 17) |

**Catatan soal Python 3.14 — sudah diverifikasi (Tahap 2, 2026-02-15):** kekhawatiran bahwa sebagian paket belum mendukung Python 3.14 **ternyata tidak terjadi**. Seluruh dependensi backend terpasang dan berjalan di Python 3.14.3 pada mesin pengembangan; semua wheel berlabel `cp314` atau `py3-none-any`, sehingga tidak ada yang perlu dikompilasi dari sumber. Versi yang terpasang dan teruji dipatok di `requirements.txt`. Kalau di mesin lain nanti muncul masalah pemasangan, jalan keluarnya tetap sama: memakai versi paket yang lebih baru, atau menyiapkan venv Python 3.12/3.13.

**Catatan ukuran (sudah diverifikasi, Tahap 11):** `faster-whisper` mengunduh berkas model yang ukurannya berbeda-beda per pilihan model. Ukuran yang benar (dicek langsung ke Hugging Face): `tiny` 76 MB, `base` 145 MB, `small` 484 MB, `medium` 1.528 GB, `large-v3` 3.087 GB. Bawaan aplikasi adalah `small` (484 MB). Model diunduh sekali lalu di-cache; setelah itu mode lokal jalan tanpa internet.

### 11.2 Aplikasi Flutter

| Paket | Fungsi |
|---|---|
| `dio` atau `http` | Memanggil API backend — **pilih satu saat implementasi** |
| `flutter_secure_storage` | Menyimpan token dengan aman |
| `provider` / `riverpod` / `bloc` | Pengelolaan keadaan aplikasi — **pilihan ditentukan di Tahap 12** |
| `fl_chart` | Grafik untuk dashboard dan analisis |
| `intl` | Format angka & tanggal bahasa Indonesia |
| `record` atau `flutter_sound` | Merekam suara |
| `permission_handler` | Meminta izin mikrofon |
| `go_router` | Navigasi antar layar |
| `mocktail` | Alat bantu pengujian |

### 11.3 Layanan luar

| Layanan | Fungsi | Biaya |
|---|---|---|
| Gemini API | Ekstraksi teks & ringkasan | **Perlu diverifikasi** |
| faster-whisper | Suara ke teks | Gratis (berjalan lokal) |

---

## 12. Risiko dan cara menanganinya

Setiap risiko ditulis beserta tingkat dampaknya dan langkah nyata untuk menguranginya. Risiko yang tidak punya penanganan ditulis apa adanya — bukan disembunyikan.

### 12.1 Risiko teknis

| # | Risiko | Dampak | Kemungkinan | Penanganan |
|---|---|---|---|---|
| R1 | **JDK belum terpasang** — build Android gagal | Tinggi | Pasti terjadi | Pasang JDK/Android Studio sebelum Tahap 12. Pekerjaan backend tidak terpengaruh dan bisa jalan lebih dulu |
| R2 | **Ekstraksi AI salah** (jumlah atau kategori keliru) | Tinggi | Sedang | Jumlah di-parse kode (bukan AI); semua transaksi wajib dikonfirmasi pengguna; `raw_input` disimpan untuk perbaikan |
| R3 | **AI mengembalikan JSON rusak** | Sedang | Sedang | Validasi skema + satu kali coba ulang + jalur cadangan input manual |
| R4 | **STT salah dengar** bahasa Indonesia (angka terutama) | Tinggi | Sedang-tinggi | Teks transkripsi selalu ditampilkan dulu untuk dikoreksi; jumlah tetap divalidasi kode; mode lokal tidak bergantung internet |
| R5 | **Biaya AI membengkak** | Sedang | Sedang | Batas permintaan harian; batas panjang teks; AI hanya untuk ekstraksi & ringkasan; aplikasi tetap berguna tanpa AI |
| R6 | **Prediksi menyesatkan** pengguna | Tinggi | Sedang | Minimal 2–3 bulan data; asumsi wajib ditampilkan; tiga skenario (bukan satu angka); prediksi disimpan untuk diukur akurasinya; peringatan defisit ditulis jelas |
| R7 | **Paket Python belum siap untuk Python 3.14** | Sedang | Sedang | ✅ **Tidak terjadi** — diverifikasi Tahap 2: seluruh dependensi backend berjalan di Python 3.14.3. Kalau muncul di mesin lain, siapkan venv Python 3.12/3.13 |
| R8 | **Pindah SQLite → PostgreSQL memunculkan bug** | Sedang | Rendah-sedang | Semua lewat ORM; migrasi diuji di kedua database sebelum rilis |
| R9 | **Perhitungan uang salah** | **Sangat tinggi** | Rendah | `Decimal` (bukan `float`); bilangan bulat di database; tes cakupan 100% untuk perhitungan; semua rumus di satu tempat |
| R10 | **Model AI berubah perilaku** tanpa pemberitahuan | Sedang | Sedang | Versi model dipatok; tes kontrak bentuk keluaran; jalur cadangan selalu ada |

### 12.2 Risiko keamanan & privasi

| # | Risiko | Dampak | Penanganan |
|---|---|---|---|
| R11 | Kunci API AI bocor | Tinggi | Kunci hanya di backend (`.env`); tidak pernah di aplikasi Flutter; `.env` masuk `.gitignore` |
| R12 | Pengguna A membaca data pengguna B | **Sangat tinggi** | Pemeriksaan kepemilikan di setiap endpoint; tes khusus untuk ini |
| R13 | Token dicuri | Tinggi | Masa berlaku pendek; refresh token bisa dicabut; penyimpanan aman di Android |
| R14 | Data keuangan terkirim ke pihak ketiga | Tinggi | Hanya teks transaksi yang dikirim; STT lokal sebagai default; pemberitahuan jelas ke pengguna |
| R15 | Database hilang tanpa cadangan | **Sangat tinggi** | Ekspor tersedia sejak awal; pencadangan otomatis di Tahap 17. **Sampai itu, risiko ini terbuka** |
| R16 | SQLite tidak terenkripsi | Sedang | Diterima untuk pemakaian pribadi; ditinjau ulang kalau aplikasi dipakai bersama |

### 12.3 Risiko produk

| # | Risiko | Dampak | Penanganan |
|---|---|---|---|
| R17 | Terlalu banyak pertanyaan klarifikasi → pengguna bosan | Tinggi | Batasi pertanyaan (maksimal satu per bidang); hanya bertanya saat benar-benar ambigu; ingat pilihan pengguna sebelumnya |
| R18 | Prediksi tidak akurat pada data sedikit | Sedang | Ambang minimal 2–3 bulan; tampilkan "data belum cukup" bila kurang |
| R19 | Lingkup melebar (fitur bertambah terus) | Sedang | Roadmap dikunci; fitur di luar lingkup harus disetujui dulu |
| R20 | Kategori bawaan tidak cocok dengan kebiasaan orang Indonesia | Sedang | Kategori bawaan dibuat bisa diubah & ditambah; daftar awal akan ditinjau saat dipakai |

### 12.4 Risiko yang secara sadar diterima

Ditulis supaya jelas, bukan karena diabaikan:

1. **SQLite tanpa enkripsi** pada tahap pengembangan.
2. **Belum ada pencadangan otomatis** sampai Tahap 17.
3. **Satu pengguna dulu** — belum ada dukungan banyak pengguna dalam satu akun (misalnya pasangan suami-istri).
4. **Hanya rupiah** yang dioptimalkan; mata uang lain belum diuji.
5. **Tidak ada sinkronisasi lintas perangkat** pada tahap awal.

---

## 13. Pertimbangan biaya

### 13.1 Prinsip

Sasaran yang disepakati: **pembangunan dan pemakaian pribadi bisa Rp 0.** Berbayar hanya kalau aplikasi dipakai banyak orang, atau untuk biaya sekali seperti Play Store.

### 13.2 Rincian

| Bagian | Perkiraan biaya | Status |
|---|---|---|
| Pengembangan (komputer sendiri) | Rp 0 | Pasti |
| Python, FastAPI, SQLAlchemy, Alembic | Rp 0 (open source) | Pasti |
| Flutter & Dart | Rp 0 (open source) | Pasti |
| SQLite | Rp 0 | Pasti |
| faster-whisper (suara ke teks) | Rp 0 — berjalan di komputer/perangkat sendiri | Pasti, tanpa biaya lisensi |
| Gemini API | **Perlu diverifikasi** | Kuota gratis dan harga berbayar **belum diverifikasi** |
| Hosting backend | **Perlu diverifikasi** | Rp 0 selama dijalankan di komputer sendiri |
| PostgreSQL | Rp 0 (open source); hosting bisa berbayar | **Perlu diverifikasi** |
| Google Play Store | **Perlu diverifikasi** | Ada biaya pendaftaran pengembang; besarannya **belum diverifikasi** |
| Domain (opsional) | **Perlu diverifikasi** | Tidak wajib untuk pemakaian pribadi |

### 13.3 Pengendali biaya yang sudah dirancang

| Pengendali | Cara kerja |
|---|---|
| AI hanya untuk dua hal | Ekstraksi & ringkasan. Bukan untuk dashboard, analisis, atau prediksi |
| Batas permintaan harian | `LLM_MAX_REQUESTS_PER_DAY` di `.env` |
| STT lokal sebagai default | Tidak ada biaya per menit audio |
| Ringkasan dibuat sekali | Disimpan, tidak dihitung ulang setiap kali dashboard dibuka |
| Aplikasi tetap berguna tanpa AI | Tidak ada ketergantungan yang memaksa membayar |
| Perhitungan di sisi aplikasi | Tidak ada biaya API untuk menghitung angka |

### 13.4 Yang harus diperiksa sebelum Tahap 9

Supaya tidak ada kejutan biaya, hal-hal berikut diperiksa langsung di dokumentasi resmi penyedia **sebelum** menulis kode AI. **Pemeriksaan ini sudah dilakukan (Tahap 9).** Sumber: `https://aistudio.google.com/docs/pricing`, `.../docs/models`, `.../docs/rate-limits`, `.../docs/terms`.

1. **Nama model yang tersedia dan cocok untuk tugas ekstraksi.** Dipakai `gemini-3.5-flash-lite`: stabil, paling murah di kelas Flash, dan direkomendasikan Google untuk proyek baru. Model lama `gemini-2.0-flash` **sudah tidak tersedia** untuk panggilan API biasa, jadi nilai lamanya di `.env.example` diganti.
2. **Besaran kuota gratis.** Ada tier gratis tanpa biaya token untuk model Flash. Batas kuota gratis per model per proyek tidak diambil sebagai angka tetap di sini karena berubah dari waktu ke waktu; sebagai gantinya aplikasi memakai batas sendiri (`LLM_MAX_REQUESTS_PER_DAY`) yang bisa diprediksi dan diuji.
3. **Batas kecepatan.** Batas kuota gratis berlaku per model per proyek (permintaan per menit dan per hari). Karena angkanya per model, batas sendiri di aplikasi dipakai sebagai pagar pengaman yang stabil.
4. **Harga kalau kuota habis.** Standar $0,30 per 1 juta token input dan $2,50 per 1 juta token output; Batch/Flex $0,15 dan $1,25. Satu permintaan ekstraksi berbiaya di bawah satu sen, jadi 200 permintaan sehari tetap masuk akal.
5. **Ketentuan penggunaan data.** Tier gratis: isi yang dikirim dan jawaban yang dihasilkan boleh dipakai Google untuk menyediakan layanan, memperbaiki produk, dan mengembangkan produk/jasa Google sendiri; secara spesifik, dokumen ini menyatakan bahwa pemeriksa manusia *dapat* membaca, memberi anotasi, dan memproses input serta output API, dan pengguna diminta untuk tidak mengirim informasi sensitif, rahasia, atau pribadi. Istilah retensi umum tidak disebutkan untuk layanan gratis ( grounding dengan Search/Maps disimpan 30 hari). Tier berbayar: Google menyatakan tidak memakai prompt maupun jawaban pengguna untuk memperbaiki produknya; prompt dan jawaban hanya dicatat untuk jangka waktu terbatas demi penanganan kebijakan keselamatan dan kewajiban hukum, dan bisa disimpan sementara atau di-cache di negara mana pun. Untuk EEA, Swiss, dan Inggris, ketentuan data tier berbayar juga berlaku untuk kuota gratis di Gemini API.
6. **Konsekuensi untuk aplikasi ini.** Karena tier gratis bisa dibaca pemeriksa manusia, teks transaksi yang dikirim tidak boleh berisi hal yang sensitif. Aplikasi hanya mengirim kalimat transaksi — bukan riwayat, nama, email, atau nomor rekening. Untuk penggunaan sungguhan, disarankan tier berbayar; biayanya sangat kecil.

Kalau hasil pemeriksaan menunjukkan biaya yang tidak terjangkau, pilihan yang tersedia: memakai model lebih kecil, memakai AI hanya untuk ringkasan (ekstraksi memakai aturan kode), atau menonaktifkan fitur AI sama sekali — aplikasi tetap berfungsi dengan input manual. **Hasilnya: biaya tidak menghalangi, jadi tahap ini dilanjutkan.**

---

## Lampiran A — Ringkasan keputusan arsitektur

| # | Keputusan | Alasan singkat |
|---|---|---|
| 1 | Flutter untuk Android | Satu basis kode, hasil native, gratis |
| 2 | FastAPI untuk backend | Ringan, dokumentasi API otomatis, cocok dengan Python untuk perhitungan |
| 3 | SQLite dulu, PostgreSQL saat rilis | SQLite tidak butuh instalasi; PostgreSQL lebih kuat untuk banyak pengguna |
| 4 | Uang disimpan sebagai bilangan bulat (`amount_minor BIGINT`) | Menghindari galat pembulatan bilangan pecahan |
| 5 | Perhitungan memakai `Decimal` | Presisi tepat untuk uang |
| 6 | AI hanya ekstraksi & ringkasan | AI tidak dapat dijamin benar; perhitungan harus dapat diprediksi |
| 7 | Jumlah dikembalikan AI sebagai **teks**, bukan angka | Mencegah AI melakukan aritmetika |
| 8 | Semua transaksi wajib dikonfirmasi | Prinsip "tidak ada transaksi tanpa konfirmasi" |
| 9 | Empat status transaksi | Jejak yang jelas dari usulan sampai tersimpan |
| 10 | Saldo tidak disimpan, selalu dihitung | Menghindari saldo tidak sinkron |
| 11 | faster-whisper lokal sebagai STT default | Gratis, offline, privasi lebih baik |
| 12 | Prediksi butuh minimal 2–3 bulan data | Menghindari angka karangan |
| 13 | Tiga lapisan backend (API / layanan / repositori) | Perhitungan uang terpisah dari HTTP dan SQL, sehingga mudah diuji |
| 14 | Prediksi disimpan & dibandingkan kenyataan | Supaya akurasi bisa diukur, bukan diklaim |
| 15 | Tiga skenario prediksi (pesimis/wajar/optimis) | Kejujuran soal ketidakpastian |
| 16 | Rupiah tanpa sen | Sesuai kenyataan pemakaian di Indonesia |

---

## Lampiran B — Daftar hal yang perlu diverifikasi

Dikumpulkan di satu tempat supaya tidak terlupa. **Tidak satu pun angka di bawah ini boleh disajikan sebagai fakta sebelum diperiksa langsung.**

| # | Yang perlu diverifikasi | Kapan diperiksa |
|---|---|---|
| 1 | Nama model Gemini yang tersedia dan cocok | ✅ Dicek (Tahap 9): dipakai `gemini-3.5-flash-lite`; `gemini-2.0-flash` sudah tidak tersedia untuk panggilan API biasa |
| 2 | Kuota gratis Gemini & syaratnya | ✅ Dicek (Tahap 9): tier gratis ada tanpa biaya token; batas per model tidak dipatok sebagai angka tetap, aplikasi memakai batas sendiri |
| 3 | Harga Gemini kalau kuota habis | ✅ Dicek (Tahap 9): $0,30/1 juta token input dan $2,50/1 juta token output (standar); Batch/Flex setengahnya |
| 4 | Ketentuan penggunaan data Gemini | ✅ Dicek (Tahap 9): tier gratis boleh dibaca pemeriksa manusia dan dipakai untuk pengembangan produk; tier berbayar tidak dipakai untuk memperbaiki produk |
| 5 | Ukuran & kecepatan model faster-whisper | ✅ Dicek (Tahap 11): ukuran model `tiny` 76 MB, `base` 145 MB, `small` 484 MB, `medium` 1.528 GB, `large-v3` 3.087 GB; bawaan `small`; model di-cache setelah unduhan pertama |
| 6 | Apakah `faster-whisper` berjalan lancar di Python 3.14 | ✅ Dicek (Tahap 11): `faster-whisper 1.2.1` + `av 19.1.0` + `ctranslate2 4.9.4` jalan di Python 3.14.3. Catatan: `faster-whisper 1.2.1` memanggil `av.open(..., metadata_errors=...)` yang sudah dihapus di `av 19.x`, jadi backend mendekode audio sendiri (`app/stt/whisper_local.py::_decode_audio`) |
| 7 | Versi paket Python & Flutter yang benar-benar tersedia | ✅ Paket Python **sudah** dipatok di `requirements.txt` (Tahap 2). Paket Flutter diperiksa di Tahap 12 |
| 8 | Biaya pendaftaran Google Play Store | Tahap 17 |
| 9 | Opsi & harga hosting backend | Tahap 17 |
| 10 | Ketersediaan JDK/Android Studio | Sebelum Tahap 12 |
| 11 | Apakah format CSV yang diekspor cocok untuk aplikasi keuangan populer | Tahap 17 |
| 12 | Ketentuan privasi Play Store untuk data keuangan | Tahap 17 |







