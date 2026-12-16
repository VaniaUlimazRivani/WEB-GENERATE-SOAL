"""Orkestrasi alur generate soal, render PNG otomatis, revalidasi, regenerate, dan ekspor."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import zipfile
from pathlib import Path
from typing import Any

from flask import current_app

from backend.core.difficulty import (
    DEFAULT_DIFFICULTY_WEIGHTS,
    DEFAULT_LEVEL_SCORES,
    assign_difficulties,
    calculate_difficulty_score,
    compute_target_composition,
    get_level_score,
    sort_by_difficulty_and_order,
)
from backend.core.image_renderer import (
    BG_COLOR_CREAM,
    DEFAULT_ICON_COLOR_MODE,
    DEFAULT_PASTEL_COLORS,
    ImageRenderError,
    render_rebus_card,
)
from backend.core.normalizer import (
    count_letters,
    count_words,
    normalize_answer_display,
    normalize_for_comparison,
    slugify_filename,
)
from backend.core.rebus_solver import solve_rebus
from backend.core.text_builder import (
    build_explanation,
    build_neutral_visual_description,
)
from backend.core.validator import (
    validate_draft,
    validate_package_composition,
    validate_plain_icons_quota,
)
from backend.extensions import db
from backend.models import Draft, ExistingQuestion, GenerationJob, Icon, Package, Setting
from backend.services.admin import (
    serialize_questions_csv,
    serialize_questions_json,
)
from backend.services.llm.base import LLMError, LLMProvider

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]

VALID_CONTENT_TYPES = (
    "paket_volume",
    "main_langsung",
    "liga_mingguan",
    "soal_arena",
)

MAIN_LANGSUNG_CATEGORIES: list[dict[str, str]] = [
    {"slug": "cities", "nama": "Tebak Kota"},
    {"slug": "foods", "nama": "Tebak Makanan"},
    {"slug": "objects", "nama": "Tebak Benda"},
    {"slug": "expressions", "nama": "Tebak Ungkapan"},
    {"slug": "blend", "nama": "Campuran"},
    {"slug": "culture", "nama": "Minang"},
]

DEFAULT_LICENSE_META: dict[str, str] = {
    "jenis_lisensi": "original_inatechno",
    "pemilik": "INATECHNO",
    "sumber": "Dibuat melalui AI Editor Studio Main Yuk! dengan kurasi & verifikasi editor.",
    "url_bukti_lisensi": "",
    "atribusi": "Ikon Twemoji oleh Twitter/Jdecked (CC BY 4.0: https://creativecommons.org/licenses/by/4.0/).",
}


def normalize_license_meta(raw: dict[str, Any] | None) -> dict[str, str]:
    base = dict(DEFAULT_LICENSE_META)
    if isinstance(raw, dict):
        for key in base:
            if key in raw and raw[key] is not None:
                base[key] = str(raw[key]).strip()
    return base


def get_runtime_settings() -> dict[str, Any]:
    """Ambil pengaturan aktif dari tabel settings dengan fallback nilai bawaan."""
    rows = {s.kunci: s.nilai for s in Setting.query.all()}
    return {
        "bobot_skor": rows.get("bobot_skor") or dict(DEFAULT_DIFFICULTY_WEIGHTS),
        "skor_per_level": rows.get("skor_per_level") or dict(DEFAULT_LEVEL_SCORES),
        "warna_pastel": rows.get("warna_pastel") or list(DEFAULT_PASTEL_COLORS),
        "mode_netral": bool(rows.get("mode_netral", True)),
        "gaya_warna_ikon": str(rows.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE),
        "kesulitan_diizinkan": rows.get("kesulitan_diizinkan")
        or ["Mudah", "Sedang", "Sulit"],
    }


def load_icon_catalog() -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    icons = [ic.to_dict() for ic in Icon.query.order_by(Icon.id).all()]
    by_id = {ic["id"]: ic for ic in icons}
    return icons, by_id


def _image_render_dirs() -> tuple[Path, Path, Path]:
    images_dir = Path(
        current_app.config.get(
            "GENERATED_IMAGES_DIR",
            str(PROJECT_ROOT / "backend" / "data" / "generated_images"),
        )
    )
    cache_dir = Path(
        current_app.config.get(
            "TWEMOJI_CACHE_DIR", str(PROJECT_ROOT / "assets" / "twemoji_cache")
        )
    )
    font_path = Path(
        current_app.config.get(
            "FONT_POPPINS_BOLD_PATH",
            str(PROJECT_ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"),
        )
    )
    return images_dir, cache_dir, font_path


def render_draft_image_if_eligible(
    draft: Draft,
    *,
    icons_by_id: dict[int, dict[str, Any]] | None = None,
    pastel_colors: list[str] | None = None,
    bg_color: str | None = None,
    icon_color_mode: str | None = None,
) -> Path | None:
    """Render PNG 980x780 (kotak 2x2) bila susunan 3-4 sel terverifikasi cocok."""
    if draft.gambar_status == "gambar_manual":
        draft.gambar_path = None
        return None

    rebus = draft.rebus or []
    if not (3 <= len(rebus) <= 4):
        draft.gambar_path = None
        return None

    if icons_by_id is None:
        _, icons_by_id = load_icon_catalog()

    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    chosen_bg = bg_color or draft.warna_latar or BG_COLOR_CREAM
    chosen_color_mode = icon_color_mode or get_runtime_settings()["gaya_warna_ikon"]

    images_dir, cache_dir, font_path = _image_render_dirs()
    filename = f"draft_{draft.id}_{slugify_filename(draft.jawaban_utama or 'soal')}"
    out_path = images_dir / f"job_{draft.job_id}" / filename

    try:
        render_rebus_card(
            rebus,
            icons_by_id,
            out_path,
            jawaban_utama=draft.jawaban_utama,
            bg_color=chosen_bg,
            cache_dir=cache_dir,
            font_path=font_path,
            icons_by_hex=icons_by_hex,
            icon_color_mode=chosen_color_mode,
        )
        draft.gambar_path = str(out_path)
        draft.warna_latar = chosen_bg
        return out_path
    except ImageRenderError as exc:
        logger.warning(
            "Gambar tidak dibuat untuk draft #%s (%s): %s",
            draft.id,
            draft.jawaban_utama,
            exc,
        )
        draft.gambar_path = None
        return None


def cycle_draft_background(
    draft: Draft, requested_color: str | None = None
) -> tuple[Draft, str]:
    """Ubah warna latar pastel draf (ke warna spesifik atau warna berikutnya di palet) lalu render ulang PNG."""
    runtime = get_runtime_settings()
    palette = runtime["warna_pastel"] or list(DEFAULT_PASTEL_COLORS)

    if requested_color and requested_color.strip().startswith("#"):
        next_color = requested_color.strip().upper()
    else:
        current = (draft.warna_latar or "").upper()
        upper_palette = [c.upper() for c in palette]
        if current in upper_palette:
            idx = (upper_palette.index(current) + 1) % len(upper_palette)
            next_color = upper_palette[idx]
        else:
            next_color = upper_palette[0]

    draft.warna_latar = next_color
    render_draft_image_if_eligible(
        draft, pastel_colors=palette, bg_color=next_color
    )
    db.session.commit()
    return draft, next_color


def _prepare_rebus_and_materials(
    *,
    jawaban_raw: str,
    bahasa: str,
    icons: list[dict[str, Any]],
    icons_by_id: dict[int, dict[str, Any]],
    runtime_settings: dict[str, Any],
    excluded_hexes: set[str] | None = None,
    style_mode: str = "classic",
) -> dict[str, Any]:
    """Susun rebus deterministik, bahan deskripsi netral, bahan penjelasan, dan skor (tanpa panggil LLM)."""
    jawaban_utama = normalize_answer_display(jawaban_raw)
    neutral_mode = runtime_settings["mode_netral"]
    bobot_skor = runtime_settings["bobot_skor"]

    rebus: list[dict[str, Any]] = []
    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    lang_clean = (bahasa or "id").strip().lower()
    solver_lang = "mix" if lang_clean == "mix" else ("en" if lang_clean == "en" else "id")
    text_lang = "en" if lang_clean == "en" else "id"
    candidates = solve_rebus(
        jawaban_utama,
        icons,
        max_candidates=5,
        weights=bobot_skor,
        allow_ambiguous=False,
        language=solver_lang,
        excluded_hexes=excluded_hexes,
        style_mode=style_mode,
    )
    if candidates:
        rebus = candidates[0]["rebus"]
        gambar_status = "otomatis"
        deskripsi_bahan = build_neutral_visual_description(
            rebus,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            language=text_lang,
            neutral_mode=neutral_mode,
        )
        penjelasan_bahan = build_explanation(
            rebus,
            jawaban_utama,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            language=text_lang,
        )
    else:
        gambar_status = "butuh_susunan_manual"
        deskripsi_bahan = ""
        penjelasan_bahan = ""

    skor = calculate_difficulty_score(
        rebus,
        jawaban_utama,
        icons_by_id=icons_by_id,
        icons_by_hex=icons_by_hex,
        weights=bobot_skor,
    )
    return {
        "jawaban_utama": jawaban_utama,
        "rebus": rebus,
        "gambar_status": gambar_status,
        "deskripsi_bahan": deskripsi_bahan,
        "penjelasan_bahan": penjelasan_bahan,
        "kesulitan_skor": skor,
    }


def _build_single_draft_payload(
    *,
    jawaban_raw: str,
    bahasa: str,
    catatan: str,
    icons: list[dict[str, Any]],
    icons_by_id: dict[int, dict[str, Any]],
    runtime_settings: dict[str, Any],
    llm: LLMProvider,
) -> dict[str, Any]:
    """Susun satu draf soal lengkap (rebus deterministik, deskripsi netral, teks AI, skor)."""
    prep = _prepare_rebus_and_materials(
        jawaban_raw=jawaban_raw,
        bahasa=bahasa,
        icons=icons,
        icons_by_id=icons_by_id,
        runtime_settings=runtime_settings,
    )
    texts = llm.write_question_texts(
        jawaban_utama=prep["jawaban_utama"],
        rebus=prep["rebus"],
        deskripsi_bahan=prep["deskripsi_bahan"],
        penjelasan_bahan=prep["penjelasan_bahan"],
        bahasa=bahasa,
        neutral_mode=runtime_settings["mode_netral"],
        catatan=catatan,
    )

    return {
        "jawaban_utama": prep["jawaban_utama"],
        "rebus": prep["rebus"],
        "gambar_status": prep["gambar_status"],
        "gambar_path": None,
        "deskripsi_visual": texts["deskripsi_visual"] or prep["deskripsi_bahan"],
        "petunjuk": texts["petunjuk"],
        "penjelasan": texts["penjelasan"] or prep["penjelasan_bahan"],
        "varian_jawaban": [],
        "kesulitan_skor": prep["kesulitan_skor"],
    }


def _collect_existing_norms() -> set[str]:
    return {row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()}


def _collect_other_job_draft_norms(exclude_job_id: int | None = None) -> set[str]:
    query = db.session.query(Draft.jawaban_utama)
    if exclude_job_id is not None:
        query = query.filter(Draft.job_id != exclude_job_id)
    return {normalize_for_comparison(row[0]) for row in query.all() if row[0]}


def revalidate_job_drafts(
    job: GenerationJob,
    *,
    reassign_difficulty: bool = True,
    renumber_by_level: bool | None = None,
) -> dict[str, Any]:
    """Hitung ulang skor, pemetaan kesulitan per Bab, penomoran #1..#N per Bab sesuai level, dan validator 7 aturan."""
    package = job.paket
    runtime_settings = get_runtime_settings()
    _, icons_by_id = load_icon_catalog()
    bobot_skor = runtime_settings["bobot_skor"]
    neutral_mode = runtime_settings["mode_netral"]

    drafts = Draft.query.filter_by(job_id=job.id).order_by(Draft.bab, Draft.urutan, Draft.id).all()

    base_comp = job.komposisi or package.komposisi
    target_comp = compute_target_composition(
        len(drafts),
        base_composition=base_comp,
        allowed_levels=package.kesulitan_diizinkan,
    )

    # Hitung kompleksitas internal untuk pemetaan level awal, lalu tetapkan skor seragam per level
    skor_per_level = runtime_settings.get("skor_per_level") or dict(DEFAULT_LEVEL_SCORES)
    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    by_bab: dict[int, list[Draft]] = {}
    complexity_by_id: dict[int, int] = {}
    for d in drafts:
        complexity_by_id[d.id] = calculate_difficulty_score(
            d.rebus or [],
            d.jawaban_utama,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            weights=bobot_skor,
        )
        by_bab.setdefault(d.bab or 1, []).append(d)

    # Pemetaan kesulitan dijalankan PER BAB (mis. 2 bab x 10 soal -> tiap bab 4/4/2)
    if reassign_difficulty and drafts:
        for bab_num, bab_drafts in sorted(by_bab.items()):
            bab_target = compute_target_composition(
                len(bab_drafts),
                base_composition=package.komposisi if (job.jumlah_bab or 1) > 1 else base_comp,
                allowed_levels=package.kesulitan_diizinkan,
            )
            bab_dicts = [
                {
                    "id": d.id,
                    "urutan": d.urutan,
                    "kesulitan": d.kesulitan,
                    "kesulitan_skor": complexity_by_id.get(d.id, 0),
                    "kesulitan_manual": d.kesulitan_manual,
                }
                for d in bab_drafts
            ]
            assigned = assign_difficulties(
                bab_dicts,
                bab_target,
                allowed_levels=package.kesulitan_diizinkan,
            )
            assigned_by_id = {a["id"]: a["kesulitan"] for a in assigned}
            for d in bab_drafts:
                if not d.kesulitan_manual:
                    d.kesulitan = assigned_by_id.get(d.id, d.kesulitan)

    # Tetapkan skor seragam per level (bawaan: Mudah=5, Sedang=7, Sulit=10)
    for d in drafts:
        d.kesulitan_skor = get_level_score(d.kesulitan, skor_per_level)

    # Urutkan soal sesuai level (Mudah -> Sedang -> Sulit) dan nomori ulang #1..#N per Bab
    # Hanya dijalankan saat generate awal atau pindah bab — TIDAK saat edit/buat ulang agar nomor # tetap terkunci
    should_renumber = (
        reassign_difficulty if renumber_by_level is None else bool(renumber_by_level)
    )
    if should_renumber and drafts:
        allowed_order = package.kesulitan_diizinkan or ["Mudah", "Sedang", "Sulit"]
        level_rank = {lvl: idx for idx, lvl in enumerate(allowed_order)}
        for bab_num, bab_drafts in sorted(by_bab.items()):
            bab_drafts.sort(
                key=lambda d: (
                    level_rank.get(d.kesulitan, 99),
                    int(complexity_by_id.get(d.id, 0)),
                    int(d.urutan or 0),
                    int(d.id or 0),
                )
            )
            for pos, d in enumerate(bab_drafts, start=1):
                d.urutan = pos

    existing_norms = _collect_existing_norms()
    other_job_norms = _collect_other_job_draft_norms(exclude_job_id=job.id)

    for d in drafts:
        sibling_norms = {
            normalize_for_comparison(other.jawaban_utama)
            for other in drafts
            if other.id != d.id and other.jawaban_utama
        }
        all_other_draft_norms = other_job_norms | sibling_norms

        d.validasi = validate_draft(
            jawaban_utama=d.jawaban_utama,
            petunjuk=d.petunjuk,
            deskripsi_visual=d.deskripsi_visual,
            rebus=d.rebus or [],
            varian_jawaban=d.varian_jawaban or [],
            batas_huruf=package.batas_huruf,
            kata_min=package.kata_min,
            kata_maks=package.kata_maks,
            existing_norms=existing_norms,
            other_draft_norms=all_other_draft_norms,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            neutral_mode=neutral_mode,
            language=job.bahasa or package.bahasa_konten,
            gambar_status=d.gambar_status,
            penjelasan=d.penjelasan,
            kesulitan=d.kesulitan,
        )

    db.session.commit()

    active_difficulties = [d.kesulitan for d in drafts if d.status != "ditolak"]
    comp_validation = validate_package_composition(active_difficulties, target_comp)
    approved_difficulties = [d.kesulitan for d in drafts if d.status == "disetujui"]
    approved_comp = validate_package_composition(approved_difficulties, target_comp)

    komposisi_per_bab: dict[str, dict[str, Any]] = {}
    for bab_num, bab_drafts in sorted(by_bab.items()):
        bab_target = compute_target_composition(
            len(bab_drafts),
            base_composition=package.komposisi if (job.jumlah_bab or 1) > 1 else base_comp,
            allowed_levels=package.kesulitan_diizinkan,
        )
        bab_approved = [d.kesulitan for d in bab_drafts if d.status == "disetujui"]
        plain_quota = validate_plain_icons_quota(
            [(d.rebus or [], d.kesulitan) for d in bab_drafts if d.status != "ditolak"]
        )
        komposisi_per_bab[str(bab_num)] = {
            "bab": bab_num,
            "jumlah": len(bab_drafts),
            "disetujui": len(bab_approved),
            "total_skor": sum(int(d.kesulitan_skor or 0) for d in bab_drafts),
            "target": bab_target,
            "komposisi_disetujui": validate_package_composition(bab_approved, bab_target),
            "kuota_polos": plain_quota,
        }

    return {
        "target_komposisi": target_comp,
        "komposisi_draf": comp_validation,
        "komposisi_disetujui": approved_comp,
        "komposisi_per_bab": komposisi_per_bab,
    }


