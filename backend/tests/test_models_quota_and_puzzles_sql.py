"""Tes integrasi bank soal puzzles.sql, pelacak kuota token multi-model, auto-failover, dan Compare + SS."""

from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

from backend.core.normalizer import normalize_for_comparison
from backend.core.sql_importer import extract_answers_from_puzzles_sql
from backend.models import ExistingQuestion, Package
from backend.services.generator_service import generate_job_with_drafts
from backend.services.llm.base import LLMProvider
from backend.services.llm.gemini_client import GeminiProvider
from backend.services.llm.quota_tracker import (
    get_ordered_candidate_models,
    get_quota_snapshot,
    mark_model_exhausted,
    record_model_usage,
)

SAMPLE_SQL = """
INSERT INTO `puzzles` (`id`, `pack_id`, `stable_key`, `sort_order`, `difficulty`, `render_type`, `composition_json`, `asset_path`, `primary_answer`, `accepted_answers`, `clue`, `hint`, `explanation`, `publication_status`, `version`, `license`, `source_note`, `reviewed_by`, `reviewed_at`, `rights_confirmed`, `published_at`, `created_at`, `updated_at`, `created_by_admin_id`, `updated_by_admin_id`, `reviewed_by_admin_id`, `review_digest`, `lock_version`, `deleted_at`, `learning`) VALUES
('id1', 'pack1', 'k1', 1, 'easy', 'composition', '[]', NULL, 'BUAH HATI', '["BUAH HATI", "BUAH HATI KU"]', 'clue1', 'hint1', 'exp1', 'published', 1, '{}', NULL, NULL, NULL, 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 1, NULL, NULL),
('id2', 'pack1', 'k2', 2, 'medium', 'composition', '[]', NULL, 'NAIK DAUN', '["NAIK DAUN"]', 'clue2', 'hint2', 'exp2', 'published', 1, '{}', NULL, NULL, NULL, 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 1, NULL, NULL);
"""


def test_puzzles_sql_import_and_strict_duplicate_prevention(app, client, auth_headers):
    # 1. Parser SQL mengekstrak jawaban utama & varian unik
    parsed = extract_answers_from_puzzles_sql(SAMPLE_SQL)
    norms = {p["jawaban_norm"] for p in parsed}
    assert "BUAHHATI" in norms
    assert "NAIKDAUN" in norms
    assert "BUAHHATIKU" in norms

    # 2. Impor berkas SQL lewat API /api/existing-questions/import
    imp = client.post(
        "/api/existing-questions/import",
        headers=auth_headers,
        json={"sql": SAMPLE_SQL},
    )
    assert imp.status_code == 200
    body = imp.get_json()
    assert body["format"] == "sql"
    assert body["diimpor"] == 3

    # 3. Pastikan generator TIDAK PERNAH menghasilkan jawaban yang ada di puzzles.sql
    class DupProposingLLM(LLMProvider):
        provider_name = "gemini"
        model_name = "test-anti-dup"

        def _complete_json(self, system_prompt, user_prompt, context):
            if context.get("task") == "propose_answers":
                return json.dumps(
                    {
                        "soal": [
                            {"jawaban_utama": "BUAH HATI", "usulan_kesulitan": "Mudah"},
                            {"jawaban_utama": "NAIK DAUN", "usulan_kesulitan": "Mudah"},
                            {"jawaban_utama": "BUNGA KAMBOJA", "usulan_kesulitan": "Mudah"},
                            {"jawaban_utama": "KUCING BURUK", "usulan_kesulitan": "Sedang"},
                        ]
                    }
                )
            if context.get("task") == "write_question_texts_batch":
                return json.dumps(
                    {
                        "items": [
                            {
                                "urutan": it["urutan"],
                                "petunjuk": "Petunjuk singkat tanpa bocor.",
                                "penjelasan": it.get("penjelasan_bahan") or "Penjelasan.",
                                "deskripsi_visual": it.get("deskripsi_bahan") or "Deskripsi.",
                            }
                            for it in (context.get("items") or [])
                        ]
                    }
                )
            return json.dumps(
                {
                    "petunjuk": "Petunjuk singkat.",
                    "penjelasan": "Penjelasan.",
                    "deskripsi_visual": "Deskripsi.",
                }
            )

    with app.app_context():
        pkg = Package.query.filter_by(bahasa_konten="id").first()
        job, _ = generate_job_with_drafts(
            package=pkg,
            tema="Uji Anti Duplikat SQL",
            jumlah=2,
            catatan="",
            bahasa="id",
            komposisi_override=None,
            llm=DupProposingLLM(),
            jumlah_bab=1,
        )
        generated_norms = {
            normalize_for_comparison(d.jawaban_utama) for d in job.drafts
        }
        assert "BUAHHATI" not in generated_norms
        assert "NAIKDAUN" not in generated_norms
        assert "BUNGAKAMBOJA" in generated_norms


