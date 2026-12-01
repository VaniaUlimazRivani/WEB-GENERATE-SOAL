"""Renderer kartu soal rebus gaya merah di latar krem, kotak 2x2 (PNG 980x780).

Spesifikasi visual exact:
- Kanvas: 980x780 px, latar satu warna #FDE5C9.
- Grid 2x2 sama besar (490x390 per sel). Bila 3 sel: 2 di atas, 1 di tengah bawah.
- Tanpa tanda '+' dan tanpa label rumus.
- Palet ikon 4 warna: putih #FFFFFF (L > 0.93), merah #D93A3C (L > 0.42),
  merah tua #9C1F26 (<= 0.42), garis tepi #6B2226 (stroke-width 0.32 pada 36 unit ~ 2.5 px).
- Ukuran ikon: 270 px, dipusatkan di sel.
- Balon coretan (pojok kiri atas ikon): elips putih berekor menunjuk ke ikon,
  tepi #8A8A8A 3 px, Poppins Bold 44 px #8A8A8A, coretan diagonal merah #D93A3C 6 px ujung membulat.
- Sel huruf: Poppins Bold 200 px (1-2 huruf) atau 140 px (3 huruf). Gaya bergantian per sel huruf:
  Gaya 1: isi #FFFFFF tepi #8A8A8A 5 px; Gaya 2: isi #D93A3C tepi #9C1F26 3 px.
"""

from __future__ import annotations

import io
import logging
import re
import xml.etree.ElementTree as ET
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont

from backend.core.rebus_rules import verify_rebus_cells

logger = logging.getLogger(__name__)

CANVAS_WIDTH = 980
CANVAS_HEIGHT = 780
BG_COLOR_CREAM = "#FDE5C9"
DEFAULT_PASTEL_COLORS = [BG_COLOR_CREAM]

COLOR_WHITE = "#FFFFFF"
COLOR_RED = "#D93A3C"
COLOR_DARK_RED = "#9C1F26"
COLOR_OUTLINE = "#6B2226"
COLOR_GREY = "#8A8A8A"

ICON_RENDER_SIZE = 270
SVG_STROKE_WIDTH_36 = "0.32"
SVG_NATURAL_STROKE_WIDTH_36 = "0.26"

ICON_COLOR_MODE_NATURAL = "natural"
ICON_COLOR_MODE_RED = "red_monochrome"
DEFAULT_ICON_COLOR_MODE = ICON_COLOR_MODE_NATURAL

