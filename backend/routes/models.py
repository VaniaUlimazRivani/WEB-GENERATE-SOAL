"""Endpoint manajemen multi-model Gemini, sisa kuota token harian, dan perbandingan (compare + SS) antar model."""

from __future__ import annotations

import re
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import jwt_required
from sqlalchemy import func

from backend.extensions import db
from backend.models import ExistingQuestion, Package
from backend.services.compare_service import compare_models_generate
from backend.services.llm.quota_tracker import (
    get_quota_snapshot,
    reset_daily_quota,
    save_model_chain,
)

models_bp = Blueprint("models", __name__, url_prefix="/api/models")

_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,80}$")
_SAFE_IMG_RE = re.compile(r"^[a-zA-Z0-9_.-]{4,120}\.png$")


def _comparisons_root() -> Path:
    images_root = Path(
        str(
            current_app.config.get(
                "GENERATED_IMAGES_DIR",
                Path(__file__).resolve().parents[1] / "data" / "generated_images",
            )
        )
    )
    return images_root / "comparisons"


@models_bp.get("/quota")
@jwt_required()
def get_models_quota():
    """Ambil ringkasan penggunaan token hari ini, sisa kuota tiap model Gemini, & total bank soal."""
    snap = get_quota_snapshot(current_app.config)
    bank_total = db.session.query(func.count(ExistingQuestion.id)).scalar() or 0
    sql_count = (
        db.session.query(func.count(ExistingQuestion.id))
        .filter(ExistingQuestion.sumber == "puzzles_sql")
        .scalar()
        or 0
    )
    snap["bank_soal_total"] = int(bank_total)
    snap["bank_puzzles_sql_total"] = int(sql_count)
    return jsonify(snap), 200


@models_bp.patch("/config")
@jwt_required()
def update_models_config():
    """Simpan urutan prioritas multi-model Gemini, status aktif, serta batas kuota token harian."""
    data = request.get_json(silent=True) or {}
    models_list = data.get("models")
    if not isinstance(models_list, list) or not models_list:
        return jsonify({"error": "Field 'models' harus berupa daftar model yang tidak kosong."}), 400

    save_model_chain(models_list)
    snap = get_quota_snapshot(current_app.config)
    return jsonify(snap), 200


@models_bp.post("/quota/reset")
@jwt_required()
def reset_models_quota():
    """Reset hitungan penggunaan token harian dan hapus status kuota_habis untuk 1 model atau semua."""
    data = request.get_json(silent=True) or {}
    model_id = str(data.get("model", "") or "").strip() or None
    reset_daily_quota(model_id=model_id)
    snap = get_quota_snapshot(current_app.config)
    return jsonify({"status": "direset", "quota": snap}), 200


@models_bp.post("/compare")
@jwt_required()
def compare_models():
    """Bandingkan hasil generate 2-4 model Gemini pada ketentuan identik + hasilkan SS PNG perbandingan."""
    data = request.get_json(silent=True) or {}
    paket_id = data.get("paket_id")
    models = data.get("models") or []
    tema = str(data.get("tema", "") or "").strip()
    jumlah = int(data.get("jumlah", 3) or 3)
    bahasa = str(data.get("bahasa", "") or "").strip() or None
    catatan = str(data.get("catatan", "") or "").strip()
    gaya_soal = str(data.get("gaya_soal", "mixed") or "mixed").strip().lower()

    if not paket_id:
        pkg = Package.query.order_by(Package.id).first()
    else:
        pkg = db.session.get(Package, int(paket_id))
    if not pkg:
        return jsonify({"error": "Paket tidak ditemukan."}), 404

    if not isinstance(models, list) or len(models) < 2:
        return jsonify({"error": "Pilih minimal 2 model Gemini untuk dibandingkan."}), 400

    try:
        result = compare_models_generate(
            package=pkg,
            tema=tema or pkg.nama,
            models=[str(m) for m in models],
            jumlah=jumlah,
            bahasa=bahasa,
            catatan=catatan,
            gaya_soal=gaya_soal,
            app_config=current_app.config,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(result), 200


@models_bp.get("/compare/<string:compare_id>/screenshot")
@jwt_required()
def get_compare_screenshot(compare_id: str):
    if not _SAFE_ID_RE.match(compare_id):
        return jsonify({"error": "compare_id tidak valid."}), 400
    ss_path = _comparisons_root() / compare_id / "comparison_ss.png"
    if not ss_path.exists():
        return jsonify({"error": "Screenshot perbandingan tidak ditemukan."}), 404
    as_download = request.args.get("download", "").lower() in ("1", "true", "yes")
    return send_file(
        ss_path,
        mimetype="image/png",
        as_attachment=as_download,
        download_name=f"{compare_id}_perbandingan_model.png",
    )


@models_bp.get("/compare/<string:compare_id>/card/<string:filename>")
@jwt_required()
def get_compare_card_image(compare_id: str, filename: str):
    if not _SAFE_ID_RE.match(compare_id) or not _SAFE_IMG_RE.match(filename):
        return jsonify({"error": "Parameter gambar tidak valid."}), 400
    img_path = _comparisons_root() / compare_id / filename
    if not img_path.exists():
        return jsonify({"error": "Gambar kartu soal tidak ditemukan."}), 404
    return send_file(img_path, mimetype="image/png")
