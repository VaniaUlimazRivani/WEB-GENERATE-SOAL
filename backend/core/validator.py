"""Validator aturan mutu soal rebus (gaya 2x2 merah di latar krem) sebagai fungsi murni."""

from __future__ import annotations

import re
from typing import Any

from backend.core.normalizer import (
    count_letters,
    count_words,
    normalize_for_comparison,
    split_words,
    word_lengths,
)
from backend.core.rebus_rules import is_all_plain_icons, verify_rebus_cells

_ALLOWED_CHARS_RE = re.compile(r"^[A-Z \-]+$")
_LOWERCASE_RE = re.compile(r"[a-z]")
_SPECIAL_CHARS_RE = re.compile(r"[^A-Za-z \-]")
_EM_DASH_RE = re.compile(r"[\u2014\u2013]")


def _rule_result(status: str, pesan: str, **extra: Any) -> dict[str, Any]:
    data: dict[str, Any] = {"status": status, "pesan": pesan}
    data.update(extra)
    return data


# --- Aturan 1: Format huruf besar & karakter yang didukung kotak huruf ---
def validate_answer_format(jawaban_utama: str) -> dict[str, Any]:
    text = (jawaban_utama or "").strip()
    if not text:
        return _rule_result("gagal", "Jawaban utama tidak boleh kosong.")

    if _LOWERCASE_RE.search(text):
        return _rule_result("gagal", "Jawaban utama harus seluruhnya HURUF BESAR.")

    specials = sorted(set(_SPECIAL_CHARS_RE.findall(text)))
    if specials:
        chars_str = ", ".join(repr(c) for c in specials)
        return _rule_result(
            "perlu_ditinjau",
            f"Jawaban mengandung karakter khusus ({chars_str}) yang mungkin tidak didukung kotak huruf; perlu ditinjau.",
            karakter_khusus=specials,
        )

    if not _ALLOWED_CHARS_RE.match(text):
        return _rule_result(
            "gagal",
            "Jawaban hanya boleh berisi huruf A-Z, spasi, dan tanda hubung.",
        )

    return _rule_result("lolos", "Format jawaban sesuai (HURUF BESAR A-Z).")


# --- Aturan 2: Batas jumlah huruf & rentang kata paket ---
def validate_length_and_words(
    jawaban_utama: str,
    batas_huruf: int,
    kata_min: int,
    kata_maks: int,
) -> dict[str, Any]:
    huruf = count_letters(jawaban_utama)
    kata = count_words(jawaban_utama)
    issues: list[str] = []

    if huruf == 0:
        issues.append("Jawaban tidak memiliki huruf.")
    elif huruf > batas_huruf:
        issues.append(
            f"Jumlah huruf {huruf} melebihi batas paket ({batas_huruf} huruf)."
        )

    if kata < kata_min or kata > kata_maks:
        issues.append(
            f"Jumlah kata {kata} di luar rentang paket ({kata_min} sampai {kata_maks} kata)."
        )

    if issues:
        return _rule_result("gagal", " ".join(issues), huruf=huruf, kata=kata)

    return _rule_result(
        "lolos",
        f"Jumlah huruf ({huruf}/{batas_huruf}) dan kata ({kata}) memenuhi ketentuan paket.",
        huruf=huruf,
        kata=kata,
    )


# --- Aturan 3: Tidak duplikat dengan existing_questions & draf lain ---
def validate_duplicate(
    jawaban_utama: str,
    existing_norms: set[str] | None = None,
    other_draft_norms: set[str] | None = None,
) -> dict[str, Any]:
    norm = normalize_for_comparison(jawaban_utama)
    if not norm:
        return _rule_result(
            "gagal", "Jawaban kosong tidak dapat diperiksa duplikatnya.", duplikat=False
        )

    existing_set = existing_norms or set()
    other_set = other_draft_norms or set()

    if norm in existing_set:
        return _rule_result(
            "gagal",
            f"Jawaban '{jawaban_utama}' duplikat dengan soal yang sudah ada di basis data.",
            duplikat=True,
            sumber_duplikat="existing_questions",
        )
    if norm in other_set:
        return _rule_result(
            "gagal",
            f"Jawaban '{jawaban_utama}' duplikat dengan draf lain.",
            duplikat=True,
            sumber_duplikat="drafts",
        )

    return _rule_result("lolos", "Tidak ada duplikat ditemukan.", duplikat=False)


