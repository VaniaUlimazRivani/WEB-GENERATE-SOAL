"""Endpoint pengelolaan katalog ikon (/api/icons), generate kartun animasi AI, Twemoji, dan unggah SVG/PNG custom."""

from __future__ import annotations

import base64
import hashlib
import io
import re
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from PIL import Image

from backend.core.image_renderer import (
    DEFAULT_CACHE_DIR,
    ImageRenderError,
    get_twemoji_svg,
    load_icon_rgba_image,
    rasterize_svg_to_image,
    remove_solid_white_background,
)
from backend.extensions import db
from backend.models import Icon
from backend.services.generator_service import normalize_license_meta
from backend.services.llm import LLMError, get_llm_provider
from backend.services.llm.base import sanitize_cartoon_svg

icons_bp = Blueprint("icons", __name__, url_prefix="/api/icons")

_SAFE_HEX_RE = re.compile(r"^[a-z0-9_-]{2,64}$")


def _cache_dir() -> Path:
    return Path(current_app.config.get("TWEMOJI_CACHE_DIR", str(DEFAULT_CACHE_DIR)))


def _normalize_icon_license_meta(raw: dict | None, *, default_source: str = "") -> dict:
    base = normalize_license_meta(raw)
    prompt_sumber = str((raw or {}).get("prompt_sumber") or "").strip() if isinstance(raw, dict) else ""
    if not base.get("sumber") and default_source:
        base["sumber"] = default_source
    base["prompt_sumber"] = prompt_sumber
    return base


def _icon_asset_sha256(kode_hex: str) -> str:
    code = (kode_hex or "").strip().lower()
    if not code or not _SAFE_HEX_RE.match(code):
        return ""
    cache_path = _cache_dir()
    for ext in (".png", ".svg"):
        candidate = cache_path / f"{code}{ext}"
        if candidate.exists() and candidate.stat().st_size > 20:
            return hashlib.sha256(candidate.read_bytes()).hexdigest()
    return ""


def _serialize_icon(icon: Icon) -> dict:
    d = icon.to_dict()
    code = (icon.kode_hex or "").strip().lower()
    d["sha256"] = _icon_asset_sha256(code)
    d["export_png_url"] = f"/api/icons/{code}/export-png"
    return d


