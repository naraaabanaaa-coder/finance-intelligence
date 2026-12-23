#!/usr/bin/env bash
set -euo pipefail

# Skrip deploy otomatis Finance Intelligence AI ke VM Ubuntu Oracle Cloud.
# Jalankan dari root folder repo:
#   bash scripts/deploy_oracle.sh

if [[ ! -f "docker-compose.yml" || ! -f "Dockerfile" ]]; then
  echo "Error: jalankan skrip ini dari folder utama proyek (finance-intelligence)."
  exit 1
fi

# 1. Pasang Docker & Compose plugin jika belum tersedia.
if ! command -v docker >/dev/null 2>&1; then
  echo ">> Memasang Docker..."
  sudo apt-get update
  sudo apt-get install -y ca-certificates curl openssl
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER" || true
  echo ">> Docker terpasang."
fi

DOCKER_CMD="docker"
if ! docker info >/dev/null 2>&1; then
  DOCKER_CMD="sudo docker"
fi

# 2. Buka port 80 dan 443 di firewall OS Ubuntu (Oracle image sering memblokirnya).
echo ">> Memastikan port 80 dan 443 terbuka di firewall VM..."
if command -v ufw >/dev/null 2>&1 && sudo ufw status | grep -q "Status: active"; then
  sudo ufw allow 80/tcp || true
  sudo ufw allow 443/tcp || true
  sudo ufw allow 443/udp || true
fi

if command -v iptables >/dev/null 2>&1; then
  if ! sudo iptables -C INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null; then
    sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT 2>/dev/null || \
      sudo iptables -A INPUT -p tcp --dport 80 -j ACCEPT
  fi
  if ! sudo iptables -C INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null; then
    sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT 2>/dev/null || \
      sudo iptables -A INPUT -p tcp --dport 443 -j ACCEPT
  fi
  if ! sudo iptables -C INPUT -p udp --dport 443 -j ACCEPT 2>/dev/null; then
    sudo iptables -I INPUT 6 -m state --state NEW -p udp --dport 443 -j ACCEPT 2>/dev/null || \
      sudo iptables -A INPUT -p udp --dport 443 -j ACCEPT
  fi
  if command -v netfilter-persistent >/dev/null 2>&1; then
    sudo netfilter-persistent save || true
  fi
fi

# 3. Siapkan file .env produksi jika belum ada.
if [[ ! -f ".env" ]]; then
  echo ">> Membuat file .env dari .env.oracle.example..."
  cp .env.oracle.example .env

  PUB_IP="$(curl -fsS --max-time 5 https://api.ipify.org || true)"
  DEFAULT_DOMAIN=""
  if [[ -n "$PUB_IP" ]]; then
    DEFAULT_DOMAIN="${PUB_IP//./-}.sslip.io"
  fi

  if [[ -n "$DEFAULT_DOMAIN" ]]; then
    read -r -p "Masukkan domain publik [${DEFAULT_DOMAIN}]: " INPUT_DOMAIN
    APP_DOMAIN="${INPUT_DOMAIN:-$DEFAULT_DOMAIN}"
  else
    read -r -p "Masukkan domain publik (contoh 129-150-55-10.sslip.io): " APP_DOMAIN
  fi

  if [[ -z "$APP_DOMAIN" ]]; then
    echo "Error: APP_DOMAIN tidak boleh kosong."
    exit 1
  fi

  read -r -s -p "Masukkan GEMINI_API_KEY (boleh kosong, tekan Enter): " INPUT_GEMINI_KEY
  echo ""

  SECRET_KEY="$(openssl rand -hex 32)"
  POSTGRES_PASSWORD="$(openssl rand -hex 24)"

  sed -i "s|^APP_DOMAIN=.*|APP_DOMAIN=${APP_DOMAIN}|" .env
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=${SECRET_KEY}|" .env
  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${POSTGRES_PASSWORD}|" .env
  sed -i "s|^GEMINI_API_KEY=.*|GEMINI_API_KEY=${INPUT_GEMINI_KEY}|" .env
  chmod 600 .env
  echo ">> File .env berhasil dibuat dengan SECRET_KEY & POSTGRES_PASSWORD acak."
fi

# 4. Build dan jalankan seluruh layanan (PostgreSQL + FastAPI + Caddy HTTPS).
echo ">> Menjalankan docker compose up -d --build..."
$DOCKER_CMD compose up -d --build

# 5. Pemeriksaan kesehatan akhir.
APP_DOMAIN="$(grep '^APP_DOMAIN=' .env | cut -d= -f2-)"
echo ">> Menunggu layanan api siap..."
for i in $(seq 1 30); do
  if $DOCKER_CMD compose exec -T api curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then
    echo ">> Backend internal sehat!"
    break
  fi
  sleep 2
done

echo ""
echo "================================================================"
echo "Deploy selesai!"
echo "Cek dari luar setelah sertifikat HTTPS terbit (~15–30 detik):"
echo "  curl https://${APP_DOMAIN}/health"
echo ""
echo "Build APK Android release di komputer Anda:"
echo "  cd mobile"
echo "  flutter build apk --release --dart-define=API_BASE_URL=https://${APP_DOMAIN}"
echo ""
echo "Lihat log jika perlu:"
echo "  $DOCKER_CMD compose logs -f api caddy"
echo "================================================================"
