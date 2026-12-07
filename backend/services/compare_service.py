"""Layanan perbandingan (compare) hasil generate antar model Gemini + render Screenshot (SS) PNG."""

from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from PIL import Image, ImageDraw, ImageFont

from backend.core.difficulty import (
    DEFAULT_LEVEL_SCORES,
    calculate_difficulty_score,
    get_level_score,
)
from backend.core.image_renderer import (
    BG_COLOR_CREAM,
    DEFAULT_FONT_PATH,
    DEFAULT_ICON_COLOR_MODE,
    ImageRenderError,
    render_rebus_card,
)
from backend.core.normalizer import (
    count_letters,
    count_words,
    normalize_for_comparison,
)
from backend.core.validator import validate_draft
from backend.extensions import db
from backend.models import Draft, ExistingQuestion, Package
from backend.services.generator_service import (
    _collect_existing_norms,
    _collect_other_job_draft_norms,
    _collect_valid_candidates,
    get_runtime_settings,
    load_icon_catalog,
)
from backend.services.llm import LLMError, get_llm_provider
from backend.services.llm.quota_tracker import get_quota_snapshot, record_model_usage

logger = logging.getLogger(__name__)

_SAFE_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


def _slug(text: str) -> str:
    return _SAFE_SLUG_RE.sub("_", (text or "").strip().lower()).strip("_") or "model"


def _load_font(size: int, font_path: Path | str = DEFAULT_FONT_PATH) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fp = Path(font_path)
    if fp.exists():
        try:
            return ImageFont.truetype(str(fp), size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int, max_lines: int = 2) -> list[str]:
    words = (text or "").split()
    if not words:
        return ["-"]
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), cand, font=font)
        if (bbox[2] - bbox[0]) <= max_width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    if len(lines) == max_lines and len(" ".join(words)) > len(" ".join(lines)):
        last = lines[-1]
        if len(last) > 3:
            lines[-1] = last[:-3].rstrip() + "..."
    return lines


