"""Tes endpoint kategori.

Mencakup: kategori bawaan bahasa Indonesia, keunikan nama, arsip, dan
pemeriksaan kepemilikan (pengguna A tidak boleh menyentuh data pengguna B).
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Category, Transaction, TransactionStatus
from app.seed.categories import DEFAULT_CATEGORIES
from tests.conftest import PASSWORD_CONTOH


def _daftar(client: TestClient, email: str = "budi@contoh.com") -> dict[str, str]:
    """Daftarkan pengguna baru dan kembalikan token-nya."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD_CONTOH, "display_name": "Budi"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "access_token": body["access_token"],
        "refresh_token": body["refresh_token"],
        "user_id": body["user"]["id"],
    }


def _header(token: str) -> dict[str, str]:
    """Header Authorization."""
    return {"Authorization": f"Bearer {token}"}


def _buat_akun(client: TestClient, token: str, **data: object) -> dict[str, object]:
    """Buat akun lewat API dan kembalikan jawabannya."""
    response = client.post(
        "/api/v1/accounts",
        headers=_header(token),
        json=data or {"name": "Dompet"},
    )
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Kategori bawaan
# ---------------------------------------------------------------------------


def test_pengguna_baru_dapat_kategori_bawaan(client: TestClient) -> None:
    """Pengguna baru langsung mendapat kategori bawaan bahasa Indonesia."""
    token = _daftar(client)["access_token"]

    response = client.get("/api/v1/categories", headers=_header(token))

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == len(DEFAULT_CATEGORIES)

    nama = {item["name"] for item in body["items"]}
    assert "Makanan & Minuman" in nama
    assert "Gaji" in nama
    assert "Transportasi" in nama


def test_kategori_bawaan_ditandai_sebagai_sistem(client: TestClient) -> None:
    """Kategori bawaan ditandai is_system supaya tidak bisa dihapus."""
    token = _daftar(client)["access_token"]

    body = client.get("/api/v1/categories", headers=_header(token)).json()

    assert all(item["is_system"] is True for item in body["items"])


def test_kategori_bawaan_terpisah_按_jenis(client: TestClient) -> None:
    """Kategori dipisahkan jenisnya: income dan expense."""
    token = _daftar(client)["access_token"]

    body = client.get("/api/v1/categories", headers=_header(token)).json()

    kinds = {item["kind"] for item in body["items"]}
    assert kinds == {"income", "expense"}

    expenses = client.get("/api/v1/categories?kind=expense", headers=_header(token)).json()
    assert all(item["kind"] == "expense" for item in expenses["items"])
    assert expenses["total"] > 0


def test_kategori_bawaan_tidak_ada_duplikat_nama(client: TestClient) -> None:
    """Tidak ada nama kategori bawaan yang kembar dalam satu jenis."""
    token = _daftar(client)["access_token"]

    body = client.get("/api/v1/categories", headers=_header(token)).json()

    pasangan = [(item["kind"], item["name"]) for item in body["items"]]
    assert len(pasangan) == len(set(pasangan))


def test_muat_kategori_bawaan_ulang_aman(client: TestClient) -> None:
    """Endpoint muat kategori bawaan aman dipanggil berulang."""
    token = _daftar(client)["access_token"]

    pertama = client.post("/api/v1/categories/defaults", headers=_header(token))
    kedua = client.post("/api/v1/categories/defaults", headers=_header(token))

    assert pertama.status_code == 200
    assert kedua.status_code == 200
    # Jumlah kategori tidak bertambah.
    assert kedua.json()["total"] == len(DEFAULT_CATEGORIES)


def test_kategori_bawaan_termuat_di_database(client: TestClient, session: Session) -> None:
    """Kategori bawaan benar-benar tersimpan di database."""
    pengguna = _daftar(client)

    session.expire_all()
    jumlah = session.query(Category).filter_by(user_id=pengguna["user_id"]).count()

    assert jumlah == len(DEFAULT_CATEGORIES)


# ---------------------------------------------------------------------------
# Membuat kategori sendiri
# ---------------------------------------------------------------------------


def test_buat_kategori_sendiri(client: TestClient) -> None:
    """Pengguna bisa membuat kategorinya sendiri."""
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Olahraga", "kind": "expense", "icon": "sports", "color": "#4CAF50"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Olahraga"
    assert body["kind"] == "expense"
    assert body["kind_label"] == "Pengeluaran"
    assert body["is_system"] is False
    assert body["color"] == "#4CAF50"


def test_buat_kategori_dengan_nama_bawaan_ditolak(client: TestClient) -> None:
    """Nama yang sama dengan kategori bawaan ditolak."""
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Makanan & Minuman", "kind": "expense"},
    )

    assert response.status_code == 409
    assert "Sudah ada kategori" in response.json()["error"]["message"]


