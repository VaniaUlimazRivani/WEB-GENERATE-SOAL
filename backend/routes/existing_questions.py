"""Endpoint pengelolaan & impor bank soal eksisting dari CSV maupun SQL (puzzles.sql) (/api/existing-questions)."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func

from backend.core.normalizer import normalize_answer_display, normalize_for_comparison
from backend.core.sql_importer import extract_answers_from_puzzles_sql
from backend.extensions import db
from backend.models import ExistingQuestion
from backend.seeds.seed_db import sync_puzzles_sql_bank

existing_bp = Blueprint(
    "existing_questions", __name__, url_prefix="/api/existing-questions"
)


@existing_bp.get("")
@jwt_required()
def list_existing_questions():
    q = str(request.args.get("q", "") or "").strip()
    limit = request.args.get("limit", type=int)

    total_all = db.session.query(func.count(ExistingQuestion.id)).scalar() or 0
    sumber_rows = (
        db.session.query(ExistingQuestion.sumber, func.count(ExistingQuestion.id))
        .group_by(ExistingQuestion.sumber)
        .all()
    )
    sumber_counts = {str(s or "admin"): int(c) for s, c in sumber_rows}

    query = ExistingQuestion.query
    if q:
        q_norm = normalize_for_comparison(q)
        like_raw = f"%{q}%"
        like_norm = f"%{q_norm}%" if q_norm else like_raw
        query = query.filter(
            (ExistingQuestion.jawaban.ilike(like_raw))
            | (ExistingQuestion.jawaban_norm.ilike(like_norm))
        )

    matched_total = query.count()
    query = query.order_by(ExistingQuestion.id.desc())
    if limit is not None and limit > 0:
        query = query.limit(min(limit, 5000))
    items = query.all()

    sql_path = Path(current_app.config.get("PUZZLES_SQL_PATH", ""))
    return (
        jsonify(
            {
                "existing_questions": [i.to_dict() for i in items],
                "total": total_all,
                "matched_total": matched_total,
                "sumber_counts": sumber_counts,
                "puzzles_sql_available": bool(sql_path.exists()),
                "puzzles_sql_name": sql_path.name if sql_path.exists() else None,
            }
        ),
        200,
    )


@existing_bp.post("/sync-puzzles-sql")
@jwt_required()
def sync_puzzles_sql_endpoint():
    """Sinkronkan ulang seluruh soal dari file puzzles.sql di root proyek ke bank anti-duplikat."""
    sql_path = Path(current_app.config.get("PUZZLES_SQL_PATH", ""))
    if not sql_path.exists():
        return (
            jsonify(
                {
                    "error": f"Berkas bank soal SQL tidak ditemukan di {sql_path.name}."
                }
            ),
            404,
        )

    res = sync_puzzles_sql_bank(sql_path)
    total_all = db.session.query(func.count(ExistingQuestion.id)).scalar() or 0
    return (
        jsonify(
            {
                "status": "berhasil",
                "file": sql_path.name,
                "diimpor": res["diimpor"],
                "dilewati": res["dilewati"],
                "total_sql": res["total_sql"],
                "total_bank": total_all,
            }
        ),
        200,
    )


@existing_bp.post("/import")
@jwt_required()
def import_existing_questions():
    """Impor daftar soal eksisting dari file CSV atau SQL dump (puzzles.sql), atau body teks/JSON."""
    raw_content = ""
    filename = ""
    default_paket_id = request.form.get("paket_id", type=int)

    if "file" in request.files:
        uploaded = request.files["file"]
        filename = (uploaded.filename or "").strip().lower()
        raw_content = uploaded.read().decode("utf-8-sig", errors="replace")
    elif request.is_json:
        body = request.get_json(silent=True) or {}
        raw_content = str(body.get("sql") or body.get("csv") or "")
        filename = "upload.sql" if body.get("sql") else "upload.csv"
        default_paket_id = body.get("paket_id")
    else:
        raw_content = request.get_data(as_text=True) or ""

    if not raw_content.strip():
        return jsonify({"error": "Isi berkas CSV/SQL tidak boleh kosong."}), 400

    existing_norms = {
        row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()
    }
    imported = 0
    skipped = 0

    is_sql = filename.endswith(".sql") or (
        "insert into" in raw_content.lower() and "puzzles" in raw_content.lower()
    )

    if is_sql:
        extracted = extract_answers_from_puzzles_sql(raw_content)
        if not extracted:
            return (
                jsonify(
                    {
                        "error": "Tidak ada baris INSERT INTO `puzzles` valid ditemukan pada berkas SQL."
                    }
                ),
                400,
            )
        for item in extracted:
            norm = item["jawaban_norm"]
            if norm in existing_norms:
                skipped += 1
                continue
            db.session.add(
                ExistingQuestion(
                    jawaban=item["jawaban"],
                    jawaban_norm=norm,
                    paket_id=default_paket_id,
                    sumber="puzzles_sql",
                )
            )
            existing_norms.add(norm)
            imported += 1
    else:
        reader = csv.DictReader(io.StringIO(raw_content))
        if not reader.fieldnames:
            return jsonify({"error": "Header CSV tidak valid."}), 400

        for row in reader:
            raw_answer = (
                row.get("jawaban")
                or row.get("jawaban_utama")
                or row.get("answer")
                or ""
            ).strip()
            if not raw_answer:
                skipped += 1
                continue

            jawaban_disp = normalize_answer_display(raw_answer)
            norm = normalize_for_comparison(jawaban_disp)
            if not norm or norm in existing_norms:
                skipped += 1
                continue

            row_paket_id = default_paket_id
            if row.get("paket_id") and str(row["paket_id"]).strip().isdigit():
                row_paket_id = int(str(row["paket_id"]).strip())

            sumber = (row.get("sumber") or "admin").strip() or "admin"
            db.session.add(
                ExistingQuestion(
                    jawaban=jawaban_disp,
                    jawaban_norm=norm,
                    paket_id=row_paket_id,
                    sumber=sumber,
                )
            )
            existing_norms.add(norm)
            imported += 1

    db.session.commit()
    total_all = db.session.query(func.count(ExistingQuestion.id)).scalar() or 0
    return (
        jsonify(
            {
                "status": "berhasil",
                "format": "sql" if is_sql else "csv",
                "diimpor": imported,
                "dilewati": skipped,
                "total_bank": total_all,
            }
        ),
        200,
    )
