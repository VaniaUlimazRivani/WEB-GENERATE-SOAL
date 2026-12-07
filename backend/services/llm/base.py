"""Antarmuka dasar LLMProvider dengan validasi skema JSON dan retry maksimal 2 kali."""

from __future__ import annotations

import base64
import json
import re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from typing import Any

import jsonschema

from backend.core.normalizer import strip_em_dash

ANSWERS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["soal"],
    "additionalProperties": False,
    "properties": {
        "soal": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["jawaban_utama"],
                "properties": {
                    "jawaban_utama": {"type": "string", "minLength": 2},
                    "usulan_kesulitan": {"type": "string"},
                },
                "additionalProperties": True,
            },
        }
    },
}

TEXTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["petunjuk", "penjelasan", "deskripsi_visual"],
    "properties": {
        "petunjuk": {"type": "string", "minLength": 3},
        "penjelasan": {"type": "string", "minLength": 3},
        "deskripsi_visual": {"type": "string"},
    },
    "additionalProperties": True,
}

BATCH_TEXTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["urutan", "petunjuk", "penjelasan", "deskripsi_visual"],
                "properties": {
                    "urutan": {"type": "integer"},
                    "petunjuk": {"type": "string", "minLength": 3},
                    "penjelasan": {"type": "string", "minLength": 3},
                    "deskripsi_visual": {"type": "string"},
                },
                "additionalProperties": True,
            },
        }
    },
}

REPAIR_HINTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["urutan", "petunjuk"],
                "properties": {
                    "urutan": {"type": "integer"},
                    "petunjuk": {"type": "string", "minLength": 5},
                },
                "additionalProperties": True,
            },
        }
    },
}

ICON_SUGGESTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["kode_hex", "nama_id", "kata_utama", "nama_en", "deskripsi_netral"],
    "properties": {
        "kode_hex": {"type": "string", "minLength": 2},
        "nama_id": {"type": "string", "minLength": 2},
        "kata_utama": {"type": "string", "minLength": 2},
        "nama_en": {"type": "string", "minLength": 2},
        "ambigu": {"type": "boolean"},
        "sinonim": {"type": "array", "items": {"type": "string"}},
        "deskripsi_netral": {"type": "string", "minLength": 5},
        "deskripsi_netral_en": {"type": "string"},
        "tag": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": True,
}

CARTOON_ICON_SVG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["svg"],
    "properties": {
        "svg": {"type": "string", "minLength": 40},
    },
    "additionalProperties": True,
}

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_SVG_BLOCK_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.DOTALL | re.IGNORECASE)
_DISALLOWED_SVG_TAGS = {
    "script",
    "foreignobject",
    "iframe",
    "object",
    "embed",
    "text",
    "tspan",
    "image",
    "audio",
    "video",
}


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def _is_full_canvas_bg_rect(elem: ET.Element, vb_w: float, vb_h: float) -> bool:
    if _strip_ns(elem.tag) != "rect":
        return False
    w_raw = (elem.get("width") or "").strip().lower()
    h_raw = (elem.get("height") or "").strip().lower()
    if w_raw in ("100%", "100vw") and h_raw in ("100%", "100vh"):
        return True
    try:
        x = float((elem.get("x") or "0").replace("px", ""))
        y = float((elem.get("y") or "0").replace("px", ""))
        w = float(w_raw.replace("px", "")) if w_raw else 0.0
        h = float(h_raw.replace("px", "")) if h_raw else 0.0
    except ValueError:
        return False
    return x <= 4 and y <= 4 and w >= vb_w * 0.92 and h >= vb_h * 0.92