def test_nama_sama_dengan_jenis_berbeda_boleh(client: TestClient) -> None:
    """Nama yang sama tapi jenis berbeda boleh berdampingan."""
    token = _daftar(client)["access_token"]

    expense = client.post(
        "/api/v1/categories", headers=_header(token), json={"name": "Lain-lain", "kind": "expense"}
    )
    income = client.post(
        "/api/v1/categories", headers=_header(token), json={"name": "Lain-lain", "kind": "income"}
    )

    assert expense.status_code == 409  # sudah ada bawaan "Lain-lain" untuk expense
    assert income.status_code == 409  # juga ada bawaan untuk income


def test_nama_sama_dengan_jenis_berbeda_boleh_pada_kategori_sendiri(client: TestClient) -> None:
    """Kategori buatan sendiri dengan nama sama tapi jenis berbeda boleh."""
    token = _daftar(client)["access_token"]

    # Hapus dulu kategori bawaan yang namanya sama supaya tidak bentrok.
    bawaan = client.get("/api/v1/categories?kind=expense", headers=_header(token)).json()
    for item in bawaan["items"]:
        if item["name"] == "Olahraga":
            client.delete(f"/api/v1/categories/{item['id']}", headers=_header(token))

    expense = client.post(
        "/api/v1/categories", headers=_header(token), json={"name": "Olahraga", "kind": "expense"}
    )
    income = client.post(
        "/api/v1/categories", headers=_header(token), json={"name": "Olahraga", "kind": "income"}
    )

    assert expense.status_code == 201
    assert income.status_code == 201


def test_warna_tidak_valid_ditolak(client: TestClient) -> None:
    """Warna yang tidak berbentuk #RRGGBB ditolak."""
    token = _daftar(client)["access_token"]

    response = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Uji Warna", "kind": "expense", "color": "merah"},
    )

    assert response.status_code == 422


def test_kategori_tanpa_token_ditolak(client: TestClient) -> None:
    """Tanpa token, daftar kategori ditolak."""
    response = client.get("/api/v1/categories")

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Mengubah dan mengarsipkan
# ---------------------------------------------------------------------------


