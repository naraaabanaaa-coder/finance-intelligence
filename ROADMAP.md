# Peta Jalan (Roadmap) — Finance Intelligence AI

Dokumen ini adalah **daftar langkah pembangunan** aplikasi, dari Tahap 0 sampai Tahap 17.

Setiap tahap dirancang supaya:
- punya tujuan yang jelas,
- bisa **diuji** (ada cara membuktikan hasilnya benar),
- bisa **di-commit sendiri** (tidak menggantung setengah jadi),
- dan **tidak menuntut tahap lain** untuk bisa jalan.

**Cara membaca status:**

| Tanda | Arti |
|---|---|
| ✅ | Selesai dan sudah di-commit |
| 🔄 | Sedang dikerjakan |
| ⬜ | Belum dikerjakan |

**Aturan pengerjaan yang berlaku untuk semua tahap:**

1. Satu tahap dikerjakan sekali jalan — tidak lompat-lompat.
2. Rencana disajikan dan **persetujuan diminta sebelum mengubah file**.
3. Tes dan lint dijalankan **sebelum** commit.
4. Hasil tes dilaporkan apa adanya. Kalau gagal, ditulis gagal.
5. Setiap tahap selesai di-commit dengan pesan bermakna.
6. Fitur di luar lingkup tahap **tidak ditambahkan** tanpa bertanya dulu.

---

## Ikhtisar seluruh tahap

| Tahap | Nama | Status | Commit |
|---|---|---|---|
| 0 | Fondasi proyek | ✅ Selesai | `8870c96` |
| 1 | Dokumen arsitektur & roadmap | ✅ Selesai | `422bede` |
| 2 | Kerangka backend FastAPI | ✅ Selesai | `083d0eb` |
| 3 | Database & migrasi awal | ✅ Selesai | `737b2a0` |
| 4 | Autentikasi pengguna | ✅ Selesai | `d568839` |
| 5 | Akun & kategori | ✅ Selesai | `e575d81` |
| 6 | Transaksi manual | ✅ Selesai | `878cda8` |
| 7 | Mesin perhitungan deterministik | ✅ Selesai | `7e57529` |
| 8 | Endpoint dashboard | ✅ Selesai | `c487ecc` |
| 9 | Lapisan AI ekstraksi | ✅ Selesai | `f953d3c` |
| 10 | Klarifikasi, konfirmasi, duplikat | ✅ Selesai | `723ad67` |
| 11 | Suara ke teks (STT lokal) | ✅ Selesai | `10f9bfd` |
| 12 | Kerangka aplikasi Flutter | ✅ Selesai | `9ecb382` |
| 13 | Flutter: input transaksi | ✅ Selesai | `008bceb` |
| 14 | Flutter: dashboard & grafik | ⬜ Belum | — |
| 15 | Analisis pengeluaran | ⬜ Belum | — |
| 16 | Prediksi arus kas | ⬜ Belum | — |
| 17 | Pengerasan rilis | ⬜ Belum | — |

### Catatan urutan

Urutan di atas sesuai kesepakatan, dengan dua penyesuaian yang punya alasan teknis:

1. **Tahap 7 (mesin hitung) didahulukan** sebelum Tahap 8 (dashboard) dan Tahap 9 (lapisan AI). Alasannya: dashboard dan validasi hasil AI sama-sama membutuhkan perhitungan yang sudah teruji. Membangunnya sekali di depan lebih murah daripada memperbaiki dua tempat belakangan.
2. **Tahap 11 (STT) dikerjakan sebelum Tahap 12–14 (Flutter).** Alasannya: supaya backend sudah bisa menerima dan memproses suara pada saat aplikasi Android mulai dibangun. Kalau urutannya dibalik, pekerjaan Flutter akan terhenti menunggu backend.

### Prasyarat yang harus dipenuhi sebelum tahap tertentu

| Prasyarat | Dibutuhkan sejak tahap | Status saat ini |
|---|---|---|
| Python (tersedia: 3.14.3) | Tahap 2 | ✅ Ada |
| Git (tersedia: 2.53) | Tahap 2 | ✅ Ada |
| **JDK / Android Studio** | **Tahap 12** | ✅ Ada (`C:\Program Files\Android\Android Studio\jbr`, OpenJDK 25.0.4.1, Android SDK di `Local\Android\Sdk`) |
| Perangkat atau emulator Android | Tahap 12 | Belum diperiksa (`flutter run` belum dijalankan) |
| Kunci API Gemini (opsional, untuk Tahap 9) | Tahap 9 | Belum ada — pemeriksaan manual belum bisa dijalankan |
| PostgreSQL | Tahap 17 | ❌ Belum ada (tidak menghalangi) |

> ⚠️ **JDK belum terpasang.** Build Android **akan gagal** tanpa itu. Harus dipasang sebelum Tahap 12. Tahap 2–11 (backend) tidak terpengaruh dan bisa dikerjakan lebih dulu.

---

## Tahap 0 — Fondasi proyek ✅

**Status:** Selesai — commit `8870c96` "Tahap 0: fondasi proyek Finance Intelligence AI"

**Tujuan:** Menyiapkan kerangka repository supaya pekerjaan berikutnya punya tempat yang rapi dan tidak ada rahasia yang tidak sengaja ter-commit.

**Lingkup:**
- Membuat repository git dan branch `main`.
- `.gitignore` untuk Python, Flutter/Dart, Android, `.env`, venv, dan berkas `*.db`.
- `.env.example` berisi nama variabel tanpa nilai rahasia.
- `README.md` berisi ringkasan produk, aturan wajib, dan rencana teknologi.

**File terpengaruh:** `.gitignore`, `.env.example`, `README.md`

**Perintah yang dijalankan:**
```bash
git init
git add .gitignore .env.example README.md
git commit -m "Tahap 0: fondasi proyek Finance Intelligence AI"
```

**Hasil yang diharapkan:** Repository bersih, tiga berkas fondasi ada, tidak ada kode aplikasi.

**Kriteria terima:**
- [x] `.gitignore` menutup `.env`, venv, `*.db`, berkas build Flutter/Android
- [x] `.env.example` tidak memuat satu pun nilai rahasia asli
- [x] `README.md` menjelaskan produk dan aturan wajib
- [x] `git status` bersih di branch `main`
- [x] Commit `8870c96` ada

---

## Tahap 1 — Dokumen arsitektur & roadmap ✅

**Status:** Selesai — commit `422bede` "Tahap 1: dokumen arsitektur dan roadmap"

**Tujuan:** Menuliskan seluruh rancangan sebelum menulis kode, supaya keputusan teknis bisa ditinjau dan disetujui lebih dulu — bukan ditemukan di tengah pembangunan.

**Lingkup:**
- `ARCHITECTURE.md` — arsitektur lengkap (13 bagian + 2 lampiran).
- `ROADMAP.md` — dokumen ini.
- `README.md` diperbarui agar menautkan kedua dokumen.

**File terpengaruh:** `ARCHITECTURE.md` (baru), `ROADMAP.md` (baru), `README.md` (diubah)

**Perintah yang dijalankan:**
```bash
git add ARCHITECTURE.md ROADMAP.md README.md
git commit -m "Tahap 1: dokumen arsitektur dan roadmap"
```

**Hasil yang diharapkan:** Dua dokumen lengkap di repo, README menautkannya, tidak ada kode aplikasi.

**Kriteria terima:**
- [x] `ARCHITECTURE.md` memuat seluruh 13 bagian yang disetujui
- [x] `ROADMAP.md` memuat Tahap 0–17, masing-masing dengan tujuan, lingkup, file, perintah, hasil, dan kriteria terima
- [x] `README.md` menautkan kedua dokumen
- [x] Tidak ada kode aplikasi yang ditambahkan
- [x] Tidak ada angka kuota/harga yang disajikan sebagai fakta tanpa penanda "perlu diverifikasi"
- [x] Commit dibuat dengan pesan `Tahap 1: dokumen arsitektur dan roadmap`

**Batasan tahap ini:** Dokumen hanya rancangan. Sebagian isi (versi paket, nama model AI, harga) sengaja dibiarkan terbuka dan wajib diverifikasi pada tahap terkait.

---

## Tahap 2 — Kerangka backend FastAPI ✅

**Status:** Selesai — commit `083d0eb` "Tahap 2: kerangka backend FastAPI"

**Tujuan:** Membuat backend yang bisa dijalankan dan menjawab pemeriksaan kesehatan, sebagai tempat menempelkan seluruh fitur berikutnya.