def _slugify_ai_code(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", (text or "").strip().lower()).strip("_")
    if not slug:
        slug = "objek"
    base = f"ai_{slug}"[:54]
    candidate = base
    suffix = 2
    while Icon.query.filter_by(kode_hex=candidate).first() is not None:
        candidate = f"{base}_{suffix}"[:64]
        suffix += 1
    return candidate


def _save_custom_artwork(
    kode_hex: str,
    *,
    svg_content: str = "",
    png_base64: str = "",
    strip_white_bg: bool = False,
) -> str | None:
    """Simpan berkas ilustrasi SVG atau PNG custom/AI ke direktori cache ikon."""
    target_dir = _cache_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    svg_path = target_dir / f"{kode_hex}.svg"
    png_path = target_dir / f"{kode_hex}.png"

    if png_base64:
        b64_payload = png_base64.strip()
        if "," in b64_payload and b64_payload.lower().startswith("data:"):
            b64_payload = b64_payload.split(",", 1)[1]
        try:
            raw = base64.b64decode(b64_payload)
            img = Image.open(io.BytesIO(raw)).convert("RGBA")
        except Exception as exc:
            raise ValueError(f"Berkas PNG custom tidak valid: {exc}") from exc
        if strip_white_bg:
            img = remove_solid_white_background(img)
        img.thumbnail((512, 512), Image.Resampling.LANCZOS)
        out_buf = io.BytesIO()
        img.save(out_buf, format="PNG", optimize=True)
        png_path.write_bytes(out_buf.getvalue())
        if svg_path.exists():
            svg_path.unlink(missing_ok=True)
        return "png"

    if svg_content:
        try:
            clean_svg = sanitize_cartoon_svg(svg_content)
            rasterize_svg_to_image(clean_svg.encode("utf-8"), size=128)
        except Exception as exc:
            raise ValueError(f"Berkas SVG tidak valid atau gagal dirender: {exc}") from exc
        svg_path.write_text(clean_svg, encoding="utf-8")
        if png_path.exists():
            png_path.unlink(missing_ok=True)
        return "svg"

    return None


def _serve_icon_asset(kode_hex: str) -> Response:
    code = (kode_hex or "").strip().lower()
    if not _SAFE_HEX_RE.match(code):
        return jsonify({"error": "kode_hex tidak valid."}), 400

    cache_path = _cache_dir()
    png_file = cache_path / f"{code}.png"
    if png_file.exists() and png_file.stat().st_size > 20:
        resp = Response(png_file.read_bytes(), status=200, mimetype="image/png")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    svg_file = cache_path / f"{code}.svg"
    if svg_file.exists() and svg_file.stat().st_size > 20:
        resp = Response(svg_file.read_bytes(), status=200, mimetype="image/svg+xml")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    try:
        data = get_twemoji_svg(code, cache_dir=cache_path, timeout=10)
        resp = Response(data, status=200, mimetype="image/svg+xml")
        resp.headers["Cache-Control"] = "no-cache"
        return resp
    except ImageRenderError:
        return jsonify({"error": "Gambar ikon belum tersedia."}), 404


@icons_bp.get("/<string:kode_hex>/svg")
@jwt_required()
def get_icon_svg_file(kode_hex: str):
    """Sajikan berkas SVG/PNG lokal (ilustrasi AI, cache Twemoji, atau unggahan custom)."""
    return _serve_icon_asset(kode_hex)


@icons_bp.get("/<string:kode_hex>/image")
@jwt_required()
def get_icon_image_file(kode_hex: str):
    """Sajikan ilustrasi ikon (PNG kartun AI atau SVG kartun/Twemoji)."""
    return _serve_icon_asset(kode_hex)


@icons_bp.get("/<string:kode_hex>/export-png")
@jwt_required()
def export_icon_transparent_png(kode_hex: str):
    """Ekspor ikon sebagai PNG transparan RGBA 1024x1024 (< 2 MiB) siap unggah ke Pustaka Ilustrasi CMS Live."""
    code = (kode_hex or "").strip().lower()
    if not _SAFE_HEX_RE.match(code):
        return jsonify({"error": "kode_hex tidak valid."}), 400

    try:
        target_size = int(request.args.get("size", 1024))
    except (TypeError, ValueError):
        target_size = 1024
    target_size = max(256, min(2048, target_size))
    inner_size = max(128, int(round(target_size * 0.88)))

    try:
        art, _renderer = load_icon_rgba_image(
            code,
            size=inner_size,
            icon_color_mode="natural",
            cache_dir=_cache_dir(),
        )
    except ImageRenderError as exc:
        return jsonify({"error": f"Gagal merender PNG ikon '{code}': {exc}"}), 404

    canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
    aw, ah = art.size
    offset_x = (target_size - aw) // 2
    offset_y = (target_size - ah) // 2
    canvas.alpha_composite(art, (offset_x, offset_y))

    out_buf = io.BytesIO()
    canvas.save(out_buf, format="PNG", optimize=True)
    png_bytes = out_buf.getvalue()
    sha256_hex = hashlib.sha256(png_bytes).hexdigest()

    resp = Response(png_bytes, status=200, mimetype="image/png")
    resp.headers["Content-Disposition"] = (
        f'attachment; filename="{code}_{target_size}.png"'
    )
    resp.headers["X-Asset-Sha256"] = sha256_hex
    resp.headers["X-Asset-Dimensions"] = f"{target_size}x{target_size}"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@icons_bp.post("/generate")
@jwt_required()
def generate_icon_suggestion():
    """Generate otomatis ilustrasi kartun animasi AI (atau pencarian Twemoji) beserta metadata katalog."""
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "") or "").strip()
    mode = str(data.get("mode", "ai_cartoon") or "ai_cartoon").strip().lower()
    if mode not in ("ai_cartoon", "twemoji"):
        mode = "ai_cartoon"
    style_note = str(data.get("style_note", "") or "").strip()
    artwork_only = bool(data.get("artwork_only", False))

    if not query:
        return jsonify({"error": "Nama benda/ikon wajib diisi."}), 400

    try:
        llm = get_llm_provider(current_app.config)
    except LLMError as exc:
        return jsonify({"error": f"Gagal inisialisasi AI: {exc}"}), 502

    if mode == "ai_cartoon":
        if artwork_only and data.get("nama_id"):
            suggestion = {
                "kode_hex": str(data.get("kode_hex") or _slugify_ai_code(str(data.get("nama_id")))).strip().lower(),
                "nama_id": str(data.get("nama_id", query)).strip().lower(),
                "kata_utama": str(data.get("kata_utama") or data.get("nama_id") or query).strip().lower(),
                "nama_en": str(data.get("nama_en", "")).strip().lower(),
                "ambigu": bool(data.get("ambigu", False)),
                "sinonim": data.get("sinonim") or [],
                "deskripsi_netral": str(data.get("deskripsi_netral", "")).strip(),
                "deskripsi_netral_en": str(data.get("deskripsi_netral_en", "")).strip(),
                "tag": data.get("tag") or ["kartun_ai"],
            }
        else:
            try:
                suggestion = llm.suggest_icon_metadata(query)
            except LLMError as exc:
                return jsonify({"error": f"Gagal generate metadata ikon: {exc}"}), 502
            suggestion["kode_hex"] = _slugify_ai_code(
                suggestion.get("kata_utama") or suggestion.get("nama_id") or query
            )
            tags = list(suggestion.get("tag") or [])
            if "kartun_ai" not in tags:
                tags.append("kartun_ai")
            suggestion["tag"] = tags

        try:
            artwork = llm.generate_cartoon_illustration(
                query=query,
                nama_id=suggestion.get("nama_id", query),
                nama_en=suggestion.get("nama_en", ""),
                style_note=style_note,
            )
            if artwork.get("format") == "svg" and artwork.get("svg_content"):
                rasterize_svg_to_image(
                    str(artwork["svg_content"]).encode("utf-8"), size=128
                )
        except (LLMError, ImageRenderError, ValueError) as exc:
            return jsonify({"error": f"Gagal menggambar ilustrasi kartun AI: {exc}"}), 502

        already_exists = bool(
            suggestion.get("kode_hex")
            and Icon.query.filter_by(kode_hex=suggestion["kode_hex"]).first()
        )
        prompt_summary = f"{query} | {style_note}" if style_note else query
        suggestion["lisensi_meta"] = _normalize_icon_license_meta(
            {
                "jenis_lisensi": "original_inatechno",
                "pemilik": "INATECHNO",
                "sumber": (
                    f"Ilustrasi orisinal dibuat melalui AI Editor Studio "
                    f"({artwork.get('model') or 'Gemini'}). Prompt: {prompt_summary}"
                ),
                "url_bukti_lisensi": "",
                "atribusi": "Main Yuk by INATECHNO",
                "prompt_sumber": prompt_summary,
            }
        )
        return (
            jsonify(
                {
                    "mode": "ai_cartoon",
                    "suggestion": suggestion,
                    "artwork": artwork,
                    "svg_cached": True,
                    "already_exists": already_exists,
                }
            ),
            200,
        )

    # Mode Twemoji klasik
    try:
        suggestion = llm.suggest_icon_metadata(query)
    except LLMError as exc:
        return jsonify({"error": f"Gagal generate metadata ikon: {exc}"}), 502

    kode_hex = suggestion.get("kode_hex", "").strip().lower()
    svg_cached = False
    if kode_hex and _SAFE_HEX_RE.match(kode_hex):
        try:
            get_twemoji_svg(kode_hex, cache_dir=_cache_dir(), timeout=10)
            svg_cached = True
        except ImageRenderError:
            svg_cached = False

    already_exists = bool(
        kode_hex and Icon.query.filter_by(kode_hex=kode_hex).first()
    )
    suggestion["lisensi_meta"] = _normalize_icon_license_meta(
        {
            "jenis_lisensi": "cc_by_4",
            "pemilik": "Twitter / Twemoji",
            "sumber": f"https://github.com/jdecked/twemoji (kode {kode_hex})",
            "url_bukti_lisensi": "https://creativecommons.org/licenses/by/4.0/",
            "atribusi": "Twemoji by Twitter, Inc. (CC BY 4.0)",
            "prompt_sumber": query,
        }
    )
    return (
        jsonify(
            {
                "mode": "twemoji",
                "suggestion": suggestion,
                "artwork": None,
                "svg_cached": svg_cached,
                "already_exists": already_exists,
            }
        ),
        200,
    )