def sanitize_cartoon_svg(raw_svg: str) -> str:
    """Validasi dan bersihkan SVG kartun AI agar aman, transparan, dan bebas teks."""
    text = (raw_svg or "").strip()
    m = _SVG_BLOCK_RE.search(text)
    if m:
        text = m.group(0)
    if "<svg" not in text.lower():
        raise LLMValidationError("Output ilustrasi SVG tidak mengandung elemen <svg> valid.")

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError as exc:
        raise LLMValidationError(f"XML SVG tidak valid: {exc}") from exc

    if _strip_ns(root.tag) != "svg":
        raise LLMValidationError("Elemen akar ilustrasi harus <svg>.")

    vb = (root.get("viewBox") or "").strip()
    vb_w, vb_h = 256.0, 256.0
    if vb:
        parts = vb.replace(",", " ").split()
        if len(parts) == 4:
            try:
                vb_w = float(parts[2])
                vb_h = float(parts[3])
            except ValueError:
                vb_w, vb_h = 256.0, 256.0
    else:
        root.set("viewBox", "0 0 256 256")

    # Hapus elemen berbahaya / teks serta atribut event handler
    def _clean_node(parent: ET.Element, is_root: bool = False) -> None:
        to_remove: list[ET.Element] = []
        for child in list(parent):
            local = _strip_ns(child.tag)
            if local in _DISALLOWED_SVG_TAGS:
                to_remove.append(child)
                continue
            if is_root and _is_full_canvas_bg_rect(child, vb_w, vb_h):
                to_remove.append(child)
                continue
            # Bersihkan atribut berbahaya
            for attr_name in list(child.attrib.keys()):
                low_attr = attr_name.lower()
                val = str(child.attrib.get(attr_name, "")).strip().lower()
                if low_attr.startswith("on") or "javascript:" in val:
                    del child.attrib[attr_name]
                elif low_attr.endswith("href") and not val.startswith("#"):
                    del child.attrib[attr_name]
            _clean_node(child, is_root=False)
        for dead in to_remove:
            parent.remove(dead)

    for attr_name in list(root.attrib.keys()):
        if attr_name.lower().startswith("on"):
            del root.attrib[attr_name]
    _clean_node(root, is_root=True)

    # Pastikan punya bentuk visual nyata
    visual_tags = {"path", "circle", "ellipse", "rect", "polygon", "polyline", "line"}
    has_shape = any(_strip_ns(el.tag) in visual_tags for el in root.iter())
    if not has_shape:
        raise LLMValidationError("SVG ilustrasi tidak memiliki bentuk vektor yang bisa digambar.")

    return ET.tostring(root, encoding="unicode")


class LLMError(RuntimeError):
    """Galat umum pemanggilan LLM."""


class LLMValidationError(LLMError):
    """Output LLM gagal lolos validasi skema JSON setelah percobaan ulang."""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Ekstrak dan parse JSON object dari respons teks LLM."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Respons LLM kosong.")

    m = _JSON_FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Coba ambil dari kurung kurawal pertama sampai terakhir
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            parsed = json.loads(text[start : end + 1])
        else:
            raise

    if not isinstance(parsed, dict):
        raise ValueError("Root JSON harus berupa objek (dict).")
    return parsed