**Lingkup:**
- Struktur folder `app/` sesuai rancangan (bagian 10.3 arsitektur).
- `app/main.py` — membuat aplikasi FastAPI.
- `app/core/config.py` — membaca `.env` lewat `pydantic-settings`.
- Endpoint `GET /health` dan `GET /api/v1/health`.
- Logging dasar dan penanganan error seragam sesuai bentuk di bagian 6.2 arsitektur.
- `requirements.txt`, `pyproject.toml` (konfigurasi ruff, mypy, pytest).
- `tests/test_health.py`.

**Tidak termasuk:** database, autentikasi, AI. Ini murni kerangka.

**File terpengaruh:** `app/main.py`, `app/core/config.py`, `app/core/logging.py`, `app/api/v1/__init__.py`, `requirements.txt`, `pyproject.toml`, `tests/test_health.py`, `README.md` (bagian cara menjalankan)

**Perintah yang dijalankan:**
```bash
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
ruff check .
uvicorn app.main:app --reload
curl http://127.0.0.1:8000/health
```

**Hasil yang diharapkan:** Server berjalan, `/health` menjawab `{"status":"ok"}`, `/docs` bisa dibuka, tes dan lint lulus.

**Kriteria terima:**
- [x] `pytest` lulus tanpa kegagalan
- [x] `ruff check .` tidak menemukan masalah
- [x] `GET /health` menjawab status ok
- [x] `/docs` menampilkan dokumentasi API
- [x] Konfigurasi terbaca dari `.env`; tidak ada rahasia di dalam kode
- [x] Error yang tidak tertangani menghasilkan bentuk JSON seragam, bukan jejak kode mentah
- [x] Versi paket yang dipasang dicatat di `requirements.txt` (bukan tebakan)

**Catatan risiko — SELESAI:** Risiko R7 (paket belum mendukung Python 3.14) ternyata **tidak terjadi**. Seluruh dependensi terpasang dan berjalan di Python 3.14.3; semua wheel berlabel `cp314` atau `py3-none-any`. Tidak perlu venv Python 3.12/3.13.

**Hasil tes yang benar-benar dijalankan:** `pytest` 14 lulus, `ruff check .` bersih, `ruff format --check .` bersih, `mypy app` bersih, dan uvicorn sungguhan menjawab `GET /health` → 200, `/api/v1/health` → 200, `/docs` → 200, alamat salah → 404 dengan bentuk error seragam.

**Pesan commit:** `Tahap 2: kerangka backend FastAPI`

---

## Tahap 3 — Database & migrasi awal ✅

**Status:** Selesai — commit `737b2a0` "Tahap 3: skema database dan migrasi awal"

**Tujuan:** Mewujudkan skema database yang sudah dirancang, dengan cara perubahan skema yang terkendali (migrasi).

**Lingkup:**
- Sambungan database di `app/core/database.py`.
- Model SQLAlchemy untuk 8 tabel: `users`, `accounts`, `categories`, `transactions`, `clarifications`, `recurring_rules`, `forecasts`, `audit_log`.
  (Tahap 4 menambah satu tabel lagi: `refresh_tokens`.)
- Alembic disiapkan (`alembic.ini`, `alembic/env.py`).
- Satu migrasi awal yang membuat seluruh tabel + indeks + kunci asing.
- `tests/test_models.py` — menguji batasan skema.
- Skrip kecil untuk mengisi kategori bawaan (data awal, bukan fitur).

**File terpengaruh:** `app/models/*.py`, `app/core/database.py`, `alembic.ini`, `alembic/env.py`, `alembic/versions/0001_initial.py`, `tests/test_models.py`, `app/seed/categories.py`

**Perintah yang dijalankan:**
```bash
alembic revision --autogenerate -m "skema awal"
alembic upgrade head
alembic downgrade -1 && alembic upgrade head   # uji migrasi bolak-balik
pytest
```

**Hasil yang diharapkan:** Berkas `data/finance.db` terbentuk dengan 8 tabel, migrasi bisa naik dan turun tanpa error.

> **Catatan:** jumlah tabel di atas (8) berlaku untuk Tahap 3. Pada Tahap 4 ditambah satu tabel lagi, `refresh_tokens`, lewat migrasi `0002`. Sekarang totalnya 9 tabel.

**Kriteria terima:**
- [x] `alembic upgrade head` membuat seluruh tabel sesuai rancangan
- [x] `alembic downgrade -1` lalu `upgrade head` berjalan tanpa error (migrasi bisa dibatalkan)
- [x] `amount_minor` bertipe bilangan bulat, **bukan** pecahan
- [x] Seluruh kunci asing dan indeks dari bagian 5.3 arsitektur ada
- [x] Tidak ada kolom saldo tersimpan di `accounts` (saldo dihitung)
- [x] `data/*.db` tidak masuk git
- [x] Kategori bawaan bahasa Indonesia bisa dimuat
- [x] Tes lulus

**Pesan commit:** `Tahap 3: skema database dan migrasi awal`

---

## Tahap 4 — Autentikasi pengguna ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 4: autentikasi JWT dan Argon2"

**Tujuan:** Pengguna bisa mendaftar, masuk, dan tetap masuk dengan aman. Setiap data terikat pada satu pengguna.

**Lingkup:**
- Hash kata sandi Argon2id (`argon2-cffi`).
- Penerbitan dan pemeriksaan JWT (access + refresh) memakai **PyJWT** — dipilih karena ringkas dan tidak butuh pustaka `cryptography` untuk HS256.
- Endpoint: `register`, `login`, `refresh`, `logout`, `me` (GET & PATCH), `change-password`.
- Ketergantungan (dependency) FastAPI `get_current_user` untuk mengambil pengguna yang sedang masuk.
- Aturan kekuatan kata sandi dan pesan dalam bahasa Indonesia.
- Tabel `refresh_tokens` (migrasi `0002`) supaya refresh token bisa dicabut.
- Normalisasi email ke huruf kecil.
- `tests/test_auth.py` — 34 tes.

**File terpengaruh:** `app/core/security.py`, `app/api/v1/auth.py`, `app/api/deps.py`, `app/schemas/auth.py`, `app/services/auth_service.py`, `app/repositories/user_repository.py`, `app/models/refresh_token.py`, `alembic/versions/0002_tabel_refresh_token.py`, `tests/test_auth.py`, `tests/conftest.py`, `requirements.txt`, `.env.example`

**Perintah yang dijalankan:**
```bash
alembic upgrade head
pytest tests/test_auth.py -v
ruff check .
mypy app
```

**Hasil yang diharapkan:** Daftar dan masuk berhasil, token bisa disegarkan, token lama bisa dicabut.

**Kriteria terima:**
- [x] Kata sandi disimpan sebagai hash Argon2id; tidak ada kata sandi asli di database maupun log
- [x] Dua pengguna dengan kata sandi sama menghasilkan hash berbeda (ada *salt*)
- [x] Access token kedaluwarsa ditolak dengan kode `UNAUTHORIZED`
- [x] Token dengan tanda tangan salah ditolak
- [x] Refresh token bisa dicabut dan setelah dicabut tidak berlaku lagi
- [x] Pesan gagal masuk tidak membedakan "email tidak ada" dan "sandi salah"
- [x] Endpoint data tanpa token ditolak
- [x] Tes lulus

**Keputusan tambahan yang diambil di tahap ini:**
- **Rotasi refresh token** — setiap penukaran mencabut token lama. Token lama hanya bisa dipakai satu kali.
- **Yang disimpan di database hanya `jti`**, bukan tokennya. Kalau isi database bocor, token yang bisa dipakai tidak ikut bocor.
- **Ganti kata sandi mencabut seluruh sesi lain** — orang mengganti kata sandi justru karena menduga akunnya dibobol.
- **Waktu jawaban dibuat sama** untuk email tidak terdaftar dan sandi salah (hash palsu tetap diverifikasi), supaya selisih waktu tidak bisa dipakai menebak email terdaftar.
- **`SECRET_KEY` minimal 32 byte** — standar HMAC-SHA256. Nilai contoh di `.env.example` diperbarui agar memenuhi syarat ini.

**Pesan commit:** `Tahap 4: autentikasi JWT dan Argon2`

---

## Tahap 5 — Akun & kategori ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 5: akun dan kategori"

**Tujuan:** Pengguna punya wadah uang (dompet, rekening) dan kategori pemasukan/pengeluaran — dua hal yang wajib ada sebelum transaksi bisa dicatat.

