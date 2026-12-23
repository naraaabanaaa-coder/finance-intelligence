# Panduan Deploy Gratis 24/7 ke Oracle Cloud Always Free

Seluruh berkas deployment otomatis sudah disiapkan di proyek ini (`Dockerfile`, `docker-compose.yml`, `Caddyfile`, `.env.oracle.example`, dan `scripts/deploy_oracle.sh`). Anda cukup membuat VM di Oracle Cloud, lalu menjalankan **satu skrip** di server.

---

## Yang akan berjalan di Oracle Cloud
- **PostgreSQL 16** (data permanen di Docker volume `pg_data`, tertutup dari internet publik).
- **FastAPI Backend** (`alembic upgrade head` otomatis jalan setiap start, model `faster-whisper` di-cache di volume `hf_cache`, non-root `appuser`).
- **Caddy 2** (reverse proxy + sertifikat **HTTPS Let's Encrypt otomatis**, wajib untuk APK Android rilis).

---

## Langkah 1 — Daftar akun Oracle Cloud Always Free
1. Buka https://www.oracle.com/cloud/free/ lalu klik **Start for free**.
2. Isi data diri dan verifikasi kartu debit/kredit (hanya untuk verifikasi; tidak ditagih selama hanya memakai resource bertanda **Always Free**).
3. Pada **Home Region**, pilih **Singapore (`ap-singapore-1`)** agar latensi dari Indonesia rendah. *(Home Region tidak bisa diubah setelah akun dibuat.)*

---

## Langkah 2 — Buat VM gratis (Always Free)
1. Masuk ke **Oracle Cloud Console** → **Compute** → **Instances** → **Create instance**.
2. Beri nama, misalnya `finance-backend`.
3. **Image and shape** → klik **Edit**:
   - **Image:** Ubuntu **24.04 Minimal** atau **24.04** (ARM / aarch64).
   - **Shape:** pilih **Ampere** → **`VM.Standard.A1.Flex`** (Always Free-eligible):
     - Atur **OCPU:** `2`, **Memory:** `12 GB` (batas total Always Free saat ini).
     - *(Jika muncul pesan "Out of capacity", coba kurangi sementara ke 1 OCPU / 6 GB RAM atau coba di jam lain; jika pakai VM AMD Micro 1 GB RAM, ubah `STT_PROVIDER=gemini` di `.env`.)*
4. **Networking:** biarkan default (pastikan **Assign a public IPv4 address** aktif).
5. **Add SSH keys:** pilih **Generate a key pair for me** → klik **Save Private Key** (simpan file `.key` ini di tempat aman di komputer Anda!).
6. Klik **Create**, lalu tunggu status **Running** dan catat **Public IP Address** VM Anda (contoh: `129.150.55.10`).

---

## Langkah 3 — Buka port HTTP (80) dan HTTPS (443) di Oracle Console
Secara default Oracle Cloud memblokir semua port selain SSH (22):
1. Di halaman detail VM, klik nama **Subnet** (di bagian *Primary VNIC*).
2. Klik **Default Security List for ...**.
3. Di tab **Ingress Rules**, klik **Add Ingress Rules** dan tambahkan:
   - **Rule 1 (HTTP):** Source CIDR `0.0.0.0/0`, IP Protocol `TCP`, Destination Port Range `80`
   - **Rule 2 (HTTPS):** Source CIDR `0.0.0.0/0`, IP Protocol `TCP`, Destination Port Range `443`
   - **Rule 3 (HTTP/3 opsional):** Source CIDR `0.0.0.0/0`, IP Protocol `UDP`, Destination Port Range `443`

---

## Langkah 4 — Upload kode & jalankan skrip otomatis
Buka PowerShell di komputer Anda (ganti `PATH_KE_FILE.key` dan `IP_PUBLIK_VM`):

```powershell
# 1. Buat folder di VM lalu salin file proyek backend (tanpa .venv, data, mobile, .env)
ssh -i "PATH_KE_FILE.key" ubuntu@IP_PUBLIK_VM "mkdir -p ~/finance-intelligence"

scp -i "PATH_KE_FILE.key" -r `
  app alembic alembic.ini requirements.txt Dockerfile docker-compose.yml `
  Caddyfile .dockerignore .env.oracle.example scripts `
  ubuntu@IP_PUBLIK_VM:~/finance-intelligence/

# 2. Masuk ke VM lewat SSH
ssh -i "PATH_KE_FILE.key" ubuntu@IP_PUBLIK_VM
```

*(Alternatif lebih rapi kalau proyek sudah ada di repo Git privat: cukup `git clone` di dalam VM.)*

Di dalam VM, jalankan **satu perintah**:

```bash
cd ~/finance-intelligence
chmod +x scripts/deploy_oracle.sh scripts/entrypoint.sh
bash scripts/deploy_oracle.sh
```

Skrip akan otomatis:
1. Memasang Docker & Docker Compose jika belum ada.
2. Membuka port `80` dan `443` di firewall OS Ubuntu (`ufw`/`iptables`).
3. Membuat file `.env` dengan `SECRET_KEY` & `POSTGRES_PASSWORD` acak kuat.
4. Menawarkan domain HTTPS gratis otomatis dari `sslip.io` (contoh: `129-150-55-10.sslip.io`) — Anda tinggal tekan **Enter**!
5. Meminta `GEMINI_API_KEY` (opsional, boleh kosong kalau tiap pengguna isi sendiri di aplikasi).
6. Menjalankan `docker compose up -d --build` (PostgreSQL + FastAPI + migrasi Alembic + Caddy HTTPS).

---

## Langkah 5 — Verifikasi server online
Setelah ~15–30 detik (Caddy mengambil sertifikat SSL Let's Encrypt):

```bash
curl https://129-150-55-10.sslip.io/health
```

Jika muncul `{"status":"ok"}`, backend Anda **resmi online 24/7 dengan HTTPS gratis!**

*(Bisa dicek juga di browser HP: buka `https://129-150-55-10.sslip.io/docs`.)*

---

## Langkah 6 — Hubungkan aplikasi Android ke server Oracle
Di komputer Anda (`C:\dev\finance-intelligence\mobile`):

```powershell
# Uji coba debug tanpa kabel USB (HP pakai kuota/Wi-Fi mana saja):
flutter run --dart-define=API_BASE_URL=https://129-150-55-10.sslip.io

# Atau build APK rilis untuk dipasang permanen di HP:
flutter build apk --release --dart-define=API_BASE_URL=https://129-150-55-10.sslip.io
```

Hasil APK ada di `mobile/build/app/outputs/flutter-apk/app-release.apk`.

---

## Perintah perawatan berguna (di dalam VM)
```bash
cd ~/finance-intelligence

# Lihat log realtime
docker compose logs -f api caddy

# Restart setelah mengubah .env
docker compose up -d --force-recreate

# Backup database PostgreSQL
docker compose exec -T db pg_dump -U finance finance > backup_$(date +%F).sql
```

## Pemecahan masalah cepat
- **Build Docker error versi wheel di ARM64:** pastikan shape VM memakai Ubuntu 24.04 ARM64 dan cek log error `pip install`. Jika memakai VM AMD Micro (1 GB RAM), ubah `STT_PROVIDER=gemini` di `.env` supaya RAM tidak habis.
- **Sertifikat HTTPS gagal terbit:** pastikan port `80` dan `443` terbuka di **dua tempat**: Security List Oracle Console (Langkah 3) **dan** firewall Ubuntu (sudah ditangani skrip).
- **Lupa mematikan `adb reverse` / masih pakai URL lama:** APK yang sudah terpasang tetap memakai `API_BASE_URL` saat di-build — build ulang APK dengan URL `https://...` di Langkah 6.
