"""Tes render kartu 980x780 gaya merah di latar krem 2x2, recolor SVG 4 warna, verifikasi keras, ZIP, dan rate limit."""

from __future__ import annotations

import io
import json
import zipfile

import pytest
from PIL import Image

from backend.core.image_renderer import (
    BG_COLOR_CREAM,
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    COLOR_DARK_RED,
    COLOR_RED,
    COLOR_WHITE,
    ImageRenderError,
    map_hex_color_to_red_palette,
    outline_twemoji_svg_natural,
    recolor_twemoji_svg,
    render_rebus_card,
)
from backend.core.rate_limiter import generate_rate_limiter
from backend.seeds.icons_seed import SEED_ICONS

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _icons_maps() -> tuple[dict[str, dict], dict[int, dict]]:
    by_hex: dict[str, dict] = {}
    by_id: dict[int, dict] = {}
    for idx, ic in enumerate(SEED_ICONS, start=1):
        rec = {"id": idx, **ic}
        by_hex[ic["kode_hex"]] = rec
        by_id[idx] = rec
    return by_hex, by_id


def test_luminance_recolor_mapping_and_svg_outline():
    # Putih murni (L=1.0 > 0.93) -> #FFFFFF
    assert map_hex_color_to_red_palette("#FFFFFF") == COLOR_WHITE
    assert map_hex_color_to_red_palette("#F5F5F5") == COLOR_WHITE
    # Kuning cerah / merah terang (0.42 < L <= 0.93) -> #D93A3C
    assert map_hex_color_to_red_palette("#FFCC4D") == COLOR_RED
    # Biru tua / hitam (L <= 0.42) -> #9C1F26
    assert map_hex_color_to_red_palette("#292F33") == COLOR_DARK_RED
    assert map_hex_color_to_red_palette("#000000") == COLOR_DARK_RED

    sample_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><circle cx="18" cy="18" r="10" fill="#FFCC4D"/><rect x="1" y="1" width="5" height="5" fill="#111111"/></svg>'
    recolored = recolor_twemoji_svg(sample_svg).decode("utf-8")
    assert COLOR_RED in recolored
    assert COLOR_DARK_RED in recolored
    assert 'stroke="#6B2226"' in recolored
    assert 'stroke-width="0.32"' in recolored

    # Mode warna asli objek: warna asli (#FFCC4D) tetap utuh + garis tepi tipis #6B2226
    natural = outline_twemoji_svg_natural(sample_svg).decode("utf-8")
    assert "#FFCC4D" in natural
    assert 'stroke="#6B2226"' in natural
    assert 'stroke-width="0.26"' in natural