def render_comparison_screenshot(
    *,
    compare_data: dict[str, Any],
    output_path: Path,
    cards_dir: Path,
    font_path: Path | str = DEFAULT_FONT_PATH,
) -> Path:
    """Render gambar Screenshot (SS) perbandingan side-by-side antar model Gemini ke PNG."""
    results = compare_data.get("results") or []
    num_models = max(1, len(results))
    max_items = max((len(r.get("items") or []) for r in results), default=1)
    max_items = max(1, max_items)

    col_w = 430
    gap_x = 24
    pad_x = 32
    header_h = 112
    col_header_h = 166
    item_card_h = 286
    item_gap_y = 14
    pad_bottom = 34

    canvas_w = pad_x * 2 + num_models * col_w + (num_models - 1) * gap_x
    canvas_h = (
        header_h
        + 24
        + col_header_h
        + 16
        + max_items * item_card_h
        + max(0, max_items - 1) * item_gap_y
        + pad_bottom
    )

    img = Image.new("RGB", (canvas_w, canvas_h), "#F4F6F1")
    draw = ImageDraw.Draw(img)

    f_title = _load_font(24, font_path)
    f_sub = _load_font(14, font_path)
    f_model = _load_font(17, font_path)
    f_stat = _load_font(13, font_path)
    f_ans = _load_font(15, font_path)
    f_hint = _load_font(12, font_path)

    # Header utama Studio Konten (#103D34)
    draw.rectangle([0, 0, canvas_w, header_h], fill="#103D34")
    draw.text(
        (pad_x, 22),
        "PERBANDINGAN HASIL ANTAR MODEL GEMINI — MAIN YUK!",
        fill="#FFFFFF",
        font=f_title,
    )
    meta_line = (
        f"Paket: {compare_data.get('paket_nama', '-')}  |  "
        f"Tema: {compare_data.get('tema', '-')}  |  "
        f"Bahasa: {str(compare_data.get('bahasa', 'id')).upper()}  |  "
        f"Bank Anti-Duplikat (puzzles.sql): {compare_data.get('bank_soal_total', 0):,} soal"
    )
    draw.text((pad_x, 58), meta_line, fill="#D7ED9C", font=f_sub)
    draw.text(
        (pad_x, 82),
        f"Dibuat: {compare_data.get('created_at', '')}  |  ID Compare: {compare_data.get('compare_id', '')}",
        fill="#C6DDD5",
        font=f_hint,
    )

    accent_colors = ["#103D34", "#B7442A", "#24694F", "#1E4E79"]

    for col_idx, res in enumerate(results):
        x0 = pad_x + col_idx * (col_w + gap_x)
        x1 = x0 + col_w
        y_col = header_h + 24
        accent = accent_colors[col_idx % len(accent_colors)]

        # Kartu ringkasan kolom model
        draw.rounded_rectangle(
            [x0, y_col, x1, y_col + col_header_h],
            radius=14,
            fill="#FFFFFF",
            outline="#D7E0D0",
            width=2,
        )
        draw.rounded_rectangle(
            [x0, y_col, x1, y_col + 44],
            radius=14,
            fill=accent,
        )
        draw.rectangle([x0, y_col + 26, x1, y_col + 44], fill=accent)

        model_title = f"#{col_idx + 1} {res.get('model', '-')}"
        draw.text((x0 + 14, y_col + 12), model_title, fill="#FFFFFF", font=f_model)

        ok = res.get("status") == "berhasil"
        badge_bg = "#D7ED9C" if ok else "#FEE2E2"
        badge_fg = "#103D34" if ok else "#991B1B"
        badge_txt = "BERHASIL" if ok else "GAGAL"
        draw.rounded_rectangle(
            [x1 - 92, y_col + 10, x1 - 12, y_col + 34],
            radius=8,
            fill=badge_bg,
        )
        draw.text((x1 - 82, y_col + 15), badge_txt, fill=badge_fg, font=f_hint)

        if ok:
            usage = res.get("usage") or {}
            quota = res.get("quota_after") or {}
            lines = [
                f"Waktu respon : {res.get('duration_sec', 0):.2f} detik ({usage.get('calls', 0)} panggilan)",
                f"Token dipakai: {usage.get('total_tokens', 0):,} (in {usage.get('input_tokens', 0):,} / out {usage.get('output_tokens', 0):,})",
                f"Sisa kuota   : {quota.get('tokens_remaining', 0):,} token ({quota.get('remaining_pct', 0):.1f}%)",
                f"Lolos valid  : {res.get('valid_count', 0)}/{res.get('generated_count', 0)} soal  |  Duplikat Bank: {res.get('duplicate_bank_count', 0)}",
            ]
            for li, line in enumerate(lines):
                draw.text(
                    (x0 + 14, y_col + 56 + li * 25),
                    line,
                    fill="#1D2B27",
                    font=f_stat,
                )
        else:
            err_lines = _wrap_text(
                draw,
                f"Galat: {res.get('error', 'Model gagal merespons')}",
                f_stat,
                col_w - 28,
                max_lines=4,
            )
            for li, line in enumerate(err_lines):
                draw.text(
                    (x0 + 14, y_col + 58 + li * 24),
                    line,
                    fill="#991B1B",
                    font=f_stat,
                )

        # Render tiap kartu soal hasil model di bawah ringkasan
        y_item = y_col + col_header_h + 16
        for item in res.get("items") or []:
            draw.rounded_rectangle(
                [x0, y_item, x1, y_item + item_card_h],
                radius=12,
                fill="#FFFFFF",
                outline="#DCE4D5",
                width=2,
            )

            # Mini kartu gambar 980x780 -> 240x191
            thumb_w, thumb_h = 240, 191
            tx0 = x0 + (col_w - thumb_w) // 2
            ty0 = y_item + 10
            card_file = item.get("card_filename")
            pasted = False
            if card_file:
                cp = cards_dir / card_file
                if cp.exists():
                    try:
                        with Image.open(cp) as card_im:
                            thumb = card_im.convert("RGB").resize(
                                (thumb_w, thumb_h), Image.Resampling.LANCZOS
                            )
                            img.paste(thumb, (tx0, ty0))
                            draw.rectangle(
                                [tx0, ty0, tx0 + thumb_w, ty0 + thumb_h],
                                outline="#D8C9AE",
                                width=1,
                            )
                            pasted = True
                    except Exception:
                        pasted = False
            if not pasted:
                draw.rounded_rectangle(
                    [tx0, ty0, tx0 + thumb_w, ty0 + thumb_h],
                    radius=8,
                    fill=BG_COLOR_CREAM,
                    outline="#D8C9AE",
                    width=1,
                )
                draw.text(
                    (tx0 + 40, ty0 + 84),
                    "(Butuh Susunan Manual)",
                    fill="#8A6A40",
                    font=f_hint,
                )

            # Judul jawaban & status validasi
            ans_txt = f"#{item.get('urutan', 1)} {item.get('jawaban_utama', '')}"
            draw.text((x0 + 14, ty0 + thumb_h + 10), ans_txt, fill="#103D34", font=f_ans)

            v_ok = bool((item.get("validasi") or {}).get("bisa_disetujui"))
            v_color = "#15803D" if v_ok else "#B45309"
            v_label = "VALID" if v_ok else "PERLU CEK"
            draw.text((x1 - 86, ty0 + thumb_h + 12), v_label, fill=v_color, font=f_hint)

            hint_lines = _wrap_text(
                draw,
                f"Clue: {item.get('petunjuk', '-')}",
                f_hint,
                col_w - 28,
                max_lines=2,
            )
            for hi, hline in enumerate(hint_lines):
                draw.text(
                    (x0 + 14, ty0 + thumb_h + 34 + hi * 17),
                    hline,
                    fill="#4B5B56",
                    font=f_hint,
                )

            y_item += item_card_h + item_gap_y

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)
    return output_path