def _merge_llm_usage(
    existing: dict[str, Any] | None, delta: dict[str, Any]
) -> dict[str, Any]:
    if not existing:
        return dict(delta)
    return {
        "provider": delta.get("provider") or existing.get("provider"),
        "model": delta.get("model") or existing.get("model"),
        "calls": int(existing.get("calls", 0)) + int(delta.get("calls", 0)),
        "input_tokens": int(existing.get("input_tokens", 0))
        + int(delta.get("input_tokens", 0)),
        "output_tokens": int(existing.get("output_tokens", 0))
        + int(delta.get("output_tokens", 0)),
        "total_tokens": int(existing.get("total_tokens", 0))
        + int(delta.get("total_tokens", 0)),
        "estimasi_biaya_usd": round(
            float(existing.get("estimasi_biaya_usd", 0.0))
            + float(delta.get("estimasi_biaya_usd", 0.0)),
            6,
        ),
    }


def _extract_rebus_hexes(rebus: list[dict[str, Any]] | None) -> set[str]:
    return {
        str(c.get("kode_hex", "")).strip().lower()
        for c in (rebus or [])
        if str(c.get("tipe", "")).strip().lower() == "ikon" and c.get("kode_hex")
    }


def _build_available_icon_words(
    icons: list[dict[str, Any]],
    bahasa: str,
    excluded_hexes: set[str],
) -> list[str]:
    lang_clean = (bahasa or "id").strip().lower()
    raw_words: set[str] = set()
    for ic in icons:
        if ic.get("ambigu"):
            continue
        hx = str(ic.get("kode_hex", "")).strip().lower()
        if hx in excluded_hexes:
            continue
        if lang_clean == "mix":
            w_id = normalize_for_comparison(
                str(ic.get("kata_utama") or ic.get("nama_id") or "")
            )
            w_en = normalize_for_comparison(str(ic.get("nama_en") or ""))
            if w_id:
                raw_words.add(w_id)
            if w_en:
                raw_words.add(w_en)
        elif lang_clean == "en":
            w_en = normalize_for_comparison(str(ic.get("nama_en") or ""))
            if w_en:
                raw_words.add(w_en)
        else:
            w_id = normalize_for_comparison(
                str(ic.get("kata_utama") or ic.get("nama_id") or "")
            )
            if w_id:
                raw_words.add(w_id)
    return sorted(raw_words)