def test_render_3_cells_and_4_cells_exact_980x780_cream_bg(tmp_path):
    by_hex, by_id = _icons_maps()

    # 3 sel: BUNGA KAMBOJA (2 atas, 1 tengah bawah)
    rebus_3 = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]
    out3 = tmp_path / "bunga_kamboja.png"
    res3 = render_rebus_card(
        rebus_3, by_id, out3, jawaban_utama="BUNGA KAMBOJA", icons_by_hex=by_hex
    )
    assert out3.exists()
    assert out3.read_bytes().startswith(PNG_SIGNATURE)
    assert res3.width == CANVAS_WIDTH == 980
    assert res3.height == CANVAS_HEIGHT == 780
    assert res3.bg_color == BG_COLOR_CREAM == "#FDE5C9"
    assert res3.cell_count == 3
    assert res3.icon_count == 2
    assert len(res3.bubble_boxes) == 1
    assert len(res3.letter_boxes) == 1
    assert res3.letter_boxes[0].font_size == 140  # 3 huruf -> 140 px

    with Image.open(out3) as im:
        assert im.format == "PNG"
        assert im.size == (980, 780)
        # Pojok latar harus #FDE5C9 = (253, 229, 201)
        assert im.getpixel((5, 5)) == (253, 229, 201)

    # 4 sel (2x2) dengan 2 sel huruf bergantian (Gaya 1 putih & Gaya 2 merah)
    rebus_4 = [
        {"tipe": "ikon", "kode_hex": "1f409", "kata": "NAGA", "coret": "GA"},
        {"tipe": "huruf", "teks": "SI"},
        {"tipe": "ikon", "kode_hex": "1f446", "kata": "JARI", "coret": "RI"},
        {"tipe": "huruf", "teks": "DI"},
    ]
    out4 = tmp_path / "nasi_jadi.png"
    res4 = render_rebus_card(
        rebus_4, by_id, out4, jawaban_utama="NASI JADI", icons_by_hex=by_hex
    )
    assert res4.cell_count == 4
    assert res4.icon_count == 2
    assert len(res4.bubble_boxes) == 2
    assert len(res4.letter_boxes) == 2
    assert res4.letter_boxes[0].font_size == 200  # 2 huruf -> 200 px
    assert res4.letter_boxes[1].font_size == 200
    # Pastikan tidak ada kotak balon/huruf yang terpotong keluar kanvas 980x780
    for box in res4.cell_boxes + res4.bubble_boxes:
        assert box.x0 >= 0 and box.y0 >= 0
        assert box.x1 <= 980 and box.y1 <= 780

    # Uji mode menantang: balon pola posisi (_ _ ❌KU) + balon ganti langsung (❌B = H) + ikon '+' (2795)
    rebus_challenging = [
        {"tipe": "ikon", "kode_hex": "1f4d5", "kata": "BUKU", "coret": "B", "ganti": "H", "gaya_balon": "ganti"},
        {"tipe": "huruf", "teks": "M"},
        {"tipe": "ikon", "kode_hex": "1f6c1", "kata": "MANDI", "coret": None},
        {"tipe": "ikon", "kode_hex": "2795", "kata": "TAMBAH", "coret": None},
    ]
    out_ch = tmp_path / "hukum_mandi_tambah.png"
    res_ch = render_rebus_card(
        rebus_challenging,
        by_id,
        out_ch,
        jawaban_utama="HUKUM MANDI TAMBAH",
        icons_by_hex=by_hex,
        icon_color_mode="natural",
    )
    assert out_ch.exists()
    assert res_ch.icon_count == 3
    assert len(res_ch.bubble_boxes) == 1
    assert res_ch.bubble_boxes[0].text == "B = H"


def test_render_refuses_to_create_image_when_answer_mismatch(tmp_path):
    by_hex, by_id = _icons_maps()
    rebus = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]
    out_file = tmp_path / "should_not_exist.png"
    with pytest.raises(ImageRenderError):
        render_rebus_card(
            rebus, by_id, out_file, jawaban_utama="JAWABAN SALAH", icons_by_hex=by_hex
        )
    assert not out_file.exists()


def test_api_image_endpoint_zip_export_and_llm_usage(client, auth_headers):
    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]

    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": pkg_id, "tema": "Peribahasa", "jumlah": 3, "bahasa": "id"},
    )
    assert gen_resp.status_code == 201
    job = gen_resp.get_json()["job"]

    usage = job["llm_usage"]
    assert usage is not None
    assert usage["provider"] == "mock"
    assert usage["calls"] >= 2
    assert usage["total_tokens"] > 0

    draft = job["drafts"][0]
    assert draft["gambar_path"] is not None
    assert draft["warna_latar"] == BG_COLOR_CREAM

    img_resp = client.get(f"/api/drafts/{draft['id']}/image", headers=auth_headers)
    assert img_resp.status_code == 200
    assert img_resp.mimetype == "image/png"
    with Image.open(io.BytesIO(img_resp.data)) as im:
        assert im.size == (980, 780)

    # Setujui 2 soal valid lalu ekspor ZIP
    approved_ids = []
    for d in job["drafts"]:
        if d["validasi"].get("bisa_disetujui") and len(approved_ids) < 2:
            assert (
                client.post(f"/api/drafts/{d['id']}/approve", headers=auth_headers).status_code
                == 200
            )
            approved_ids.append(d["id"])
    assert len(approved_ids) == 2

    for fmt, expected_data_file in (("zip_json", "soal_disetujui.json"), ("zip_csv", "soal_disetujui.csv")):
        zip_resp = client.get(
            f"/api/jobs/{job['id']}/export?format={fmt}", headers=auth_headers
        )
        assert zip_resp.status_code == 200
        with zipfile.ZipFile(io.BytesIO(zip_resp.data)) as zf:
            names = zf.namelist()
            assert expected_data_file in names
            assert "ATTRIBUTION.txt" in names
            img_entries = [n for n in names if n.startswith("images/") and n.endswith(".png")]
            assert len(img_entries) == 2
            for entry in img_entries:
                with Image.open(io.BytesIO(zf.read(entry))) as im:
                    assert im.size == (980, 780)
            if expected_data_file.endswith(".json"):
                parsed = json.loads(zf.read(expected_data_file).decode("utf-8"))
                assert len(parsed) == 2
                assert parsed[0]["rebus"][0]["tipe"] in ("ikon", "huruf")