def compare_models_generate(
    *,
    package: Package,
    tema: str,
    models: list[str],
    jumlah: int = 3,
    bahasa: str | None = None,
    catatan: str = "",
    gaya_soal: str = "mixed",
    app_config: Mapping[str, object],
) -> dict[str, Any]:
    """Jalankan generate pada 2-4 model Gemini dengan input identik & bank soal puzzles.sql untuk dibandingkan."""
    clean_models: list[str] = []
    for m in models:
        cm = str(m or "").strip()
        if cm and cm not in clean_models:
            clean_models.append(cm)
    if len(clean_models) < 2:
        raise ValueError("Pilih minimal 2 model Gemini untuk dibandingkan.")
    clean_models = clean_models[:4]

    safe_jumlah = max(1, min(5, int(jumlah or 3)))
    lang = (bahasa or package.bahasa_konten or "id").strip().lower()
    tema_clean = (tema or "").strip() or package.nama

    runtime_settings = get_runtime_settings()
    icons, icons_by_id = load_icon_catalog()
    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic for ic in icons
    }
    bobot_skor = runtime_settings["bobot_skor"]
    skor_per_level = runtime_settings.get("skor_per_level") or dict(DEFAULT_LEVEL_SCORES)
    neutral_mode = runtime_settings["mode_netral"]
    icon_color_mode = runtime_settings.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE

    existing_norms = _collect_existing_norms()
    other_draft_norms = _collect_other_job_draft_norms()
    existing_answers = [
        row[0] for row in db.session.query(ExistingQuestion.jawaban).all()
    ]
    recent_drafts = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .order_by(Draft.id.desc())
        .limit(120)
        .all()
    ]
    avoid_answers = list(dict.fromkeys(recent_drafts + existing_answers))

    compare_id = f"cmp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    images_root = Path(
        str(
            app_config.get(
                "GENERATED_IMAGES_DIR",
                Path(__file__).resolve().parents[1] / "data" / "generated_images",
            )
        )
    )
    compare_dir = images_root / "comparisons" / compare_id
    compare_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(str(app_config.get("TWEMOJI_CACHE_DIR", "")))
    font_path = Path(str(app_config.get("FONT_POPPINS_BOLD_PATH", DEFAULT_FONT_PATH)))

    results: list[dict[str, Any]] = []

    for model_id in clean_models:
        t0 = time.perf_counter()
        try:
            llm = get_llm_provider(
                app_config, preferred_model=model_id, allow_failover=False
            )
            llm.reset_usage()

            preps = _collect_valid_candidates(
                package=package,
                tema=tema_clean,
                jumlah=safe_jumlah,
                bahasa=lang,
                catatan=catatan,
                avoid_answers=avoid_answers,
                icons=icons,
                icons_by_id=icons_by_id,
                runtime_settings=runtime_settings,
                llm=llm,
                gaya_soal=gaya_soal,
            )

            batch_payload = [
                {
                    "urutan": idx,
                    "jawaban_utama": p["jawaban_utama"],
                    "rebus": p["rebus"],
                    "deskripsi_bahan": p["deskripsi_bahan"],
                    "penjelasan_bahan": p["penjelasan_bahan"],
                }
                for idx, p in enumerate(preps, start=1)
            ]
            texts_by_order = (
                llm.write_question_texts_batch(
                    items=batch_payload,
                    bahasa=lang,
                    neutral_mode=neutral_mode,
                    catatan=catatan,
                )
                if batch_payload
                else {}
            )

            usage_summary = llm.get_usage_summary()
            # Catat penggunaan bila provider adalah mock agar pelacak kuota dapat diverifikasi di tes
            if getattr(llm, "provider_name", "") == "mock" and usage_summary["total_tokens"] > 0:
                record_model_usage(
                    model_id,
                    input_tokens=usage_summary["input_tokens"],
                    output_tokens=usage_summary["output_tokens"],
                )

            items_out: list[dict[str, Any]] = []
            valid_count = 0
            dup_bank_count = 0
            model_slug = _slug(model_id)

            for idx, prep in enumerate(preps, start=1):
                t_item = texts_by_order.get(idx) or {}
                jawaban = prep["jawaban_utama"]
                rebus = prep["rebus"]
                deskripsi = t_item.get("deskripsi_visual") or prep["deskripsi_bahan"]
                petunjuk = t_item.get("petunjuk") or "-"
                penjelasan = t_item.get("penjelasan") or prep["penjelasan_bahan"]

                comp_score = calculate_difficulty_score(
                    rebus,
                    jawaban,
                    icons_by_id=icons_by_id,
                    icons_by_hex=icons_by_hex,
                    weights=bobot_skor,
                )
                kesulitan = (
                    "Mudah" if comp_score <= 5 else ("Sedang" if comp_score <= 9 else "Sulit")
                )
                level_score = get_level_score(kesulitan, skor_per_level)

                norm_ans = normalize_for_comparison(jawaban)
                is_dup_bank = norm_ans in existing_norms
                if is_dup_bank:
                    dup_bank_count += 1

                val_res = validate_draft(
                    jawaban_utama=jawaban,
                    petunjuk=petunjuk,
                    deskripsi_visual=deskripsi,
                    rebus=rebus,
                    varian_jawaban=[],
                    batas_huruf=package.batas_huruf,
                    kata_min=package.kata_min,
                    kata_maks=package.kata_maks,
                    existing_norms=existing_norms,
                    other_draft_norms=other_draft_norms,
                    icons_by_id=icons_by_id,
                    icons_by_hex=icons_by_hex,
                    neutral_mode=neutral_mode,
                    language=lang,
                    gambar_status=prep["gambar_status"],
                    penjelasan=penjelasan,
                    kesulitan=kesulitan,
                )
                if val_res.get("bisa_disetujui"):
                    valid_count += 1

                card_filename = None
                if rebus and prep["gambar_status"] == "otomatis":
                    fname = f"{model_slug}_{idx}.png"
                    try:
                        render_rebus_card(
                            rebus=rebus,
                            jawaban_utama=jawaban,
                            icons_by_id=icons_by_id,
                            output_path=compare_dir / fname,
                            bg_color=BG_COLOR_CREAM,
                            cache_dir=cache_dir,
                            font_path=font_path,
                            icon_color_mode=icon_color_mode,
                        )
                        card_filename = fname
                    except ImageRenderError as exc:
                        logger.warning("Render kartu compare %s #%d gagal: %s", model_id, idx, exc)

                items_out.append(
                    {
                        "urutan": idx,
                        "jawaban_utama": jawaban,
                        "jumlah_huruf": count_letters(jawaban),
                        "jumlah_kata": count_words(jawaban),
                        "kesulitan": kesulitan,
                        "kesulitan_skor": level_score,
                        "petunjuk": petunjuk,
                        "deskripsi_visual": deskripsi,
                        "penjelasan": penjelasan,
                        "rebus": rebus,
                        "duplikat_bank": is_dup_bank,
                        "validasi": val_res,
                        "card_filename": card_filename,
                        "card_url": (
                            f"/api/backend/models/compare/{compare_id}/card/{card_filename}"
                            if card_filename
                            else None
                        ),
                    }
                )

            duration_sec = round(time.perf_counter() - t0, 2)
            snap = get_quota_snapshot(app_config)
            model_quota = next(
                (m for m in snap["models"] if m["model"] == model_id),
                {
                    "tokens_remaining": 1_000_000,
                    "remaining_pct": 100.0,
                    "status": "aktif",
                },
            )
            results.append(
                {
                    "model": model_id,
                    "status": "berhasil",
                    "error": None,
                    "duration_sec": duration_sec,
                    "usage": usage_summary,
                    "quota_after": {
                        "total_tokens": model_quota.get("total_tokens", 0),
                        "daily_token_limit": model_quota.get("daily_token_limit", 1_000_000),
                        "tokens_remaining": model_quota.get("tokens_remaining", 0),
                        "remaining_pct": model_quota.get("remaining_pct", 0.0),
                        "status": model_quota.get("status", "aktif"),
                    },
                    "generated_count": len(items_out),
                    "valid_count": valid_count,
                    "duplicate_bank_count": dup_bank_count,
                    "items": items_out,
                }
            )
        except LLMError as exc:
            duration_sec = round(time.perf_counter() - t0, 2)
            results.append(
                {
                    "model": model_id,
                    "status": "gagal",
                    "error": str(exc),
                    "duration_sec": duration_sec,
                    "usage": {"calls": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                    "quota_after": None,
                    "generated_count": 0,
                    "valid_count": 0,
                    "duplicate_bank_count": 0,
                    "items": [],
                }
            )

    compare_data: dict[str, Any] = {
        "compare_id": compare_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "paket_id": package.id,
        "paket_nama": package.nama,
        "tema": tema_clean,
        "bahasa": lang,
        "jumlah": safe_jumlah,
        "gaya_soal": gaya_soal,
        "bank_soal_total": len(existing_norms),
        "results": results,
        "screenshot_url": f"/api/backend/models/compare/{compare_id}/screenshot",
        "quota_snapshot": get_quota_snapshot(app_config),
    }

    ss_path = compare_dir / "comparison_ss.png"
    render_comparison_screenshot(
        compare_data=compare_data,
        output_path=ss_path,
        cards_dir=compare_dir,
        font_path=font_path,
    )
    return compare_data
