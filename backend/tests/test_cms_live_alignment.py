"""Pengujian penyelarasan CMS Live Main Yuk! (Poin 1, 2, dan 3)."""

from __future__ import annotations

import io
import json
import zipfile

from PIL import Image

from backend.models import Package


def test_content_modes_and_generate_all_four_targets(client, app, auth_headers):
    headers = auth_headers

    # 1. Daftar 4 jenis konten + 6 kategori resmi Main Langsung
    modes_res = client.get("/api/content-modes", headers=headers)
    assert modes_res.status_code == 200
    modes_data = modes_res.get_json()
    mode_ids = [m["id"] for m in modes_data["content_types"]]
    assert mode_ids == ["paket_volume", "main_langsung", "liga_mingguan", "soal_arena"]
    cat_slugs = [c["slug"] for c in modes_data["main_langsung_categories"]]
    assert cat_slugs == ["cities", "foods", "objects", "expressions", "blend", "culture"]

    with app.app_context():
        pkg = Package.query.first()
        pkg_id = pkg.id

    # 2. Generate mode Main Langsung (kategori foods) dengan metadata lisensi kustom
    ml_res = client.post(
        "/api/generate",
        headers=headers,
        json={
            "paket_id": pkg_id,
            "jenis_konten": "main_langsung",
            "kategori_slug": "foods",
            "jumlah": 3,
            "jumlah_bab": 1,
            "bahasa": "id",
            "lisensi_meta": {
                "jenis_lisensi": "original_inatechno",
                "pemilik": "Tim Vania INATECHNO",
                "sumber": "AI Editor Studio Main Yuk!",
                "url_bukti_lisensi": "",
                "atribusi": "Main Yuk by INATECHNO",
            },
        },
    )
    assert ml_res.status_code == 201, ml_res.get_json()
    ml_job = ml_res.get_json()["job"]
    assert ml_job["jenis_konten"] == "main_langsung"
    assert ml_job["kategori_slug"] == "foods"
    assert ml_job["lisensi_meta"]["pemilik"] == "Tim Vania INATECHNO"

    # 3. Generate mode Liga Mingguan (default 5 soal bila jumlah dikosongkan)
    liga_res = client.post(
        "/api/generate",
        headers=headers,
        json={
            "paket_id": pkg_id,
            "jenis_konten": "liga_mingguan",
            "bahasa": "id",
        },
    )
    assert liga_res.status_code == 201, liga_res.get_json()
    liga_job = liga_res.get_json()["job"]
    assert liga_job["jenis_konten"] == "liga_mingguan"
    assert liga_job["jumlah"] == 5
    assert len(liga_job["drafts"]) == 5

    # 4. Generate mode Soal Arena -> stable_key harus cms_arena/...
    arena_res = client.post(
        "/api/generate",
        headers=headers,
        json={
            "paket_id": pkg_id,
            "jenis_konten": "soal_arena",
            "jumlah": 3,
            "jumlah_bab": 1,
            "bahasa": "id",
        },
    )
    assert arena_res.status_code == 201, arena_res.get_json()
    arena_job = arena_res.get_json()["job"]
    assert arena_job["jenis_konten"] == "soal_arena"

    # 5. Uji filter daftar job per jenis_konten & counts_by_jenis untuk navigasi koleksi
    list_all = client.get("/api/jobs", headers=headers)
    assert list_all.status_code == 200
    list_all_data = list_all.get_json()
    assert list_all_data["counts_by_jenis"]["main_langsung"] >= 1
    assert list_all_data["counts_by_jenis"]["liga_mingguan"] >= 1
    assert list_all_data["counts_by_jenis"]["soal_arena"] >= 1

    list_ml = client.get("/api/jobs?jenis_konten=main_langsung&kategori_slug=foods", headers=headers)
    assert list_ml.status_code == 200
    ml_jobs = list_ml.get_json()["jobs"]
    assert len(ml_jobs) >= 1
    assert all(j["jenis_konten"] == "main_langsung" and j["kategori_slug"] == "foods" for j in ml_jobs)

    # Setujui semua draf valid di job Arena lalu uji CMS Live Import JSON & ZIP
    approve_res = client.post(
        f"/api/jobs/{arena_job['id']}/approve-all",
        headers=headers,
        json={},
    )
    assert approve_res.status_code == 200

    cms_res = client.get(
        f"/api/jobs/{arena_job['id']}/cms-import-json",
        headers=headers,
    )
    assert cms_res.status_code == 200
    cms_payload = cms_res.get_json()
    assert cms_payload["content_type"] == "arena"
    assert cms_payload["jenis_konten"] == "soal_arena"
    assert cms_payload["import_key"]
    assert cms_payload["slug"]
    assert cms_payload["total_puzzles"] >= 1
    first_puzzle = cms_payload["puzzles"][0]
    assert first_puzzle["publication_status"] == "draft"
    assert first_puzzle["stable_key"].startswith("cms_arena/")
    assert first_puzzle["difficulty"] in ("easy", "medium", "hard")
    assert first_puzzle["primary_answer"]
    assert first_puzzle["asset_sha256"]

    # Uji endpoint /export?format=cms_json
    dl_cms = client.get(
        f"/api/jobs/{arena_job['id']}/export?format=cms_json",
        headers=headers,
    )
    assert dl_cms.status_code == 200
    assert "cms_import.json" in dl_cms.headers.get("Content-Disposition", "")
    parsed_dl = json.loads(dl_cms.data.decode("utf-8"))
    assert parsed_dl["import_key"] == cms_payload["import_key"]

    # Uji ZIP export menyertakan cms_import_ready.json + subfolder images/bab_1/
    zip_res = client.get(
        f"/api/jobs/{arena_job['id']}/export?format=zip_json",
        headers=headers,
    )
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.data), "r") as zf:
        names = zf.namelist()
        assert "cms_import_ready.json" in names
        assert "soal_disetujui.json" in names
        assert "ATTRIBUTION.txt" in names
        assert any(n.startswith("images/bab_1/") and n.endswith(".png") for n in names)


