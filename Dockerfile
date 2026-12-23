FROM python:3.14-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/home/appuser/.cache/huggingface

# Dependensi sistem untuk audio (faster-whisper / PyAV) dan pemeriksaan health.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Buat pengguna non-root agar container lebih aman.
RUN useradd --create-home --shell /bin/sh appuser

WORKDIR /app

# Pasang dependensi Python lebih dulu supaya cache layer Docker optimal.
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt "psycopg[binary]"

# Salin kode backend, migrasi Alembic, dan skrip entrypoint.
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts/entrypoint.sh /usr/local/bin/entrypoint.sh

# Pastikan izin folder data & cache model sesuai untuk appuser.
RUN chmod +x /usr/local/bin/entrypoint.sh \
    && mkdir -p /app/data /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /app /home/appuser/.cache

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/health || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
