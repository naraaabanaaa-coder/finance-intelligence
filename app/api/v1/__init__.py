"""Rute API versi 1.

Semua rute digabung di sini supaya ``app/main.py`` cukup memanggil satu fungsi.
Penambahan modul baru (transaksi, dashboard, dan seterusnya) dilakukan dengan
membuat berkas rute baru di folder ini lalu mendaftarkannya di bawah.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    account,
    accounts,
    analysis,
    auth,
    categories,
    dashboard,
    export,
    forecast,
    health,
    plans,
    transactions,
    transfers,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["kesehatan"])
api_router.include_router(auth.router)
api_router.include_router(account.router)
api_router.include_router(accounts.router)
api_router.include_router(categories.router)
api_router.include_router(transactions.router)
api_router.include_router(transfers.router)
api_router.include_router(dashboard.router)
api_router.include_router(analysis.router)
api_router.include_router(forecast.router)
api_router.include_router(plans.router)
api_router.include_router(export.router)