def test_generate_rate_limiting_returns_429(app, client, auth_headers):
    generate_rate_limiter.reset()
    app.config["GENERATE_RATE_LIMIT_MAX"] = 2
    app.config["GENERATE_RATE_LIMIT_WINDOW_SECONDS"] = 60

    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]
    payload = {"paket_id": pkg_id, "tema": "Uji Rate Limit", "jumlah": 1, "bahasa": "id"}

    assert client.post("/api/generate", headers=auth_headers, json=payload).status_code == 201
    assert client.post("/api/generate", headers=auth_headers, json=payload).status_code == 201

    third = client.post("/api/generate", headers=auth_headers, json=payload)
    assert third.status_code == 429
    assert "Retry-After" in third.headers


def test_ai_cartoon_svg_and_png_rendering(tmp_path):
    from backend.core.image_renderer import (
        is_custom_cartoon_svg,
        outline_twemoji_svg_natural,
        remove_solid_white_background,
        render_rebus_card,
    )
    from backend.services.llm.base import sanitize_cartoon_svg

    # 1. Sanitasi SVG kartun: hapus <script>, <text>, dan <rect> latar penuh
    dirty_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'
        '<defs><linearGradient id="g1"><stop offset="0%" stop-color="#FF9E64"/><stop offset="100%" stop-color="#F25F4C"/></linearGradient></defs>'
        '<rect x="0" y="0" width="256" height="256" fill="#FFFFFF"/>'
        '<script>alert(1)</script>'
        '<text x="10" y="20">LABEL</text>'
        '<circle cx="128" cy="128" r="88" fill="url(#g1)" stroke="#2B1B17" stroke-width="5"/>'
        '</svg>'
    )
    clean_svg = sanitize_cartoon_svg(dirty_svg)
    assert "<script" not in clean_svg.lower()
    assert "<text" not in clean_svg.lower()
    assert 'width="256"' not in clean_svg
    assert is_custom_cartoon_svg(clean_svg.encode("utf-8"))
    # Kartun AI dipertahankan utuh (tidak ditimpa outline Twemoji 0.26)
    assert outline_twemoji_svg_natural(clean_svg.encode("utf-8")) == clean_svg.encode("utf-8")

    # 2. Hapus latar putih solid pada PNG kartun raster -> RGBA transparan
    white_img = Image.new("RGBA", (64, 64), (255, 255, 255, 255))
    for y in range(20, 44):
        for x in range(20, 44):
            white_img.putpixel((x, y), (220, 40, 40, 255))
    cut = remove_solid_white_background(white_img)
    assert cut.size == (24, 24)
    assert cut.getpixel((12, 12))[3] == 255

    # 3. Render kartu 980x780 menggunakan gabungan kartun SVG AI & PNG AI
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    (cache_dir / "ai_kartun_svg.svg").write_text(clean_svg, encoding="utf-8")
    cut.save(cache_dir / "ai_kartun_png.png", format="PNG")

    rebus = [
        {"tipe": "ikon", "kode_hex": "ai_kartun_svg", "kata": "BECAK", "coret": "CAK", "gaya_balon": "posisi"},
        {"tipe": "ikon", "kode_hex": "ai_kartun_png", "kata": "UDANG", "coret": "U", "gaya_balon": "posisi"},
        {"tipe": "huruf", "teks": "AN"},
    ]
    out_png = tmp_path / "card_cartoon.png"
    res = render_rebus_card(
        rebus=rebus,
        jawaban_utama="BEDANG AN",
        icons_by_id={},
        output_path=out_png,
        cache_dir=cache_dir,
    )
    assert out_png.exists()
    assert (res.width, res.height) == (980, 780)
    assert res.icon_count == 2