# --- Aturan 4: Susunan 3-4 sel rebus valid & kriteria tidak terlalu mudah ---
def validate_rebus_rules(
    rebus: list[dict[str, Any]],
    jawaban_utama: str,
    *,
    gambar_status: str = "otomatis",
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    kesulitan: str | None = None,
) -> dict[str, Any]:
    if gambar_status == "gambar_manual":
        return _rule_result(
            "lolos",
            "Mode gambar manual (format teks English Rebus); verifikasi sel ikon dilewati.",
        )

    if gambar_status == "butuh_susunan_manual" and not rebus:
        return _rule_result(
            "gagal",
            "Soal belum memiliki susunan sel rebus; butuh susunan manual dari editor.",
        )

    ok, errors = verify_rebus_cells(
        rebus,
        jawaban_utama,
        icons_by_hex=icons_by_hex,
        icons_by_id=icons_by_id,
        kesulitan=kesulitan,
        enforce_quality_rules=True,
    )
    if not ok:
        return _rule_result("gagal", " ".join(errors), galat=errors)

    return _rule_result(
        "lolos", "Susunan sel rebus valid, cocok dengan jawaban, dan memenuhi kriteria mutu."
    )


# --- Aturan 5: Petunjuk & deskripsi visual tidak membocorkan jawaban ---
def validate_no_leak(
    jawaban_utama: str,
    petunjuk: str,
    deskripsi_visual: str,
    rebus: list[dict[str, Any]] | None = None,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    neutral_mode: bool = True,
    language: str = "id",
    penjelasan: str = "",
) -> dict[str, Any]:
    bocor_reasons: list[str] = []
    warnings: list[str] = []

    words = [normalize_for_comparison(w) for w in split_words(jawaban_utama)]
    petunjuk_upper = (petunjuk or "").upper()
    deskripsi_upper = (deskripsi_visual or "").upper()
    deskripsi_compact = normalize_for_comparison(deskripsi_visual or "")
    jawaban_compact = normalize_for_comparison(jawaban_utama)

    # 5a. Petunjuk tidak boleh memuat kata berhuruf >= 4 dari jawaban (substring, case-insensitive)
    for w in words:
        if len(w) >= 4 and w in petunjuk_upper:
            bocor_reasons.append(f"Petunjuk membocorkan kata jawaban '{w}'.")

    # 5b. Deskripsi visual tidak boleh memuat jawaban utuh
    if jawaban_compact and (
        (jawaban_utama or "").strip().upper() in deskripsi_upper
        or jawaban_compact in deskripsi_compact
    ):
        bocor_reasons.append("Deskripsi visual memuat jawaban utuh.")

    # 5c. Mode netral: deskripsi visual tidak boleh menyebut nama benda ikon
    if neutral_mode and rebus:
        id_map = icons_by_id or {}
        hex_map = icons_by_hex or {
            str(ic.get("kode_hex", "")).strip().lower(): ic
            for ic in id_map.values()
            if ic.get("kode_hex")
        }
        is_en = (language or "id").lower() == "en"

        # Hapus frasa keterangan huruf balon/tulisan agar tidak keliru dideteksi
        desc_for_icon_check = re.sub(
            r"(?:dengan balon ucapan berisi huruf [A-Z]+ yang disilang diganti menjadi [A-Z]+|dengan balon ucapan pola garis bawah dan huruf [A-Z]+ yang disilang|dengan balon ucapan berisi huruf [A-Z]+ yang dicoret|ada tulisan [A-Z]+|with a speech bubble showing [A-Z]+ crossed out and replaced by [A-Z]+|with a speech bubble masking letters and crossing out [A-Z]+|containing the crossed-out letters [A-Z]+|is the text [A-Z]+)",
            "",
            deskripsi_visual or "",
            flags=re.IGNORECASE,
        )

        checked_names: set[str] = set()
        for cell in rebus:
            if str(cell.get("tipe", "")).lower() != "ikon":
                continue
            hx = str(cell.get("kode_hex", "")).strip().lower()
            icon = hex_map.get(hx) or (
                id_map.get(cell.get("ikon_id")) if cell.get("ikon_id") is not None else None
            ) or {}

            names_to_check: list[str] = []
            if is_en:
                if icon.get("nama_en"):
                    names_to_check.append(str(icon["nama_en"]))
            else:
                if icon.get("kata_utama"):
                    names_to_check.append(str(icon["kata_utama"]))
                if icon.get("nama_id"):
                    names_to_check.append(str(icon["nama_id"]))
                if cell.get("bahasa_ikon") == "en" and icon.get("nama_en"):
                    names_to_check.append(str(icon["nama_en"]))
                if cell.get("kata"):
                    names_to_check.append(str(cell["kata"]))

            for name in names_to_check:
                n_clean = name.strip().lower()
                if len(n_clean) < 3 or n_clean in checked_names:
                    continue
                checked_names.add(n_clean)
                if re.search(
                    rf"\b{re.escape(n_clean)}\b",
                    desc_for_icon_check,
                    flags=re.IGNORECASE,
                ):
                    bocor_reasons.append(
                        f"Deskripsi visual mode netral menyebut nama benda ikon '{n_clean}'."
                    )

    # 5d. Cek tanda pisah panjang (em-dash / en-dash)
    for field_label, val in (
        ("petunjuk", petunjuk),
        ("deskripsi visual", deskripsi_visual),
        ("penjelasan", penjelasan),
    ):
        if val and _EM_DASH_RE.search(val):
            warnings.append(
                f"Teks {field_label} menggunakan tanda pisah panjang; gunakan kalimat sederhana."
            )

    if bocor_reasons:
        return _rule_result(
            "gagal",
            " ".join(bocor_reasons + warnings),
            bocor=True,
            alasan=bocor_reasons,
            peringatan=warnings,
        )

    if warnings:
        return _rule_result(
            "perlu_ditinjau",
            " ".join(warnings),
            bocor=False,
            peringatan=warnings,
        )

    return _rule_result(
        "lolos",
        "Petunjuk dan deskripsi visual aman dari kebocoran jawaban.",
        bocor=False,
    )


