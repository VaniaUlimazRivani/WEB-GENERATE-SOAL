"""Penyusun deskripsi visual (mode netral posisi 2x2) dan penjelasan langkah rebus."""

from __future__ import annotations

from typing import Any

from backend.core.normalizer import strip_em_dash
from backend.core.rebus_rules import RuleError, evaluate_cell

_POSITIONS_ID_3 = ["Di kiri atas", "Di kanan atas", "Di bawah"]
_POSITIONS_ID_4 = ["Di kiri atas", "Di kanan atas", "Di kiri bawah", "Di kanan bawah"]

_POSITIONS_EN_3 = ["At the top left", "At the top right", "At the bottom center"]
_POSITIONS_EN_4 = [
    "At the top left",
    "At the top right",
    "At the bottom left",
    "At the bottom right",
]


def _lookup_icon(
    cell: dict[str, Any],
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    hx = str(cell.get("kode_hex", "")).strip().lower()
    if icons_by_hex and hx in icons_by_hex:
        return icons_by_hex[hx]
    ikon_id = cell.get("ikon_id")
    if icons_by_id and ikon_id is not None and ikon_id in icons_by_id:
        return icons_by_id[ikon_id]
    if icons_by_id and hx:
        for ic in icons_by_id.values():
            if str(ic.get("kode_hex", "")).strip().lower() == hx:
                return ic
    return {}


def build_neutral_visual_description(
    rebus: list[dict[str, Any]],
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    language: str = "id",
    neutral_mode: bool = True,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
) -> str:
    """Susun deskripsi visual kotak 2x2 dari deskripsi_netral tiap ikon, balon coretan, dan sel huruf.

    Contoh:
    'Di kiri atas ada kelopak merah berkelopak lima. Di kanan atas ada hewan berkaki empat
    bertanduk melengkung dengan balon ucapan berisi huruf ING yang dicoret. Di bawah ada tulisan OJA.'
    """
    if not rebus:
        return ""

    is_en = (language or "id").lower() == "en"
    positions = (
        (_POSITIONS_EN_3 if len(rebus) == 3 else _POSITIONS_EN_4)
        if is_en
        else (_POSITIONS_ID_3 if len(rebus) == 3 else _POSITIONS_ID_4)
    )

    sentences: list[str] = []
    for idx, cell in enumerate(rebus):
        pos_label = (
            positions[idx]
            if idx < len(positions)
            else (f"In cell {idx + 1}" if is_en else f"Di kotak ke-{idx + 1}")
        )
        tipe = str(cell.get("tipe", "")).strip().lower()

        if tipe == "huruf":
            teks = str(cell.get("teks", "")).strip().upper()
            if is_en:
                sentences.append(f"{pos_label} is the text {teks}.")
            else:
                sentences.append(f"{pos_label} ada tulisan {teks}.")
            continue

        # Sel ikon
        icon = _lookup_icon(cell, icons_by_id=icons_by_id, icons_by_hex=icons_by_hex)
        if neutral_mode:
            if is_en:
                desc = (
                    icon.get("deskripsi_netral_en")
                    or icon.get("deskripsi_netral")
                    or "a red illustrated object"
                )
            else:
                desc = icon.get("deskripsi_netral") or "sebuah objek bergambar berwarna merah"
        else:
            if is_en:
                desc = f"an illustration of {icon.get('nama_en') or cell.get('kata', 'object')}"
            else:
                desc = f"gambar {icon.get('kata_utama') or icon.get('nama_id') or str(cell.get('kata', 'benda')).lower()}"

        desc = strip_em_dash(desc).strip().rstrip(".")
        coret_raw = cell.get("coret")
        coret = str(coret_raw).strip().upper() if coret_raw is not None else ""
        ganti_raw = cell.get("ganti")
        ganti = str(ganti_raw).strip().upper() if ganti_raw is not None else ""
        gaya_balon = str(cell.get("gaya_balon") or "").strip().lower()

        if is_en:
            if coret and ganti:
                sentences.append(
                    f"{pos_label} is {desc} with a speech bubble showing {coret} crossed out and replaced by {ganti}."
                )
            elif coret and gaya_balon == "posisi":
                sentences.append(
                    f"{pos_label} is {desc} with a speech bubble masking letters and crossing out {coret}."
                )
            elif coret:
                sentences.append(
                    f"{pos_label} is {desc} with a speech bubble containing the crossed-out letters {coret}."
                )
            else:
                sentences.append(f"{pos_label} is {desc}.")
        else:
            if coret and ganti:
                sentences.append(
                    f"{pos_label} ada {desc} dengan balon ucapan berisi huruf {coret} yang disilang diganti menjadi {ganti}."
                )
            elif coret and gaya_balon == "posisi":
                sentences.append(
                    f"{pos_label} ada {desc} dengan balon ucapan pola garis bawah dan huruf {coret} yang disilang."
                )
            elif coret:
                sentences.append(
                    f"{pos_label} ada {desc} dengan balon ucapan berisi huruf {coret} yang dicoret."
                )
            else:
                sentences.append(f"{pos_label} ada {desc}.")

    return " ".join(sentences)


def build_explanation(
    rebus: list[dict[str, Any]],
    jawaban_utama: str,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    language: str = "id",
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
) -> str:
    """Susun penjelasan langkah demi langkah dari kiri ke kanan, atas ke bawah."""
    if not rebus:
        return ""

    is_en = (language or "id").lower() == "en"
    parts: list[str] = []

    for cell in rebus:
        tipe = str(cell.get("tipe", "")).strip().lower()
        try:
            hasil = evaluate_cell(cell)
        except RuleError:
            hasil = ""

        if tipe == "huruf":
            teks = str(cell.get("teks", "")).strip().upper()
            if is_en:
                parts.append(f"Add the letters {teks}.")
            else:
                parts.append(f"Ditambah huruf {teks}.")
            continue

        kata = str(cell.get("kata", "")).strip().upper()
        coret_raw = cell.get("coret")
        coret = str(coret_raw).strip().upper() if coret_raw is not None else ""
        ganti_raw = cell.get("ganti")
        ganti = str(ganti_raw).strip().upper() if ganti_raw is not None else ""
        icon_lang = str(cell.get("bahasa_ikon") or "").strip().lower()
        icon_meta = _lookup_icon(cell, icons_by_id=icons_by_id, icons_by_hex=icons_by_hex)

        if is_en:
            if coret and ganti:
                parts.append(
                    f"The icon represents {kata}; replacing {coret} with {ganti} gives {hasil}."
                )
            elif coret:
                parts.append(
                    f"The icon represents {kata}; crossing out {coret} leaves {hasil}."
                )
            else:
                parts.append(f"The icon represents {kata}.")
        elif icon_lang == "en":
            nama_id = str(icon_meta.get("kata_utama") or icon_meta.get("nama_id") or kata).lower()
            if coret and ganti:
                parts.append(
                    f"Gambar {nama_id} (bahasa Inggris) adalah {kata}; huruf {coret} diganti {ganti} menjadi {hasil}."
                )
            elif coret:
                parts.append(
                    f"Gambar {nama_id} (bahasa Inggris) adalah {kata}; huruf {coret} dicoret menjadi {hasil}."
                )
            else:
                parts.append(f"Gambar {nama_id} (bahasa Inggris) adalah {kata}.")
        else:
            if coret and ganti:
                parts.append(
                    f"Gambar {kata.lower()} adalah {kata}; huruf {coret} diganti {ganti} menjadi {hasil}."
                )
            elif coret:
                parts.append(
                    f"Gambar {kata.lower()} adalah {kata}; huruf {coret} dicoret menjadi {hasil}."
                )
            else:
                parts.append(f"Gambar {kata.lower()} adalah {kata}.")

    if is_en:
        parts.append(f"Combined: {jawaban_utama.upper()}.")
    else:
        parts.append(f"Digabung: {jawaban_utama.upper()}.")

    return strip_em_dash(" ".join(parts))