**Lingkup:**
- CRUD akun (`accounts`) + arsip.
- CRUD kategori + arsip.
- Kategori bawaan bahasa Indonesia dimuat otomatis saat pengguna baru mendaftar.
- Aturan: akun dan kategori selalu milik satu pengguna (pemeriksaan kepemilikan).
- `tests/test_accounts.py`, `tests/test_categories.py`.

**File terpengaruh:** `app/api/v1/accounts.py`, `app/api/v1/categories.py`, `app/services/*`, `app/repositories/*`, `app/schemas/*`, `app/seed/categories.py`, `tests/*`

**Perintah yang dijalankan:**
```bash
alembic upgrade head
pytest tests/test_accounts.py tests/test_categories.py -v
ruff check .
```

**Hasil yang diharapkan:** Pengguna baru otomatis punya kategori bawaan dan bisa membuat akun pertamanya.

**Kriteria terima:**
- [x] Pengguna baru mendapat kategori bawaan bahasa Indonesia
- [x] Nama akun ganda dalam satu pengguna ditolak dengan pesan jelas
- [x] Akun yang diarsipkan tidak muncul di daftar aktif, tetapi transaksinya tetap ada
- [x] Pengguna A tidak bisa membaca, mengubah, atau mengarsipkan akun/kategori pengguna B
- [x] Kategori bawaan tidak bisa dihapus (hanya bisa diarsipkan)
- [x] Tes lulus

**Pesan commit:** `Tahap 5: akun dan kategori`

---

## Tahap 6 — Transaksi manual ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 6: transaksi manual dengan alur status"

**Tujuan:** Bisa mencatat transaksi lewat formulir manual, dengan validasi dan status yang benar. Ini jalur paling dasar — jalur yang tetap bekerja walau AI mati.

**Lingkup:**
- Endpoint: buat, daftar (dengan filter & paginasi), detail, ubah, hapus, konfirmasi.
- Penerapan alur status: `draft` → `confirmed` → `saved`.
- Validasi: jumlah > 0, di bawah batas wajar, jenis valid, tanggal tidak di masa depan, akun & kategori milik pengguna.
- Pencatatan `raw_input`, `input_method`, `occurred_at` + `occurred_at_utc` + `timezone`.
- `Idempotency-Key` supaya klik ganda tidak membuat dua transaksi.
- Pencatatan ke `audit_log` saat transaksi diubah atau dihapus.
- `tests/test_transactions.py`.

**File terpengaruh:** `app/api/v1/transactions.py`, `app/services/transaction_service.py`, `app/repositories/transaction_repository.py`, `app/repositories/audit_log_repository.py`, `app/schemas/transaction.py`, `app/models/transaction.py`, `alembic/versions/0003_kolom_idempotensi_transaksi.py`, `app/api/v1/__init__.py`, `app/core/exceptions.py`, `tests/test_transactions.py`

**Perintah yang dijalankan:**
```bash
alembic upgrade head
pytest tests/test_transactions.py -v
pytest
ruff check .
ruff format --check .
mypy
```

**Hasil yang diharapkan:** Transaksi bisa disimpan, diubah, dihapus; statusnya benar di setiap langkah.

**Catatan implementasi:**
- Tanggal di masa depan ditolak kalau lebih dari 1 hari ke depan (toleransi sesuai ARCHITECTURE.md bagian 7.4, untuk beda jam perangkat).
- `Idempotency-Key` disimpan pada tabel `transactions` (kolom `idempotency_key` + `idempotency_fingerprint`, indeks unik per pengguna) — ini sebabnya ada migrasi `0003`.
- Kunci yang sama dengan isi sama → transaksi yang sama dikembalikan (tanpa membuat baru); kunci yang sama dengan isi berbeda → 409.
- `POST /transactions/{id}/confirm` tanpa body → langsung `saved`; dengan `{"save": false}` → `confirmed` (sudah disetujui, belum dihitung).
- `app/core/exceptions.py` sedikit diubah: pesan 404 milik backend sendiri (misal "Akun tidak ditemukan.") sekarang diteruskan ke pengguna, bukan diganti pesan umum. Pesan 404 untuk alamat yang tidak dikenal tetap pesan umum.

**Kriteria terima:**
- [x] `POST /transactions` tanpa `confirm: true` menyimpan sebagai `draft`, **bukan** `saved`
- [x] Jumlah `0` atau negatif ditolak dengan pesan bahasa Indonesia
- [x] Jumlah di atas batas wajar ditolak
- [x] Tanggal di masa depan ditolak
- [x] Transaksi dengan kategori milik pengguna lain ditolak
- [x] Dua permintaan dengan `Idempotency-Key` sama hanya membuat satu transaksi
- [x] Filter (tanggal, jenis, kategori, akun, status) dan paginasi bekerja benar
- [x] Setiap perubahan tercatat di `audit_log`
- [x] Tes lulus

**Pesan commit:** `Tahap 6: transaksi manual dengan alur status`

---

## Tahap 7 — Mesin perhitungan deterministik ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 7: mesin perhitungan uang deterministik"

**Tujuan:** Membuat satu tempat terpercaya untuk semua perhitungan uang. Semua fitur lain (dashboard, analisis, prediksi, validasi AI) mengambil angka dari sini.

**Mengapa didahulukan:** Dashboard dan validasi hasil AI sama-sama membutuhkan perhitungan yang sudah teruji. Membangunnya sekali di depan lebih murah daripada memperbaiki di dua tempat belakangan.

**Lingkup:**
- Parser jumlah uang dari teks: `"5rb"` → 5000, `"5 juta"` → 5000000, `"50.000"` → 50000, `"Rp 25.000"` → 25000, angka terbilang (`"seribu"`).
- Perhitungan saldo (saldo awal + pemasukan − pengeluaran) memakai `Decimal`.
- Agregasi: total per periode, total per kategori, perbandingan antar periode.
- Konversi `Decimal` ↔ `amount_minor` (bilangan bulat) tanpa kehilangan nilai.
- Penanganan pembagian nol dan periode kosong.
- **Tes paling lengkap di seluruh proyek** — cakupan 100% untuk modul ini.

**File terpengaruh:** `app/services/money_parser.py`, `app/services/calculator.py`, `app/services/periods.py`, `tests/test_money_parser.py`, `tests/test_calculator.py`, `tests/test_periods.py`, `app/services/transaction_service.py`

**Perintah yang dijalankan:**
```bash
pytest tests/test_money_parser.py tests/test_calculator.py tests/test_periods.py -v
pytest --cov=app.services.money_parser --cov=app.services.calculator --cov=app.services.periods --cov-report=term-missing --cov-fail-under=100
pytest
ruff check .
ruff format --check .
mypy
```

**Hasil yang diharapkan:** Seluruh perhitungan uang terbukti benar oleh tes, termasuk kasus sulit.

**Catatan implementasi:**
- `money_parser.parse_amount(teks) -> Decimal`; masukan yang tidak dimengerti DITOLAK (tidak pernah ditebak).
- Pemisah angka gaya Indonesia: `"50.000"` / `"50,000"` = 50000, `"1,5"` = desimal, `"5.000.000,50"` = 5000000.50.
- Kata angka yang didukung sampai "juta" (pilihan pengguna): satuan 1–10, "sebelas", "dua belas", "puluh", "ratus", "seribu", "juta" — termasuk gabungan seperti "dua juta lima ratus ribu".
- Pembulatan ke satuan terkecil memakai `ROUND_HALF_EVEN` (pilihan pengguna): `"5000000,50"` → `5000000`, sama dengan contoh ARCHITECTURE.md bagian 9.2.
- `calculator` tidak bergantung database: masukannya `AmountRow` (data ringan), jadi bisa diuji penuh sebagai unit.
- Pembagian dengan nol menghasilkan `None` (makna "data belum cukup"), bukan error. Periode tanpa data menghasilkan nol yang jujur.
- `periods` menerima `today` secara terbuka, jadi tesnya tidak bergantung waktu nyata. Alias Indonesia & Inggris sama-sama berlaku ("bulan-ini" / "this-month").
- Batas wajar 1 triliun kini punya satu sumber kebenaran: `money_parser.BATAS_JUMLAH_MAKSIMAL` (dipakai juga oleh `transaction_service`).