def _collect_valid_candidates(
    *,
    package: Package,
    tema: str,
    jumlah: int,
    bahasa: str,
    catatan: str,
    avoid_answers: list[str],
    icons: list[dict[str, Any]],
    icons_by_id: dict[int, dict[str, Any]],
    runtime_settings: dict[str, Any],
    llm: LLMProvider,
    initial_excluded_hexes: set[str] | None = None,
    gaya_soal: str = "mixed",
) -> list[dict[str, Any]]:
    """Minta kandidat dari LLM lalu saring secara deterministik (panjang huruf, jumlah kata, unik,
    bisa disusun rebus, dan TANPA pengulangan ikon antar soal dalam 1 volume/job).
    """
    used_job_hexes: set[str] = {
        h.strip().lower() for h in (initial_excluded_hexes or set()) if h
    }

    seen_norms: set[str] = {
        normalize_for_comparison(ans) for ans in avoid_answers if ans
    }
    dynamic_avoid: list[str] = list(avoid_answers)

    accepted_solvable: list[dict[str, Any]] = []
    fallback_reused_icon: list[dict[str, Any]] = []
    fallback_valid_length: list[dict[str, Any]] = []
    fallback_any: list[dict[str, Any]] = []

    is_mock = getattr(llm, "provider_name", "") == "mock"
    max_rounds = 1 if is_mock else 4

    for round_idx in range(max_rounds):
        needed = jumlah - len(accepted_solvable)
        if needed <= 0:
            break

        available_icon_words = _build_available_icon_words(
            icons, bahasa, used_job_hexes
        )

        if is_mock:
            ask_count = min(27, needed + 7)
        elif round_idx == 0:
            ask_count = min(55, max(jumlah + 15, int(jumlah * 2.4)))
        else:
            ask_count = min(45, max(needed * 3, 14))

        round_note = catatan or ""
        if round_idx > 0:
            round_note = (
                f"{round_note}\n"
                f"PERHATIAN: Pastikan panjang <= {package.batas_huruf} huruf (idealnya 8-13 huruf) "
                "dan HANYA gunakan kata benda dari daftar ikon yang tersisa agar tidak ada ikon yang terulang."
            ).strip()

        try:
            proposed = llm.propose_answers(
                tema=tema,
                jumlah=ask_count,
                batas_huruf=package.batas_huruf,
                kata_min=package.kata_min,
                kata_maks=package.kata_maks,
                bahasa=bahasa,
                avoid_answers=dynamic_avoid,
                catatan=round_note,
                icon_words=available_icon_words,
            )
        except LLMError:
            if (
                accepted_solvable
                or fallback_reused_icon
                or fallback_valid_length
                or fallback_any
            ):
                logger.warning(
                    "Ronde tambahan kandidat #%d gagal; memakai %d kandidat yang sudah terkumpul.",
                    round_idx + 1,
                    len(accepted_solvable) + len(fallback_reused_icon),
                )
                break
            raise

        for item in proposed:
            raw_ans = str(item.get("jawaban_utama", "")).strip()
            jawaban_disp = normalize_answer_display(raw_ans)
            norm = normalize_for_comparison(jawaban_disp)
            if not norm or norm in seen_norms:
                continue

            seen_norms.add(norm)
            dynamic_avoid.append(jawaban_disp)

            huruf = count_letters(jawaban_disp)
            kata = count_words(jawaban_disp)
            length_ok = (
                huruf > 0
                and huruf <= package.batas_huruf
                and package.kata_min <= kata <= package.kata_maks
            )

            if length_ok:
                # Tentukan gaya sel untuk soal ini: pada mode 'mixed', bergantian antara
                # gaya menantang (_ _ ❌ & ❌LAMA=BARU) dan gaya klasik 2x2 agar variatif & seru
                req_style = (gaya_soal or "mixed").strip().lower()
                if req_style == "mixed":
                    slot_style = (
                        "challenging"
                        if (len(accepted_solvable) % 2 == 1)
                        else "classic"
                    )
                elif req_style == "challenging":
                    slot_style = "challenging"
                else:
                    slot_style = "classic"

                # 1. Prioritas utama: susun rebus HANYA dari ikon yang belum pernah dipakai di job ini
                prep = _prepare_rebus_and_materials(
                    jawaban_raw=jawaban_disp,
                    bahasa=bahasa,
                    icons=icons,
                    icons_by_id=icons_by_id,
                    runtime_settings=runtime_settings,
                    excluded_hexes=used_job_hexes,
                    style_mode=slot_style,
                )
                # Bila gaya slot pertama tidak ketemu di mode mixed, coba gaya pasangannya
                if not prep["rebus"] and req_style == "mixed":
                    alt_style = "classic" if slot_style == "challenging" else "challenging"
                    prep = _prepare_rebus_and_materials(
                        jawaban_raw=jawaban_disp,
                        bahasa=bahasa,
                        icons=icons,
                        icons_by_id=icons_by_id,
                        runtime_settings=runtime_settings,
                        excluded_hexes=used_job_hexes,
                        style_mode=alt_style,
                    )
                prep["usulan_kesulitan"] = str(item.get("usulan_kesulitan") or "Mudah")
                if prep["rebus"]:
                    used_job_hexes.update(_extract_rebus_hexes(prep["rebus"]))
                    accepted_solvable.append(prep)
                    if len(accepted_solvable) >= jumlah:
                        break
                else:
                    # Simpan cadangan bila memang butuh ikon ulang (hanya dipakai jika katalog habis)
                    prep_any_icon = _prepare_rebus_and_materials(
                        jawaban_raw=jawaban_disp,
                        bahasa=bahasa,
                        icons=icons,
                        icons_by_id=icons_by_id,
                        runtime_settings=runtime_settings,
                        excluded_hexes=None,
                        style_mode=slot_style,
                    )
                    prep_any_icon["usulan_kesulitan"] = prep["usulan_kesulitan"]
                    if prep_any_icon["rebus"]:
                        fallback_reused_icon.append(prep_any_icon)
                    else:
                        fallback_valid_length.append(prep)
            else:
                fallback_any.append(
                    {
                        "jawaban_utama": jawaban_disp,
                        "usulan_kesulitan": str(item.get("usulan_kesulitan") or "Mudah"),
                    }
                )

    result = list(accepted_solvable[:jumlah])
    if len(result) < jumlah and fallback_reused_icon:
        result.extend(fallback_reused_icon[: jumlah - len(result)])
    if len(result) < jumlah and fallback_valid_length:
        result.extend(fallback_valid_length[: jumlah - len(result)])
    if len(result) < jumlah and fallback_any:
        for raw_item in fallback_any[: jumlah - len(result)]:
            prep = _prepare_rebus_and_materials(
                jawaban_raw=raw_item["jawaban_utama"],
                bahasa=bahasa,
                icons=icons,
                icons_by_id=icons_by_id,
                runtime_settings=runtime_settings,
                excluded_hexes=used_job_hexes,
            )
            prep["usulan_kesulitan"] = raw_item["usulan_kesulitan"]
            result.append(prep)

    logger.info(
        "Penyaringan kandidat selesai: diminta=%d, ikon_unik=%d, total_ikon_terpakai=%d, fallback_ikon=%d, fallback_panjang=%d",
        jumlah,
        len(accepted_solvable),
        len(used_job_hexes),
        len(fallback_reused_icon),
        len(fallback_valid_length),
    )
    return result