TWEMOJI_SVG_BASE = (
    "https://raw.githubusercontent.com/twitter/twemoji/master/assets/svg"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FONT_PATH = PROJECT_ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"
DEFAULT_CACHE_DIR = PROJECT_ROOT / "assets" / "twemoji_cache"

_HEX_COLOR_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_STYLE_FILL_RE = re.compile(r"(fill\s*:\s*)(#[0-9a-fA-F]{3,6})", re.IGNORECASE)
_STYLE_STROKE_RE = re.compile(r"(stroke\s*:\s*)(#[0-9a-fA-F]{3,6})", re.IGNORECASE)

_CAIROSVG_MODULE: Any = None
_CAIROSVG_CHECKED: bool = False


class ImageRenderError(RuntimeError):
    """Galat saat merender gambar kartu soal."""


@dataclass
class BoxInfo:
    x0: int
    y0: int
    x1: int
    y1: int
    text: str = ""
    font_size: int = 0
    cell_index: int = 0
    cell_type: str = ""


@dataclass
class RenderResult:
    output_path: Path
    width: int
    height: int
    bg_color: str
    renderer: str
    cell_count: int
    icon_count: int
    cell_boxes: list[BoxInfo] = field(default_factory=list)
    bubble_boxes: list[BoxInfo] = field(default_factory=list)
    letter_boxes: list[BoxInfo] = field(default_factory=list)


def get_twemoji_svg(
    kode_hex: str,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    timeout: int = 20,
) -> bytes:
    """Ambil SVG Twemoji dari cache lokal atau unduh dari GitHub lalu simpan ke cache."""
    code = (kode_hex or "").strip().lower()
    if not code:
        raise ImageRenderError("Kode hex Twemoji kosong.")

    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    svg_file = cache_path / f"{code}.svg"

    if svg_file.exists() and svg_file.stat().st_size > 20:
        logger.debug("Twemoji cache hit: %s", svg_file.name)
        return svg_file.read_bytes()

    url = f"{TWEMOJI_SVG_BASE}/{code}.svg"
    logger.info("Mengunduh SVG Twemoji: %s", url)
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ImageRenderError(
            f"Gagal mengunduh ikon Twemoji '{code}' dari {url}: {exc}"
        ) from exc

    svg_file.write_bytes(resp.content)
    return resp.content


def map_hex_color_to_red_palette(hex_color: str) -> str:
    """Petakan warna hex RGB ke palet 3 warna berdasarkan luminansi (0.299R + 0.587G + 0.114B).

    - L > 0.93 -> #FFFFFF (putih)
    - L > 0.42 -> #D93A3C (merah)
    - selain itu -> #9C1F26 (merah tua)
    """
    m = _HEX_COLOR_RE.match((hex_color or "").strip())
    if not m:
        return hex_color
    raw = m.group(1)
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    r = int(raw[0:2], 16) / 255.0
    g = int(raw[2:4], 16) / 255.0
    b = int(raw[4:6], 16) / 255.0
    luminance = 0.299 * r + 0.587 * g + 0.114 * b

    if luminance > 0.93:
        return COLOR_WHITE
    if luminance > 0.42:
        return COLOR_RED
    return COLOR_DARK_RED


def recolor_twemoji_svg(svg_bytes: bytes) -> bytes:
    """Warnai ulang SVG Twemoji ke palet merah 4 warna + garis tepi #6B2226 (stroke-width 0.32)."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg_bytes)

    # Pastikan padding viewBox sedikit lega agar garis tepi 0.32 di tepi 0..36 tidak terpotong
    if root.get("viewBox") == "0 0 36 36":
        root.set("viewBox", "-0.6 -0.6 37.2 37.2")

    for elem in root.iter():
        fill = elem.get("fill")
        if fill and fill.strip().lower() not in ("none", "transparent", "currentcolor"):
            if _HEX_COLOR_RE.match(fill.strip()):
                elem.set("fill", map_hex_color_to_red_palette(fill))

        stroke = elem.get("stroke")
        if stroke and stroke.strip().lower() not in ("none", "transparent"):
            elem.set("stroke", COLOR_OUTLINE)

        style = elem.get("style")
        if style:
            new_style = _STYLE_FILL_RE.sub(
                lambda m: f"{m.group(1)}{map_hex_color_to_red_palette(m.group(2))}",
                style,
            )
            new_style = _STYLE_STROKE_RE.sub(
                lambda m: f"{m.group(1)}{COLOR_OUTLINE}",
                new_style,
            )
            elem.set("style", new_style)

    # Bungkus seluruh anak langsung <svg> ke dalam <g> bergaris tepi #6B2226 (stroke-width 0.32)
    ns_prefix = ""
    if root.tag.startswith("{"):
        ns_prefix = root.tag[: root.tag.index("}") + 1]

    children = list(root)
    for ch in children:
        root.remove(ch)

    wrapper = ET.Element(
        f"{ns_prefix}g",
        {
            "stroke": COLOR_OUTLINE,
            "stroke-width": SVG_STROKE_WIDTH_36,
            "stroke-linejoin": "round",
            "stroke-linecap": "round",
        },
    )
    for ch in children:
        wrapper.append(ch)
    root.append(wrapper)

    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def is_custom_cartoon_svg(svg_bytes: bytes) -> bool:
    """Deteksi apakah SVG adalah ilustrasi kartun kustom/AI (bukan Twemoji 36x36 standar)."""
    try:
        root = ET.fromstring(svg_bytes)
    except ET.ParseError:
        return False
    vb = (root.get("viewBox") or "").strip()
    if vb and vb not in ("0 0 36 36", "-0.6 -0.6 37.2 37.2"):
        return True
    raw_low = svg_bytes.lower()
    if b"lineargradient" in raw_low or b"radialgradient" in raw_low:
        return True
    return False


def remove_solid_white_background(
    img: Image.Image, threshold: int = 236
) -> Image.Image:
    """Hapus latar putih solid di tepi gambar raster AI menjadi RGBA transparan."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    if w < 4 or h < 4:
        return rgba

    px = rgba.load()
    # Pastikan tepi memang dominan putih sebelum menghapus
    border_samples = [
        px[0, 0],
        px[w - 1, 0],
        px[0, h - 1],
        px[w - 1, h - 1],
        px[w // 2, 0],
        px[w // 2, h - 1],
    ]
    white_corners = sum(
        1 for r, g, b, a in border_samples if a > 200 and r >= threshold and g >= threshold and b >= threshold
    )
    if white_corners < 4:
        return rgba

    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        q.append((x, 0))
        q.append((x, h - 1))
    for y in range(1, h - 1):
        q.append((0, y))
        q.append((w - 1, y))

    soft_threshold = max(205, threshold - 22)
    while q:
        x, y = q.popleft()
        idx = y * w + x
        if visited[idx]:
            continue
        visited[idx] = 1
        r, g, b, a = px[x, y]
        if a == 0:
            continue
        min_ch = min(r, g, b)
        max_ch = max(r, g, b)
        # Piksel dekat putih dengan saturasi sangat rendah
        if min_ch >= threshold and (max_ch - min_ch) <= 22:
            px[x, y] = (r, g, b, 0)
            if x > 0:
                q.append((x - 1, y))
            if x + 1 < w:
                q.append((x + 1, y))
            if y > 0:
                q.append((x, y - 1))
            if y + 1 < h:
                q.append((x, y + 1))
        elif min_ch >= soft_threshold and (max_ch - min_ch) <= 20:
            # Transisi tepi halus agar tidak bergerigi
            factor = (threshold - min_ch) / max(1, (threshold - soft_threshold))
            px[x, y] = (r, g, b, int(round(a * max(0.0, min(1.0, factor)))))

    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    return rgba


def recolor_rgba_image_to_red_palette(img: Image.Image) -> Image.Image:
    """Konversi gambar RGBA kartun ke palet merah 3-tingkat dengan menjaga transparansi."""
    rgba = img.convert("RGBA")
    out = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    src = rgba.load()
    dst = out.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if a == 0:
                continue
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            if lum > 0.90:
                dst[x, y] = (255, 255, 255, a)
            elif lum > 0.42:
                dst[x, y] = (217, 58, 60, a)
            elif lum > 0.18:
                dst[x, y] = (156, 31, 38, a)
            else:
                dst[x, y] = (107, 34, 38, a)
    return out


def outline_twemoji_svg_natural(svg_bytes: bytes) -> bytes:
    """Pertahankan warna asli objek Twemoji + tambahkan garis tepi tipis #6B2226.

    Bila SVG adalah ilustrasi kartun animasi AI/kustom (sudah memiliki gradient dan outline sendiri),
    pertahankan apa adanya agar detail kartun tidak tertimpa garis tipis Twemoji.
    """
    if is_custom_cartoon_svg(svg_bytes):
        return svg_bytes

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg_bytes)

    if root.get("viewBox") == "0 0 36 36":
        root.set("viewBox", "-0.6 -0.6 37.2 37.2")

    ns_prefix = ""
    if root.tag.startswith("{"):
        ns_prefix = root.tag[: root.tag.index("}") + 1]

    children = list(root)
    for ch in children:
        root.remove(ch)

    wrapper = ET.Element(
        f"{ns_prefix}g",
        {
            "stroke": COLOR_OUTLINE,
            "stroke-width": SVG_NATURAL_STROKE_WIDTH_36,
            "stroke-linejoin": "round",
            "stroke-linecap": "round",
        },
    )
    for ch in children:
        wrapper.append(ch)
    root.append(wrapper)

    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def load_icon_rgba_image(
    kode_hex: str,
    *,
    size: int = ICON_RENDER_SIZE,
    icon_color_mode: str = DEFAULT_ICON_COLOR_MODE,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
) -> tuple[Image.Image, str]:
    """Muat ilustrasi ikon (prioritas PNG kartun AI/custom di cache, lalu SVG kartun/Twemoji)."""
    code = (kode_hex or "").strip().lower()
    if not code:
        raise ImageRenderError("Kode ikon kosong.")

    cache_path = Path(cache_dir)
    png_file = cache_path / f"{code}.png"
    mode = (icon_color_mode or DEFAULT_ICON_COLOR_MODE).strip().lower()

    if png_file.exists() and png_file.stat().st_size > 20:
        img = Image.open(png_file).convert("RGBA")
        if mode == ICON_COLOR_MODE_RED:
            img = recolor_rgba_image_to_red_palette(img)
        img.thumbnail((size, size), Image.Resampling.LANCZOS)
        return img, "png_cache"

    raw_svg = get_twemoji_svg(code, cache_dir=cache_path)
    if mode == ICON_COLOR_MODE_RED:
        styled_svg = recolor_twemoji_svg(raw_svg)
    else:
        styled_svg = outline_twemoji_svg_natural(raw_svg)
    icon_img, renderer_used = rasterize_svg_to_image(styled_svg, size=size)
    icon_img.thumbnail((size, size), Image.Resampling.LANCZOS)
    return icon_img, renderer_used


def rasterize_svg_to_image(svg_bytes: bytes, size: int) -> tuple[Image.Image, str]:
    """Rasterisasi SVG menjadi PIL Image RGBA ukuran (size x size).

    Prioritas utama: cairosvg (native di Linux/Railway). Fallback otomatis: resvg-py (Windows lokal).
    """
    global _CAIROSVG_MODULE, _CAIROSVG_CHECKED

    if not _CAIROSVG_CHECKED:
        _CAIROSVG_CHECKED = True
        try:
            import cairosvg  # type: ignore

            _CAIROSVG_MODULE = cairosvg
        except (ImportError, OSError) as exc:
            logger.debug(
                "cairosvg tidak tersedia (%s), menggunakan fallback resvg-py.", exc
            )
            _CAIROSVG_MODULE = None

    if _CAIROSVG_MODULE is not None:
        png_bytes = _CAIROSVG_MODULE.svg2png(
            bytestring=svg_bytes,
            output_width=size,
            output_height=size,
        )
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        return img, "cairosvg"

    try:
        import resvg_py  # type: ignore

        png_bytes = resvg_py.svg_to_bytes(
            svg_string=svg_bytes.decode("utf-8"),
            width=size,
            height=size,
        )
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        return img, "resvg"
    except Exception as exc:
        raise ImageRenderError(
            f"Gagal merasterisasi SVG dengan cairosvg maupun resvg-py: {exc}"
        ) from exc


def _load_poppins_font(
    font_size: int, font_path: Path | str = DEFAULT_FONT_PATH
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fp = Path(font_path)
    if fp.exists():
        return ImageFont.truetype(str(fp), size=font_size)
    logger.warning(
        "Font Poppins-Bold.ttf tidak ditemukan di %s; memakai font default.", fp
    )
    return ImageFont.load_default()


def _cell_centers(cell_count: int) -> list[tuple[int, int, int, int, int, int]]:
    """Kembalikan daftar (cx, cy, cell_x0, cell_y0, cell_x1, cell_y1) untuk 3 atau 4 sel pada 980x780."""
    half_w = CANVAS_WIDTH // 2   # 490
    half_h = CANVAS_HEIGHT // 2  # 390

    if cell_count == 3:
        return [
            (half_w // 2, half_h // 2, 0, 0, half_w, half_h),
            (half_w + half_w // 2, half_h // 2, half_w, 0, CANVAS_WIDTH, half_h),
            (
                CANVAS_WIDTH // 2,
                half_h + half_h // 2,
                CANVAS_WIDTH // 4,
                half_h,
                CANVAS_WIDTH - CANVAS_WIDTH // 4,
                CANVAS_HEIGHT,
            ),
        ]

    # 4 sel (2x2 sama besar)
    return [
        (half_w // 2, half_h // 2, 0, 0, half_w, half_h),
        (half_w + half_w // 2, half_h // 2, half_w, 0, CANVAS_WIDTH, half_h),
        (half_w // 2, half_h + half_h // 2, 0, half_h, half_w, CANVAS_HEIGHT),
        (
            half_w + half_w // 2,
            half_h + half_h // 2,
            half_w,
            half_h,
            CANVAS_WIDTH,
            CANVAS_HEIGHT,
        ),
    ]


def _draw_rounded_diagonal_strike(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: str = COLOR_RED,
    width: int = 6,
) -> None:
    """Gambar garis coretan diagonal merah tebal 6 px dengan ujung membulat."""
    draw.line([(x0, y0), (x1, y1)], fill=color, width=width)
    r = width / 2.0
    draw.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=color)
    draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=color)


def _draw_red_x_cross(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: str = COLOR_RED,
    width: int = 5,
) -> None:
    """Gambar tanda silang merah 'X' tebal berujung membulat di atas potongan huruf."""
    _draw_rounded_diagonal_strike(draw, x0, y0, x1, y1, color=color, width=width)
    _draw_rounded_diagonal_strike(draw, x0, y1, x1, y0, color=color, width=width)


def _draw_comic_bubble_frame(
    draw: ImageDraw.ImageDraw,
    bx0: int,
    by0: int,
    bx1: int,
    by1: int,
    tail_tip: tuple[int, int],
    outline_color: str = "#2F2F2F",
    outline_width: int = 3,
) -> None:
    """Gambar bingkai balon ucapan putih sudut membulat berekor menunjuk ke ikon."""
    bw = bx1 - bx0
    radius = min(22, (by1 - by0) // 2)
    tail_base_1 = (bx0 + int(bw * 0.45), by1 - 8)
    tail_base_2 = (bx0 + int(bw * 0.65), by1 - 8)

    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=radius,
        fill=COLOR_WHITE,
        outline=outline_color,
        width=outline_width,
    )
    draw.polygon([tail_base_1, tail_base_2, tail_tip], fill=COLOR_WHITE)
    draw.line([tail_base_1, tail_tip], fill=outline_color, width=outline_width)
    draw.line([tail_base_2, tail_tip], fill=outline_color, width=outline_width)
    # Tutup garis sambungan di dalam balon agar rapi
    draw.rounded_rectangle(
        [bx0 + outline_width, by0 + outline_width, bx1 - outline_width, by1 - outline_width],
        radius=max(4, radius - outline_width),
        fill=COLOR_WHITE,
    )


def _draw_swap_speech_bubble(
    draw: ImageDraw.ImageDraw,
    old_text: str,
    new_text: str,
    icon_x0: int,
    icon_y0: int,
    cell_x0: int,
    cell_y0: int,
    cell_x1: int,
    font_path: Path | str,
) -> BoxInfo:
    """Gambar balon ucapan gaya Tebak Gambar: ❌LAMA = BARU di atas ikon."""
    full_text = f"{old_text} = {new_text}"
    chosen_size = 38 if len(full_text) <= 7 else 32
    font = _load_poppins_font(chosen_size, font_path)
    tb_full = draw.textbbox((0, 0), full_text, font=font)
    tw = tb_full[2] - tb_full[0]
    th = tb_full[3] - tb_full[1]

    pad_x = 22
    pad_y = 14
    bw = max(124, tw + pad_x * 2)
    bh = max(64, th + pad_y * 2)

    bx0 = max(cell_x0 + 12, min(cell_x1 - bw - 12, icon_x0 - int(bw * 0.25)))
    by0 = max(cell_y0 + 10, icon_y0 - int(bh * 0.45))
    bx1 = bx0 + bw
    by1 = by0 + bh

    tail_tip = (bx0 + int(bw * 0.62), by1 + 16)
    _draw_comic_bubble_frame(draw, bx0, by0, bx1, by1, tail_tip=tail_tip)

    bcx = (bx0 + bx1) / 2.0
    bcy = (by0 + by1) / 2.0
    tx = int(round(bcx - tw / 2.0 - tb_full[0]))
    ty = int(round(bcy - th / 2.0 - tb_full[1]))
    draw.text((tx, ty), full_text, fill="#222222", font=font)

    # Silang merah 'X' tepat di atas potongan `old_text`
    tb_old = draw.textbbox((tx, ty), old_text, font=font)
    _draw_red_x_cross(
        draw,
        int(tb_old[0]) - 3,
        int(tb_old[1]) - 3,
        int(tb_old[2]) + 3,
        int(tb_old[3]) + 3,
        color=COLOR_RED,
        width=5,
    )

    return BoxInfo(
        x0=int(bx0),
        y0=int(by0),
        x1=int(bx1),
        y1=int(by1),
        text=full_text,
        font_size=chosen_size,
        cell_type="balon",
    )


def _draw_position_speech_bubble(
    draw: ImageDraw.ImageDraw,
    kata: str,
    coret: str,
    icon_x0: int,
    icon_y0: int,
    cell_x0: int,
    cell_y0: int,
    cell_x1: int,
    font_path: Path | str,
) -> BoxInfo:
    """Gambar balon ucapan gaya pola garis bawah + silang merah (contoh: _ _ ❌KU atau ❌U _ _ _ _)."""
    word = (kata or "").strip().upper()
    cut = (coret or "").strip().upper()
    idx = word.find(cut) if (word and cut) else -1
    if idx < 0:
        return _draw_crossed_speech_bubble(
            draw, cut, icon_x0, icon_y0, cell_x0, cell_y0, font_path
        )

    prefix_count = idx
    suffix_count = max(0, len(word) - (idx + len(cut)))

    chosen_size = 36 if len(word) <= 6 else 30
    font = _load_poppins_font(chosen_size, font_path)
    tb_cut = draw.textbbox((0, 0), cut, font=font)
    cut_w = tb_cut[2] - tb_cut[0]
    cut_h = tb_cut[3] - tb_cut[1]

    bar_w = 22 if len(word) <= 6 else 17
    bar_gap = 7
    section_gap = 10

    prefix_w = (prefix_count * bar_w + max(0, prefix_count - 1) * bar_gap) if prefix_count else 0
    suffix_w = (suffix_count * bar_w + max(0, suffix_count - 1) * bar_gap) if suffix_count else 0
    total_w = (
        prefix_w
        + (section_gap if prefix_count else 0)
        + cut_w
        + (section_gap if suffix_count else 0)
        + suffix_w
    )

    pad_x = 22
    pad_y = 16
    bw = max(124, total_w + pad_x * 2)
    bh = max(64, cut_h + pad_y * 2)

    bx0 = max(cell_x0 + 12, min(cell_x1 - bw - 12, icon_x0 - int(bw * 0.25)))
    by0 = max(cell_y0 + 10, icon_y0 - int(bh * 0.45))
    bx1 = bx0 + bw
    by1 = by0 + bh

    tail_tip = (bx0 + int(bw * 0.62), by1 + 16)
    _draw_comic_bubble_frame(draw, bx0, by0, bx1, by1, tail_tip=tail_tip)

    cur_x = int(round((bx0 + bx1) / 2.0 - total_w / 2.0))
    baseline_y = int(round((by0 + by1) / 2.0 + cut_h / 2.0 - 2))

    # Garis bawah untuk huruf yang dipertahankan di depan
    for _ in range(prefix_count):
        draw.line([(cur_x, baseline_y), (cur_x + bar_w, baseline_y)], fill="#222222", width=4)
        cur_x += bar_w + bar_gap
    if prefix_count:
        cur_x += section_gap - bar_gap

    # Potongan huruf yang disilang merah 'X'
    cut_tx = cur_x - int(tb_cut[0])
    cut_ty = int(round((by0 + by1) / 2.0 - cut_h / 2.0 - tb_cut[1]))
    draw.text((cut_tx, cut_ty), cut, fill="#222222", font=font)
    actual_cut_tb = draw.textbbox((cut_tx, cut_ty), cut, font=font)
    _draw_red_x_cross(
        draw,
        int(actual_cut_tb[0]) - 3,
        int(actual_cut_tb[1]) - 3,
        int(actual_cut_tb[2]) + 3,
        int(actual_cut_tb[3]) + 3,
        color=COLOR_RED,
        width=5,
    )
    cur_x += cut_w

    # Garis bawah untuk huruf yang dipertahankan di belakang
    if suffix_count:
        cur_x += section_gap
        for _ in range(suffix_count):
            draw.line([(cur_x, baseline_y), (cur_x + bar_w, baseline_y)], fill="#222222", width=4)
            cur_x += bar_w + bar_gap

    pattern_label = ("_ " * prefix_count) + cut + (" _" * suffix_count)
    return BoxInfo(
        x0=int(bx0),
        y0=int(by0),
        x1=int(bx1),
        y1=int(by1),
        text=pattern_label.strip(),
        font_size=chosen_size,
        cell_type="balon",
    )


def _draw_crossed_speech_bubble(
    draw: ImageDraw.ImageDraw,
    text: str,
    icon_x0: int,
    icon_y0: int,
    cell_x0: int,
    cell_y0: int,
    font_path: Path | str,
) -> BoxInfo:
    """Gambar balon ucapan putih berekor di pojok kiri atas ikon berisi huruf dicoret merah."""
    font = _load_poppins_font(44, font_path)
    tb = draw.textbbox((0, 0), text, font=font)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]

    pad_x = 28
    pad_y = 18
    bw = max(96, tw + pad_x * 2)
    bh = max(72, th + pad_y * 2)

    # Posisi pojok kiri atas ikon, pastikan tetap di dalam batas sel & kanvas
    bx0 = max(cell_x0 + 14, icon_x0 - int(bw * 0.48))
    by0 = max(cell_y0 + 14, icon_y0 - int(bh * 0.35))
    bx1 = bx0 + bw
    by1 = by0 + bh

    # Gambar ekor balon menunjuk ke arah ikon (kanan bawah balon)
    tail_base_1 = (bx0 + int(bw * 0.62), by1 - 12)
    tail_base_2 = (bx0 + int(bw * 0.80), by1 - 24)
    tail_tip = (bx1 + 10, by1 + 20)

    # 1. Elips utama dengan tepi abu 3 px
    draw.ellipse([bx0, by0, bx1, by1], fill=COLOR_WHITE, outline=COLOR_GREY, width=3)
    # 2. Ekor putih + 2 sisi garis tepi abu 3 px (menutup garis sambungan di dalam balon)
    draw.polygon([tail_base_1, tail_base_2, tail_tip], fill=COLOR_WHITE)
    draw.line([tail_base_1, tail_tip], fill=COLOR_GREY, width=3)
    draw.line([tail_base_2, tail_tip], fill=COLOR_GREY, width=3)
    # Isi ulang bagian dalam elips sedikit di dalam outline agar sambungan ekor bersih
    draw.ellipse([bx0 + 3, by0 + 3, bx1 - 3, by1 - 3], fill=COLOR_WHITE)

    # 3. Teks Poppins Bold 44 px abu #8A8A8A terpusat di balon
    bcx = (bx0 + bx1) / 2.0
    bcy = (by0 + by1) / 2.0
    tx = int(round(bcx - tw / 2.0 - tb[0]))
    ty = int(round(bcy - th / 2.0 - tb[1]))
    draw.text((tx, ty), text, fill=COLOR_GREY, font=font)

    actual_tb = draw.textbbox((tx, ty), text, font=font)
    # 4. Coretan diagonal merah #D93A3C 6 px dengan ujung membulat
    _draw_rounded_diagonal_strike(
        draw,
        actual_tb[0] - 8,
        actual_tb[3] + 4,
        actual_tb[2] + 8,
        actual_tb[1] - 4,
        color=COLOR_RED,
        width=6,
    )

    return BoxInfo(
        x0=int(bx0),
        y0=int(by0),
        x1=int(bx1),
        y1=int(by1),
        text=text,
        font_size=44,
        cell_type="balon",
    )


def render_rebus_card(
    rebus: list[dict[str, Any]],
    icons_by_id: dict[Any, dict[str, Any]] | None,
    output_path: Path | str,
    *,
    jawaban_utama: str | None = None,
    bg_color: str = BG_COLOR_CREAM,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    font_path: Path | str = DEFAULT_FONT_PATH,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    icon_color_mode: str = DEFAULT_ICON_COLOR_MODE,
) -> RenderResult:
    """Render kartu soal rebus 980x780 PNG (gaya merah di latar krem, kotak 2x2).

    Bila `jawaban_utama` diberikan, kode memverifikasi bahwa gabungan hasil semua sel
    sama persis dengan jawaban. Bila tidak sama, gambar TIDAK dibuat (raise ImageRenderError).
    """
    if not rebus or not (3 <= len(rebus) <= 4):
        raise ImageRenderError(
            f"Render otomatis membutuhkan 3 atau 4 sel (diterima {len(rebus or [])})."
        )

    if jawaban_utama is not None:
        ok, errs = verify_rebus_cells(
            rebus,
            jawaban_utama,
            icons_by_hex=icons_by_hex,
            icons_by_id=icons_by_id,
            enforce_quality_rules=False,
        )
        if not ok:
            raise ImageRenderError(
                f"Gambar tidak dibuat karena verifikasi gabungan sel gagal: {' '.join(errs)}"
            )

    chosen_bg = bg_color or BG_COLOR_CREAM
    canvas = Image.new("RGBA", (CANVAS_WIDTH, CANVAS_HEIGHT), chosen_bg)
    draw = ImageDraw.Draw(canvas)

    centers = _cell_centers(len(rebus))
    renderer_used = "cairosvg"
    icon_count = 0
    letter_cell_counter = 0

    cell_boxes: list[BoxInfo] = []
    bubble_boxes: list[BoxInfo] = []
    letter_boxes: list[BoxInfo] = []

    id_map = icons_by_id or {}

    for idx, cell in enumerate(rebus):
        cx, cy, cell_x0, cell_y0, cell_x1, cell_y1 = centers[idx]
        tipe = str(cell.get("tipe", "")).strip().lower()

        if tipe == "ikon":
            icon_count += 1
            kode_hex = str(cell.get("kode_hex", "")).strip().lower()
            if not kode_hex and cell.get("ikon_id") is not None:
                meta = id_map.get(cell["ikon_id"]) or {}
                kode_hex = str(meta.get("kode_hex", "")).strip().lower()
            if not kode_hex:
                raise ImageRenderError(
                    f"Sel ikon ke-{idx + 1} ({cell.get('kata')}) tidak memiliki kode_hex Twemoji."
                )

            icon_img, renderer_used = load_icon_rgba_image(
                kode_hex,
                size=ICON_RENDER_SIZE,
                icon_color_mode=icon_color_mode,
                cache_dir=cache_dir,
            )

            ix = int(round(cx - icon_img.width / 2.0))
            iy = int(round(cy - icon_img.height / 2.0))
            canvas.paste(icon_img, (ix, iy), icon_img)

            cell_boxes.append(
                BoxInfo(
                    x0=ix,
                    y0=iy,
                    x1=ix + icon_img.width,
                    y1=iy + icon_img.height,
                    text=str(cell.get("kata", "")),
                    cell_index=idx,
                    cell_type="ikon",
                )
            )

            coret_raw = cell.get("coret")
            coret = str(coret_raw).strip().upper() if coret_raw is not None else ""
            ganti_raw = cell.get("ganti")
            ganti = str(ganti_raw).strip().upper() if ganti_raw is not None else ""
            gaya_balon = str(cell.get("gaya_balon") or "").strip().lower()
            if coret:
                if ganti:
                    b_box = _draw_swap_speech_bubble(
                        draw,
                        coret,
                        ganti,
                        icon_x0=ix,
                        icon_y0=iy,
                        cell_x0=cell_x0,
                        cell_y0=cell_y0,
                        cell_x1=cell_x1,
                        font_path=font_path,
                    )
                elif gaya_balon == "posisi":
                    b_box = _draw_position_speech_bubble(
                        draw,
                        str(cell.get("kata", "")),
                        coret,
                        icon_x0=ix,
                        icon_y0=iy,
                        cell_x0=cell_x0,
                        cell_y0=cell_y0,
                        cell_x1=cell_x1,
                        font_path=font_path,
                    )
                else:
                    b_box = _draw_crossed_speech_bubble(
                        draw,
                        coret,
                        icon_x0=ix,
                        icon_y0=iy,
                        cell_x0=cell_x0,
                        cell_y0=cell_y0,
                        font_path=font_path,
                    )
                b_box.cell_index = idx
                bubble_boxes.append(b_box)

        elif tipe == "huruf":
            teks = str(cell.get("teks", "")).strip().upper()
            if not teks:
                raise ImageRenderError(f"Sel huruf ke-{idx + 1} kosong.")

            # Poppins Bold: 200 px untuk 1-2 huruf, 140 px untuk 3 huruf
            target_font_size = 200 if len(teks) <= 2 else 140
            max_cell_w = (cell_x1 - cell_x0) - 36
            chosen_size = target_font_size
            font = _load_poppins_font(chosen_size, font_path)
            tb = draw.textbbox((0, 0), teks, font=font, stroke_width=5)
            while (tb[2] - tb[0]) > max_cell_w and chosen_size > 80:
                chosen_size -= 8
                font = _load_poppins_font(chosen_size, font_path)
                tb = draw.textbbox((0, 0), teks, font=font, stroke_width=5)

            # Gaya bergantian per sel huruf:
            # Gaya 1 (genap: ke-1, ke-3): isi putih #FFFFFF, tepi abu #8A8A8A 5 px
            # Gaya 2 (ganjil: ke-2, ke-4): isi merah #D93A3C, tepi merah tua #9C1F26 3 px
            if letter_cell_counter % 2 == 0:
                fill_col, stroke_col, stroke_w = COLOR_WHITE, COLOR_GREY, 5
            else:
                fill_col, stroke_col, stroke_w = COLOR_RED, COLOR_DARK_RED, 3
            letter_cell_counter += 1

            tb = draw.textbbox((0, 0), teks, font=font, stroke_width=stroke_w)
            tw = tb[2] - tb[0]
            th = tb[3] - tb[1]
            tx = int(round(cx - tw / 2.0 - tb[0]))
            ty = int(round(cy - th / 2.0 - tb[1]))

            draw.text(
                (tx, ty),
                teks,
                fill=fill_col,
                font=font,
                stroke_width=stroke_w,
                stroke_fill=stroke_col,
            )

            actual_tb = draw.textbbox(
                (tx, ty), teks, font=font, stroke_width=stroke_w
            )
            box = BoxInfo(
                x0=int(actual_tb[0]),
                y0=int(actual_tb[1]),
                x1=int(actual_tb[2]),
                y1=int(actual_tb[3]),
                text=teks,
                font_size=chosen_size,
                cell_index=idx,
                cell_type="huruf",
            )
            cell_boxes.append(box)
            letter_boxes.append(box)
        else:
            raise ImageRenderError(f"Tipe sel ke-{idx + 1} tidak dikenali: '{tipe}'.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, format="PNG", optimize=True)

    logger.info(
        "Kartu soal 2x2 dirender: %s (%dx%d, %d sel, %d ikon, renderer=%s)",
        out.name,
        CANVAS_WIDTH,
        CANVAS_HEIGHT,
        len(rebus),
        icon_count,
        renderer_used,
    )

    return RenderResult(
        output_path=out,
        width=CANVAS_WIDTH,
        height=CANVAS_HEIGHT,
        bg_color=chosen_bg,
        renderer=renderer_used,
        cell_count=len(rebus),
        icon_count=icon_count,
        cell_boxes=cell_boxes,
        bubble_boxes=bubble_boxes,
        letter_boxes=letter_boxes,
    )