**Kriteria terima:**
- [x] Semua masukan di tabel parser (bagian 9.2 arsitektur) punya tes, benar dan salah
- [x] `"5rb"`, `"50rb"`, `"5jt"`, `"1,5 juta"`, `"50.000"`, `"Rp 25.000"` diuraikan dengan benar
- [x] Masukan tidak sah (`"abc"`, `""`, `"0"`, `"-5000"`) ditolak dengan pesan jelas, bukan menghasilkan angka
- [x] Penjumlahan 10.000 transaksi tidak menghasilkan galat pembulatan
- [x] Tidak ada satu pun penggunaan `float` untuk uang (diperiksa lewat pencarian kode)
- [x] Pembagian nol dan periode tanpa data tidak menghasilkan error
- [x] Cakupan tes modul perhitungan **100%**
- [x] `mypy app` lulus

**Pesan commit:** `Tahap 7: mesin perhitungan uang deterministik`

---

## Tahap 8 — Endpoint dashboard ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 8: endpoint dashboard"

**Tujuan:** Aplikasi bisa menampilkan ringkasan keuangan: pemasukan, pengeluaran, arus kas bersih, saldo, dan rincian kategori.

**Lingkup:**
- `GET /dashboard/summary`, `/dashboard/by-category`, `/dashboard/trend`.
- Seluruh angka diambil dari mesin perhitungan Tahap 7 — tidak ada rumus baru di lapisan API.
- Penanda "data belum cukup" untuk perbandingan periode yang belum punya pembanding.
- Struktur jawaban sudah menyediakan tempat untuk ringkasan naratif AI (diisi bersama tahap insight AI, Tahap 14–15).
- `tests/test_dashboard.py`.

**File terpengaruh:** `app/api/v1/dashboard.py`, `app/services/dashboard_service.py`, `app/schemas/dashboard.py`, `app/repositories/transaction_repository.py`, `app/services/periods.py`, `app/api/v1/__init__.py`, `tests/test_dashboard.py`, `tests/test_periods.py`

**Perintah yang dijalankan:**
```bash
pytest tests/test_dashboard.py -v
pytest
ruff check .
ruff format --check .
mypy
```

**Hasil yang diharapkan:** Endpoint dashboard mengembalikan angka yang benar dan jujur soal keterbatasan data.

**Catatan implementasi:**
- `total_balance_minor` = saldo **seluruh akun** pengguna (saldo awal + semua transaksi tersimpan), bukan hanya periode ini — pilihan pengguna, supaya angkanya tidak berubah tiap ganti periode.
- Parameter periode: `?period=bulan-ini` (alias `this_month`, `last_month`, `3_months`, ...) atau `?from=...&to=...`. `from` tanpa `to` ditolak.
- `by-category` menerima `?type=income|expense` (default `expense`) dan mengurutkan dari terbesar.
- `trend` menerima `?granularity=day|week|month`; tanpa itu dipilih otomatis (harian ≤60 hari, mingguan ≤365 hari, bulunan di atasnya). Titik tanpa transaksi tetap dikirim dengan nol supaya grafik tidak bolong.
- `narrative.available` selalu `false` di tahap ini — **tidak ada panggilan AI sama sekali**. `calculated_by: "app"` menandai angka dihitung kode.
- `app/repositories/transaction_repository.py` dapat fungsi `list_saved_transactions()` yang hanya mengambil transaksi berstatus `saved`.
- `app/services/periods.py` dapat alias bergaris bawah (`this_month`, `last_month`, `3_months`, `last_year`) supaya cocok dengan contoh ARCHITECTURE.md bagian 6.7.

**Kriteria terima:**
- [x] Angka dashboard sama persis dengan hasil mesin perhitungan Tahap 7 (diuji dengan data contoh)
- [x] Hanya transaksi berstatus `saved` yang dihitung
- [x] Periode tanpa data mengembalikan nol dengan penjelasan, bukan error
- [x] Perbandingan periode mengembalikan `available: false` bila tidak ada data pembanding
- [x] `GET /dashboard/trend` mengembalikan deret waktu yang bisa langsung digambar
- [x] Tidak ada panggilan AI di tahap ini
- [x] Tes lulus

**Pesan commit:** `Tahap 8: endpoint dashboard`

---

## Tahap 9 — Lapisan AI ekstraksi ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 9: lapisan AI ekstraksi dengan validasi deterministik"

**Tujuan:** Pengguna bisa mengetik kalimat bebas dan mendapat kandidat transaksi terstruktur — dengan AI yang tidak pernah menghitung dan tidak pernah menyimpan.

**Prasyarat yang sudah diperiksa (sumber: dokumentasi resmi Google — `aistudio.google.com/docs/pricing`, `/docs/models`, `/docs/rate-limits`, `/docs/terms`):**
- Nama model: dipakai **`gemini-3.5-flash-lite`** (stabil, termurah di kelas Flash, direkomendasikan untuk proyek baru). Model lama `gemini-2.0-flash` **sudah tidak tersedia** untuk panggilan API biasa, jadi nilai lamanya di `.env.example` diganti.
- Kuota gratis: ada, tanpa biaya token. Batas kuota gratis per model tidak dipatok sebagai angka tetap (berubah dari waktu ke waktu) — aplikasi memakai batas sendiri yang bisa diuji.
- Batas kecepatan: kuota gratis berlaku per model per proyek; aplikasi menutup celahnya dengan `LLM_MAX_REQUESTS_PER_DAY`.
- Harga: $0,30 per 1 juta token input, $2,50 per 1 juta token output (standar); Batch/Flex setengahnya. Satu permintaan ekstraksi berbiaya di bawah satu sen.
- Ketentuan penggunaan data: tier gratis boleh dibaca pemeriksa manusia dan dipakai untuk pengembangan produk; tier berbayar tidak dipakai untuk memperbaiki produk.

**Hasil pemeriksaan biaya: biaya tidak menghalangi, jadi tahap ini dilanjutkan** (sesuai aturan di atas). Catatan jujur untuk pengguna: di tier gratis, kalimat transaksi yang dikirim bisa dibaca pemeriksa manusia Google — untuk data keuangan sungguhan disarankan tier berbayar.

**Lingkup:**
- `app/ai/client.py` — pemanggilan Gemini dengan batas waktu dan penanganan kegagalan.
- `app/ai/prompts.py` — prompt ekstraksi sesuai rancangan bagian 7.3 arsitektur.
- `app/ai/schemas.py` — bentuk kandidat JSON.
- `app/services/extraction_service.py` — validasi deterministik kandidat (bagian 7.4 arsitektur).
- `POST /transactions/parse`.
- Jalur cadangan saat AI gagal: jawab `ai_unavailable` dan tawarkan input manual.
- Batas permintaan harian (`LLM_MAX_REQUESTS_PER_DAY`).
- `tests/test_extraction.py` — memakai contoh keluaran AI yang disimpan, **bukan** panggilan AI sungguhan.

**File terpengaruh:** `app/ai/client.py`, `app/ai/prompts.py`, `app/ai/schemas.py`, `app/services/extraction_service.py`, `app/api/v1/transactions.py`, `app/core/config.py`, `tests/test_extraction.py`, `tests/fixtures/ai_samples/*.json`

**Perintah yang dijalankan:**
```bash
pytest tests/test_extraction.py -v
ruff check .
# Pemeriksaan manual sekali dengan kunci asli (hasilnya dicatat di laporan tahap):
python -m app.ai.check --text "beli bakso 5000"
```

**Hasil yang diharapkan:** Kalimat bahasa Indonesia berubah menjadi kandidat yang sudah divalidasi, siap dikonfirmasi pengguna.

**Catatan implementasi:**
- `app/ai/` berisi empat berkas: `client.py` (pemanggilan Gemini + pemetaan kegagalan ke kode error), `prompts.py` (prompt ekstraksi & ringkasan sesuai bagian 7.3 & 7.6 arsitektur), `schemas.py` (bentuk kandidat + skema Structured Output), dan `check.py` (pemeriksaan manual dari baris perintah).
- Skema keluaran dikunci dengan `responseSchema` Gemini. Kalau API menolaknya, kode mencoba **satu kali** lagi tanpa skema (keluaran tetap JSON dan tetap diperiksa kode).
- Jumlah uang selalu kembali dari AI sebagai **teks** (`amount_text`), lalu di-parse `app/services/money_parser.py`. Kalau uraiannya gagal → aplikasi bertanya, bukan menebak.
- Kategori hasil AI wajib ada di daftar kategori milik pengguna **dan** jenisnya cocok. Kategori asing tidak pernah lolos.
- Tanggal diuraikan kode dari teks (`2025-03-14`, `14/03/2025`, `14 Maret 2025`, `hari ini`, `kemarin`, `3 hari lalu`, `2 minggu lalu`, nama hari). Tanggal yang tidak bisa dimengerti atau lebih dari 1 hari di masa depan → pertanyaan.
- Jumlah yang jauh di atas kebiasaan pengguna (lebih dari 5× rata-rata transaksi sejenis yang tersimpan dalam 30 hari terakhir) → **pertanyaan**, bukan penolakan. Keputusan tetap di pengguna.
- `POST /api/v1/transactions/parse` **tidak menyimpan apa pun** ke database; kandidat dan pertanyaannya dikembalikan ke aplikasi. Penyimpanan tetap lewat `POST /api/v1/transactions` setelah konfirmasi pengguna.
- Batas harian dihitung dari `audit_log` (entitas `ai_parse`), jadi berlaku lintas restart dan lintas instance. Permintaan yang gagal pun terhitung, karena dicatat sebelum AI dipanggil.
- Semua kegagalan AI (kunci ditolak, kuota habis, layanan mati, keluaran rusak) → kode `AI_UNAVAILABLE`, dengan pesan yang selalu menawarkan input manual. HTTP 503 dipetakan ke kode tersebut.
- Pertanyaan klarifikasi dibatasi **maksimal satu per bidang** dan diurutkan dari yang paling penting.