class LLMProvider(ABC):
    """Antarmuka provider LLM yang dapat diganti (Anthropic, Gemini, Mock)."""

    provider_name: str = "unknown"
    model_name: str = ""
    max_retries: int = 2

    def __init__(self) -> None:
        self._usage_records: list[dict[str, int]] = []

    def reset_usage(self) -> None:
        self._usage_records = []

    def _record_usage(self, input_tokens: int = 0, output_tokens: int = 0) -> None:
        self._usage_records.append(
            {
                "input_tokens": max(0, int(input_tokens)),
                "output_tokens": max(0, int(output_tokens)),
            }
        )

    def get_usage_summary(self) -> dict[str, Any]:
        """Ringkasan pemakaian token dan estimasi biaya USD seluruh pemanggilan sejak reset."""
        calls = len(self._usage_records)
        input_tokens = sum(r["input_tokens"] for r in self._usage_records)
        output_tokens = sum(r["output_tokens"] for r in self._usage_records)
        total_tokens = input_tokens + output_tokens

        # Estimasi tarif publik per 1 juta token (USD); mock = $0
        input_rate_per_m = 0.0
        output_rate_per_m = 0.0
        if self.provider_name == "anthropic":
            model_lower = (self.model_name or "").lower()
            if "haiku" in model_lower:
                input_rate_per_m, output_rate_per_m = 0.80, 4.00
            elif "opus" in model_lower:
                input_rate_per_m, output_rate_per_m = 15.00, 75.00
            else:
                input_rate_per_m, output_rate_per_m = 3.00, 15.00
        elif self.provider_name == "gemini":
            input_rate_per_m, output_rate_per_m = 0.30, 2.50

        cost_usd = round(
            (input_tokens / 1_000_000) * input_rate_per_m
            + (output_tokens / 1_000_000) * output_rate_per_m,
            6,
        )
        return {
            "provider": self.provider_name,
            "model": self.model_name or self.provider_name,
            "calls": calls,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "estimasi_biaya_usd": cost_usd,
        }

    @abstractmethod
    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        """Kirim prompt ke model dan kembalikan string respons mentah (diharapkan JSON)."""

    def _call_with_schema(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Panggil LLM, validasi terhadap skema JSON, dan ulangi maks 2 kali bila gagal."""
        current_prompt = user_prompt
        last_error: str = ""

        for attempt in range(self.max_retries + 1):
            before_count = len(getattr(self, "_usage_records", []))
            raw = self._complete_json(system_prompt, current_prompt, context)
            # Pastikan setiap panggilan tercatat walau subclass sederhana tidak memanggil _record_usage
            if not hasattr(self, "_usage_records"):
                self._usage_records = []
            if len(self._usage_records) == before_count:
                self._record_usage(0, 0)
            try:
                data = _extract_json_object(raw)
                jsonschema.validate(instance=data, schema=schema)
                return data
            except (json.JSONDecodeError, ValueError, jsonschema.ValidationError) as exc:
                last_error = str(exc)
                if attempt < self.max_retries:
                    current_prompt = (
                        f"{user_prompt}\n\n"
                        f"PERBAIKAN WAJIB (percobaan ulang {attempt + 1}): "
                        f"Output JSON sebelumnya gagal validasi dengan galat: {last_error}. "
                        f"Keluarkan HANYA objek JSON valid sesuai skema yang diminta tanpa teks tambahan."
                    )

        raise LLMValidationError(
            f"Output LLM gagal validasi skema JSON setelah {self.max_retries + 1} percobaan: {last_error}"
        )

    def propose_answers(
        self,
        *,
        tema: str,
        jumlah: int,
        batas_huruf: int,
        kata_min: int,
        kata_maks: int,
        bahasa: str = "id",
        avoid_answers: list[str] | None = None,
        catatan: str = "",
        icon_words: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Minta AI mengusulkan daftar jawaban sesuai ketentuan paket.

        AI hanya mengusulkan kandidat jawaban dan usulan kesulitan (bukan keputusan akhir).
        Penghitungan huruf, validasi, dan skor kesulitan dilakukan oleh kode.
        """
        avoid_list = avoid_answers or []
        lang_code = (bahasa or "id").strip().lower()
        if lang_code == "en":
            lang_label = "Bahasa Inggris (English Rebus)"
        elif lang_code == "min":
            lang_label = "Bahasa Minangkabau (kosakata & ungkapan Minangkabau sehari-hari)"
        elif lang_code == "mix":
            lang_label = "Bahasa Indonesia (mode Rebus Campuran: ikon Bahasa Inggris + ikon Bahasa Indonesia -> jawaban akhir Bahasa Indonesia)"
        else:
            lang_label = "Bahasa Indonesia"

        ideal_max = max(8, min(batas_huruf - 2, 14))
        icon_hint = ""
        if icon_words:
            sample_icons = ", ".join(icon_words[:140])
            if lang_code == "en":
                icon_hint = (
                    "\n- IMPORTANT FOR AUTOMATIC 2x2 REBUS IMAGE GENERATION (3-4 cells):\n"
                    "  Every answer MUST be a natural, popular English phrase (2-3 short words) "
                    "whose spelling uses or closely resembles (differing by 1-3 letters) the English icon words "
                    f"from our catalog: {sample_icons}.\n"
                    "  Good examples: 'APPLE PIE' (APPLE + PIG - G + E), 'STAR FISH', "
                    "'SUN FLOWER', 'CAT WALK' (CAT + WHALE - HALE + WALK), 'BOOK SHOP', 'MOON LIGHT', 'FISH BOWL'.\n"
                )
            elif lang_code == "mix":
                icon_hint = (
                    "\n- PENTING UNTUK MODE REBUS CAMPURAN (IKON INGGRIS + IKON INDONESIA -> JAWABAN BAHASA INDONESIA):\n"
                    "  Jawaban akhir HARUS frasa/ungkapan Bahasa Indonesia alami (2-3 kata pendek), "
                    "yang suku katanya bisa dirangkai dari gabungan minimal 1 kata ikon Bahasa Inggris "
                    "(mis. CAP, CAT, CAR, HAND, BULB, RING, MOON, SUN, KEY, STAR, BOOK) DAN minimal 1 kata ikon Bahasa Indonesia "
                    f"dari katalog gabungan berikut: {sample_icons}.\n"
                    "  Contoh bagus: 'MATA HARI' (MATA [ID] + HAND-ND [EN] + RI), "
                    "'CATAT BUKU' (CAP-P [EN] + TAT + BUKU [ID]), 'BUAH TANGAN' (BULB-LB [EN] + AH + TANGAN [ID]), "
                    "'BULAN MADU' (BULB-LB [EN] + LAN + MADU [ID]).\n"
                )
            else:
                icon_hint = (
                    "\n- PENTING AGAR GAMBAR REBUS BISA DISUSUN OTOMATIS (3-4 sel):\n"
                    "  Setiap jawaban HARUS tersusun dari gabungan 2 kata (atau maksimal 3 kata pendek) "
                    "yang ejaannya cocok atau sangat mirip (beda 1-3 huruf saja) dengan kata-kata benda "
                    f"di katalog ikon berikut: {sample_icons}.\n"
                    "  Contoh bagus: 'BUNGA KAMBOJA' (BUNGA + KAMBING - ING + OJA), "
                    "'KUCING BURUK' (KUCING + BURUNG - NG + K), 'MATA HARI', 'BUAH TANGAN', 'KAKI TANGAN', 'NASI BUBUR'.\n"
                )

        system_prompt = (
            "Kamu adalah asisten penyusun ide soal untuk game tebak gambar (rebus) 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"soal": [{"jawaban_utama": "CONTOH JAWABAN", "usulan_kesulitan": "Mudah"}]}. '
            "Jangan menyertakan teks di luar JSON."
        )
        user_prompt = (
            f"Usulkan {jumlah} jawaban soal kuis tebak gambar yang UNIK.\n"
            f"- Tema: {tema}\n"
            f"- Bahasa: {lang_label}\n"
            f"- ATURAN PANJANG KETAT: WAJIB {kata_min} sampai {kata_maks} kata, dan "
            f"TOTAL HURUF (tanpa menghitung spasi) WAJIB <= {batas_huruf} huruf "
            f"(utamakan 7 sampai {ideal_max} huruf agar ringkas dan tidak pernah melebihi {batas_huruf} huruf).\n"
            f"- Gunakan HANYA HURUF BESAR A-Z dan spasi (tanpa angka/tanda baca).\n"
            f"- VARIASI OBJEK WAJIB: setiap soal HARUS menggunakan kata benda/objek yang BERBEDA-BEDA "
            f"(JANGAN mengulang benda/hewan/makanan yang sama di beberapa soal dalam satu volume).\n"
            f"{icon_hint}"
            f"- BANK SOAL EKSISTING (DILARANG KERAS mengulang jawaban ini maupun variasi spasinya): {json.dumps(avoid_list[:200], ensure_ascii=False)}\n"
            f"- Catatan tambahan editor: {catatan or '-'}\n"
            "Kembalikan JSON valid sesuai skema."
        )

        ctx = {
            "task": "propose_answers",
            "tema": tema,
            "jumlah": jumlah,
            "batas_huruf": batas_huruf,
            "kata_min": kata_min,
            "kata_maks": kata_maks,
            "bahasa": bahasa,
            "avoid_answers": avoid_list,
            "catatan": catatan,
        }
        result = self._call_with_schema(system_prompt, user_prompt, ANSWERS_SCHEMA, ctx)
        return result["soal"]

    def write_question_texts(
        self,
        *,
        jawaban_utama: str,
        rebus: list[dict[str, Any]],
        deskripsi_bahan: str,
        penjelasan_bahan: str,
        bahasa: str = "id",
        neutral_mode: bool = True,
        catatan: str = "",
    ) -> dict[str, str]:
        """Minta AI menulis petunjuk, penjelasan, dan merapikan deskripsi visual dari bahan terverifikasi kode."""
        lang_code = (bahasa or "id").lower()
        if lang_code == "en":
            lang_instruction = (
                "Tulis semua teks (petunjuk, penjelasan, deskripsi_visual) dalam Bahasa Inggris."
            )
        elif lang_code == "min":
            lang_instruction = (
                "Jawaban berbahasa Minangkabau. Tulis petunjuk dan penjelasan dengan jelas dalam "
                "Bahasa Indonesia (boleh menyertakan konteks Minangkabau), dan pertahankan deskripsi visual netral."
            )
        else:
            lang_instruction = (
                "Tulis semua teks (petunjuk, penjelasan, deskripsi_visual) dalam Bahasa Indonesia."
            )
        neutral_instruction = (
            "Mode netral AKTIF: deskripsi_visual TIDAK BOLEH menyebut nama benda ikon atau jawaban, "
            "pertahankan deskripsi bentuk/warna/posisi dari bahan yang diberikan."
            if neutral_mode
            else "Deskripsi visual menjelaskan elemen gambar tanpa membocorkan jawaban."
        )

        system_prompt = (
            "Kamu adalah penulis teks soal untuk game 'Main Yuk! Kuis Tebak Gambar'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"petunjuk": "...", "penjelasan": "...", "deskripsi_visual": "..."}. '
            "Jangan memakai tanda pisah panjang (em-dash). Gunakan kalimat sederhana."
        )
        user_prompt = (
            f"{lang_instruction}\n"
            f"- Jawaban: {jawaban_utama}\n"
            f"- Susunan rebus terverifikasi kode (JANGAN ubah aturan huruf): {json.dumps(rebus, ensure_ascii=False)}\n"
            f"- Bahan deskripsi visual: {deskripsi_bahan}\n"
            f"- Bahan penjelasan langkah: {penjelasan_bahan}\n"
            f"- Aturan petunjuk: jelaskan arti atau gambaran jawaban secara singkat. "
            f"DILARANG memuat kata apa pun dari jawaban (terutama kata 4 huruf atau lebih).\n"
            f"- {neutral_instruction}\n"
            f"- Catatan editor: {catatan or '-'}\n"
            "Kembalikan JSON valid."
        )

        ctx = {
            "task": "write_question_texts",
            "jawaban_utama": jawaban_utama,
            "rebus": rebus,
            "deskripsi_bahan": deskripsi_bahan,
            "penjelasan_bahan": penjelasan_bahan,
            "bahasa": bahasa,
            "neutral_mode": neutral_mode,
            "catatan": catatan,
        }
        data = self._call_with_schema(system_prompt, user_prompt, TEXTS_SCHEMA, ctx)
        return {
            "petunjuk": strip_em_dash(str(data["petunjuk"]).strip()),
            "penjelasan": strip_em_dash(str(data["penjelasan"]).strip()),
            "deskripsi_visual": strip_em_dash(str(data["deskripsi_visual"]).strip()),
        }

    def write_question_texts_batch(
        self,
        *,
        items: list[dict[str, Any]],
        bahasa: str = "id",
        neutral_mode: bool = True,
        catatan: str = "",
    ) -> dict[int, dict[str, str]]:
        """Tulis petunjuk, penjelasan, dan deskripsi visual untuk sekumpulan soal dalam 1 panggilan LLM.

        Menghemat kuota RPM Free Tier Gemini dan mempercepat generate 20 soal (2 bab).
        Mengembalikan mapping `{urutan: {petunjuk, penjelasan, deskripsi_visual}}`.
        """
        if not items:
            return {}

        lang_code = (bahasa or "id").lower()
        if lang_code == "en":
            lang_instruction = "Write all fields (petunjuk, penjelasan, deskripsi_visual) in English."
        elif lang_code == "min":
            lang_instruction = (
                "Jawaban berbahasa Minangkabau. Tulis petunjuk dan penjelasan dalam Bahasa Indonesia "
                "yang menjelaskan makna kata Minangkabau tersebut tanpa membocorkan jawabannya."
            )
        else:
            lang_instruction = "Tulis semua teks (petunjuk, penjelasan, deskripsi_visual) dalam Bahasa Indonesia."

        neutral_instruction = (
            "Mode netral AKTIF: deskripsi_visual TIDAK BOLEH menyebut nama benda ikon atau jawaban; "
            "pertahankan bahan deskripsi netral yang diberikan."
            if neutral_mode
            else "Deskripsi visual menjelaskan gambar tanpa membocorkan jawaban."
        )

        system_prompt = (
            "Kamu adalah penulis teks soal untuk game 'Main Yuk! Kuis Tebak Gambar'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"items": [{"urutan": 1, "petunjuk": "...", "penjelasan": "...", "deskripsi_visual": "..."}]}. '
            "Jangan memakai tanda pisah panjang (em-dash). Gunakan kalimat sederhana."
        )
        compact_items = [
            {
                "urutan": it["urutan"],
                "jawaban_utama": it["jawaban_utama"],
                "rebus": it.get("rebus") or [],
                "deskripsi_bahan": it.get("deskripsi_bahan") or "",
                "penjelasan_bahan": it.get("penjelasan_bahan") or "",
            }
            for it in items
        ]
        user_prompt = (
            f"{lang_instruction}\n"
            f"- {neutral_instruction}\n"
            f"- Aturan petunjuk: jelaskan arti atau gambaran jawaban secara singkat. "
            f"DILARANG keras memuat potongan kata berhuruf 4 atau lebih dari jawaban_utama!\n"
            f"- Jangan mengubah aturan huruf rebus pada penjelasan_bahan.\n"
            f"- Catatan editor: {catatan or '-'}\n"
            f"- Daftar soal ({len(compact_items)} item):\n"
            f"{json.dumps(compact_items, ensure_ascii=False)}\n"
            "Kembalikan JSON valid dengan jumlah item yang sama."
        )

        ctx = {
            "task": "write_question_texts_batch",
            "items": compact_items,
            "bahasa": bahasa,
            "neutral_mode": neutral_mode,
            "catatan": catatan,
        }
        data = self._call_with_schema(system_prompt, user_prompt, BATCH_TEXTS_SCHEMA, ctx)
        out: dict[int, dict[str, str]] = {}
        for entry in data.get("items") or []:
            urutan = int(entry["urutan"])
            out[urutan] = {
                "petunjuk": strip_em_dash(str(entry["petunjuk"]).strip()),
                "penjelasan": strip_em_dash(str(entry["penjelasan"]).strip()),
                "deskripsi_visual": strip_em_dash(str(entry["deskripsi_visual"]).strip()),
            }
        return out

    def repair_leaked_hints(
        self,
        *,
        leaked_items: list[dict[str, Any]],
        bahasa: str = "id",
    ) -> dict[int, str]:
        """Tulis ulang petunjuk untuk draf yang terdeteksi membocorkan kata jawaban."""
        if not leaked_items:
            return {}

        lang_code = (bahasa or "id").lower()
        lang_instruction = (
            "Write each rewritten hint in English."
            if lang_code == "en"
            else "Tulis setiap petunjuk baru dalam Bahasa Indonesia yang singkat dan alami."
        )

        system_prompt = (
            "Kamu memperbaiki petunjuk soal kuis tebak gambar yang membocorkan jawaban. "
            "Keluarkan HANYA JSON valid: "
            '{"items": [{"urutan": 1, "petunjuk": "..."}]}. '
            "ATURAN KERAS: petunjuk baru TIDAK BOLEH mengandung satupun potongan kata dari `kata_terlarang` "
            "(termasuk sebagai bagian dari kata berimbuhan, misalnya jika LOMPAT dilarang maka 'melompat' juga DILARANG). "
            "Gunakan sinonim, deskripsi sifat, atau perumpamaan. Jangan memakai tanda pisah panjang."
        )
        user_prompt = (
            f"{lang_instruction}\n"
            f"Perbaiki daftar petunjuk berikut agar 100% bebas dari kata_terlarang:\n"
            f"{json.dumps(leaked_items, ensure_ascii=False)}\n"
            "Kembalikan JSON valid."
        )
        ctx = {
            "task": "repair_leaked_hints",
            "items": leaked_items,
            "bahasa": bahasa,
        }
        data = self._call_with_schema(
            system_prompt, user_prompt, REPAIR_HINTS_SCHEMA, ctx
        )
        return {
            int(entry["urutan"]): strip_em_dash(str(entry["petunjuk"]).strip())
            for entry in (data.get("items") or [])
        }

    def suggest_icon_metadata(self, query: str) -> dict[str, Any]:
        """Minta AI mengusulkan kode hex Twemoji dan metadata katalog ikon netral dari nama benda."""
        clean_q = (query or "").strip()
        system_prompt = (
            "Kamu adalah kurator katalog ikon Twemoji untuk game tebak gambar 'Main Yuk!'. "
            "Keluarkan HANYA JSON valid dengan format: "
            '{"kode_hex": "1f355", "nama_id": "pizza", "kata_utama": "pizza", "nama_en": "pizza", '
            '"ambigu": false, "sinonim": [], "deskripsi_netral": "...", "deskripsi_netral_en": "...", "tag": ["makanan"]}. '
            "kode_hex HARUS kode hex Twemoji huruf kecil yang valid tanpa awalan U+ (contoh: 1f355, 1f427, 26bd). "
            "deskripsi_netral dan deskripsi_netral_en WAJIB mendeskripsikan bentuk dan warna visual TANPA menyebut nama bendanya."
        )
        user_prompt = (
            f"Buatkan metadata ikon Twemoji untuk benda/kata berikut: '{clean_q}'.\n"
            "- kata_utama & nama_id: 1 kata benda Bahasa Indonesia huruf kecil (tanpa spasi).\n"
            "- nama_en: 1 kata benda Bahasa Inggris huruf kecil (tanpa spasi).\n"
            "- deskripsi_netral: kalimat netral bentuk & warna dalam Bahasa Indonesia tanpa menyebut kata_utama/nama_id/sinonim.\n"
            "- deskripsi_netral_en: kalimat netral bentuk & warna dalam Bahasa Inggris tanpa menyebut nama_en.\n"
            "- ambigu: true hanya bila ikon sangat mudah dibaca lebih dari 1 kata berbeda.\n"
            "Kembalikan JSON valid sesuai skema."
        )
        ctx = {"task": "suggest_icon_metadata", "query": clean_q}
        data = self._call_with_schema(
            system_prompt, user_prompt, ICON_SUGGESTION_SCHEMA, ctx
        )
        raw_hex = (
            str(data.get("kode_hex", ""))
            .strip()
            .lower()
            .replace("u+", "")
            .replace("0x", "")
        )
        nama_id = str(data.get("nama_id", clean_q)).strip().lower()
        kata_utama = str(data.get("kata_utama") or nama_id).strip().lower()
        return {
            "kode_hex": raw_hex,
            "nama_id": nama_id,
            "kata_utama": kata_utama,
            "nama_en": str(data.get("nama_en", nama_id)).strip().lower(),
            "ambigu": bool(data.get("ambigu", False)),
            "sinonim": [
                str(s).strip().lower()
                for s in (data.get("sinonim") or [])
                if str(s).strip()
            ],
            "deskripsi_netral": strip_em_dash(
                str(data.get("deskripsi_netral", "")).strip()
            ),
            "deskripsi_netral_en": strip_em_dash(
                str(data.get("deskripsi_netral_en", "")).strip()
            ),
            "tag": [
                str(t).strip().lower()
                for t in (data.get("tag") or [])
                if str(t).strip()
            ],
        }

    def _generate_raster_cartoon_png(
        self,
        *,
        subject: str,
        style_note: str = "",
    ) -> tuple[bytes, str] | None:
        """Hook opsional untuk provider yang mendukung image-generation raster native."""
        return None

    def generate_cartoon_illustration(
        self,
        *,
        query: str,
        nama_id: str = "",
        nama_en: str = "",
        style_note: str = "",
    ) -> dict[str, Any]:
        """Minta AI menggambar ilustrasi kartun animasi 2D sendiri (PNG native atau SVG vektor berlapis)."""
        clean_q = (query or "").strip()
        label_id = (nama_id or clean_q).strip()
        label_en = (nama_en or "").strip()
        style = (style_note or "").strip()

        subject = clean_q or label_id
        if label_id and label_id.lower() not in subject.lower():
            subject = f"{label_id} ({subject})"
        if label_en and label_en.lower() not in subject.lower():
            subject = f"{subject} / {label_en}"

        # 1. Coba native raster image-gen bila aktif & tersedia kuota
        raster = self._generate_raster_cartoon_png(subject=subject, style_note=style)
        if raster is not None:
            png_bytes, img_model = raster
            return {
                "format": "png",
                "svg_content": None,
                "png_base64": base64.b64encode(png_bytes).decode("ascii"),
                "model": img_model,
                "source": "ai_cartoon_png",
            }

        # 2. Ilustrasi kartun animasi 2D vektor (SVG berlapis cel-shaded dengan gradient, highlight, outline tebal)
        system_prompt = (
            "You are a lead 2D cartoon animation & game-art vector illustrator creating vibrant, charming, "
            "instantly recognizable illustrations for an Indonesian picture-guessing game (like Tebak Gambar). "
            'Return ONLY valid JSON: {"svg": "<svg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 256 256\'>...</svg>"}.\n'
            "MANDATORY ART DIRECTION:\n"
            "1. Genuine 2D animated cartoon style (clean bold outlines, lively silhouette, expressive proportions) — "
            "NEVER a flat minimalist icon, wireframe, or crude geometric blocks.\n"
            "2. Rich vector craft: use 20-45 well-constructed SVG elements (smooth cubic Bezier <path>, <ellipse>, <circle>, <polygon>) "
            "organized cleanly from back-to-front layers (soft oval ground shadow -> base silhouette -> gradients -> cel-shading -> glossy highlights -> foreground details).\n"
            "3. Vibrant natural colors with <defs> containing 3-6 <linearGradient> or <radialGradient> fills for smooth cel-shaded volume.\n"
            "4. Crisp cartoon dark outline (stroke='#2B1B17', stroke-width='4' to '5.5', stroke-linecap='round', stroke-linejoin='round').\n"
            "5. Glossy specular highlights (semi-transparent white arcs/ovals) and darker cel-shade crescent shadows.\n"
            "6. For animals, creatures, or cute mascots: include big lively glossy cartoon eyes (white sclera, dark glossy pupil, white catchlight dot) and a cheerful expression. "
            "For objects, vehicles, or foods: draw accurate, iconic, richly detailed 2D cartoon proportions with appetizing/lively highlights.\n"
            "7. Transparent background ONLY (do NOT draw any background rectangle or square frame).\n"
            "8. Center the subject nicely inside coordinates 16..240 of the 256x256 viewBox so thick outlines never clip.\n"
            "9. STRICTLY NO <text>, <tspan>, letters, numbers, watermarks, <script>, or external URLs."
        )
        style_line = f"\n- Arahan gaya tambahan dari editor: {style}" if style else ""
        user_prompt = (
            f"Draw a vibrant, detailed, instantly recognizable 2D cartoon animation SVG illustration of: {subject}.{style_line}\n"
            "Make it look like professional hand-drawn 2D animated game art (Tebak Gambar / children's cartoon), "
            "NOT a plain emoji or simple icon. Return ONLY valid JSON with the `svg` field."
        )

        ctx = {
            "task": "generate_cartoon_svg",
            "query": clean_q,
            "nama_id": label_id,
            "nama_en": label_en,
            "style_note": style,
            "prefer_illustration_model": True,
        }
        data = self._call_with_schema(
            system_prompt, user_prompt, CARTOON_ICON_SVG_SCHEMA, ctx
        )
        clean_svg = sanitize_cartoon_svg(str(data.get("svg", "")))
        return {
            "format": "svg",
            "svg_content": clean_svg,
            "png_base64": None,
            "model": self.model_name,
            "source": "ai_cartoon_svg",
        }