# --- Aturan 6: Varian jawaban punya jumlah huruf & panjang tiap kata yang sama ---
def validate_variants(
    jawaban_utama: str,
    varian_jawaban: list[str] | None,
) -> dict[str, Any]:
    variants = [v.strip() for v in (varian_jawaban or []) if str(v).strip()]
    if not variants:
        return _rule_result("lolos", "Tidak ada varian jawaban.")

    main_letters = count_letters(jawaban_utama)
    main_lengths = word_lengths(jawaban_utama)
    errors: list[str] = []

    for var in variants:
        var_letters = count_letters(var)
        var_lengths = word_lengths(var)
        if var_letters != main_letters or var_lengths != main_lengths:
            errors.append(
                f"Varian '{var}' (huruf={var_letters}, pola kata={var_lengths}) "
                f"tidak cocok dengan jawaban utama (huruf={main_letters}, pola kata={main_lengths})."
            )

    if errors:
        return _rule_result("gagal", " ".join(errors), galat=errors)

    return _rule_result("lolos", "Semua varian jawaban sesuai panjang huruf dan kata.")


# --- Aturan 7: Komposisi kesulitan paket terpenuhi ---
def validate_package_composition(
    draft_difficulties: list[str],
    target_composition: dict[str, int],
) -> dict[str, Any]:
    actual: dict[str, int] = {lvl: 0 for lvl in target_composition.keys()}
    extra_levels: dict[str, int] = {}

    for lvl in draft_difficulties:
        if lvl in actual:
            actual[lvl] += 1
        else:
            extra_levels[lvl] = extra_levels.get(lvl, 0) + 1

    kurang: dict[str, int] = {}
    lebih: dict[str, int] = {}
    messages: list[str] = []

    for lvl, target in target_composition.items():
        diff = actual.get(lvl, 0) - int(target)
        if diff < 0:
            kurang[lvl] = abs(diff)
            messages.append(f"Kurang {abs(diff)} soal {lvl}.")
        elif diff > 0:
            lebih[lvl] = diff
            messages.append(f"Kelebihan {diff} soal {lvl}.")

    for lvl, cnt in extra_levels.items():
        lebih[lvl] = cnt
        messages.append(
            f"Terdapat {cnt} soal dengan tingkat '{lvl}' di luar target komposisi."
        )

    if messages:
        return _rule_result(
            "gagal",
            " ".join(messages),
            terpenuhi=False,
            target=target_composition,
            aktual=actual,
            kurang=kurang,
            lebih=lebih,
        )

    return _rule_result(
        "lolos",
        "Komposisi kesulitan paket terpenuhi.",
        terpenuhi=True,
        target=target_composition,
        aktual=actual,
        kurang={},
        lebih={},
    )


