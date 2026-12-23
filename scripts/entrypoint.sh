#!/bin/sh
set -eu

# Jalankan migrasi database otomatis sebelum server menerima trafik.
# Alembic memakai DATABASE_URL dari environment container.
alembic upgrade head

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-${APP_PORT:-8000}}" \
  --proxy-headers \
  --forwarded-allow-ips="*"
