"""Penghitung skor kesulitan (rumus baru 3-4 sel) dan pembagi komposisi paket."""

from __future__ import annotations

from typing import Any

from backend.core.normalizer import count_words, normalize_for_comparison
from backend.core.rebus_rules import has_ambiguous_icon

DEFAULT_DIFFICULTY_WEIGHTS: dict[str, int] = {
    "per_extra_cell": 3,      # (jumlah_sel - 2) * 3
    "per_crossed_char": 1,    # jumlah huruf yang dicoret
    "per_added_char": 1,      # jumlah huruf yang ditambahkan
    "per_ambiguous_icon": 2,  # +2 untuk tiap ikon bertanda ambigu
    "extra_words_gt3": 2,     # +2 jika jawaban lebih dari 3 kata
}

DEFAULT_COMPOSITION: dict[str, int] = {"Mudah": 4, "Sedang": 4, "Sulit": 2}
DEFAULT_LEVEL_ORDER: list[str] = ["Mudah", "Sedang", "Sulit"]
DEFAULT_LEVEL_SCORES: dict[str, int] = {
    "Mudah": 5,
    "Sedang": 7,
    "Sulit": 10,
}


def get_level_score(
    kesulitan: str, level_scores: dict[str, int] | None = None
) -> int:
    """Kembalikan skor seragam tetap berdasarkan tingkat kesulitan (bawaan: Mudah=5, Sedang=7, Sulit=10)."""
    table = {**DEFAULT_LEVEL_SCORES, **(level_scores or {})}
    key = (kesulitan or "").strip()
    if key in table:
        return int(table[key])
    # Pencocokan tidak peka huruf besar/kecil
    lower_map = {k.lower(): int(v) for k, v in table.items()}
    if key.lower() in lower_map:
        return lower_map[key.lower()]
    return int(table.get("Sedang", 7))


def calculate_difficulty_score(
    rebus: list[dict[str, Any]],
    jawaban_utama: str,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    weights: dict[str, int] | None = None,
) -> int:
    """Hitung skor kesulitan soal sesuai rumus baru:

    skor = (jumlah_sel - 2) * 3
         + jumlah huruf yang dicoret + jumlah huruf yang ditambahkan
         + 2 untuk tiap ikon bertanda ambigu
         + 2 jika jawaban lebih dari 3 kata
    """
    w = {**DEFAULT_DIFFICULTY_WEIGHTS, **(weights or {})}
    cells = rebus or []
    jumlah_sel = len(cells)
    skor = max(0, jumlah_sel - 2) * int(w["per_extra_cell"])

    for cell in cells:
        tipe = str(cell.get("tipe", "")).strip().lower()
        if tipe == "ikon":
            coret = cell.get("coret")
            if coret is not None and str(coret).strip():
                skor += len(normalize_for_comparison(str(coret))) * int(
                    w["per_crossed_char"]
                )
            ganti = cell.get("ganti")
            if ganti is not None and str(ganti).strip():
                skor += len(normalize_for_comparison(str(ganti))) * int(
                    w["per_added_char"]
                )
        elif tipe == "huruf":
            teks = cell.get("teks")
            if teks is not None and str(teks).strip():
                skor += len(normalize_for_comparison(str(teks))) * int(
                    w["per_added_char"]
                )

    ambiguous_icons = has_ambiguous_icon(
        cells, icons_by_hex=icons_by_hex, icons_by_id=icons_by_id
    )
    skor += len(ambiguous_icons) * int(w["per_ambiguous_icon"])

    if count_words(jawaban_utama) > 3:
        skor += int(w["extra_words_gt3"])

    return skor


def compute_target_composition(
    total_soal: int,
    base_composition: dict[str, int] | None = None,
    allowed_levels: list[str] | None = None,
) -> dict[str, int]:
    """Hitung target jumlah soal per tingkat kesulitan sesuai aturan kelompok & sisa."""
    base = base_composition if base_composition else dict(DEFAULT_COMPOSITION)
    levels = list(allowed_levels) if allowed_levels else list(base.keys())
    for lvl in base.keys():
        if lvl not in levels:
            levels.append(lvl)

    ordered_levels = [lvl for lvl in levels if lvl in base]
    if not ordered_levels:
        ordered_levels = list(DEFAULT_LEVEL_ORDER)
        base = dict(DEFAULT_COMPOSITION)

    result: dict[str, int] = {lvl: 0 for lvl in ordered_levels}
    if total_soal <= 0:
        return result

    group_size = sum(max(0, int(base.get(lvl, 0))) for lvl in ordered_levels)
    if group_size <= 0:
        result[ordered_levels[0]] = total_soal
        return result

    full_groups = total_soal // group_size
    remainder = total_soal % group_size

    for lvl in ordered_levels:
        result[lvl] += full_groups * max(0, int(base.get(lvl, 0)))

    for lvl in ordered_levels:
        if remainder <= 0:
            break
        cap = max(0, int(base.get(lvl, 0)))
        take = min(remainder, cap)
        result[lvl] += take
        remainder -= take

    return result


def assign_difficulties(
    drafts: list[dict[str, Any]],
    target_composition: dict[str, int],
    allowed_levels: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Petakan tingkat kesulitan dari skor terendah -> tertinggi sesuai target_composition."""
    levels = (
        list(allowed_levels) if allowed_levels else list(target_composition.keys())
    )
    remaining_quota: dict[str, int] = {
        lvl: max(0, int(target_composition.get(lvl, 0))) for lvl in levels
    }

    auto_indices: list[int] = []
    for idx, d in enumerate(drafts):
        if d.get("kesulitan_manual") and d.get("kesulitan") in remaining_quota:
            if remaining_quota[d["kesulitan"]] > 0:
                remaining_quota[d["kesulitan"]] -= 1
        else:
            auto_indices.append(idx)

    auto_indices.sort(
        key=lambda i: (
            int(drafts[i].get("kesulitan_skor", 0)),
            int(drafts[i].get("urutan", i + 1)),
        )
    )

    slot_sequence: list[str] = []
    for lvl in levels:
        slot_sequence.extend([lvl] * remaining_quota.get(lvl, 0))

    fallback_level = levels[-1] if levels else "Sulit"
    for pos, idx in enumerate(auto_indices):
        lvl = slot_sequence[pos] if pos < len(slot_sequence) else fallback_level
        drafts[idx]["kesulitan"] = lvl

    return drafts


def sort_by_difficulty_and_order(
    drafts: list[dict[str, Any]],
    allowed_levels: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Urutkan draf per tingkat kesulitan, dan di dalam satu tingkat urutkan berdasarkan urutan pembuatan."""
    levels = list(allowed_levels) if allowed_levels else list(DEFAULT_LEVEL_ORDER)
    rank_map = {lvl: idx for idx, lvl in enumerate(levels)}
    return sorted(
        drafts,
        key=lambda d: (
            rank_map.get(str(d.get("kesulitan", "")), len(levels)),
            int(d.get("urutan", 0)),
        ),
    )