def generate_job_with_drafts(
    *,
    package: Package,
    tema: str,
    jumlah: int,
    catatan: str,
    bahasa: str | None,
    komposisi_override: dict[str, int] | None,
    llm: LLMProvider,
    jumlah_bab: int = 1,
    nama_volume: str = "",
    gaya_warna_ikon: str | None = None,
    gaya_soal: str = "mixed",
    jenis_konten: str = "paket_volume",
    kategori_slug: str = "",
    lisensi_meta: dict[str, Any] | None = None,
) -> tuple[GenerationJob, dict[str, Any]]:
    """Alur lengkap generate (mendukung 4 jenis konten Main Yuk!: Paket/Volume, Main Langsung, Liga Mingguan, Soal Arena)."""
    lang = (bahasa or package.bahasa_konten or "id").strip().lower()
    safe_bab = max(1, min(10, int(jumlah_bab or 1)))
    clean_jenis = (jenis_konten or "paket_volume").strip().lower()
    if clean_jenis not in VALID_CONTENT_TYPES:
        clean_jenis = "paket_volume"
    clean_kategori = (kategori_slug or "").strip().lower()
    clean_lisensi = normalize_license_meta(lisensi_meta)

    runtime_settings = get_runtime_settings()
    palette = runtime_settings["warna_pastel"] or list(DEFAULT_PASTEL_COLORS)
    icons, icons_by_id = load_icon_catalog()

    # Tambahkan arahan prompt khusus sesuai jenis konten Main Yuk!
    mode_prompt_hint = ""
    if clean_jenis == "main_langsung":
        cat_label = next(
            (c["nama"] for c in MAIN_LANGSUNG_CATEGORIES if c["slug"] == clean_kategori),
            clean_kategori or tema,
        )
        mode_prompt_hint = (
            f"MODE SOAL MAIN LANGSUNG (Quick Play) — Kategori: {cat_label}. "
            "Utamakan jawaban populer, singkat, mudah ditebak cepat oleh pemain umum."
        )
    elif clean_jenis == "liga_mingguan":
        mode_prompt_hint = (
            "MODE LIGA MINGGUAN (5 soal edisi resmi mingguan). "
            "Buat 5 soal bertema seragam yang menarik, menantang, dan segar."
        )
    elif clean_jenis == "soal_arena":
        mode_prompt_hint = (
            "MODE SOAL ARENA (Duel & Arena Grup). "
            "Buat soal tebak gambar adu cepat yang lugas, jelas, dan bervariasi tingkat kesulitannya."
        )

    effective_catatan = "\n".join(p for p in [mode_prompt_hint, catatan or ""] if p).strip()

    llm.reset_usage()
    logger.info(
        "Memulai generate job: jenis=%s, paket=%s, volume='%s', kategori='%s', tema='%s', jumlah=%d, bab=%d, bahasa=%s",
        clean_jenis,
        package.nama,
        nama_volume,
        clean_kategori,
        tema,
        jumlah,
        safe_bab,
        lang,
    )

    existing_answers = [
        row[0] for row in db.session.query(ExistingQuestion.jawaban).all()
    ]
    existing_drafts = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .order_by(Draft.id.desc())
        .all()
    ]
    avoid_answers = list(dict.fromkeys(existing_drafts + existing_answers))

    prepared_list = _collect_valid_candidates(
        package=package,
        tema=tema,
        jumlah=jumlah,
        bahasa=lang,
        catatan=effective_catatan,
        avoid_answers=avoid_answers,
        icons=icons,
        icons_by_id=icons_by_id,
        runtime_settings=runtime_settings,
        llm=llm,
        gaya_soal=gaya_soal,
    )

    job = GenerationJob(
        paket_id=package.id,
        tema=tema,
        nama_volume=(nama_volume or "").strip(),
        jenis_konten=clean_jenis,
        kategori_slug=clean_kategori,
        jumlah=jumlah,
        jumlah_bab=safe_bab,
        catatan=catatan or "",
        bahasa=lang,
        komposisi=komposisi_override,
        lisensi_meta=clean_lisensi,
        status="selesai",
    )
    db.session.add(job)
    db.session.flush()

    # Pembagian bab untuk seluruh soal yang lolos penyaringan
    per_bab = max(1, (len(prepared_list) + safe_bab - 1) // safe_bab)
    for idx, prep in enumerate(prepared_list, start=1):
        bab_num = min(safe_bab, ((idx - 1) // per_bab) + 1)
        prep["urutan"] = idx
        prep["bab"] = bab_num

    # Panggil LLM secara batch per kelompok 10 soal (hemat RPM Free Tier Gemini!)
    texts_by_urutan: dict[int, dict[str, str]] = {}
    batch_size = 10
    for start in range(0, len(prepared_list), batch_size):
        chunk = prepared_list[start : start + batch_size]
        try:
            batch_res = llm.write_question_texts_batch(
                items=chunk,
                bahasa=lang,
                neutral_mode=runtime_settings["mode_netral"],
                catatan=catatan or "",
            )
            texts_by_urutan.update(batch_res)
        except LLMError as exc:
            logger.warning(
                "Batch teks LLM gagal (%s); beralih ke panggilan per soal.", exc
            )

    created_drafts: list[Draft] = []
    for prep in prepared_list:
        idx = prep["urutan"]
        texts = texts_by_urutan.get(idx)
        if not texts:
            texts = llm.write_question_texts(
                jawaban_utama=prep["jawaban_utama"],
                rebus=prep["rebus"],
                deskripsi_bahan=prep["deskripsi_bahan"],
                penjelasan_bahan=prep["penjelasan_bahan"],
                bahasa=lang,
                neutral_mode=runtime_settings["mode_netral"],
                catatan=catatan or "",
            )

        bg = BG_COLOR_CREAM
        draft = Draft(
            job_id=job.id,
            bab=prep["bab"],
            urutan=idx,
            jawaban_utama=prep["jawaban_utama"],
            deskripsi_visual=texts["deskripsi_visual"] or prep["deskripsi_bahan"],
            kesulitan=prep["usulan_kesulitan"],
            kesulitan_skor=prep["kesulitan_skor"],
            kesulitan_manual=False,
            varian_jawaban=[],
            petunjuk=texts["petunjuk"],
            penjelasan=texts["penjelasan"] or prep["penjelasan_bahan"],
            rebus=prep["rebus"],
            gambar_path=None,
            warna_latar=bg,
            gambar_status=prep["gambar_status"],
            validasi={},
            status="draf",
        )
        db.session.add(draft)
        created_drafts.append(draft)

    db.session.flush()

    chosen_icon_color = (
        gaya_warna_ikon or runtime_settings.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE
    )
    for draft in created_drafts:
        render_draft_image_if_eligible(
            draft,
            icons_by_id=icons_by_id,
            pastel_colors=palette,
            icon_color_mode=chosen_icon_color,
        )

    job.llm_usage = llm.get_usage_summary()
    db.session.commit()
    summary = revalidate_job_drafts(job, reassign_difficulty=True, renumber_by_level=True)

    # Auto-repair otomatis bila ada draf dengan petunjuk bocor atau deskripsi netral bocor
    for _repair_round in range(2):
        leaked_payload = []
        fixed_desc = False
        for d in created_drafts:
            kebocoran = (d.validasi or {}).get("aturan", {}).get("kebocoran_teks", {})
            if kebocoran.get("status") != "gagal":
                continue
            alasan = " ".join(kebocoran.get("alasan") or [])
            # Bila deskripsi visual mode netral bocor karena AI mengubahnya, kembalikan ke bahan kode
            if "Deskripsi visual" in alasan and d.rebus:
                d.deskripsi_visual = build_neutral_visual_description(
                    d.rebus,
                    icons_by_id,
                    language="en" if lang == "en" else "id",
                    neutral_mode=runtime_settings["mode_netral"],
                )
                fixed_desc = True
            if "Petunjuk membocorkan" in alasan:
                forbidden = [
                    w
                    for w in d.jawaban_utama.replace("-", " ").split()
                    if len(w) >= 4
                ]
                leaked_payload.append(
                    {
                        "urutan": d.id,
                        "jawaban_utama": d.jawaban_utama,
                        "petunjuk_lama": d.petunjuk,
                        "kata_terlarang": forbidden,
                    }
                )

        if not leaked_payload and not fixed_desc:
            break

        if leaked_payload:
            try:
                repaired_map = llm.repair_leaked_hints(
                    leaked_items=leaked_payload, bahasa=lang
                )
                for d in created_drafts:
                    if d.id in repaired_map:
                        d.petunjuk = repaired_map[d.id]
                job.llm_usage = llm.get_usage_summary()
            except LLMError as exc:
                logger.warning("Auto-repair petunjuk bocor gagal: %s", exc)
                break

        db.session.commit()
        summary = revalidate_job_drafts(
            job, reassign_difficulty=False, renumber_by_level=False
        )

    logger.info(
        "Job #%d selesai: %d draf (%d bab), panggilan LLM=%s, token=%s",
        job.id,
        len(created_drafts),
        safe_bab,
        job.llm_usage.get("calls"),
        job.llm_usage.get("total_tokens"),
    )
    return job, summary


def regenerate_single_draft(
    draft: Draft, llm: LLMProvider, catatan_tambahan: str = ""
) -> tuple[Draft, dict[str, Any]]:
    """Buat ulang satu soal sambil menghindari jawaban eksisting dan draf lain."""
    job = draft.job
    package = job.paket
    lang = job.bahasa or package.bahasa_konten or "id"
    runtime_settings = get_runtime_settings()
    palette = runtime_settings["warna_pastel"] or list(DEFAULT_PASTEL_COLORS)
    icons, icons_by_id = load_icon_catalog()

    llm.reset_usage()
    existing_answers = [
        row[0] for row in db.session.query(ExistingQuestion.jawaban).all()
    ]
    same_job_answers = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .filter(Draft.job_id == job.id)
        .order_by(Draft.id.desc())
        .all()
    ]
    other_draft_answers = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .filter(Draft.job_id != job.id)
        .order_by(Draft.id.desc())
        .all()
    ]
    avoid_answers = list(
        dict.fromkeys(same_job_answers + other_draft_answers + existing_answers)
    )

    catatan = job.catatan
    if catatan_tambahan:
        catatan = f"{catatan}\n{catatan_tambahan}".strip()

    sibling_hexes: set[str] = set()
    for other in job.drafts:
        if other.id != draft.id:
            sibling_hexes.update(_extract_rebus_hexes(other.rebus))

    candidates = _collect_valid_candidates(
        package=package,
        tema=job.tema,
        jumlah=1,
        bahasa=lang,
        catatan=catatan,
        avoid_answers=avoid_answers,
        icons=icons,
        icons_by_id=icons_by_id,
        runtime_settings=runtime_settings,
        llm=llm,
        initial_excluded_hexes=sibling_hexes,
    )
    if not candidates:
        raise LLMError("AI tidak menghasilkan kandidat pengganti yang baru.")

    prep = candidates[0]
    texts = llm.write_question_texts(
        jawaban_utama=prep["jawaban_utama"],
        rebus=prep["rebus"],
        deskripsi_bahan=prep["deskripsi_bahan"],
        penjelasan_bahan=prep["penjelasan_bahan"],
        bahasa=lang,
        neutral_mode=runtime_settings["mode_netral"],
        catatan=catatan,
    )

    draft.jawaban_utama = prep["jawaban_utama"]
    draft.rebus = prep["rebus"]
    draft.gambar_status = prep["gambar_status"]
    draft.gambar_path = None
    draft.deskripsi_visual = texts["deskripsi_visual"] or prep["deskripsi_bahan"]
    draft.petunjuk = texts["petunjuk"]
    draft.penjelasan = texts["penjelasan"] or prep["penjelasan_bahan"]
    draft.varian_jawaban = []
    # Pertahankan nomor urut (#), bab, dan tingkat kesulitan slot agar posisi soal tidak bergeser/acak
    skor_per_level = runtime_settings.get("skor_per_level") or dict(DEFAULT_LEVEL_SCORES)
    draft.kesulitan_skor = get_level_score(draft.kesulitan, skor_per_level)
    draft.status = "draf"

    render_draft_image_if_eligible(
        draft, icons_by_id=icons_by_id, pastel_colors=palette
    )
    job.llm_usage = _merge_llm_usage(job.llm_usage, llm.get_usage_summary())

    db.session.commit()
    summary = revalidate_job_drafts(
        job, reassign_difficulty=False, renumber_by_level=False
    )
    return draft, summary


def move_draft_position(
    draft: Draft,
    *,
    direction: str | None = None,
    target_bab: int | None = None,
) -> tuple[Draft, dict[str, Any]]:
    """Pindahkan posisi soal (naik/turun urutan dalam bab atau pindah ke bab lain) dan rapikan nomor #1..#N per bab."""
    job = draft.job
    if not job:
        raise ValueError("Job untuk draf tidak ditemukan.")

    current_bab = int(draft.bab or 1)
    if target_bab is not None and int(target_bab) != current_bab:
        new_bab = max(1, min(10, int(target_bab)))
        if new_bab > (job.jumlah_bab or 1):
            job.jumlah_bab = new_bab
        draft.bab = new_bab
        draft.urutan = 9999
        db.session.commit()
        summary = revalidate_job_drafts(
            job, reassign_difficulty=False, renumber_by_level=True
        )
        db.session.refresh(draft)
        return draft, summary

    dir_clean = (direction or "").strip().lower()
    if dir_clean in ("up", "down"):
        siblings = (
            Draft.query.filter_by(job_id=job.id, bab=current_bab)
            .order_by(Draft.urutan, Draft.id)
            .all()
        )
        idx = next((i for i, d in enumerate(siblings) if d.id == draft.id), -1)
        if idx != -1:
            swap_idx = idx - 1 if dir_clean == "up" else idx + 1
            if 0 <= swap_idx < len(siblings):
                siblings[idx], siblings[swap_idx] = siblings[swap_idx], siblings[idx]
                for pos, d in enumerate(siblings, start=1):
                    d.urutan = pos
                db.session.commit()

    summary = revalidate_job_drafts(
        job, reassign_difficulty=False, renumber_by_level=False
    )
    db.session.refresh(draft)
    return draft, summary


def move_draft_to_job(
    draft: Draft,
    *,
    target_job: GenerationJob,
    target_bab: int | None = None,
) -> tuple[Draft, dict[str, Any], dict[str, Any]]:
    """Pindahkan satu soal ke Volume / Paket lain (target_job) dan validasi ulang kedua job."""
    source_job = draft.job
    if not source_job:
        raise ValueError("Job asal untuk draf tidak ditemukan.")
    if source_job.id == target_job.id:
        updated, summary = move_draft_position(draft, target_bab=target_bab)
        return updated, summary, summary

    old_bab = int(draft.bab or 1)
    dest_bab = max(1, min(10, int(target_bab or 1)))
    if dest_bab > (target_job.jumlah_bab or 1):
        target_job.jumlah_bab = dest_bab

    dest_siblings = (
        Draft.query.filter_by(job_id=target_job.id, bab=dest_bab)
        .order_by(Draft.urutan, Draft.id)
        .all()
    )
    next_urutan = (
        max((int(d.urutan or 0) for d in dest_siblings), default=0) + 1
    )

    draft.job_id = target_job.id
    draft.bab = dest_bab
    draft.urutan = next_urutan

    # Pindahkan/salin file gambar ke folder job tujuan bila ada
    if draft.gambar_path:
        old_img = Path(draft.gambar_path)
        if old_img.exists():
            images_root = Path(
                current_app.config.get(
                    "GENERATED_IMAGES_DIR",
                    str(PROJECT_ROOT / "backend" / "data" / "generated_images"),
                )
            )
            new_dir = images_root / f"job_{target_job.id}"
            new_dir.mkdir(parents=True, exist_ok=True)
            new_img = new_dir / f"draft_{draft.id}.png"
            if new_img.resolve() != old_img.resolve():
                new_img.write_bytes(old_img.read_bytes())
                draft.gambar_path = str(new_img)

    db.session.flush()

    # Rapikan nomor urut (#1..#N) di bab asal agar tidak ada nomor yang bolong
    remaining_old_bab = (
        Draft.query.filter_by(job_id=source_job.id, bab=old_bab)
        .order_by(Draft.urutan, Draft.id)
        .all()
    )
    for pos, d in enumerate(remaining_old_bab, start=1):
        d.urutan = pos

    source_job.jumlah = Draft.query.filter_by(job_id=source_job.id).count()
    target_job.jumlah = Draft.query.filter_by(job_id=target_job.id).count()
    db.session.commit()

    source_summary = revalidate_job_drafts(
        source_job, reassign_difficulty=False, renumber_by_level=False
    )
    target_summary = revalidate_job_drafts(
        target_job, reassign_difficulty=False, renumber_by_level=False
    )

    # Jika setelah pindah ke paket baru validasi tidak lolos, turunkan status disetujui ke draf
    db.session.refresh(draft)
    if draft.status == "disetujui" and not (draft.validasi or {}).get(
        "bisa_disetujui", False
    ):
        draft.status = "draf"
        db.session.commit()
        target_summary = revalidate_job_drafts(
            target_job, reassign_difficulty=False, renumber_by_level=False
        )
        db.session.refresh(draft)

    return draft, source_summary, target_summary


def approve_all_valid_drafts(
    job: GenerationJob, *, include_rejected: bool = False
) -> dict[str, Any]:
    """Setujui seluruh draf yang lolos validasi dalam satu job sekaligus."""
    revalidate_job_drafts(job, reassign_difficulty=False, renumber_by_level=False)
    drafts = Draft.query.filter_by(job_id=job.id).order_by(Draft.bab, Draft.urutan, Draft.id).all()

    disetujui_baru = 0
    sudah_disetujui = 0
    dilewati_gagal = 0
    dilewati_ditolak = 0

    for d in drafts:
        if d.status == "disetujui":
            sudah_disetujui += 1
            continue
        if d.status == "ditolak" and not include_rejected:
            dilewati_ditolak += 1
            continue
        if (d.validasi or {}).get("bisa_disetujui", False):
            d.status = "disetujui"
            disetujui_baru += 1
        else:
            dilewati_gagal += 1

    db.session.commit()
    summary = revalidate_job_drafts(
        job, reassign_difficulty=False, renumber_by_level=False
    )
    return {
        "ringkasan": summary,
        "disetujui_baru": disetujui_baru,
        "sudah_disetujui": sudah_disetujui,
        "dilewati_gagal_validasi": dilewati_gagal,
        "dilewati_ditolak": dilewati_ditolak,
    }


def rerender_job_images(
    job: GenerationJob, *, icon_color_mode: str | None = None
) -> int:
    """Render ulang seluruh PNG kartu soal dalam satu job (mis. saat mengganti gaya warna ikon)."""
    _, icons_by_id = load_icon_catalog()
    runtime = get_runtime_settings()
    chosen_mode = icon_color_mode or runtime.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE
    rendered_count = 0
    for draft in job.drafts:
        out = render_draft_image_if_eligible(
            draft,
            icons_by_id=icons_by_id,
            pastel_colors=runtime["warna_pastel"],
            icon_color_mode=chosen_mode,
        )
        if out is not None:
            rendered_count += 1
    db.session.commit()
    return rendered_count


def _sorted_approved_drafts(job: GenerationJob) -> list[Draft]:
    approved = [d for d in job.drafts if d.status == "disetujui"]
    sorted_items = sort_by_difficulty_and_order(
        [
            {"draft": d, "kesulitan": d.kesulitan, "urutan": d.urutan}
            for d in approved
        ],
        allowed_levels=job.paket.kesulitan_diizinkan if job.paket else None,
    )
    return [item["draft"] for item in sorted_items]


def get_sorted_approved_export_data(job: GenerationJob) -> list[dict[str, Any]]:
    """Ambil draf berstatus 'disetujui' terurut per tingkat kesulitan lalu urutan pembuatan."""
    return [d.to_export_dict() for d in _sorted_approved_drafts(job)]


def _slugify_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").strip().lower()).strip("_") or "item"


def _difficulty_to_cms_enum(kesulitan: str) -> str:
    low = (kesulitan or "").strip().lower()
    if low in ("mudah", "easy"):
        return "easy"
    if low in ("sulit", "hard", "sangat sulit"):
        return "hard"
    return "medium"


def _file_sha256(path: Path | None) -> str | None:
    if not path or not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_cms_live_import_payload(job: GenerationJob) -> dict[str, Any]:
    """Bangun payload JSON 100% kompatibel dengan halaman 'Impor soal' & 'Soal dari gambar' CMS Main Yuk! live."""
    approved_drafts = _sorted_approved_drafts(job)
    # Jika belum ada yang disetujui saat pratinjau/salin, fallback ke semua draf valid agar editor tetap bisa melihat struktur
    source_drafts = approved_drafts or [
        d for d in job.drafts if (d.validasi or {}).get("bisa_disetujui", False)
    ]

    jenis_map = {
        "paket_volume": "solo_pack",
        "main_langsung": "quick_play",
        "liga_mingguan": "weekly_league",
        "soal_arena": "arena",
    }
    jenis = (job.jenis_konten or "paket_volume").strip().lower()
    cms_content_type = jenis_map.get(jenis, "solo_pack")

    paket_nama = job.paket.nama if job.paket else job.tema
    judul_parts = [paket_nama]
    if job.nama_volume and job.nama_volume.lower() not in paket_nama.lower():
        judul_parts.append(job.nama_volume)
    judul = " ".join(p for p in judul_parts if p).strip()
    slug = re.sub(r"[^a-z0-9]+", "-", judul.lower()).strip("-") or f"paket-{job.id}"
    import_key = f"ai_editor_job_{job.id}_{_slugify_key(judul)[:32]}"

    lic = normalize_license_meta(job.lisensi_meta)
    cms_license = {
        "type": lic["jenis_lisensi"],
        "owner": lic["pemilik"],
        "source": lic["sumber"],
        "license_url": lic["url_bukti_lisensi"] or None,
        "attribution": lic["atribusi"],
    }

    lang = (job.bahasa or (job.paket.bahasa_konten if job.paket else "id") or "id").lower()
    puzzles: list[dict[str, Any]] = []
    for idx, d in enumerate(source_drafts, start=1):
        diff_enum = _difficulty_to_cms_enum(d.kesulitan)
        ans_slug = _slugify_key(d.jawaban_utama)
        if jenis == "soal_arena":
            stable_key = f"cms_arena/job{job.id}_{ans_slug}_{idx:03d}"
        else:
            stable_key = f"{lang}_{diff_enum}_{ans_slug}_{idx:03d}"

        img_path = Path(d.gambar_path) if d.gambar_path else None
        asset_fname = slugify_filename(d.jawaban_utama)
        accepted = [d.jawaban_utama] + [
            v for v in (d.varian_jawaban or []) if v and v != d.jawaban_utama
        ]
        puzzles.append(
            {
                "stable_key": stable_key,
                "sort_order": int(d.urutan or idx),
                "bab": int(d.bab or 1),
                "difficulty": diff_enum,
                "difficulty_label": d.kesulitan,
                "score": int(d.kesulitan_skor or 0),
                "render_type": "image" if d.gambar_status != "gambar_manual" else "composition",
                "primary_answer": d.jawaban_utama,
                "accepted_answers": accepted,
                "clue": d.deskripsi_visual,
                "hint": d.petunjuk,
                "explanation": d.penjelasan,
                "publication_status": "draft",
                "asset_filename": asset_fname,
                "asset_sha256": _file_sha256(img_path),
                "rebus": d.rebus or [],
                "license": cms_license,
            }
        )

    return {
        "schema_version": "mainyuk_cms_import_v1",
        "judul": judul,
        "slug": slug,
        "import_key": import_key,
        "language": lang,
        "content_type": cms_content_type,
        "jenis_konten": jenis,
        "category_slug": job.kategori_slug or None,
        "tema": job.tema,
        "nama_volume": job.nama_volume or "",
        "jumlah_bab": int(job.jumlah_bab or 1),
        "license": cms_license,
        "total_puzzles": len(puzzles),
        "puzzles": puzzles,
    }


def build_job_export_zip(
    job: GenerationJob, data_format: str = "json"
) -> bytes:
    """Bangun arsip ZIP berisi JSON/CSV, cms_import_ready.json, ATTRIBUTION, dan PNG dipisah per Bab (maks 10 PNG/batch)."""
    approved_drafts = _sorted_approved_drafts(job)
    export_items = [d.to_export_dict() for d in approved_drafts]
    _, icons_by_id = load_icon_catalog()
    palette = get_runtime_settings()["warna_pastel"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        if data_format == "csv":
            zf.writestr("soal_disetujui.csv", serialize_questions_csv(export_items))
        else:
            zf.writestr("soal_disetujui.json", serialize_questions_json(export_items))

        # Sertakan berkas JSON siap impor langsung ke menu 'Impor soal' CMS Main Yuk! live
        cms_payload = build_cms_live_import_payload(job)
        zf.writestr(
            "cms_import_ready.json",
            json.dumps(cms_payload, ensure_ascii=False, indent=2),
        )

        # Sertakan berkas atribusi Twemoji CC-BY 4.0
        attr_file = PROJECT_ROOT / "ATTRIBUTION"
        if attr_file.exists():
            zf.writestr("ATTRIBUTION.txt", attr_file.read_text(encoding="utf-8"))

        # Sertakan gambar PNG dipisah rapi per Bab (maks 10 PNG per batch untuk 'Soal dari gambar' CMS live)
        bab_counts: dict[int, int] = {}
        used_names: set[str] = set()
        for draft, exp in zip(approved_drafts, export_items):
            if draft.gambar_status == "gambar_manual":
                continue

            img_path = Path(draft.gambar_path) if draft.gambar_path else None
            if not img_path or not img_path.exists():
                rendered = render_draft_image_if_eligible(
                    draft, icons_by_id=icons_by_id, pastel_colors=palette
                )
                if rendered:
                    db.session.commit()
                    img_path = rendered

            if img_path and img_path.exists():
                bab_num = int(draft.bab or 1)
                bab_counts[bab_num] = bab_counts.get(bab_num, 0) + 1
                batch_idx = ((bab_counts[bab_num] - 1) // 10) + 1
                folder = (
                    f"images/bab_{bab_num}"
                    if batch_idx == 1
                    else f"images/bab_{bab_num}_batch_{batch_idx}"
                )
                arc_name = exp.get("gambar") or slugify_filename(draft.jawaban_utama)
                full_arc = f"{folder}/{arc_name}"
                if full_arc in used_names:
                    stem = Path(arc_name).stem
                    full_arc = f"{folder}/{stem}_{draft.id}.png"
                used_names.add(full_arc)
                zf.write(img_path, arcname=full_arc)

    return buf.getvalue()
