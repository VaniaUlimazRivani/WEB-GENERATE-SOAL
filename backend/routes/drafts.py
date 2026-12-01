"""Endpoint pengelolaan draf (/api/drafts)."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import jwt_required

from backend.core.difficulty import sort_by_difficulty_and_order
from backend.core.normalizer import normalize_for_comparison, slugify_filename
from backend.core.text_builder import (
    build_explanation,
    build_neutral_visual_description,
)
from backend.extensions import db
from backend.models import Draft, GenerationJob, Package
from backend.routes.packages import _compute_next_volume_for_package
from backend.services.generator_service import (
    cycle_draft_background,
    get_runtime_settings,
    load_icon_catalog,
    move_draft_position,
    move_draft_to_job,
    regenerate_single_draft,
    render_draft_image_if_eligible,
    revalidate_job_drafts,
)
from backend.services.llm import LLMError, get_llm_provider

drafts_bp = Blueprint("drafts", __name__, url_prefix="/api/drafts")


@drafts_bp.get("")
@jwt_required()
def list_drafts():
    job_id = request.args.get("job_id", type=int)
    query = Draft.query
    allowed_levels = None

    if job_id is not None:
        job = db.session.get(GenerationJob, job_id)
        if not job:
            return jsonify({"error": "Job tidak ditemukan."}), 404
        query = query.filter_by(job_id=job_id)
        if job.paket:
            allowed_levels = job.paket.kesulitan_diizinkan

    drafts = query.order_by(Draft.urutan).all()
    items = [d.to_dict() for d in drafts]

    if request.args.get("sort_by_difficulty", "true").lower() == "true":
        items = sort_by_difficulty_and_order(items, allowed_levels=allowed_levels)

    return jsonify({"drafts": items}), 200


@drafts_bp.patch("/<int:draft_id>")
@jwt_required()
def update_draft(draft_id: int):
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}

    if "jawaban_utama" in data:
        draft.jawaban_utama = str(data["jawaban_utama"]).strip()

    if "deskripsi_visual" in data:
        draft.deskripsi_visual = str(data["deskripsi_visual"]).strip()

    if "petunjuk" in data:
        draft.petunjuk = str(data["petunjuk"]).strip()

    if "penjelasan" in data:
        draft.penjelasan = str(data["penjelasan"]).strip()

    if "varian_jawaban" in data:
        raw_var = data["varian_jawaban"]
        if isinstance(raw_var, str):
            draft.varian_jawaban = [
                line.strip() for line in raw_var.splitlines() if line.strip()
            ]
        elif isinstance(raw_var, list):
            draft.varian_jawaban = [
                str(v).strip() for v in raw_var if str(v).strip()
            ]

    if "kesulitan" in data and data["kesulitan"]:
        draft.kesulitan = str(data["kesulitan"]).strip()
        draft.kesulitan_manual = True

    need_rerender = False

    if "warna_latar" in data and data["warna_latar"]:
        draft.warna_latar = str(data["warna_latar"]).strip().upper()
        need_rerender = True

    if "rebus" in data and isinstance(data["rebus"], list):
        _, icons_by_id = load_icon_catalog()
        icons_by_hex = {
            str(ic.get("kode_hex", "")).strip().lower(): ic
            for ic in icons_by_id.values()
        }
        normalized_rebus = []
        for item in data["rebus"]:
            tipe = str(item.get("tipe", "")).strip().lower()
            if tipe == "huruf":
                teks = normalize_for_comparison(str(item.get("teks", "")))
                normalized_rebus.append({"tipe": "huruf", "teks": teks})
            else:
                kode_hex = str(item.get("kode_hex", "")).strip().lower()
                ikon_id = item.get("ikon_id")
                icon_meta = (
                    icons_by_hex.get(kode_hex)
                    or (icons_by_id.get(ikon_id) if ikon_id is not None else None)
                    or {}
                )
                if not kode_hex and icon_meta:
                    kode_hex = str(icon_meta.get("kode_hex", "")).strip().lower()
                if ikon_id is None and icon_meta:
                    ikon_id = icon_meta.get("id")
                kata = normalize_for_comparison(
                    str(
                        item.get("kata")
                        or icon_meta.get("kata_utama")
                        or icon_meta.get("nama_id")
                        or ""
                    )
                )
                coret_raw = item.get("coret")
                coret = (
                    normalize_for_comparison(str(coret_raw))
                    if coret_raw is not None and str(coret_raw).strip()
                    else None
                )
                ganti_raw = item.get("ganti")
                ganti = (
                    normalize_for_comparison(str(ganti_raw))
                    if ganti_raw is not None and str(ganti_raw).strip()
                    else None
                )
                gaya_balon = str(item.get("gaya_balon") or "").strip().lower() or None
                cell_payload = {
                    "tipe": "ikon",
                    "kode_hex": kode_hex,
                    "kata": kata,
                    "coret": coret,
                    "ikon_id": ikon_id,
                }
                if ganti:
                    cell_payload["ganti"] = ganti
                    cell_payload["gaya_balon"] = "ganti"
                elif gaya_balon in ("coret", "posisi", "ganti"):
                    cell_payload["gaya_balon"] = gaya_balon
                normalized_rebus.append(cell_payload)
        draft.rebus = normalized_rebus
        need_rerender = True
        if normalized_rebus and draft.gambar_status == "butuh_susunan_manual":
            draft.gambar_status = "otomatis"

        if data.get("auto_build_texts"):
            runtime_settings = get_runtime_settings()
            lang = draft.job.bahasa if draft.job else "id"
            draft.deskripsi_visual = build_neutral_visual_description(
                normalized_rebus,
                icons_by_id=icons_by_id,
                icons_by_hex=icons_by_hex,
                language=lang,
                neutral_mode=runtime_settings["mode_netral"],
            )
            draft.penjelasan = build_explanation(
                normalized_rebus,
                draft.jawaban_utama,
                icons_by_id=icons_by_id,
                icons_by_hex=icons_by_hex,
                language=lang,
            )

    if need_rerender:
        render_draft_image_if_eligible(draft)

    db.session.commit()

    # Jalankan validator ulang dan hitung ulang skor seragam per level TANPA mengacak nomor # soal
    summary = revalidate_job_drafts(
        draft.job, reassign_difficulty=False, renumber_by_level=False
    )
    db.session.refresh(draft)

    # Jika soal yang sudah disetujui menjadi gagal validasi setelah diedit, kembalikan ke status draf
    if draft.status == "disetujui" and not draft.validasi.get("bisa_disetujui", False):
        draft.status = "draf"
        db.session.commit()

    return jsonify({"draft": draft.to_dict(), "ringkasan": summary}), 200


@drafts_bp.post("/<int:draft_id>/regenerate")
@jwt_required()
def regenerate_draft(draft_id: int):
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    catatan_tambahan = str(data.get("catatan", "") or "")

    try:
        llm = get_llm_provider(current_app.config)
        updated, summary = regenerate_single_draft(
            draft, llm=llm, catatan_tambahan=catatan_tambahan
        )
    except LLMError as exc:
        return jsonify({"error": f"Gagal membuat ulang soal: {exc}"}), 502

    return jsonify({"draft": updated.to_dict(), "ringkasan": summary}), 200


@drafts_bp.post("/<int:draft_id>/approve")
@jwt_required()
def approve_draft(draft_id: int):
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    # Pastikan validasi terbaru dijalankan sebelum persetujuan
    summary = revalidate_job_drafts(draft.job, reassign_difficulty=False)
    db.session.refresh(draft)

    if not draft.validasi.get("bisa_disetujui", False):
        return (
            jsonify(
                {
                    "error": "Soal yang gagal validasi tidak dapat disetujui.",
                    "validasi": draft.validasi,
                }
            ),
            400,
        )

    draft.status = "disetujui"
    db.session.commit()
    summary = revalidate_job_drafts(draft.job, reassign_difficulty=False)
    return jsonify({"draft": draft.to_dict(), "ringkasan": summary}), 200


@drafts_bp.post("/<int:draft_id>/reject")
@jwt_required()
def reject_draft(draft_id: int):
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    draft.status = "ditolak"
    db.session.commit()
    summary = revalidate_job_drafts(draft.job, reassign_difficulty=False)
    return jsonify({"draft": draft.to_dict(), "ringkasan": summary}), 200


@drafts_bp.get("/<int:draft_id>/image")
@jwt_required()
def get_draft_image(draft_id: int):
    """Sajikan atau unduh gambar PNG kartu soal 1100x520 untuk satu draf."""
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    img_path = Path(draft.gambar_path) if draft.gambar_path else None
    if not img_path or not img_path.exists():
        rendered = render_draft_image_if_eligible(draft)
        if rendered:
            db.session.commit()
            img_path = rendered

    if not img_path or not img_path.exists():
        return jsonify({"error": "Gambar kartu soal belum tersedia untuk draf ini."}), 404

    download = str(request.args.get("download", "0")).lower() in ("1", "true", "yes")
    download_name = slugify_filename(draft.jawaban_utama or f"soal_{draft.id}")
    resp = send_file(
        img_path,
        mimetype="image/png",
        as_attachment=download,
        download_name=download_name,
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp


@drafts_bp.post("/<int:draft_id>/change-bg")
@jwt_required()
def change_draft_background(draft_id: int):
    """Ganti warna latar pastel kartu soal dan render ulang PNG."""
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    requested_color = data.get("warna_latar")
    updated, next_color = cycle_draft_background(draft, requested_color=requested_color)
    return (
        jsonify(
            {
                "draft": updated.to_dict(),
                "warna_latar": next_color,
            }
        ),
        200,
    )


@drafts_bp.post("/<int:draft_id>/move")
@jwt_required()
def move_draft(draft_id: int):
    """Pindahkan soal: naik/turun dalam bab, pindah bab, atau pindah antar Volume / Paket berbeda."""
    draft = db.session.get(Draft, draft_id)
    if not draft:
        return jsonify({"error": "Draf tidak ditemukan."}), 404

    source_job = draft.job
    data = request.get_json(silent=True) or {}
    direction = data.get("direction")
    target_bab = data.get("target_bab")
    target_job_id = data.get("target_job_id")
    target_paket_id = data.get("target_paket_id")
    target_nama_volume = str(data.get("target_nama_volume", "") or "").strip()

    # 1. Pindah antar Volume / Paket berbeda
    if target_job_id is not None or target_paket_id is not None:
        target_job: GenerationJob | None = None
        if target_job_id is not None:
            try:
                target_job = db.session.get(GenerationJob, int(target_job_id))
            except (TypeError, ValueError):
                return jsonify({"error": "target_job_id tidak valid."}), 400
            if not target_job:
                return jsonify({"error": "Volume/Job tujuan tidak ditemukan."}), 404
        else:
            try:
                pkg = db.session.get(Package, int(target_paket_id))
            except (TypeError, ValueError):
                return jsonify({"error": "target_paket_id tidak valid."}), 400
            if not pkg:
                return jsonify({"error": "Paket tujuan tidak ditemukan."}), 404

            # Buat volume baru di paket tujuan (atau gunakan nama_volume yang diminta)
            _, next_vol = _compute_next_volume_for_package(pkg)
            vol_name = target_nama_volume or next_vol
            dest_bab_val = max(1, min(10, int(target_bab or 1)))
            target_job = GenerationJob(
                paket_id=pkg.id,
                tema=pkg.nama,
                jumlah=0,
                jumlah_bab=dest_bab_val,
                nama_volume=vol_name,
                bahasa=pkg.bahasa_konten or "id",
                catatan="Volume tujuan pemindahan soal",
                status="selesai",
            )
            db.session.add(target_job)
            db.session.commit()

        updated, source_summary, _ = move_draft_to_job(
            draft,
            target_job=target_job,
            target_bab=int(target_bab) if target_bab is not None else 1,
        )
        db.session.refresh(source_job)
        db.session.refresh(target_job)
        return (
            jsonify(
                {
                    "draft": updated.to_dict(),
                    "job": source_job.to_dict(include_drafts=True),
                    "ringkasan": source_summary,
                    "moved_across_job": source_job.id != target_job.id,
                    "target_job": {
                        "id": target_job.id,
                        "paket_id": target_job.paket_id,
                        "paket_nama": target_job.paket.nama if target_job.paket else "",
                        "nama_volume": target_job.nama_volume,
                        "tema": target_job.tema,
                        "jumlah": target_job.jumlah,
                        "jumlah_bab": target_job.jumlah_bab,
                    },
                }
            ),
            200,
        )

    # 2. Pindah urutan / bab dalam volume yang sama
    if direction not in ("up", "down", None) or (direction is None and target_bab is None):
        return (
            jsonify(
                {
                    "error": "Sertakan 'direction' ('up'/'down'), 'target_bab', 'target_job_id', atau 'target_paket_id'."
                }
            ),
            400,
        )

    updated, summary = move_draft_position(
        draft,
        direction=str(direction) if direction else None,
        target_bab=int(target_bab) if target_bab is not None else None,
    )
    return (
        jsonify(
            {
                "draft": updated.to_dict(),
                "job": updated.job.to_dict(include_drafts=True),
                "ringkasan": summary,
                "moved_across_job": False,
            }
        ),
        200,
    )