**Kriteria terima:**
- [x] `"beli bakso 5000"` menghasilkan kandidat pengeluaran Rp 5.000 dengan kategori makanan
- [x] `"gaji masuk 5 juta"` menghasilkan kandidat pemasukan Rp 5.000.000
- [x] Jumlah **selalu** di-parse kode; tidak ada angka yang diambil mentah dari AI
- [x] Kategori yang tidak ada di daftar pengguna tidak pernah lolos ke kandidat akhir
- [x] Keluaran AI yang rusak/tidak sesuai skema ditolak, aplikasi tidak error
- [x] Saat AI mati atau kuota habis, endpoint menjawab `ai_unavailable` dan **tidak** menyimpan apa pun
- [x] Tidak ada jalur di mana keluaran AI langsung masuk database
- [x] Batas permintaan harian benar-benar bekerja
- [x] Tes lulus tanpa memanggil AI sungguhan (tanpa biaya, tanpa internet)
- [x] Hasil pemeriksaan manual dengan kunci asli dicatat apa adanya di laporan tahap

**Laporan pemeriksaan manual (dicatat apa adanya):**

Pemeriksaan manual **belum dijalankan** — lingkungan ini tidak punya `GEMINI_API_KEY` yang terisi, jadi tidak ada panggilan API sungguhan yang dibuat. Yang sudah dilakukan:

- Format keluaran Gemini yang dipakai tes diambil dari contoh keluaran model yang disimpan di `tests/fixtures/ai_samples/*.json`.
- Perintah untuk menjalankannya nanti (perlu `.env` berisi kunci):
  ```bash
  python -m app.ai.check --text "beli bakso 5000"
  ```
- Perintah itu menampilkan keluaran mentah AI, hasil validasi kode, dan daftar pertanyaan klarifikasi.

**Catatan ruang lingkup:** ringkasan naratif dashboard (`narrative`) **tidak** diisi pada tahap ini — promptnya sudah ada di `app/ai/prompts.py`, dan isinya akan diisi bersama tahap insight AI (Tahap 14–15) supaya tidak bentrok dengan kuota harian ekstraksi.

**Pesan commit:** `Tahap 9: lapisan AI ekstraksi dengan validasi deterministik`

---

## Tahap 10 — Klarifikasi, konfirmasi, duplikat ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 10: klarifikasi, konfirmasi, dan deteksi duplikat"

**Tujuan:** Menutup celah terakhir sebelum transaksi tersimpan: aplikasi bertanya kalau ambigu, memberi peringatan kalau mirip duplikat, dan hanya menyimpan setelah pengguna setuju.

**Lingkup:**
- Alur `draft` → `needs_clarification` → `confirmed` → `saved` secara penuh.
- Tabel `clarifications` dipakai: pertanyaan dibuat, jawaban disimpan.
- Aturan kapan bertanya (bagian 7.5 arsitektur) — maksimal satu pertanyaan per bidang.
- Deteksi duplikat: jumlah sama + jenis sama + tanggal sama dalam rentang 24 jam.
- Teks dengan lebih dari satu transaksi (`"beli bakso 5000 dan bensin 50rb"`) → tawarkan memisah.
- Pembersihan otomatis draf telantar yang tidak pernah dikonfirmasi.
- `tests/test_clarification.py`, `tests/test_duplicate.py`.

**File terpengaruh:** `app/services/clarification_service.py`, `app/services/duplicate_service.py`, `app/api/v1/transactions.py`, `app/schemas/clarification.py`, `app/schemas/duplicate.py`, `app/services/extraction_service.py`, `app/repositories/transaction_repository.py`, `app/models/clarification.py`, `tests/test_clarification.py`, `tests/test_duplicate.py`

**Perintah yang dijalankan:**
```bash
alembic upgrade head
pytest tests/test_clarification.py tests/test_duplicate.py -v
ruff check .
ruff format --check .
mypy
```

**Hasil yang diharapkan:** Tidak ada transaksi yang bisa tersimpan tanpa jawaban pengguna.

**Catatan implementasi:**
- Endpoint baru `POST /api/v1/transactions/from-text` — jalur lengkap: teks → draf → pertanyaan klarifikasi. Status jawabannya: `ready`, `needs_clarification`, `needs_split`, atau `not_a_transaction`. Endpoint `POST /transactions/parse` (Tahap 9) tetap ada dan tetap **tidak menyimpan apa pun**.
- `app/services/clarification_service.py` adalah satu-satunya sumber aturan "kapan bertanya" (`pertanyaan_untuk()`). Aturan dari Tahap 9 (`extraction_service.validasi_kandidat`) hanya memberi pesan yang lebih informatif; daftar pertanyaannya digabung di `_gabung_pertanyaan()` sehingga **maksimal satu pertanyaan per bidang** tetap terjaga di satu tempat.
- Pertanyaan klarifikasi punya nama field yang sama dengan kolom `clarifications.field`: `amount`, `type`, `category`, `date`, `account`, dan `duplicate`. Field `duplicate` adalah keputusan pengguna ("ini transaksi baru, bukan duplikat"), dijawab `ya`/`tidak`.
- Draf boleh belum lengkap: jumlah `0` dan jenis `unknown` bisa disimpan **sementara** sebagai draf. Aturan "jumlah harus lebih dari nol" dan "jenis harus income/expense" ditegakkan lagi saat konfirmasi, jadi draf yang belum lengkap tidak pernah masuk dashboard.
- `POST /transactions/{id}/confirm` menolak transaksi berstatus `needs_clarification` dengan 409 — tidak ada jalan pintas untuk menyimpan sebelum pertanyaan terjawab.
- Kategori dari kandidat AI dicek ulang terhadap daftar kategori pengguna. Kategori asing (atau yang sudah diarsipkan) dianggap belum pasti → jadi pertanyaan, bukan diam-diam dipakai.
- Deteksi duplikat hanya membandingkan transaksi yang benar-benar sudah ada (`saved` atau `confirmed`). Draf yang belum pernah dikonfirmasi tidak dihitung, jadi pengguna tidak melihat peringatan untuk transaksi yang belum pernah dia setujui.
- Peringatan duplikat **tidak pernah** membatalkan penyimpanan. Dua transaksi serupa tetap bisa disimpan dua kali; yang terjadi hanya pertanyaan tambahan, dan jawabannya tersimpan di `clarifications`.
- Teks multi-transaksi: AI mengembalikan array `transactions`; `extraction_service.pecah_kandidat()` memecahnya, dan tiap bagian divalidasi terpisah. Dua transaksi tidak pernah digabung.
- Draf telantar (status `draft` atau `needs_clarification`, sudah lewat 7 hari) dibersihkan lewat `POST /transactions/drafts/cleanup`, dan juga otomatis setiap kali `/from-text` dipanggil. Draf seperti ini tidak pernah dihitung di mana pun, jadi membersihkannya tidak mengubah angka pengguna.
- Tidak ada perubahan skema database pada tahap ini — tabel `clarifications` sudah ada sejak Tahap 3.

**Kriteria terima:**
- [x] Setiap aturan "kapan bertanya" di bagian 7.5 arsitektur punya tes
- [x] Jumlah transaksi tidak boleh lebih dari satu pertanyaan per bidang
- [x] Transaksi berstatus `needs_clarification` **tidak pernah** muncul di dashboard
- [x] Jawaban pengguna tersimpan di `clarifications` beserta waktunya
- [x] Dua transaksi serupa dalam 24 jam memicu peringatan duplikat (bukan penolakan otomatis)
- [x] Pengguna tetap bisa menyimpan meski ada peringatan duplikat (keputusan ada di pengguna)
- [x] Teks dengan dua transaksi menawarkan pemisahan
- [x] Draf telantar dibersihkan setelah jangka waktu tertentu
- [x] Tes lulus

