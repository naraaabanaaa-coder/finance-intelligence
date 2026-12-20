"""Bentuk data untuk peringatan duplikat.

Peringatan duplikat bukan penolakan. Aturan bisnisnya ada di
``app/services/duplicate_service.py``.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DuplicateMatchSchema(BaseModel):
    """Satu transaksi yang mirip dengan transaksi yang sedang diperiksa."""

    id: str
    occurred_at: datetime
    amount_minor: int
    type: str
    type_label: str
    description: str | None = None
    status: str


class DuplicateWarningSchema(BaseModel):
    """Peringatan kemungkinan duplikat.

    Ini **peringatan**, bukan penolakan: pengguna tetap boleh menyimpan.
    """

    has_duplicate: bool
    message: str | None = None
    matches: list[DuplicateMatchSchema] = Field(default_factory=list)
