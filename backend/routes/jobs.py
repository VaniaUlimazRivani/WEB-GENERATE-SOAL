"""Endpoint generate, detail job, ekspor JSON/CSV, dan kirim ke web admin."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.core.difficulty import compute_target_composition
from backend.core.normalizer import normalize_answer_display, normalize_for_comparison
from backend.core.rate_limiter import generate_rate_limiter
from backend.core.validator import validate_package_composition
from backend.extensions import db
from backend.models import ExistingQuestion, GenerationJob, Package
from backend.services.admin import (
    AdminClientError,
    get_admin_client,
    serialize_questions_csv,
    serialize_questions_json,
)
from backend.services.generator_service import (
    approve_all_valid_drafts,
    build_job_export_zip,
    generate_job_with_drafts,
    get_sorted_approved_export_data,
    rerender_job_images,
)
from backend.services.llm import LLMError, get_llm_provider

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api")


def _job_composition_summary(job: GenerationJob) -> dict:
    package = job.paket
    base_comp = job.komposisi or (package.komposisi if package else None)
    target_comp = compute_target_composition(
        len(job.drafts),
        base_composition=base_comp,
        allowed_levels=package.kesulitan_diizinkan if package else None,
    )
    active_levels = [d.kesulitan for d in job.drafts if d.status != "ditolak"]
    approved_levels = [d.kesulitan for d in job.drafts if d.status == "disetujui"]

    by_bab: dict[int, list] = {}
    for d in job.drafts:
        by_bab.setdefault(d.bab or 1, []).append(d)

    komposisi_per_bab = {}
    for bab_num, bab_drafts in sorted(by_bab.items()):
        bab_target = compute_target_composition(
            len(bab_drafts),
            base_composition=(
                package.komposisi if (job.jumlah_bab or 1) > 1 and package else base_comp
            ),
            allowed_levels=package.kesulitan_diizinkan if package else None,
        )
        bab_approved = [d.kesulitan for d in bab_drafts if d.status == "disetujui"]
        komposisi_per_bab[str(bab_num)] = {
            "bab": bab_num,
            "jumlah": len(bab_drafts),
            "disetujui": len(bab_approved),
            "total_skor": sum(int(d.kesulitan_skor or 0) for d in bab_drafts),
            "target": bab_target,
            "komposisi_disetujui": validate_package_composition(bab_approved, bab_target),
        }

    return {
        "target_komposisi": target_comp,
        "komposisi_draf": validate_package_composition(active_levels, target_comp),
        "komposisi_disetujui": validate_package_composition(approved_levels, target_comp),
        "komposisi_per_bab": komposisi_per_bab,
        "jumlah_disetujui": len(approved_levels),
        "jumlah_total": len(job.drafts),
    }


@jobs_bp.post("/generate")
@jwt_required()
def generate_questions():
    # Batas laju (rate limiting) untuk melindungi biaya pemanggilan LLM
    max_req = int(current_app.config.get("GENERATE_RATE_LIMIT_MAX", 10))
    window_sec = int(current_app.config.get("GENERATE_RATE_LIMIT_WINDOW_SECONDS", 60))
    limiter_key = f"user:{get_jwt_identity() or request.remote_addr}"
    allowed, remaining, retry_after = generate_rate_limiter.check(
        limiter_key, max_requests=max_req, window_seconds=window_sec
    )
    if not allowed:
        resp = jsonify(
            {
                "error": f"Terlalu banyak permintaan generate. Silakan coba lagi dalam {retry_after} detik.",
                "retry_after": retry_after,
            }
        )
        resp.status_code = 429
        resp.headers["Retry-After"] = str(retry_after)
        return resp

    data = request.get_json(silent=True) or {}
    paket_id = data.get("paket_id")
    tema = str(data.get("tema", "") or "").strip()

    if not paket_id:
        return jsonify({"error": "paket_id wajib diisi."}), 400

    package = db.session.get(Package, int(paket_id))
    if not package:
        return jsonify({"error": "Paket tidak ditemukan."}), 404

    if not tema:
        tema = package.nama

    jumlah = int(data.get("jumlah") or package.jumlah_soal or 10)
    if jumlah < 1 or jumlah > 50:
        return jsonify({"error": "jumlah harus antara 1 sampai 50 soal."}), 400

    jumlah_bab = int(data.get("jumlah_bab") or 1)
    if jumlah_bab < 1 or jumlah_bab > 10:
        return jsonify({"error": "jumlah_bab harus antara 1 sampai 10 bab."}), 400

    nama_volume = str(data.get("nama_volume", "") or "").strip()
    catatan = str(data.get("catatan", "") or "")
    bahasa = data.get("bahasa")
    komposisi_override = data.get("komposisi")
    gaya_warna_ikon = data.get("gaya_warna_ikon")
    gaya_soal = str(data.get("gaya_soal") or "mixed").strip().lower()
    if gaya_soal not in ("mixed", "challenging", "classic"):
        gaya_soal = "mixed"

    try:
        llm = get_llm_provider(current_app.config)
        job, summary = generate_job_with_drafts(
            package=package,
            tema=tema,
            jumlah=jumlah,
            catatan=catatan,
            bahasa=bahasa,
            komposisi_override=komposisi_override,
            llm=llm,
            jumlah_bab=jumlah_bab,
            nama_volume=nama_volume,
            gaya_warna_ikon=str(gaya_warna_ikon).strip() if gaya_warna_ikon else None,
            gaya_soal=gaya_soal,
        )
    except LLMError as exc:
        return jsonify({"error": f"Gagal memanggil AI: {exc}"}), 502

    return (
        jsonify(
            {
                "job": job.to_dict(include_drafts=True),
                "ringkasan": summary,
            }
        ),
        201,
    )


@jobs_bp.get("/jobs")
@jwt_required()
def list_jobs():
    jobs = GenerationJob.query.order_by(GenerationJob.id.desc()).limit(50).all()
    return jsonify({"jobs": [j.to_dict() for j in jobs]}), 200


@jobs_bp.get("/jobs/<int:job_id>")
@jwt_required()
def get_job(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    return (
        jsonify(
            {
                "job": job.to_dict(include_drafts=True),
                "ringkasan": _job_composition_summary(job),
            }
        ),
        200,
    )


@jobs_bp.post("/jobs/<int:job_id>/rerender-images")
@jwt_required()
def rerender_job_all_images(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    mode = str(data.get("gaya_warna_ikon") or "").strip().lower() or None
    if mode and mode not in ("natural", "red_monochrome"):
        return jsonify({"error": "gaya_warna_ikon harus 'natural' atau 'red_monochrome'."}), 400

    count = rerender_job_images(job, icon_color_mode=mode)
    return (
        jsonify(
            {
                "rendered": count,
                "gaya_warna_ikon": mode,
                "job": job.to_dict(include_drafts=True),
                "ringkasan": _job_composition_summary(job),
            }
        ),
        200,
    )


@jobs_bp.get("/jobs/<int:job_id>/export")
@jwt_required()
def export_job(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    fmt = str(request.args.get("format", "json")).strip().lower()
    if fmt not in ("json", "csv", "zip", "zip_json", "zip_csv"):
        return (
            jsonify(
                {
                    "error": "Parameter format harus 'json', 'csv', 'zip', 'zip_json', atau 'zip_csv'."
                }
            ),
            400,
        )

    approved_items = get_sorted_approved_export_data(job)

    if fmt == "json":
        payload = serialize_questions_json(approved_items)
        return Response(
            payload,
            status=200,
            mimetype="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="job_{job.id}_approved.json"'
            },
        )

    if fmt == "csv":
        csv_text = serialize_questions_csv(approved_items)
        return Response(
            csv_text,
            status=200,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="job_{job.id}_approved.csv"'
            },
        )

    # Ekspor ZIP berisi JSON atau CSV + seluruh gambar PNG soal disetujui + ATTRIBUTION
    data_format = str(request.args.get("data_format", "")).strip().lower()
    if fmt == "zip_csv" or data_format == "csv":
        chosen_data = "csv"
    else:
        chosen_data = "json"

    zip_bytes = build_job_export_zip(job, data_format=chosen_data)
    return Response(
        zip_bytes,
        status=200,
        mimetype="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="job_{job.id}_approved_{chosen_data}.zip"'
        },
    )


@jobs_bp.post("/jobs/<int:job_id>/send-to-admin")
@jwt_required()
def send_job_to_admin(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    approved_items = get_sorted_approved_export_data(job)
    if not approved_items:
        return (
            jsonify(
                {"error": "Belum ada draf berstatus 'disetujui' untuk dikirim ke web admin."}
            ),
            400,
        )

    try:
        client = get_admin_client(current_app.config)
        result = client.send_questions(approved_items, batch_name=f"job_{job.id}")
    except (AdminClientError, NotImplementedError) as exc:
        return jsonify({"error": str(exc)}), 501

    # Catat soal yang sudah dikirim ke existing_questions (sumber="generator") agar tidak duplikat lagi
    existing_norms = {
        row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()
    }
    added_existing = 0
    for item in approved_items:
        jawaban_disp = normalize_answer_display(item["jawaban_utama"])
        norm = normalize_for_comparison(jawaban_disp)
        if norm and norm not in existing_norms:
            db.session.add(
                ExistingQuestion(
                    jawaban=jawaban_disp,
                    jawaban_norm=norm,
                    paket_id=job.paket_id,
                    sumber="generator",
                )
            )
            existing_norms.add(norm)
            added_existing += 1
    db.session.commit()

    return (
        jsonify(
            {
                "status": "berhasil",
                "hasil_admin": result,
                "ditambahkan_ke_existing": added_existing,
            }
        ),
        200,
    )


@jobs_bp.post("/jobs/<int:job_id>/approve-all")
@jwt_required()
def approve_all_job_drafts(job_id: int):
    """Setujui seluruh draf yang lolos validasi dalam satu volume sekaligus."""
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    include_rejected = bool(data.get("include_rejected", False))
    res = approve_all_valid_drafts(job, include_rejected=include_rejected)
    db.session.refresh(job)
    return (
        jsonify(
            {
                "job": job.to_dict(include_drafts=True),
                "ringkasan": res["ringkasan"],
                "disetujui_baru": res["disetujui_baru"],
                "sudah_disetujui": res["sudah_disetujui"],
                "dilewati_gagal_validasi": res["dilewati_gagal_validasi"],
                "dilewati_ditolak": res["dilewati_ditolak"],
            }
        ),
        200,
    )