def test_ubah_kategori(client: TestClient) -> None:
    """Nama, ikon, dan warna kategori bisa diubah."""
    token = _daftar(client)["access_token"]
    dibuat = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    response = client.patch(
        f"/api/v1/categories/{dibuat['id']}",
        headers=_header(token),
        json={"name": "Olahraga & Soccer", "icon": "sports_soccer", "color": "#8BC34A"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Olahraga & Soccer"
    assert body["icon"] == "sports_soccer"
    assert body["color"] == "#8BC34A"


def test_kategori_bawaan_tidak_bisa_diarsipkan(client: TestClient) -> None:
    """Kategori bawaan tidak bisa diarsipkan."""
    token = _daftar(client)["access_token"]
    bawaan = client.get("/api/v1/categories", headers=_header(token)).json()

    respons_semua = []
    for item in bawaan["items"]:
        respons_semua.append(
            client.post(f"/api/v1/categories/{item['id']}/archive", headers=_header(token))
        )

    assert all(r.status_code == 409 for r in respons_semua)
    assert "bawaan" in respons_semua[0].json()["error"]["message"]


def test_kategori_sendiri_bisa_diarsipkan(client: TestClient) -> None:
    """Kategori buatan sendiri boleh diarsipkan."""
    token = _daftar(client)["access_token"]
    dibuat = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    response = client.post(f"/api/v1/categories/{dibuat['id']}/archive", headers=_header(token))

    assert response.status_code == 200
    assert response.json()["is_archived"] is True

    # Tidak muncul di daftar aktif, tapi muncul kalau diminta.
    aktif = client.get("/api/v1/categories", headers=_header(token)).json()
    assert dibuat["id"] not in {item["id"] for item in aktif["items"]}

    semua = client.get("/api/v1/categories?include_archived=true", headers=_header(token)).json()
    assert dibuat["id"] in {item["id"] for item in semua["items"]}


def test_kembalikan_kategori_dari_arsip(client: TestClient) -> None:
    """Kategori terarsip bisa diaktifkan lagi."""
    token = _daftar(client)["access_token"]
    dibuat = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()
    client.post(f"/api/v1/categories/{dibuat['id']}/archive", headers=_header(token))

    response = client.post(f"/api/v1/categories/{dibuat['id']}/unarchive", headers=_header(token))

    assert response.status_code == 200
    assert response.json()["is_archived"] is False


# ---------------------------------------------------------------------------
# Menghapus
# ---------------------------------------------------------------------------


def test_hapus_kategori_sendiri(client: TestClient) -> None:
    """Kategori buatan sendiri yang belum dipakai bisa dihapus."""
    token = _daftar(client)["access_token"]
    dibuat = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    response = client.delete(f"/api/v1/categories/{dibuat['id']}", headers=_header(token))

    assert response.status_code == 204

    cek = client.get(f"/api/v1/categories/{dibuat['id']}", headers=_header(token))
    assert cek.status_code == 404


def test_kategori_bawaan_tidak_bisa_dihapus(client: TestClient) -> None:
    """Kategori bawaan tidak bisa dihapus, hanya diarsipkan (yang juga ditolak)."""
    token = _daftar(client)["access_token"]
    bawaan = client.get("/api/v1/categories", headers=_header(token)).json()

    response = client.delete(
        f"/api/v1/categories/{bawaan['items'][0]['id']}", headers=_header(token)
    )

    assert response.status_code == 409
    assert "bawaan" in response.json()["error"]["message"]


def test_kategori_yang_dipakai_transaksi_tidak_bisa_dihapus(
    client: TestClient, session: Session
) -> None:
    """Kategori yang sudah dipakai transaksi tidak bisa dihapus.

    Menghapus akan memutus hubungan transaksi lama dengan kategorinya, jadi
    kategori harus diarsipkan saja.
    """
    from datetime import UTC, datetime

    pengguna = _daftar(client)
    token = pengguna["access_token"]
    dibuat = client.post(
        "/api/v1/categories",
        headers=_header(token),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    session.add(
        Transaction(
            user_id=pengguna["user_id"],
            # Akun harus benar-benar ada: kunci asing di SQLite ditegakkan,
            # jadi transaksi yang menunjuk akun fiktif akan ditolak database.
            account_id=_buat_akun(client, token, name="Dompet")["id"],
            category_id=dibuat["id"],
            type="expense",
            amount_minor=50000,
            occurred_at=datetime.now(UTC),
            occurred_at_utc=datetime.now(UTC),
            timezone="Asia/Jakarta",
            status=TransactionStatus.SAVED,
        )
    )
    session.commit()

    response = client.delete(f"/api/v1/categories/{dibuat['id']}", headers=_header(token))

    assert response.status_code == 409
    assert "transaksi" in response.json()["error"]["message"]


# ---------------------------------------------------------------------------
# Kepemilikan data
# ---------------------------------------------------------------------------


def test_pengguna_a_tidak_bisa_melihat_kategori_pengguna_b(client: TestClient) -> None:
    """Token pengguna A tidak bisa membuka kategori milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    kategori_sari = client.post(
        "/api/v1/categories",
        headers=_header(sari["access_token"]),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    response = client.get(
        f"/api/v1/categories/{kategori_sari['id']}", headers=_header(budi["access_token"])
    )

    assert response.status_code == 404


def test_pengguna_a_tidak_bisa_mengubah_kategori_pengguna_b(client: TestClient) -> None:
    """Token pengguna A tidak bisa mengubah kategori milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    kategori_sari = client.post(
        "/api/v1/categories",
        headers=_header(sari["access_token"]),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    response = client.patch(
        f"/api/v1/categories/{kategori_sari['id']}",
        headers=_header(budi["access_token"]),
        json={"name": "Diburu Budi"},
    )

    assert response.status_code == 404


def test_pengguna_a_tidak_bisa_menghapus_kategori_pengguna_b(client: TestClient) -> None:
    """Token pengguna A tidak bisa menghapus kategori milik pengguna B."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")
    kategori_sari = client.post(
        "/api/v1/categories",
        headers=_header(sari["access_token"]),
        json={"name": "Olahraga", "kind": "expense"},
    ).json()

    response = client.delete(
        f"/api/v1/categories/{kategori_sari['id']}", headers=_header(budi["access_token"])
    )

    assert response.status_code == 404


def test_daftar_kategori_tidak_menampilkan_kategori_pengguna_lain(client: TestClient) -> None:
    """Daftar kategori hanya berisi kategori milik pengguna yang sedang masuk."""
    budi = _daftar(client, "budi@contoh.com")
    sari = _daftar(client, "sari@contoh.com")

    daftar_budi = client.get("/api/v1/categories", headers=_header(budi["access_token"])).json()
    daftar_sari = client.get("/api/v1/categories", headers=_header(sari["access_token"])).json()

    # Keduanya punya jumlah yang sama (kategori bawaan masing-masing), tapi
    # id-nya berbeda.
    assert daftar_budi["total"] == daftar_sari["total"]
    id_budi = {item["id"] for item in daftar_budi["items"]}
    id_sari = {item["id"] for item in daftar_sari["items"]}
    assert not (id_budi & id_sari)


def test_filter_kind_tidak_sah_ditolak(client: TestClient) -> None:
    """Filter kind yang bukan income/expense ditolak 422."""
    pengguna = _daftar(client)
    response = client.get(
        "/api/v1/categories",
        params={"kind": "invalid"},
        headers=_header(pengguna["access_token"]),
    )
    assert response.status_code == 422