**Pesan commit:** `Tahap 10: klarifikasi, konfirmasi, dan deteksi duplikat`

---

## Tahap 11 — Suara ke teks (STT lokal) ✅

**Status:** Selesai — commit `10f9bfd` "Tahap 11: transkripsi suara lokal dengan faster-whisper"

**Tujuan:** Pengguna bisa mencatat transaksi dengan berbicara bahasa Indonesia, diproses di komputer sendiri tanpa biaya dan tanpa internet.

**Lingkup:**
- `app/stt/` — pembungkus faster-whisper.
- `POST /transactions/transcribe` — menerima berkas audio, mengembalikan teks.
- Batas ukuran dan format berkas audio.
- Mode `local` (default) dan `gemini` (opsional) sesuai `STT_PROVIDER`.
- Hasil transkripsi **selalu dikembalikan ke pengguna untuk dikoreksi** sebelum diproses jadi kandidat.
- Pemuatan model sekali saja (tidak diulang setiap permintaan).
- `tests/test_stt.py` — memakai berkas audio contoh kecil.

**File terpengaruh:** `app/stt/__init__.py`, `app/stt/base.py`, `app/stt/whisper_local.py`, `app/stt/gemini_stt.py`, `app/services/stt_service.py`, `app/schemas/transcription.py`, `app/api/v1/transactions.py`, `app/core/config.py`, `app/core/exceptions.py`, `tests/test_stt.py`, `tests/fixtures/audio/rekaman_uang.wav`, `tests/fixtures/audio/rekaman_angka.wav`, `requirements.txt`, `pyproject.toml`, `.env.example`

**Perintah yang dijalankan:**
```bash
pip install faster-whisper python-multipart
pytest tests/test_stt.py -v
pytest -q
ruff check .
ruff format --check .
mypy
```

**Hasil yang diharapkan:** Berkas audio bahasa Indonesia berubah menjadi teks yang bisa dikoreksi pengguna.

**Catatan implementasi:**
- Endpoint baru `POST /api/v1/transactions/transcribe` (multipart, field `file`). Endpoint ini **tidak pernah** menyimpan apa pun: jawabannya cuma teks, dan field `saved` selalu `false`. Teks yang sudah dikoreksi pengguna masuk lewat alur biasa (`POST /transactions/from-text`).
- Dua penyedia: `local` (faster-whisper, default, offline) dan `gemini` (opsional, online). Mode Gemini **mengirim berkas audio ke luar perangkat** — karena itu hanya dipakai kalau `STT_PROVIDER=gemini`, dan kuncinya wajib diisi (`GeminiSTT` menolak dengan pesan Indonesia kalau `GEMINI_API_KEY` kosong).
- Batas masukan ditegakkan di `app/services/stt_service.py`: format berkas harus salah satu dari `STT_ALLOWED_EXTENSIONS` (default 8 format audio, termasuk WAV/MP3/M4A/OGG/OPUS/WEBM/FLAC) dan ukuran tidak boleh melebihi `STT_MAX_UPLOAD_BYTES` (default 15 MB). Format salah → **415**, terlalu besar → **413**, kosong → **422**, semuanya dengan pesan bahasa Indonesia.
- Model **dimuat sekali** dan dipakai bersama. Cache-nya di `app/stt/whisper_local.py` dengan kunci (nama model, perangkat, tipe komputasi), jadi permintaan berikutnya tidak mengunduh atau memuat ulang model.
- Decode audio dilakukan sendiri (`_decode_audio`) memakai `av`, lalu larik 16 kHz mono dikirim ke model. Alasannya: `faster-whisper 1.2.1` memanggil `av.open(..., metadata_errors="ignore")`, sedangkan `av 19.x` sudah menghapus parameter itu — decode sendiri membuat backend tidak bergantung pada satu versi `av`.
- Rekaman yang rusak tidak membuat server berhenti: error dari model ditangkap dan diterjemahkan jadi `STTError` 422 ("Berkas audio tidak bisa dibaca…").
- Berkas audio contoh diambil dari dataset **FLEURS** (lisensi CC BY 4.0, `google/fleurs`, bahasa `id_id`): `rekaman_uang.wav` ("Uang dapat ditukar di satu-satunya bank…") dan `rekaman_angka.wav` (mengandung angka 8 dan 30). Keduanya dipangkas heningnya dan tetap mono 16 kHz.
- Tes integrasi dengan model sungguhan memakai model `base` dan **hanya jalan kalau** `STT_RUN_MODEL_TEST=1` diatur (model diunduh sekali dari Hugging Face, ±145 MB). Tes lain memakai model tiruan, jadi tidak butuh internet maupun kunci API.

**Ukuran model faster-whisper yang sebenarnya** (dicek langsung ke Hugging Face, total berkas model):

| Model | Ukuran | Catatan |
|---|---|---|
| `tiny` | 76 MB | paling cepat, paling sering salah dengar |
| `base` | 145 MB | dipakai tes integrasi |
| `small` | 484 MB | **bawaan aplikasi** (`STT_MODEL=small`) |
| `medium` | 1.528 GB | akurat, berat untuk CPU |
| `large-v3` | 3.087 GB | paling akurat, paling berat |

Model diunduh **sekali** dari Hugging Face lalu di-cache; setelah itu mode `local` berjalan tanpa internet. Kalau model belum terunduh, pemakaian pertama butuh koneksi internet — pesan errornya menyebutkan hal itu.

**Kriteria terima:**
- [x] Berkas audio contoh menghasilkan teks yang bisa dibaca (dicek dengan model `base`: "…dapat ditukar di satu-satunya bang di kepulohan yang terletak di standi di seberang Toko FIC West")
- [x] Berkas terlalu besar atau formatnya salah ditolak dengan pesan bahasa Indonesia (413 / 415)
- [x] Berkas rusak tidak membuat server berhenti (error tertangani, 422)
- [x] Model dimuat sekali, bukan setiap permintaan (tes `test_model_dimuat_sekali_saja`)
- [x] Mode `local` berjalan **tanpa internet** setelah model terunduh sekali
- [x] Transkripsi tidak langsung disimpan sebagai transaksi — harus lewat koreksi & konfirmasi (tes `test_endpoint_transkripsi_tidak_menyimpan_transaksi`)
- [x] Paket & model dipasang, ukuran model yang sebenarnya dicatat di atas
- [x] Tes lulus

**Pesan commit:** `Tahap 11: transkripsi suara lokal dengan faster-whisper`

**Batasan:** Mutu transkripsi bergantung pada model dan mutu rekaman. Angka yang salah dengar tetap terlindungi karena teks selalu dikoreksi dulu dan jumlah divalidasi kode. Yang **belum** terbukti: mutu model `small` (bawaan) pada bahasa Indonesia di perangkat keras yang varied — yang diuji hanya model `base` pada satu mesin. Berkas contoh untuk tes diambil dari dataset publik (FLEURS), bukan rekaman suara pribadi.

---

## Tahap 12 — Kerangka aplikasi Flutter ✅

**Status:** Selesai — commit (lihat riwayat git) "Tahap 12: kerangka aplikasi Flutter dan autentikasi"

**Tujuan:** Aplikasi Android bisa dijalankan, punya navigasi dan tema, serta bisa masuk ke akun lewat backend.

**Keputusan teknis yang dipilih di tahap ini:**
- **Navigasi**: `go_router` `18.2.1` — deklaratif, mendukung redirect otomatis berdasarkan status sesi autentikasi.
- **Pengelolaan keadaan**: `provider` `6.1.6` (`ChangeNotifier`) — ringan, minim boilerplate, mudah diuji.
- **HTTP client**: `dio` `5.11.1` — mendukung interceptor `Authorization: Bearer` dan penyegaran otomatis token kedaluwarsa (`401` → `/auth/refresh` → retry sekali dengan mutex `Completer`).
- **Penyimpanan token**: `flutter_secure_storage` `11.2.0` — penyimpanan aman berbasis Keystore Android (tanpa SharedPreferences biasa).
- **UI**: `material_ui` `1.14.0` (bawaan Flutter `3.50.3` / Dart `3.14.3`), `mocktail` `1.0.5` untuk tes.

