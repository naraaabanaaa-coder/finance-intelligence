"""Tes bentuk jawaban error seragam.

Sesuai ARCHITECTURE.md bagian 6.2: setiap kegagalan harus berbentuk
``{"error": {"code": ..., "message": ..., "request_id": ...}}``.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.exceptions import register_exception_handlers


class _Payload(BaseModel):
    """Data contoh untuk menguji validasi masukan."""

    jumlah: int


def _build_app() -> FastAPI:
    """Aplikasi kecil berisi rute yang sengaja memicu berbagai error."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/meledak")
    def meledak() -> None:
        raise RuntimeError("kesalahan buatan untuk tes")

    @app.get("/tidak-ada-izin")
    def tidak_ada_izin() -> None:
        from fastapi import HTTPException

        raise HTTPException(status_code=401, detail="Anda perlu masuk terlebih dahulu.")

    @app.post("/periksa")
    def periksa(payload: _Payload) -> dict[str, int]:
        return {"jumlah": payload.jumlah}

    return app


def test_alamat_tidak_ditemukan() -> None:
    """Alamat yang salah menghasilkan NOT_FOUND dengan pesan bahasa Indonesia."""
    with TestClient(_build_app()) as client:
        response = client.get("/alamat-yang-tidak-ada")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["message"] == "Alamat yang diminta tidak ditemukan."
    assert body["error"]["request_id"].startswith("req_")


def test_masukan_tidak_sesuai() -> None:
    """Data masukan yang salah bentuk menghasilkan VALIDATION_ERROR + rincian kolom."""
    with TestClient(_build_app()) as client:
        response = client.post("/periksa", json={"jumlah": "bukan angka"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "jumlah" in body["error"]["fields"]


def test_error_tidak_tertangani_tidak_membocorkan_detail() -> None:
    """Error tak terduga menjadi pesan umum, tanpa jejak kode."""
    with TestClient(_build_app(), raise_server_exceptions=False) as client:
        response = client.get("/meledak")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert (
        body["error"]["message"] == "Terjadi gangguan pada server. Mohon coba lagi sebentar lagi."
    )
    # Yang penting: rincian teknis tidak ikut terkirim ke pengguna.
    assert "RuntimeError" not in response.text
    assert "kesalahan buatan" not in response.text


def test_pesan_sendiri_dipakai_apa_adanya() -> None:
    """HTTPException dengan pesan sendiri memakai pesan itu dan kode yang sesuai."""
    with TestClient(_build_app()) as client:
        response = client.get("/tidak-ada-izin")

    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "UNAUTHORIZED"
    assert body["error"]["message"] == "Anda perlu masuk terlebih dahulu."


def test_request_id_dari_header_dipakai() -> None:
    """Kalau aplikasi mengirim X-Request-ID, nilai itu yang dipakai."""
    with TestClient(_build_app()) as client:
        response = client.get(
            "/alamat-yang-tidak-ada", headers={"X-Request-ID": "req_dari_aplikasi"}
        )

    assert response.json()["error"]["request_id"] == "req_dari_aplikasi"
