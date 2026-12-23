# Panduan Deploy Gratis 24/7: Render + Neon (Tanpa Kartu Kredit)

Semua file untuk deploy ke **Render + Neon** sudah disiapkan di proyek ini:
- `requirements-render.txt` — dependensi ringan (tanpa `faster-whisper`, hemat RAM agar muat di paket gratis 512 MB).
- `Dockerfile.render` — image Docker ramping untuk Render (mode suara memakai `STT_PROVIDER=gemini`).
- `render.yaml` — Blueprint Render (region **Singapore**, health check `/health`, `SECRET_KEY` otomatis acak).
- `app/core/database.py` — otomatis menyesuaikan format URL `postgresql://` dari Neon ke `postgresql+psycopg://`.

---

## Langkah 1 — Buat database PostgreSQL gratis di Neon
1. Buka https://neon.tech lalu daftar gratis (bisa pakai akun GitHub atau Google).
2. Buat project baru:
   - **Project name:** `finance-intelligence`
   - **Region:** pilih **Singapore (`ap-southeast-1`)** supaya dekat & cepat dari Indonesia.
3. Setelah jadi, di dashboard klik **Connect** → salin **Connection string** (formatnya mirip `postgresql://neondb_owner:...@ep-xxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`). Simpan sementara — akan ditempel ke Render di Langkah 3.

---

## Langkah 2 — Push kode ke GitHub (repositori privat)
Pastikan `.env` dan `data/*.db` **tidak** ikut ter-upload (keduanya sudah ada di `.gitignore`):

```powershell
cd C:\dev\finance-intelligence
git status
git add .
git commit -m "Siapkan konfigurasi deploy Render + Neon dan perbaikan latensi AI"
```

1. Buat **repository baru (Private)** di https://github.com/new (misalnya `finance-intelligence`).
2. Hubungkan dan push:
   ```powershell
   git remote add origin https://github.com/USERNAME_ANDA/finance-intelligence.git
   git branch -M main
   git push -u origin main
   ```

*(Jika sudah punya remote `origin`, cukup `git push`.)*

---

## Langkah 3 — Deploy backend gratis di Render
1. Buka https://render.com lalu daftar gratis pakai akun **GitHub**.
2. Klik **New +** → **Blueprint**.
3. Pilih repository **`finance-intelligence`** yang baru di-push.
4. Render otomatis membaca `render.yaml`. Isi dua nilai berikut:
   - **`DATABASE_URL`** → tempel Connection String dari **Neon** (Langkah 1).
   - **`GEMINI_API_KEY`** → tempel kunci API Gemini Anda (opsional, boleh dikosongkan jika tiap pengguna mengisi sendiri di menu **Pengaturan AI** di aplikasi).
5. Klik **Apply**. Tunggu build Docker selesai (pertama kali sekitar 2–4 menit).
6. Saat status sudah **Live**, catat URL publik Anda, misalnya:
   `https://finance-intelligence-api.onrender.com`

---

## Langkah 4 — Verifikasi server online
Buka di browser (PC atau HP):
```
https://NAMA-SERVICE-ANDA.onrender.com/health
```
Harus muncul:
```json
{"status":"ok"}
```
*(Migrasi Alembic `0001`–`0003` sudah berjalan otomatis saat container Render menyala.)*

---

## Langkah 5 — Jaga backend tetap bangun 24/7 (Gratis)
Paket gratis Render akan menidurkan server setelah **15 menit** tanpa permintaan. Pasang ping otomatis gratis:
1. Daftar gratis di https://uptimerobot.com (atau https://cron-job.org).
2. Buat monitor baru:
   - **Type:** HTTP(s)
   - **URL:** `https://NAMA-SERVICE-ANDA.onrender.com/health`
   - **Interval:** setiap **5 menit** (atau **10 menit**).
3. Selesai! Backend tetap hidup 24 jam penuh di dalam kuota gratis Render (750 jam/bulan).

---

## Langkah 6 — Hubungkan aplikasi Android ke Render
Di komputer Anda (`C:\dev\finance-intelligence\mobile`):

```powershell
# Build APK rilis (bisa dipakai di HP tanpa kabel USB, lewat kuota/Wi-Fi mana saja):
flutter build apk --release --dart-define=API_BASE_URL=https://NAMA-SERVICE-ANDA.onrender.com
```

Hasil APK ada di:
`C:\dev\finance-intelligence\mobile\build\app\outputs\flutter-apk\app-release.apk`

Install ke HP (lewat kabel USB):
```powershell
& "C:\Users\hanan\AppData\Local\Android\Sdk\platform-tools\adb.exe" install -r build\app\outputs\flutter-apk\app-release.apk
```

---

## Catatan Penting
- **Input suara:** di Render gratis memakai **`STT_PROVIDER=gemini`**, jadi rekaman audio dikirim ke API Gemini (butuh `GEMINI_API_KEY` terisi di Render atau di Pengaturan AI aplikasi).
- **Database Neon:** karena memakai Neon (bukan SQLite lokal), data transaksi Anda **aman** walaupun Render restart atau deploy ulang.
- **Jangan pernah upload file `.env` atau `GEMINI_API_KEY` ke GitHub.**