def validate_plain_icons_quota(
    drafts_rebus_and_level: list[tuple[list[dict[str, Any]], str]],
    max_plain_per_group: int = 1,
) -> dict[str, Any]:
    """Pastikan soal semua-sel-ikon-polos maksimal 1 per kelompok dan hanya di kesulitan Mudah."""
    plain_count = 0
    invalid_levels = 0
    for rebus, level in drafts_rebus_and_level:
        if is_all_plain_icons(rebus):
            plain_count += 1
            if level != "Mudah":
                invalid_levels += 1

    if invalid_levels > 0:
        return _rule_result(
            "gagal",
            f"Ada {invalid_levels} soal semua-ikon-polos di luar kesulitan 'Mudah'.",
            jumlah_polos=plain_count,
        )
    if plain_count > max_plain_per_group:
        return _rule_result(
            "gagal",
            f"Soal semua-ikon-polos berjumlah {plain_count} (maksimal {max_plain_per_group} per kelompok).",
            jumlah_polos=plain_count,
        )
    return _rule_result("lolos", "Kuota soal ikon polos terpenuhi.", jumlah_polos=plain_count)


# --- Gabungan Validasi Satu Draf (Aturan 1 sampai 6) ---
def validate_draft(
    *,
    jawaban_utama: str,
    petunjuk: str,
    deskripsi_visual: str,
    rebus: list[dict[str, Any]],
    varian_jawaban: list[str] | None,
    batas_huruf: int,
    kata_min: int,
    kata_maks: int,
    existing_norms: set[str] | None = None,
    other_draft_norms: set[str] | None = None,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    neutral_mode: bool = True,
    language: str = "id",
    gambar_status: str = "otomatis",
    penjelasan: str = "",
    kesulitan: str | None = None,
) -> dict[str, Any]:
    """Jalankan aturan 1-6 pada satu draf dan kembalikan laporan validasi lengkap."""
    r1 = validate_answer_format(jawaban_utama)
    r2 = validate_length_and_words(jawaban_utama, batas_huruf, kata_min, kata_maks)
    r3 = validate_duplicate(jawaban_utama, existing_norms, other_draft_norms)
    r4 = validate_rebus_rules(
        rebus,
        jawaban_utama,
        gambar_status=gambar_status,
        icons_by_hex=icons_by_hex,
        icons_by_id=icons_by_id,
        kesulitan=kesulitan,
    )
    r5 = validate_no_leak(
        jawaban_utama=jawaban_utama,
        petunjuk=petunjuk,
        deskripsi_visual=deskripsi_visual,
        rebus=rebus,
        icons_by_id=icons_by_id,
        icons_by_hex=icons_by_hex,
        neutral_mode=neutral_mode,
        language=language,
        penjelasan=penjelasan,
    )
    r6 = validate_variants(jawaban_utama, varian_jawaban)

    aturan = {
        "format_jawaban": r1,
        "panjang_dan_kata": r2,
        "duplikat": r3,
        "aturan_rebus": r4,
        "kebocoran_teks": r5,
        "varian_jawaban": r6,
    }

    statuses = [r["status"] for r in aturan.values()]
    if "gagal" in statuses:
        overall = "gagal"
    elif "perlu_ditinjau" in statuses:
        overall = "perlu_ditinjau"
    else:
        overall = "lolos"

    pesan = [r["pesan"] for r in aturan.values() if r["status"] != "lolos"]

    return {
        "status": overall,
        "bisa_disetujui": overall != "gagal",
        "huruf": r2.get("huruf", count_letters(jawaban_utama)),
        "kata": r2.get("kata", count_words(jawaban_utama)),
        "duplikat": bool(r3.get("duplikat", False)),
        "bocor": bool(r5.get("bocor", False)),
        "aturan": aturan,
        "pesan": pesan,
    }
