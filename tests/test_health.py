"""Tes endpoint kesehatan."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import __version__


def test_health_root_ok(client: TestClient) -> None:
    """GET /health di akar menjawab ok."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_v1_ok(client: TestClient) -> None:
    """GET /api/v1/health menjawab ok beserta keterangan aplikasi."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"] == "Finance Intelligence AI"
    assert body["app_env"] == "development"
    assert body["version"] == __version__


def test_openapi_tersedia(client: TestClient) -> None:
    """Dokumentasi API otomatis bisa dibuka dan memuat endpoint kesehatan."""
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/health" in paths
    assert "/api/v1/health" in paths