def test_real_puzzles_sql_sync_endpoint(app, client, auth_headers):
    real_sql = Path(__file__).resolve().parents[2] / "puzzles.sql"
    if not real_sql.exists():
        return
    app.config["PUZZLES_SQL_PATH"] = str(real_sql)
    res = client.post("/api/existing-questions/sync-puzzles-sql", headers=auth_headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["total_sql"] >= 1000
    assert data["diimpor"] >= 1000
    assert data["total_bank"] >= 1000

    # Sinkronisasi ulang harus idempoten (0 baru diimpor)
    res2 = client.post("/api/existing-questions/sync-puzzles-sql", headers=auth_headers)
    assert res2.status_code == 200
    assert res2.get_json()["diimpor"] == 0


def test_multi_model_quota_tracking_and_auto_failover(app, client, auth_headers):
    # 1. Cek endpoint kuota awal
    q0 = client.get("/api/models/quota", headers=auth_headers)
    assert q0.status_code == 200
    snap0 = q0.get_json()
    assert snap0["total_remaining_pct"] == 100.0
    assert len(snap0["models"]) >= 4

    # 2. Catat pemakaian token & simulasi model #1 kuota habis -> otomatis lanjut ke model #2
    with app.app_context():
        m1 = snap0["models"][0]["model"]
        m2 = snap0["models"][1]["model"]
        record_model_usage(m1, input_tokens=4000, output_tokens=1000)
        snap1 = get_quota_snapshot(app.config)
        m1_info = next(m for m in snap1["models"] if m["model"] == m1)
        assert m1_info["total_tokens"] == 5000
        assert m1_info["tokens_remaining"] == m1_info["daily_token_limit"] - 5000

        # Tandai model #1 kuota habis -> active_model harus berpindah ke model #2
        mark_model_exhausted(m1, reason="HTTP 429 RESOURCE_EXHAUSTED", next_model=m2)
        ordered = get_ordered_candidate_models(app.config)
        assert ordered[0] == m2
        snap2 = get_quota_snapshot(app.config)
        assert snap2["active_model"] == m2
        assert len(snap2["failover_events"]) >= 1

    # 3. Uji auto-failover langsung di GeminiProvider saat model #1 mengembalikan HTTP 429
    resp_429 = MagicMock(status_code=429, text="RESOURCE_EXHAUSTED quota exceeded")
    resp_200 = MagicMock(status_code=200)
    resp_200.json.return_value = {
        "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 45},
        "candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}],
    }

    with app.app_context():
        provider = GeminiProvider(
            api_key="fake-test-key",
            model="gemini-3.1-flash-lite",
            fallback_models=["gemini-3.5-flash-lite"],
        )
        with patch("backend.services.llm.gemini_client.requests.post", side_effect=[resp_429, resp_200]):
            out = provider._complete_json("sys", "usr", {"task": "test"})
        assert '{"ok": true}' in out
        assert provider.model_name == "gemini-3.5-flash-lite"
        snap3 = get_quota_snapshot(app.config)
        m2_after = next(m for m in snap3["models"] if m["model"] == "gemini-3.5-flash-lite")
        assert m2_after["total_tokens"] >= 165

    # 4. Reset kuota via API
    rst = client.post("/api/models/quota/reset", headers=auth_headers, json={})
    assert rst.status_code == 200
    assert rst.get_json()["quota"]["total_tokens_used"] == 0


def test_compare_models_and_screenshot_png(client, auth_headers):
    pkgs = client.get("/api/packages", headers=auth_headers).get_json()["packages"]
    pkg_id = pkgs[0]["id"]

    res = client.post(
        "/api/models/compare",
        headers=auth_headers,
        json={
            "paket_id": pkg_id,
            "tema": "Uji Perbandingan Model",
            "jumlah": 2,
            "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"],
        },
    )
    assert res.status_code == 200
    data = res.get_json()
    assert len(data["results"]) == 2
    assert data["results"][0]["status"] == "berhasil"
    assert data["results"][1]["status"] == "berhasil"
    assert data["results"][0]["duplicate_bank_count"] == 0
    assert data["results"][1]["duplicate_bank_count"] == 0

    # Unduh Screenshot (SS) PNG perbandingan
    ss_resp = client.get(
        f"/api/models/compare/{data['compare_id']}/screenshot",
        headers=auth_headers,
    )
    assert ss_resp.status_code == 200
    assert ss_resp.mimetype == "image/png"
    with Image.open(io.BytesIO(ss_resp.data)) as im:
        assert im.width >= 800
        assert im.height >= 400