**Lingkup:**
- Proyek Flutter di folder `mobile/`.
- Struktur folder sesuai rancangan (bagian 10.3 arsitektur): `core/`, `data/`, `features/`, `widgets/`.
- Tema dan warna aplikasi, huruf yang nyaman dibaca, dukungan bahasa Indonesia.
- Navigasi antar layar (`go_router`).
- Pengelolaan keadaan aplikasi (`provider`).
- Klien API ke backend, termasuk penanganan token kedaluwarsa (segarkan otomatis).
- Penyimpanan token di `flutter_secure_storage`.
- Layar: splash pemeriksaan sesi, masuk, daftar, dan kerangka beranda.
- `test/` — tes unit & widget (`api_client_test.dart`, `auth_controller_test.dart`, `widget_test.dart`).

**File terpengaruh:** `mobile/*` (proyek baru), `ROADMAP.md`

**Perintah yang dijalankan:**
```bash
flutter create --offline --no-pub --platforms=android --org=id.financeintelligence --project-name=finance_intelligence mobile
cd mobile
flutter pub add dio go_router provider flutter_secure_storage dev:mocktail
flutter analyze
flutter test
```

**Hasil yang diharapkan:** Aplikasi siap dijalankan di emulator/perangkat, bisa mendaftar dan masuk, token tersimpan aman.

**Kriteria terima:**
- [x] `flutter analyze` tidak menemukan masalah (`No issues found!`)
- [x] `flutter test` lulus (`11/11 All tests passed!`)
- [ ] Aplikasi bisa mendaftar dan masuk ke backend yang berjalan lokal (kontrak API & interceptor sudah teruji unit/widget; uji manual di emulator/perangkat belum dijalankan)
- [x] Token tersimpan di `flutter_secure_storage`, **bukan** di penyimpanan biasa
- [x] Tidak ada kunci API atau rahasia di dalam kode Flutter
- [x] Token kedaluwarsa memicu penyegaran otomatis, bukan layar error (diuji `api_client_test.dart`)
- [x] Saat backend mati, aplikasi menampilkan pesan yang bisa dimengerti (bukan layar putih)
- [x] Pilihan pustaka navigasi & pengelolaan keadaan dicatat beserta alasannya

**Pesan commit:** `Tahap 12: kerangka aplikasi Flutter dan autentikasi`

---

## Tahap 13 — Flutter: input transaksi (teks & suara) ✅

**Status:** Selesai — commit `008bceb` "Tahap 13: input transaksi pintar teks dan suara"

**Tujuan:** Modul inti ke-4 selesai: pengguna mencatat transaksi dengan mengetik atau berbicara, lalu mengonfirmasi.

**Catatan teknis:**
- Route `/input` dibuat di `app_router.dart`; `TransactionInputController` dibuat baru tiap kali layar dibuka, jadi alur lama tidak bocor ke transaksi berikutnya.
- Semua panggilan backend lewat `TransactionRepository` (`mobile/lib/data/transactions/transaction_repository.dart`): akun, kategori, transkripsi, `from-text`, klarifikasi, konfirmasi, hapus draf, ringkasan dashboard.
- Tes memakai `mocktail`; tiruan ada di `mobile/test/support/fakes.dart`.
- `flutter analyze` bersih, `flutter test` lulus (27 tes).
- Penting: di tes harus pakai `package:material_ui/material_ui.dart` (bukan `package:flutter/material.dart`) — kalau dicampur, `MaterialLocalizations` tidak ditemukan dan widget gagal build.

**Lingkup:**
- Layar input teks.
- Tombol rekam suara, permintaan izin mikrofon, pengiriman audio ke backend.
- Layar koreksi hasil transkripsi (wajib sebelum diproses).
- Layar kandidat: menampilkan hasil ekstraksi dengan jumlah terformat rupiah.
- Layar klarifikasi: pertanyaan satu per satu dengan pilihan jawaban.
- Layar konfirmasi dengan peringatan duplikat.
- Jalur cadangan input manual saat AI tidak tersedia.
- Penyegaran dashboard setelah transaksi tersimpan.

**File terpengaruh:** `mobile/lib/features/input/*`, `mobile/lib/data/*`, `mobile/test/*`

**Perintah yang dijalankan:**
```bash
cd mobile
flutter analyze
flutter test
flutter run
```

**Hasil yang diharapkan:** Alur lengkap dari ucapan/ketikan sampai transaksi tersimpan, seluruhnya lewat konfirmasi pengguna.

**Kriteria terima:**
- [x] `"beli bakso 5000"` diketik → kandidat muncul → dikonfirmasi → tersimpan
- [x] Transaksi **tidak bisa** tersimpan tanpa menekan tombol konfirmasi
- [x] Jumlah selalu tampil terformat rupiah (`Rp 5.000`), bukan `5000` mentah
- [x] Saat AI tidak tersedia, muncul tawaran input manual — aplikasi tidak macet
- [x] Saat klarifikasi diminta, pengguna bisa menjawab tanpa kehilangan data yang sudah diisi
- [x] Peringatan duplikat muncul, tetapi pengguna tetap bisa melanjutkan
- [x] Izin mikrofon ditolak → aplikasi tetap bisa dipakai dengan input teks
- [x] Setelah tersimpan, dashboard ikut diperbarui
- [x] `flutter analyze` bersih, `flutter test` lulus

**Pesan commit:** `Tahap 13: input transaksi pintar teks dan suara`

---

## Tahap 14 — Flutter: dashboard & grafik ⬜

**Tujuan:** Modul inti ke-1 selesai: pengguna melihat kondisi keuangannya dalam satu layar.

**Lingkup:**
- Layar dashboard: saldo, pemasukan, pengeluaran, arus kas bersih.
- Grafik tren (harian/mingguan/bulanan).
- Rincian per kategori.
- Pemilih periode dan perbandingan dengan periode sebelumnya.
- Tempat ringkasan naratif AI, dengan penanda jelas bahwa itu buatan AI.
- Penanda "data belum cukup" yang jujur.
- Daftar transaksi dengan filter dan pencarian.

**File terpengaruh:** `mobile/lib/features/dashboard/*`, `mobile/lib/features/transactions/*`, `mobile/lib/widgets/*`, `mobile/test/*`

**Perintah yang dijalankan:**
```bash
cd mobile
flutter analyze
flutter test
flutter run
```

**Hasil yang diharapkan:** Dashboard menampilkan angka yang sama dengan backend, dan jujur saat data kurang.

**Kriteria terima:**
- [ ] Angka di dashboard sama dengan jawaban backend (tidak ada perhitungan ulang di Flutter)
- [ ] Periode tanpa data pembanding menampilkan "data belum cukup", **bukan** angka nol yang menyesatkan
- [ ] Ringkasan AI diberi penanda bahwa itu dibuat AI dan berasal dari angka yang dihitung aplikasi
- [ ] Grafik bisa digambar dari data `trend`
- [ ] Daftar transaksi bisa difilter dan dicari
- [ ] Dashboard tetap tampil saat ringkasan AI gagal dibuat
- [ ] Tampilan nyaman di ukuran layar ponsel kecil
- [ ] `flutter analyze` bersih, `flutter test` lulus

**Pesan commit:** `Tahap 14: dashboard dan grafik`

---

## Tahap 15 — Analisis pengeluaran ⬜

**Tujuan:** Modul inti ke-3 selesai: pengguna tahu ke mana uangnya pergi dan di mana bisa berhemat.

**Lingkup:**
- Tren per kategori (naik/turun dibanding periode sebelumnya).
- Kategori terbesar.
- Deteksi transaksi tidak wajar (menyimpang dari kebiasaan pengguna sendiri).
- Peluang penghematan, disajikan hati-hati dan tanpa menghakimi.
- Wawasan naratif dari AI, dengan penanda `basis: deterministic` atau `basis: ai`.
- Penanda "data belum cukup" untuk periode yang belum punya pembanding.
- Layar Flutter untuk analisis.

**File terpengaruh:** `app/api/v1/analysis.py`, `app/services/analysis_service.py`, `app/schemas/analysis.py`, `app/ai/prompts.py`, `mobile/lib/features/analysis/*`, `tests/test_analysis.py`, `mobile/test/*`

**Perintah yang dijalankan:**
```bash
pytest tests/test_analysis.py -v
ruff check .
cd mobile && flutter analyze && flutter test
```

**Hasil yang diharapkan:** Pengguna melihat tren dan wawasan yang bisa dipertanggungjawabkan angkanya.