@icons_bp.post("/<int:icon_id>/illustrate")
@jwt_required()
def illustrate_existing_icon(icon_id: int):
    """Ubah ikon katalog yang sudah ada menjadi ilustrasi kartun animasi 2D buatan AI."""
    icon = db.session.get(Icon, icon_id)
    if not icon:
        return jsonify({"error": "Ikon tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    style_note = str(data.get("style_note", "") or "").strip()

    try:
        llm = get_llm_provider(current_app.config)
        artwork = llm.generate_cartoon_illustration(
            query=icon.kata_utama or icon.nama_id,
            nama_id=icon.nama_id,
            nama_en=icon.nama_en or "",
            style_note=style_note,
        )
        saved_fmt = _save_custom_artwork(
            icon.kode_hex.strip().lower(),
            svg_content=str(artwork.get("svg_content") or ""),
            png_base64=str(artwork.get("png_base64") or ""),
        )
    except (LLMError, ImageRenderError, ValueError) as exc:
        return jsonify({"error": f"Gagal menggambar kartun AI untuk '{icon.nama_id}': {exc}"}), 502

    tags = list(icon.tag or [])
    if "kartun_ai" not in tags:
        tags.append("kartun_ai")
        icon.tag = tags

    prompt_summary = (
        f"{icon.kata_utama or icon.nama_id} | {style_note}"
        if style_note
        else (icon.kata_utama or icon.nama_id)
    )
    icon.lisensi_meta = _normalize_icon_license_meta(
        {
            "jenis_lisensi": "original_inatechno",
            "pemilik": "INATECHNO",
            "sumber": (
                f"Ilustrasi orisinal dibuat melalui AI Editor Studio "
                f"({artwork.get('model') or 'Gemini'}). Prompt: {prompt_summary}"
            ),
            "url_bukti_lisensi": "",
            "atribusi": "Main Yuk by INATECHNO",
            "prompt_sumber": prompt_summary,
        }
    )
    db.session.commit()

    return (
        jsonify(
            {
                "icon": _serialize_icon(icon),
                "artwork": {
                    "format": saved_fmt or artwork.get("format"),
                    "model": artwork.get("model"),
                    "source": artwork.get("source"),
                },
            }
        ),
        200,
    )


@icons_bp.get("")
@jwt_required()
def list_icons():
    q = str(request.args.get("q", "")).strip().lower()
    tag = str(request.args.get("tag", "")).strip().lower()

    icons = Icon.query.order_by(Icon.id).all()
    results = []
    for ic in icons:
        d = _serialize_icon(ic)
        if q:
            haystack = " ".join(
                [d["nama_id"], d["nama_en"], d["kode_hex"]]
                + [str(s) for s in d["sinonim"]]
            ).lower()
            if q not in haystack:
                continue
        if tag and tag not in [str(t).lower() for t in d["tag"]]:
            continue
        results.append(d)

    return jsonify({"icons": results, "total": len(results)}), 200


@icons_bp.post("")
@jwt_required()
def create_icon():
    data = request.get_json(silent=True) or {}
    kode_hex = str(data.get("kode_hex", "")).strip().lower()
    nama_id = str(data.get("nama_id", "")).strip().lower()
    deskripsi_netral = str(data.get("deskripsi_netral", "")).strip()

    if not kode_hex or not nama_id or not deskripsi_netral:
        return (
            jsonify(
                {"error": "kode_hex, nama_id, dan deskripsi_netral wajib diisi."}
            ),
            400,
        )

    if not _SAFE_HEX_RE.match(kode_hex):
        return (
            jsonify(
                {"error": "kode_hex hanya boleh berisi huruf kecil, angka, '-', atau '_'."}
            ),
            400,
        )

    if Icon.query.filter_by(kode_hex=kode_hex).first():
        return jsonify({"error": f"Ikon dengan kode_hex '{kode_hex}' sudah ada."}), 409

    svg_content = str(data.get("svg_content", "") or "").strip()
    png_base64 = str(data.get("png_base64", "") or "").strip()
    if svg_content or png_base64:
        try:
            _save_custom_artwork(
                kode_hex,
                svg_content=svg_content,
                png_base64=png_base64,
                strip_white_bg=bool(data.get("strip_white_bg", False)),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
    else:
        try:
            get_twemoji_svg(kode_hex, cache_dir=_cache_dir(), timeout=10)
        except ImageRenderError:
            pass

    raw_license = data.get("lisensi_meta") if isinstance(data.get("lisensi_meta"), dict) else None
    if raw_license:
        lisensi_meta = _normalize_icon_license_meta(raw_license)
    elif svg_content or png_base64 or kode_hex.startswith("ai_"):
        lisensi_meta = _normalize_icon_license_meta(
            {
                "jenis_lisensi": "original_inatechno",
                "pemilik": "INATECHNO",
                "sumber": "Ilustrasi orisinal AI Editor Studio / unggahan kustom",
                "url_bukti_lisensi": "",
                "atribusi": "Main Yuk by INATECHNO",
                "prompt_sumber": nama_id,
            }
        )
    else:
        lisensi_meta = _normalize_icon_license_meta(
            {
                "jenis_lisensi": "cc_by_4",
                "pemilik": "Twitter / Twemoji",
                "sumber": f"https://github.com/jdecked/twemoji (kode {kode_hex})",
                "url_bukti_lisensi": "https://creativecommons.org/licenses/by/4.0/",
                "atribusi": "Twemoji by Twitter, Inc. (CC BY 4.0)",
                "prompt_sumber": nama_id,
            }
        )

    icon = Icon(
        kode_hex=kode_hex,
        nama_id=nama_id,
        kata_utama=str(data.get("kata_utama") or nama_id).strip().lower(),
        ambigu=bool(data.get("ambigu", False)),
        sinonim=data.get("sinonim") or [],
        nama_en=str(data.get("nama_en", "")).strip().lower(),
        deskripsi_netral=deskripsi_netral,
        deskripsi_netral_en=str(data.get("deskripsi_netral_en", "")).strip(),
        tag=data.get("tag") or [],
        lisensi_meta=lisensi_meta,
    )
    db.session.add(icon)
    db.session.commit()
    return jsonify(_serialize_icon(icon)), 201


@icons_bp.patch("/<int:icon_id>")
@jwt_required()
def update_icon(icon_id: int):
    icon = db.session.get(Icon, icon_id)
    if not icon:
        return jsonify({"error": "Ikon tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    old_hex = (icon.kode_hex or "").strip().lower()
    new_hex = old_hex
    if "kode_hex" in data:
        new_hex = str(data.get("kode_hex", "")).strip().lower()
        if not new_hex or not _SAFE_HEX_RE.match(new_hex):
            return (
                jsonify(
                    {
                        "error": "kode_hex hanya boleh berisi huruf kecil, angka, '-', atau '_'."
                    }
                ),
                400,
            )
        if new_hex != old_hex:
            dup = Icon.query.filter_by(kode_hex=new_hex).first()
            if dup and dup.id != icon.id:
                return (
                    jsonify(
                        {"error": f"Ikon dengan kode_hex '{new_hex}' sudah digunakan."}
                    ),
                    409,
                )

    for field in (
        "kode_hex",
        "nama_id",
        "kata_utama",
        "ambigu",
        "sinonim",
        "nama_en",
        "deskripsi_netral",
        "deskripsi_netral_en",
        "tag",
    ):
        if field in data:
            if field == "ambigu":
                val = bool(data[field])
            elif field == "kode_hex":
                val = new_hex
            elif field in ("nama_id", "kata_utama", "nama_en"):
                val = str(data[field] or "").strip().lower()
            elif field in ("deskripsi_netral", "deskripsi_netral_en"):
                val = str(data[field] or "").strip()
            elif field in ("sinonim", "tag"):
                raw_list = data[field]
                if isinstance(raw_list, str):
                    val = [s.strip().lower() for s in raw_list.split(",") if s.strip()]
                elif isinstance(raw_list, list):
                    val = [str(s).strip().lower() for s in raw_list if str(s).strip()]
                else:
                    val = []
            else:
                val = data[field]
            setattr(icon, field, val)

    if not (icon.nama_id or "").strip() or not (icon.deskripsi_netral or "").strip():
        return jsonify({"error": "nama_id dan deskripsi_netral wajib diisi."}), 400

    # Bila kode_hex diubah tanpa unggah gambar baru, pindahkan berkas cache lama bila ada
    svg_content = str(data.get("svg_content", "") or "").strip()
    png_base64 = str(data.get("png_base64", "") or "").strip()
    if new_hex != old_hex and not (svg_content or png_base64):
        cache_path = _cache_dir()
        for ext in (".png", ".svg"):
            old_file = cache_path / f"{old_hex}{ext}"
            new_file = cache_path / f"{new_hex}{ext}"
            if old_file.exists() and not new_file.exists():
                new_file.write_bytes(old_file.read_bytes())

    if svg_content or png_base64:
        try:
            _save_custom_artwork(
                new_hex,
                svg_content=svg_content,
                png_base64=png_base64,
                strip_white_bg=bool(data.get("strip_white_bg", False)),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    if "lisensi_meta" in data and isinstance(data.get("lisensi_meta"), dict):
        icon.lisensi_meta = _normalize_icon_license_meta(data["lisensi_meta"])

    db.session.commit()
    return jsonify(_serialize_icon(icon)), 200


@icons_bp.delete("/<int:icon_id>")
@jwt_required()
def delete_icon(icon_id: int):
    icon = db.session.get(Icon, icon_id)
    if not icon:
        return jsonify({"error": "Ikon tidak ditemukan."}), 404

    db.session.delete(icon)
    db.session.commit()
    return jsonify({"status": "dihapus", "id": icon_id}), 200