def test_pustaka_ilustrasi_icon_export_png_sha256_and_license(client, app, auth_headers, tmp_path):
    headers = auth_headers
    app.config["TWEMOJI_CACHE_DIR"] = str(tmp_path / "icon_cache")

    sample_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'
        '<circle cx="128" cy="128" r="96" fill="#FF8A3D" stroke="#2D1B12" stroke-width="8"/>'
        '<circle cx="96" cy="108" r="14" fill="#FFFFFF"/>'
        '<circle cx="160" cy="108" r="14" fill="#FFFFFF"/>'
        "</svg>"
    )

    # Buat ikon kartun baru lengkap dengan metadata lisensi Pustaka Ilustrasi
    create_res = client.post(
        "/api/icons",
        headers=headers,
        json={
            "kode_hex": "ai_jeruk_uji",
            "nama_id": "jeruk uji",
            "kata_utama": "jeruk",
            "deskripsi_netral": "Buah bulat berwarna oranye cerah dengan permukaan halus.",
            "tag": ["buah", "kartun_ai"],
            "svg_content": sample_svg,
            "lisensi_meta": {
                "jenis_lisensi": "original_inatechno",
                "pemilik": "INATECHNO",
                "sumber": "Ilustrasi kartun AI untuk pengujian Pustaka Ilustrasi",
                "url_bukti_lisensi": "",
                "atribusi": "Main Yuk by INATECHNO",
                "prompt_sumber": "jeruk kartun lucu",
            },
        },
    )
    assert create_res.status_code == 201, create_res.get_json()
    created = create_res.get_json()
    assert created["kode_hex"] == "ai_jeruk_uji"
    assert len(created["sha256"]) == 64
    assert created["lisensi_meta"]["jenis_lisensi"] == "original_inatechno"
    assert created["lisensi_meta"]["prompt_sumber"] == "jeruk kartun lucu"

    # Ekspor PNG transparan 1024x1024 siap unggah ke Pustaka Ilustrasi CMS Live
    png_res = client.get(
        "/api/icons/ai_jeruk_uji/export-png?size=1024",
        headers=headers,
    )
    assert png_res.status_code == 200
    assert png_res.mimetype == "image/png"
    assert len(png_res.headers.get("X-Asset-Sha256", "")) == 64
    assert png_res.headers.get("X-Asset-Dimensions") == "1024x1024"
    assert len(png_res.data) < 2 * 1024 * 1024  # < 2 MiB sesuai syarat CMS Live

    img = Image.open(io.BytesIO(png_res.data))
    assert img.mode == "RGBA"
    assert img.size == (1024, 1024)
    # Sudut kanvas harus transparan (alpha = 0)
    assert img.getpixel((0, 0))[3] == 0