**Kriteria terima:**
- [ ] Seluruh angka berasal dari mesin perhitungan; AI hanya menarasikan
- [ ] Setiap wawasan punya penanda asal: perhitungan kode atau narasi AI
- [ ] Perbandingan antar periode jujur saat data tidak sebanding (misalnya bulan penuh vs bulan berjalan)
- [ ] Data kurang → "data belum cukup", bukan tren karangan
- [ ] Deteksi kejanggalan dijelaskan alasannya ("biasanya Rp 50.000, kali ini Rp 800.000")
- [ ] Nada bahasa tidak menghakimi
- [ ] Tes backend dan Flutter lulus

**Pesan commit:** `Tahap 15: analisis pengeluaran`

---

## Tahap 16 — Prediksi arus kas ⬜

**Tujuan:** Modul inti ke-2 selesai: pengguna mendapat perkiraan arus kas dengan asumsi dan rentang yang jujur.

**Lingkup:**
- Deteksi pola transaksi berulang (gaji, sewa, langganan) — diusulkan kode, **dikonfirmasi pengguna** sebelum dipakai.
- Prediksi deterministik: proyeksi transaksi berulang + rata-rata pengeluaran nyata.
- Tiga skenario: pesimis, wajar, optimis.
- Asumsi wajib ditampilkan dalam bahasa manusia.
- Peringatan defisit.
- Penyimpanan prediksi ke tabel `forecasts` untuk diukur akurasinya nanti.
- Ambang minimal 2–3 bulan data; di bawah itu jawab `insufficient_data`.
- Endpoint `/forecast/*` dan layar Flutter.

**File terpengaruh:** `app/api/v1/forecast.py`, `app/services/forecast_service.py`, `app/services/recurring_detector.py`, `app/schemas/forecast.py`, `mobile/lib/features/forecast/*`, `tests/test_forecast.py`, `tests/test_recurring.py`, `mobile/test/*`

**Perintah yang dijalankan:**
```bash
pytest tests/test_forecast.py tests/test_recurring.py -v
ruff check .
cd mobile && flutter analyze && flutter test
```

**Hasil yang diharapkan:** Prediksi muncul hanya saat data cukup, selalu dengan asumsi dan tiga skenario.

**Kriteria terima:**
- [ ] Data di bawah ambang → jawab `insufficient_data` dengan penjelasan dan **tanpa satu pun angka prediksi**
- [ ] Pola berulang tidak dipakai untuk prediksi sebelum dikonfirmasi pengguna
- [ ] Setiap jawaban prediksi memuat daftar `assumptions`
- [ ] Tiga skenario selalu ada dan urutannya benar (pesimis < wajar < optimis)
- [ ] Prediksi disimpan ke `forecasts` beserta metode dan jumlah bulan data yang dipakai
- [ ] Prediksi bisa diuji akurasinya belakangan (`/forecast/history`)
- [ ] Peringatan defisit muncul saat skenario pesimis bernilai negatif
- [ ] AI hanya menarasikan, tidak menghitung
- [ ] Tes backend dan Flutter lulus

**Pesan commit:** `Tahap 16: prediksi arus kas dengan asumsi dan skenario`

---

## Tahap 17 — Pengerasan rilis ⬜

**Tujuan:** Menyiapkan aplikasi agar layak dipakai sehari-hari dan bisa dirilis.

**Lingkup:**
- Pindah ke PostgreSQL; uji seluruh migrasi di PostgreSQL.
- Ekspor CSV dan cadangan JSON.
- Penghapusan akun beserta seluruh datanya (`DELETE /account`).
- Pembatasan laju (rate limit) dan penguncian sementara setelah gagal masuk berulang.
- Pemeriksaan keamanan menyeluruh: kepemilikan data, kebocoran rahasia, pesan error.
- **Pencadangan otomatis** — menutup risiko R15.
- Pemeriksaan akurasi prediksi terhadap kenyataan.
- Peninjauan ulang kategori bawaan berdasarkan pemakaian nyata.
- Kemasan Android: ikon, nama, versi, penandatanganan rilis.
- Pemeriksaan biaya akhir (Gemini, hosting, Play Store) — **diperiksa, bukan dikarang**.
- Pemberitahuan privasi: apa yang dikirim ke layanan AI.

**File terpengaruh:** `app/core/database.py`, `app/api/v1/export.py`, `app/api/v1/account.py`, `app/core/rate_limit.py`, `app/core/backup.py`, `mobile/android/*`, `mobile/pubspec.yaml`, `README.md`, `ARCHITECTURE.md` (pembaruan), `tests/*`

**Perintah yang dijalankan:**
```bash
alembic upgrade head
pytest --cov=app
ruff check .
mypy app
cd mobile && flutter analyze && flutter test && flutter build appbundle --release
```

**Hasil yang diharapkan:** Aplikasi siap dipakai sehari-hari dan siap dirilis.

**Kriteria terima:**
- [ ] Seluruh migrasi berjalan di PostgreSQL tanpa perubahan
- [ ] Ekspor CSV berisi data yang benar dan bisa dibuka di aplikasi tabel
- [ ] Penghapusan akun benar-benar menghapus seluruh data pengguna
- [ ] Pembatasan laju bekerja pada endpoint AI dan login
- [ ] Tidak ada rahasia yang bocor di kode, log, atau pesan error
- [ ] Pencadangan otomatis berjalan dan hasilnya bisa dipulihkan (diuji)
- [ ] Laporan akurasi prediksi dibuat dari data nyata, apa adanya
- [ ] `flutter build appbundle --release` berhasil
- [ ] Pemberitahuan privasi ditampilkan di aplikasi
- [ ] Biaya nyata diperiksa dan dilaporkan sebagai fakta yang sudah diverifikasi
- [ ] Seluruh tes lulus; cakupan modul perhitungan tetap 100%

**Pesan commit:** `Tahap 17: pengerasan rilis`

---

## Setelah Tahap 17 — gagasan, belum masuk lingkup

Ditulis supaya tercatat, **bukan** sebagai janji. Semua ini butuh persetujuan pengguna sebelum dikerjakan:

- Sinkronisasi lintas perangkat.
- Dukungan banyak pengguna dalam satu rumah tangga.
- Anggaran (budget) dan target menabung.
- Impor dari mutasi bank (format CSV bank tertentu).
- Pengingat mencatat transaksi.
- Widget layar utama Android.
- Mata uang selain rupiah.
- Versi iOS.
- Versi web.

---

## Lampiran — Hal yang perlu diverifikasi sebelum tahap tertentu

| Yang perlu diverifikasi | Tahap | Kalau ternyata tidak sesuai |
|---|---|---|
| Versi paket Python yang tersedia untuk Python 3.14 | 2 | Siapkan venv Python 3.12/3.13 |
| Nama model Gemini & kesesuaiannya | 9 | Pilih model lain, atau AI hanya untuk ringkasan |
| Kuota gratis & batas kecepatan Gemini | 9 | Kurangi pemakaian AI, atau hentikan dan lapor ke pengguna |
| Harga Gemini | 9 | Sama seperti di atas |
| Ketentuan penggunaan data Gemini | 9 | Ganti penyedia, atau nonaktifkan AI |
| Ukuran & kecepatan model faster-whisper | 11 | Pakai model lebih kecil (`tiny`/`base`) |
| Ketersediaan JDK / Android Studio | 12 | Pasang dulu; tahap tidak bisa dimulai tanpanya |
| Versi paket Flutter | 12 | Sesuaikan di `pubspec.yaml` |
| Biaya & opsi hosting backend | 17 | Tetap jalankan di komputer sendiri |
| Biaya pendaftaran Play Store | 17 | Tunda rilis, tetap pakai secara pribadi |
| Ketentuan privasi Play Store untuk data keuangan | 17 | Sesuaikan pemberitahuan privasi aplikasi |

---

## Aturan pelaporan setiap tahap

Setiap tahap selesai, laporan harus memuat — tanpa kecuali:

1. **Langkah yang selesai** dan apa yang sekarang bisa dilakukan.
2. **File yang berubah** (ditambah, diubah).
3. **Hasil tes** — keluaran apa adanya. Kalau tidak dijalankan, tulis "belum dijalankan".
4. **Hash commit**.
5. **Batasan** — apa yang belum selesai atau belum terbukti.
6. **Rekomendasi tahap berikutnya.**
7. Lalu **berhenti dan menunggu persetujuan.**

Hasil tes tidak pernah dikarang. Ketersediaan API, kuota, dan kredensial tidak pernah diasumsikan.



