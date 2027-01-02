import os
import re
import json
import time
import tempfile
import unicodedata
import html
from functools import lru_cache
from PIL import Image
import fitz
from reportlab.pdfgen import canvas
from reportlab import rl_config

# Avoid ASCII85 wrapping of already-compressed JPEG streams. It is lossless but
# CPU-heavy; direct DCTDecode streams are valid PDF and materially faster/smaller.
rl_config.useA85 = 0
from reportlab.lib.pagesizes import A4, legal, letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .digits import bengali_digits
from .db import get_conn, get_setting
from .layout import compute_auto_grid
from .layout import compute_cut_stack_print_indices

PAGE_SIZES = {"A4": A4, "LEGAL": legal, "LETTER": letter}
MAX_RENDER_PIXELS = 16_000_000
# Top-to-bottom default order: centre, area, date+ward row, voter record.
# Metadata boxes keep their saved geometry; text auto-fits inside them up to 12pt.
DEFAULT_TEMPLATE_LAYOUT = {
    # The first ~42% is reserved for the candidate/header artwork in the supplied slip.
    "center": {"x": 1, "y": 43, "w": 98, "h": 9},
    "area": {"x": 1, "y": 53, "w": 98, "h": 9},
    "date": {"x": 1, "y": 63, "w": 72, "h": 9},
    "ward": {"x": 74, "y": 63, "w": 25, "h": 9},
    "voter": {"x": 1, "y": 74, "w": 98, "h": 24},
}
LEGACY_DEFAULT_TEMPLATE_LAYOUT = {
    "voter": {"x": 0, "y": 64, "w": 68, "h": 32},
    "center": {"x": 1, "y": 47, "w": 66, "h": 9},
    "area": {"x": 1, "y": 57, "w": 42, "h": 6},
    "ward": {"x": 43, "y": 57, "w": 24, "h": 6},
    "date": {"x": 1, "y": 43, "w": 66, "h": 5},
}
METADATA_FONT_SIZE_PT = 12.0
METADATA_MIN_FONT_SIZE_PT = 6.0
METADATA_TEXT_PADDING_X_PT = 2.5
METADATA_TEXT_PADDING_Y_PT = 1.25
METADATA_LINE_HEIGHT = 1.18


def _normalize_pdf_text(value):
    """Normalize UTF-8 text and remove accidental surrounding/control characters."""
    text = unicodedata.normalize("NFC", str(value or "").strip())
    return "".join(ch for ch in text if ch not in "\r\n\t")


def _format_bangla_date(value):
    raw = _normalize_pdf_text(value)
    if not raw:
        return ""
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw)
    if match:
        year, month, day = map(int, match.groups())
        months = (
            "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
            "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
        )
        if 1 <= month <= 12 and 1 <= day <= 31:
            raw = f"{day} {months[month - 1]} {year}"
    return raw.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def _normalize_template_layout(value):
    """Validate persisted percentage-based template positions before drawing."""
    try:
        supplied = json.loads(value) if isinstance(value, str) else value
    except (TypeError, ValueError):
        supplied = {}
    if not isinstance(supplied, dict):
        supplied = {}
    # Migrate only untouched legacy defaults; retain genuinely customized layouts.
    def _is_legacy_default():
        try:
            return all(
                isinstance(supplied.get(key), dict)
                and all(abs(float(supplied[key].get(field, default[field])) - default[field]) < 0.01
                        for field in ("x", "y", "w", "h"))
                for key, default in LEGACY_DEFAULT_TEMPLATE_LAYOUT.items()
            )
        except (TypeError, ValueError):
            return False
    if not supplied or _is_legacy_default():
        supplied = DEFAULT_TEMPLATE_LAYOUT
    result = {}
    for key, default in DEFAULT_TEMPLATE_LAYOUT.items():
        item = supplied.get(key, {})
        if not isinstance(item, dict):
            item = {}
        box = {}
        for field in ("x", "y", "w", "h"):
            try:
                box[field] = float(item.get(field, default[field]))
            except (TypeError, ValueError):
                box[field] = float(default[field])
        box["w"] = max(1.0, min(100.0, box["w"]))
        box["h"] = max(1.0, min(100.0, box["h"]))
        box["x"] = max(0.0, min(100.0 - box["w"], box["x"]))
        box["y"] = max(0.0, min(100.0 - box["h"], box["y"]))
        result[key] = box
    return result


def _fit_metadata_layout(layout, required_heights_pt, cell_height_pt):
    """Keep saved box geometry fixed; text is auto-fitted inside each box."""
    if cell_height_pt <= 0:
        raise ValueError("স্লিপের উচ্চতা সঠিক নয়")
    result = {key: dict(value) for key, value in layout.items()}
    labels = {
        "center": "ভোট কেন্দ্র",
        "area": "ভোটার এলাকা",
        "date": "ভোট গ্রহণের তারিখ",
        "ward": "ওয়ার্ড নং",
        "voter": "ভোটারের তথ্য",
    }
    tolerance = 0.01
    for key, box in result.items():
        x, y, w, h = (float(box[k]) for k in ("x", "y", "w", "h"))
        if x < -tolerance or y < -tolerance or w <= 0 or h <= 0 or x + w > 100 + tolerance or y + h > 100 + tolerance:
            raise ValueError(f"{labels.get(key, key)}-এর নির্ধারিত বক্স স্লিপের সীমানার বাইরে। ডিজাইনে বক্সটি স্লিপের ভেতরে আনুন।")

    # Text is rendered to the exact pixel dimensions of its assigned box. The
    # font may auto-fit down from 12pt only when needed; box x/y/w/h never move.
    # This matches the editor preview: content fits the dashed region without
    # expanding it, shifting neighbours, or painting outside the boundary.
    keys = list(result)
    for index, first_key in enumerate(keys):
        a = result[first_key]
        for second_key in keys[index + 1:]:
            b = result[second_key]
            overlap_w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
            overlap_h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
            if overlap_w > tolerance and overlap_h > tolerance:
                raise ValueError(
                    f"{labels.get(first_key, first_key)} এবং {labels.get(second_key, second_key)} Text Box একে অপরের ওপর পড়েছে। "
                    "ডিজাইনে বক্স দুটো আলাদা জায়গায় রাখুন।"
                )
    return result


def _load_bangla_font():
    """Register bundled Bengali font for the invisible searchable PDF text layer."""
    module_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(module_dir, "fonts", "NotoSansBengali-Regular.ttf")
    if not os.path.isfile(path):
        raise RuntimeError("বাংলা ফন্ট পাওয়া যায়নি। অ্যাপের fonts ফোল্ডার পুনরায় ইনস্টল করুন।")
    name = "VoterSlipSearchBangla"
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, path))
    return name

def _load_bangla_font_path():
    module_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        configured = str(get_setting("pdf_font_path", "") or "").strip()
    except Exception:
        configured = ""
    if configured and os.path.isfile(configured):
        return configured
    path = os.path.join(module_dir, "fonts", "NotoSansBengali-Regular.ttf")
    if os.path.isfile(path):
        return path
    raise RuntimeError("PDF ফন্ট পাওয়া যায়নি। সেটিংস থেকে একটি TTF/OTF ফন্ট নির্বাচন করুন।")

def _page_render_matrix(page_rect, quality_dpi: int = 200):
    dpi = int(quality_dpi)
    if dpi not in {75, 100, 150, 200, 300}:
        raise ValueError("PDF মান 75, 100, 150, 200 অথবা 300 DPI হতে হবে")
    target_scale = dpi / 72.0
    max_scale = (MAX_RENDER_PIXELS / max(1.0, page_rect.width * page_rect.height)) ** 0.5
    scale = min(target_scale, max_scale)
    return fitz.Matrix(scale, scale)


@lru_cache(maxsize=64)
def _bengali_image_reader(text: str, font_size: float, px_width: int,
                         px_height: int, align: str, wrap: bool, font_path: str = ""):
    """Shape Bengali and auto-fit it into the exact assigned box dimensions.

    The requested font size is treated as the maximum (normally 12pt). If the
    text cannot fit, a bounded binary search finds the largest readable size
    down to AUTO_FIT_MIN_FONT_PT. The returned image always has exactly the
    requested box width/height, so the PDF renderer cannot overflow the box.
    """
    text = _normalize_pdf_text(text)
    if not text:
        return None
    if not os.path.isfile(font_path):
        font_path = _load_bangla_font_path()

    scale = 4
    point_width = max(1.0, px_width / scale)
    point_height = max(1.0, px_height / scale)
    max_font_size = float(font_size)
    min_font_size = min(max_font_size, METADATA_MIN_FONT_SIZE_PT)
    font_name = "NotoSansBengali"
    font_file = os.path.basename(font_path)
    white_space = "normal" if wrap else "nowrap"

    def _css(size):
        return (
            f"@font-face {{ font-family: '{font_name}'; src: url('{font_file}'); }}"
            f"body {{ font-family: '{font_name}'; font-size: {size:.3f}pt; "
            f"line-height: {METADATA_LINE_HEIGHT:.2f}; color: #000; "
            f"margin: 0; box-sizing: border-box; "
            f"padding: {METADATA_TEXT_PADDING_Y_PT:.2f}pt {METADATA_TEXT_PADDING_X_PT:.2f}pt; "
            f"text-align: {'left' if align == 'left' else 'center'}; "
            f"white-space: {white_space}; overflow-wrap: anywhere; word-break: break-word; }}"
        )

    def _measure(document, size):
        measure_height = max(240.0, min(3600.0, len(text) * 8.0 + 120.0))
        page = document.new_page(width=point_width, height=measure_height)
        try:
            spare_height, _scale = page.insert_htmlbox(
                page.rect, f"<body>{html.escape(text)}</body>", css=_css(size),
                archive=fitz.Archive(os.path.dirname(font_path)), scale_low=1.0,
            )
            if spare_height < 0:
                return float("inf")
            return max(0.0, measure_height - spare_height)
        finally:
            document.delete_page(-1)

    document = fitz.open()
    try:
        # Prefer the full 12pt size. If the assigned box is shorter/narrower,
        # select the largest size that fits rather than failing or moving it.
        needed_at_max = _measure(document, max_font_size)
        if needed_at_max <= point_height:
            fitted_size = max_font_size
        else:
            needed_at_min = _measure(document, min_font_size)
            if needed_at_min > point_height:
                raise ValueError(
                    f"{text[:28]}… লেখা নির্ধারিত Text Box-এর মধ্যে {min_font_size:.0f} pt-এও ধরছে না। "
                    "বক্সের অবস্থান অপরিবর্তিত রেখে প্রস্থ/উচ্চতা বাড়ান অথবা লেখাটি সংক্ষিপ্ত করুন।"
                )
            low, high = min_font_size, max_font_size
            for _ in range(12):
                middle = (low + high) / 2.0
                if _measure(document, middle) <= point_height:
                    low = middle
                else:
                    high = middle
            fitted_size = low

        page = document.new_page(width=point_width, height=point_height)
        spare_height, _scale = page.insert_htmlbox(
            page.rect, f"<body>{html.escape(text)}</body>", css=_css(fitted_size),
            archive=fitz.Archive(os.path.dirname(font_path)), scale_low=1.0,
        )
        if spare_height < -0.01:
            raise ValueError("বাংলা লেখা নির্ধারিত Text Box-এর মধ্যে সাজানো যায়নি। বক্সটি বড় করুন বা লেখাটি সংক্ষিপ্ত করুন।")
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=True, annots=False)
        image = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    finally:
        document.close()
    return ImageReader(image)


def _draw_bengali_image(c, x: float, y: float, width: float, height: float,
                        text: str, font_size: float, align: str = "left",
                        wrap: bool = False, font_path: str | None = None):
    """Draw cached MuPDF/HarfBuzz-shaped Bengali text in a PDF box."""
    if not text or width <= 0 or height <= 0:
        return
    scale = 4
    px_width = max(1, int(max(width, 1) * scale))
    px_height = max(1, int(max(height, 1) * scale))
    reader = _bengali_image_reader(str(text), float(font_size), px_width,
                                   px_height, align, bool(wrap), font_path or _load_bangla_font_path())
    if reader is not None:
        c.saveState()
        try:
            path = c.beginPath()
            path.rect(x, y, width, height)
            c.clipPath(path, stroke=0, fill=0)
            c.drawImage(reader, x, y, width=width, height=height, preserveAspectRatio=True,
                        anchor='c', mask="auto")
        finally:
            c.restoreState()

def _draw_fitted_text(c, x: float, y: float, width: float, height: float,
                      text: str, max_font: float = 18.0, align: str = "left",
                      wrap: bool = True, font_path: str | None = None):
    """Legacy auto-fit helper for the built-in (non-uploaded-template) slip."""
    if width <= 0 or height <= 0:
        return
    font_size = max(3.0, min(float(max_font), height * 0.68))
    _draw_bengali_image(c, x, y, width, height, text, font_size,
                        align, wrap=wrap, font_path=font_path)


def _draw_fixed_metadata_text(c, x: float, y: float, width: float, height: float,
                              text: str, align: str = "left",
                              font_path: str | None = None):
    """Draw uploaded-template metadata within a fixed box, up to 12pt."""
    if width <= 0 or height <= 0:
        return
    _draw_bengali_image(c, x, y, width, height, text, METADATA_FONT_SIZE_PT,
                        align, wrap=True, font_path=font_path)

def _draw_text(c, x: float, y: float, text: str, font_path: str | None = None):
    size = float(getattr(c, "_fontSize", 10.0) or 10.0)
    _draw_bengali_image(c, x, y - size * 0.12, max(size * 28, 40), max(size * 1.5, 12),
                        text, size, "left", wrap=False, font_path=font_path)


def _draw_hidden_unicode_text(c, x: float, y: float, font_name: str, values):
    """Keep actual Unicode text searchable while the shaped raster remains visible."""
    lines = [_normalize_pdf_text(value) for value in values if _normalize_pdf_text(value)]
    if not lines:
        return
    text = c.beginText(x, y)
    text.setFont(font_name, 1)
    text.setTextRenderMode(3)
    for line in lines:
        text.textLine(line)
    c.drawText(text)


def _safe_filename(name: str) -> str:
    return (re.sub(r'[\\/*?:"<>|]+', '_', str(name or '')).strip(' .')[:80] or 'unnamed')

def generate_slips_pdf(
    import_id: int,
    candidate_id: int,
    output_path: str,
    per_page: int = 4,
    page_size_name: str = "A4",
    polling_center: str | None = None,
    voter_area_override: str | None = None,
    ward_override: str | None = None,
    margin_mm: float = 5.0,
    gap_mm: float = 2.0,
    orientation: str = "auto",
    quality_dpi: int = 150,
    print_mode: str = "normal",
):
    t0 = time.perf_counter()
    per_page = int(per_page)
    if per_page not in {1, 2, 4, 6, 8, 10}:
        raise ValueError("প্রতি পৃষ্ঠায় স্লিপ ১, ২, ৪, ৬, ৮ অথবা ১০ হতে হবে")
    print_mode = str(print_mode or "normal").strip().lower().replace("-", "_")
    if print_mode not in {"normal", "cut_stack"}:
        raise ValueError("Print mode Normal অথবা Cut & Stack হতে হবে")
    with get_conn() as conn:
        imp = conn.execute("SELECT * FROM imports WHERE id = ?", (import_id,)).fetchone()
        if not imp:
            raise ValueError("ইম্পোর্ট রেকর্ড পাওয়া যায়নি")
        cand = conn.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        if not cand:
            raise ValueError("প্রার্থী পাওয়া যায়নি")
        total_crops = conn.execute(
            "SELECT COUNT(*) FROM voter_crops WHERE import_id = ?", (import_id,)
        ).fetchone()[0]
        if not total_crops:
            raise ValueError("এই ইম্পোর্টে কোনো ভোটার ক্রপ পাওয়া যায়নি")
        # Keep the SQLite cursor streaming; do not load 50,000 image paths at once.
        crop_columns = {r[1] for r in conn.execute("PRAGMA table_info(voter_crops)").fetchall()}
        metadata_mode = {"page_num", "crop_geometry"}.issubset(crop_columns)
        if metadata_mode:
            crops_query = conn.execute(
                "SELECT page_num, crop_geometry, image_path, original_serial "
                "FROM voter_crops WHERE import_id = ? ORDER BY slot_index ASC",
                (import_id,)
            )
            if print_mode == "cut_stack":
                crops_rows = crops_query.fetchall()
                crop_order = compute_cut_stack_print_indices(total_crops, per_page)
                crops_cursor = [crops_rows[index] for index in crop_order]
            else:
                crops_cursor = crops_query
            source_path = str(imp["source_path"] or "")
            if not source_path or not os.path.isfile(source_path):
                raise FileNotFoundError("মূল ভোটার PDF পাওয়া যায়নি")
            source_doc = fitz.open(source_path)
        else:  # Backward compatibility for older databases and migration tests.
            crops_query = conn.execute(
                "SELECT image_path FROM voter_crops WHERE import_id = ? ORDER BY slot_index ASC", (import_id,)
            )
            if print_mode == "cut_stack":
                crops_rows = crops_query.fetchall()
                crop_order = compute_cut_stack_print_indices(total_crops, per_page)
                crops_cursor = [crops_rows[index] for index in crop_order]
            else:
                crops_cursor = crops_query
            source_doc = None

        page_key = str(page_size_name or "A4").upper()
        if page_key not in PAGE_SIZES:
            raise ValueError(f"অসমর্থিত পেজ সাইজ: {page_size_name}")
        page_w, page_h = PAGE_SIZES[page_key]
        template_path = str(cand["template_path"] or "").strip() if "template_path" in cand.keys() else ""
        template_layout = _normalize_template_layout(
            cand["template_layout"] if "template_layout" in cand.keys() else "{}"
        )
        if template_path and not os.path.isfile(template_path):
            raise FileNotFoundError(f"স্লিপ টেমপ্লেট ফাইল পাওয়া যায়নি: {template_path}")
        # Use stable file paths for repeated static assets. ReportLab hashes every
        # ImageReader's full pixel buffer on every draw; path-based XObjects are cached
        # by filename and avoid repeatedly hashing the same template/photo/symbol.
        if not template_path:
            from .builtin_template import BW_LAYOUT, LAYOUT, build_bw, build_template
            classic = not ("theme_accent" in cand.keys() and cand["theme_accent"] == "style:bw")
            build, layout = (build_template, LAYOUT) if classic else (build_bw, BW_LAYOUT)
            template_path = build(cand, _load_bangla_font_path())
            template_layout = _normalize_template_layout(layout)
        template_reader = template_path if template_path else None
        template_aspect = None
        if template_reader:
            with Image.open(template_path) as template_image:
                template_width, template_height = template_image.size
            template_aspect = template_width / template_height
        orientation = str(orientation or "auto").lower()
        if orientation == "portrait":
            if page_w > page_h:
                page_w, page_h = page_h, page_w
            template_aspect = None
        elif orientation == "landscape":
            if page_w < page_h:
                page_w, page_h = page_h, page_w
        elif template_reader and template_aspect and template_aspect > 1 and page_w < page_h:
            page_w, page_h = page_h, page_w
        margin_pt = max(0.0, min(25.0, float(margin_mm))) * 72.0 / 25.4
        gap_pt = max(0.0, min(15.0, float(gap_mm))) * 72.0 / 25.4
        grid = compute_auto_grid(
            page_w, page_h, per_page, margin=margin_pt, gap=gap_pt,
            preferred_aspect=template_aspect
        )
        font_name = _load_bangla_font()
        # Resolve the selected PDF font once per export. Previously every text box
        # opened SQLite to read this setting, causing thousands of DB connections
        # during large exports.
        selected_font_path = _load_bangla_font_path()

        photo_path = str(cand["photo_path"] or "").strip()
        symbol_path = str(cand["symbol_path"] or "").strip()
        if photo_path and not os.path.isfile(photo_path):
            raise FileNotFoundError(f"প্রার্থীর ছবির ফাইল পাওয়া যায়নি: {photo_path}")
        if symbol_path and not os.path.isfile(symbol_path):
            raise FileNotFoundError(f"প্রতীকের ছবির ফাইল পাওয়া যায়নি: {symbol_path}")
        photo_reader = photo_path if photo_path else None
        symbol_reader = symbol_path if symbol_path else None

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        # Write to a temporary file first so an interrupted job cannot leave a
        # seemingly-complete PDF at the final destination.
        fd, temp_path = tempfile.mkstemp(prefix=".voterslip-", suffix=".tmp.pdf", dir=os.path.dirname(os.path.abspath(output_path)))
        os.close(fd)
        asset_temp_dir = None
        # Initialize every resource referenced by finally BEFORE entering try.
        # If Canvas construction or metadata rendering fails, cleanup must never
        # mask the original exception with UnboundLocalError.
        cached_page_no = None
        cached_page_image = None
        cached_page_pix = None
        try:
            c = canvas.Canvas(temp_path, pagesize=(page_w, page_h), pageCompression=1, invariant=1)
            asset_temp_dir = tempfile.TemporaryDirectory(prefix=".voterslip-assets-", dir=os.path.dirname(os.path.abspath(output_path)))
            c.setTitle(f"VoterSlips - {cand['name']}")
    
            # None means use the saved list value; an explicit string (including
            # an empty string) is the current UI override and must win.
            ward_text = bengali_digits(_normalize_pdf_text(imp["ward"] if ward_override is None else ward_override))
            area_text = _normalize_pdf_text(imp["voter_area"] if voter_area_override is None else voter_area_override)
            center_text = _normalize_pdf_text((imp["polling_center"] or "") if polling_center is None else polling_center)
            election_date_text = _format_bangla_date(
                cand["election_date"] if "election_date" in cand.keys() else ""
            )
            metadata_asset_paths = {}
            metadata_asset_heights = {}
            metadata_layout = template_layout
            if template_reader:
                metadata_values = (
                    ("center", f"ভোট কেন্দ্র: {center_text}".strip()),
                    ("area", f"ভোটার এলাকা: {area_text}".strip()),
                    ("date", f"ভোট গ্রহণের তারিখ: {election_date_text}".strip()),
                    ("ward", f"ওয়ার্ড নং: {ward_text}".strip()),
                )
                required_heights = {}
                for key, value in metadata_values:
                    pct = template_layout[key]
                    box_width = grid.cell_w * pct["w"] / 100
                    box_height = grid.cell_h * pct["h"] / 100
                    px_width = max(1, int(round(box_width * 4)))
                    px_height = max(1, int(round(box_height * 4)))
                    reader = _bengali_image_reader(
                        value, METADATA_FONT_SIZE_PT, px_width, px_height,
                        "left", True, selected_font_path
                    )
                    asset_path = os.path.join(asset_temp_dir.name, f"metadata-{key}.png")
                    reader._image.save(asset_path, format="PNG", optimize=False)
                    metadata_asset_paths[key] = asset_path
                    asset_width_px, asset_height_px = reader.getSize()
                    # The raster is exactly the assigned box size; use the full
                    # fixed box and let its internal padding preserve glyph edges.
                    metadata_asset_heights[key] = box_height
                    required_heights[key] = box_height
                metadata_layout = _fit_metadata_layout(
                    template_layout, required_heights, grid.cell_h
                )
            quality_dpi = int(quality_dpi)
            if quality_dpi not in {75, 100, 150, 200, 300}:
                raise ValueError("PDF মান 75, 100, 150, 200 অথবা 300 DPI হতে হবে")
            for idx, row in enumerate(crops_cursor):
                voter_serial = str(row["original_serial"] or "") if metadata_mode else ""
                if metadata_mode:
                    geometry = json.loads(row["crop_geometry"] or "{}")
                    page_no = int(row["page_num"]) - 1
                    if page_no < 0 or page_no >= len(source_doc):
                        raise ValueError(f"মূল PDF পৃষ্ঠা পাওয়া যায়নি: {row['page_num']}")
                    source_page = source_doc[page_no]
                    page_rect = source_page.rect
                    # Render each source page once, then crop all voters on that page
                    # from the in-memory raster. This avoids 1,860 separate MuPDF
                    # renders and JPEG encodes for a typical 1,860-voter PDF.
                    if cached_page_no != page_no:
                        if cached_page_image is not None:
                            cached_page_image.close()
                        # Keep the MuPDF pixmap alive and expose its RGB buffer to
                        # Pillow without copying the full source page into Python
                        # memory. This is a meaningful win on multi-hundred-page
                        # voter lists and keeps peak RAM bounded to one source page.
                        cached_page_pix = source_page.get_pixmap(
                            matrix=_page_render_matrix(page_rect, quality_dpi),
                            colorspace=fitz.csRGB, alpha=False, annots=False
                        )
                        cached_page_image = Image.frombuffer(
                            "RGB", (cached_page_pix.width, cached_page_pix.height),
                            cached_page_pix.samples_mv, "raw", "RGB", 0, 1
                        )
                        cached_page_no = page_no
                    page_image = cached_page_image
                    px0 = max(0, int(round(page_image.width * float(geometry.get("x", 0)))))
                    py0 = max(0, int(round(page_image.height * float(geometry.get("y", 0)))))
                    px1 = min(page_image.width, int(round(page_image.width * (float(geometry.get("x", 0)) + float(geometry.get("w", 1))))))
                    py1 = min(page_image.height, int(round(page_image.height * (float(geometry.get("y", 0)) + float(geometry.get("h", 1))))))
                    # Tighten to the real PDF text so every slip prints at a similar size.
                    rect = source_page.rect
                    sx, sy = page_image.width / rect.width, page_image.height / rect.height
                    inside = [wd for wd in source_page.get_text("words")
                              if wd[3] - wd[1] < 25  # skip the giant watermark
                              and px0 <= (wd[0] + wd[2]) / 2 * sx < px1 and py0 <= (wd[1] + wd[3]) / 2 * sy < py1]
                    if px1 <= px0 or py1 <= py0:
                        raise ValueError(f"ভোটার {idx + 1}-এর ক্রপ সীমানা ভুল")
                    voter_image = page_image.crop((px0, py0, px1, py1))
                    if len(inside) >= 6 and not source_page.rotation:
                        voter_image = _wrap_voter_image(page_image, inside, sx, sy)
                    # Unique temporary JPEG path avoids ReportLab re-hashing every
                    # cropped image's complete RGB buffer before placing it.
                    voter_asset_path = os.path.join(asset_temp_dir.name, f"voter-{idx:08d}.jpg")
                    voter_image.save(voter_asset_path, format="JPEG", quality=94, optimize=False, subsampling=0)
                    voter_reader = voter_asset_path
                else:
                    voter_reader = row["image_path"]
                slot = idx % per_page
                if idx > 0 and slot == 0:
                    c.showPage()
    
                col = slot % grid.cols
                r = slot // grid.cols
                x = grid.margin_x + col * (grid.cell_w + grid.gap_x)
                y = page_h - grid.margin_y - (r + 1) * grid.cell_h - r * grid.gap_y
                w = grid.cell_w
                h = grid.cell_h
    
                if template_reader:
                    # Keep the candidate design's proportions (photo must not stretch).
                    from reportlab.lib.utils import ImageReader
                    tw, th = ImageReader(template_reader).getSize()
                    scale = min(w / tw, h / th)
                    x, y = x + (w - tw * scale) / 2, y + (h - th * scale) / 2
                    w, h = tw * scale, th * scale
                    c.drawImage(template_reader, x, y, width=w, height=h, mask='auto')
                    boxes = {}
                    for key, pct in metadata_layout.items():
                        boxes[key] = (
                            x + w * pct["x"] / 100,
                            y + h * (100 - pct["y"] - pct["h"]) / 100,
                            w * pct["w"] / 100,
                            h * pct["h"] / 100,
                        )
                    voter_x, voter_y, voter_w, voter_h = boxes["voter"]
                    c.drawImage(voter_reader, voter_x, voter_y, width=voter_w, height=voter_h,
                                preserveAspectRatio=True, anchor='w', mask='auto')
                    if metadata_mode:
                        voter_image.close()
                    c.setFillColorRGB(0, 0, 0)
                    for key in ("center", "area", "date", "ward"):
                        text_x, text_y, text_w, text_h = boxes[key]
                        # Render into the full assigned rectangle. Text itself is
                        # padded/wrapped inside the raster; never crop its top/bottom
                        # by vertically centering a measured line-height.
                        natural_h = text_h
                        draw_y = text_y
                        c.saveState()
                        try:
                            clip = c.beginPath()
                            clip.rect(text_x, text_y, text_w, text_h)
                            c.clipPath(clip, stroke=0, fill=0)
                            c.drawImage(metadata_asset_paths[key], text_x, draw_y,
                                        width=text_w, height=natural_h, mask="auto")
                        finally:
                            c.restoreState()
                    _draw_hidden_unicode_text(c, x + 2, y + 2, font_name, (
                        voter_serial, cand["name"], cand["position"], cand["symbol_name"],
                        f"ভোট কেন্দ্র: {center_text}",
                        f"ভোটার এলাকা: {area_text}",
                        f"ভোট গ্রহণের তারিখ: {election_date_text}" if election_date_text else "",
                        f"ওয়ার্ড নং: {ward_text}",
                    ))
                    continue

                c.setLineWidth(0.75)
                c.setStrokeColorRGB(0.18, 0.2, 0.24)
                c.rect(x, y, w, h)
    
                header_h = h * 0.34
                header_y = y + h - header_h
                c.setFillColorRGB(0.95, 0.96, 0.98)
                c.rect(x, header_y, w, header_h, fill=1, stroke=0)
    
                if photo_reader:
                    pw = w * 0.22
                    ph = header_h * 0.88
                    c.drawImage(photo_reader, x + 4, header_y + (header_h - ph) / 2, width=pw, height=ph, preserveAspectRatio=True, mask='auto')
    
                left_col_w = w * 0.24
                if symbol_reader:
                    sw = left_col_w * 0.85
                    sh = (h - header_h) * 0.72
                    c.drawImage(symbol_reader, x + 4, y + 6, width=sw, height=sh, preserveAspectRatio=True, mask='auto')
    
                tx = x + w * 0.26
                c.setFillColorRGB(0.05, 0.05, 0.05)
                c.setFont(font_name, max(6, min(11, h * 0.06)))
                if election_date_text:
                    _draw_text(c, tx, header_y + header_h * 0.76, election_date_text, selected_font_path)
                c.setFont(font_name, max(7, min(14, h * 0.085)))
                _draw_text(c, tx, header_y + header_h * 0.44, cand["name"], selected_font_path)
                c.setFont(font_name, max(6, min(10, h * 0.055)))
                sub = f"{cand['position']}  |  {cand['symbol_name']}".strip(" |")
                _draw_text(c, tx, header_y + header_h * 0.16, sub, selected_font_path)
    
                strip_h = max(36.0, min(h * 0.25, 72.0))
                strip_y = header_y - strip_h
                c.setLineWidth(0.4)
                c.line(x + left_col_w, strip_y, x + w, strip_y)
                c.setFillColorRGB(0.1, 0.1, 0.1)
                metadata = (
                    f"ভোট কেন্দ্র: {center_text}",
                    f"ভোটার এলাকা: {area_text}",
                    f"ওয়ার্ড নং: {ward_text}",
                    f"ভোট গ্রহণের তারিখ: {election_date_text}",
                )
                metadata_line_h = strip_h / len(metadata)
                metadata_font = max(5.5, min(9.5, h * 0.048))
                for line_no, value in enumerate(metadata):
                    _draw_fitted_text(
                        c, x + left_col_w + 4,
                        strip_y + strip_h - (line_no + 1) * metadata_line_h,
                        w - left_col_w - 8, metadata_line_h,
                        value, max_font=metadata_font, align="left",
                        wrap=(line_no == 0), font_path=selected_font_path,
                    )
    
                crop_x = x + left_col_w + 3
                crop_y = y + 4
                crop_w = w - left_col_w - 6
                crop_h = strip_y - y - 6
                c.drawImage(voter_reader, crop_x, crop_y, width=crop_w, height=crop_h, preserveAspectRatio=True, anchor='c')
    
                c.setLineWidth(0.4)
                c.line(x + left_col_w, y, x + left_col_w, header_y)
                _draw_hidden_unicode_text(c, x + 2, y + 2, font_name, (
                    voter_serial, cand["name"], cand["position"], cand["symbol_name"],
                    f"ভোট কেন্দ্র: {center_text}",
                    f"ভোটার এলাকা: {area_text}",
                    f"ভোট গ্রহণের তারিখ: {election_date_text}" if election_date_text else "",
                    f"ওয়ার্ড নং: {ward_text}",
                ))
    
            c.save()
            os.replace(temp_path, output_path)
        except Exception:
            try:
                os.remove(temp_path)
            except OSError:
                pass
            raise
        finally:
            # Cleanup is best-effort and must never replace the actual PDF error.
            # Close the Pillow view before releasing the MuPDF pixmap buffer.
            if asset_temp_dir is not None:
                try:
                    asset_temp_dir.cleanup()
                except Exception:
                    pass
            if cached_page_image is not None:
                try:
                    cached_page_image.close()
                except Exception:
                    pass
                cached_page_image = None
            cached_page_pix = None
            if source_doc is not None:
                try:
                    source_doc.close()
                except Exception:
                    pass
        elapsed = round(time.perf_counter() - t0, 2)
        return {
            "output_path": output_path,
            "total_slips": total_crops,
            "total_pages": (total_crops + per_page - 1) // per_page,
            "per_page": per_page,
            "elapsed_sec": elapsed
        }

def generate_batch_pdfs(
    import_ids: list,
    candidate_id: int,
    output_dir: str,
    per_page: int = 4,
    page_size_name: str = "A4",
    polling_center_override: str | None = None,
    voter_area_override: str | None = None,
    ward_override: str | None = None,
    margin_mm: float = 5.0,
    gap_mm: float = 2.0,
    orientation: str = "auto",
    quality_dpi: int = 150,
    print_mode: str = "normal",
):
    t0 = time.perf_counter()
    per_page = int(per_page)
    if per_page not in {1, 2, 4, 6, 8, 10}:
        raise ValueError("প্রতি পৃষ্ঠায় স্লিপ ১, ২, ৪, ৬, ৮ অথবা ১০ হতে হবে")
    print_mode = str(print_mode or "normal").strip().lower().replace("-", "_")
    if print_mode not in {"normal", "cut_stack"}:
        raise ValueError("Print mode Normal অথবা Cut & Stack হতে হবে")
    import_ids = list(dict.fromkeys(int(value) for value in import_ids))
    results = []
    jobs = []
    failed = []
    if not import_ids:
        raise ValueError("ব্যাচ এক্সপোর্টের জন্য অন্তত একটি তালিকা নির্বাচন করুন")
    os.makedirs(output_dir, exist_ok=True)
    with get_conn() as conn:
        cand = conn.execute("SELECT name FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        cand_slug = _safe_filename(cand["name"] if cand else "Candidate")
        for imp_id in import_ids:
            imp = conn.execute("SELECT * FROM imports WHERE id = ?", (int(imp_id),)).fetchone()
            if not imp:
                failed.append({"import_id": imp_id, "error": "ইম্পোর্ট রেকর্ড পাওয়া যায়নি"})
                continue
            gender_bn = "Male" if imp["gender"] == "male" else "Female"
            center_part = f"_{_safe_filename(imp['polling_center'])}" if imp["polling_center"] else ""
            mode_label = "CutStack" if print_mode == "cut_stack" else "Normal"
            fname = f"{cand_slug}_{_safe_filename(imp['district'])}_{_safe_filename(imp['upazila'])}_{_safe_filename(imp['union_name'])}_W{_safe_filename(imp['ward'])}{center_part}_{_safe_filename(imp['voter_area'])}_{gender_bn}_I{imp_id}_{per_page}up_{mode_label}.pdf"
            out_path = os.path.join(output_dir, fname)
            effective_center = (imp["polling_center"] or "") if polling_center_override is None else polling_center_override
            jobs.append((int(imp_id), out_path, effective_center))

    for imp_id, out_path, center_val in jobs:
        try:
            res = generate_slips_pdf(
                import_id=imp_id,
                candidate_id=candidate_id,
                output_path=out_path,
                per_page=per_page,
                page_size_name=page_size_name,
                polling_center=center_val,
                voter_area_override=voter_area_override,
                ward_override=ward_override,
                margin_mm=margin_mm,
                gap_mm=gap_mm,
                orientation=orientation,
                quality_dpi=quality_dpi,
                print_mode=print_mode,
            )
            results.append(res)
            try:
                with get_conn() as history_conn:
                    history_conn.execute(
                        "INSERT INTO export_jobs(candidate_id,candidate_name,template_name,output_path,total_slips,total_pages,print_mode) VALUES(?,?,?,?,?,?,?)",
                        (int(candidate_id), str(cand["name"] if cand else ""), "Batch voter slip PDF",
                         out_path, int(res.get("total_slips", 0)), int(res.get("total_pages", 0)), print_mode)
                    )
            except Exception:
                pass
        except Exception as exc:
            failed.append({"import_id": imp_id, "error": str(exc)})

    return {
        "files_generated": len(results),
        "total_slips": sum(r["total_slips"] for r in results),
        "output_dir": output_dir,
        "failed": failed,
        "elapsed_sec": round(time.perf_counter() - t0, 2)
    }


def _wrap_voter_image(page_image, words, sx, sy, max_pt=250.0):
    """Rebuild a voter block from the PDF's own pixels, moving overflow words to a new line."""
    lines = []
    for wd in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
        mid = (wd[1] + wd[3]) / 2
        if not lines or mid - lines[-1][0] > 4:
            lines.append((mid, []))
        lines[-1][1].append(wd)
    # Light watermark becomes white; text stays.
    page_image = page_image.convert("L").point(lambda v: 255 if v > 170 else v)
    mids = [m for m, _ in lines]
    pitch = min((b - a for a, b in zip(mids, mids[1:])), default=12.0)

    def cut(y_pt, x0, x1):
        """Row with the least ink near y_pt, so no letter or mark is sliced."""
        lo, hi = int((y_pt - pitch * 0.2) * sy), int((y_pt + pitch * 0.2) * sy) + 1
        ink = lambda y: sum(page_image.crop((x0, y, x1, y + 1)).histogram()[:128])
        return min(range(lo, hi), key=lambda y: (ink(y), abs(y - y_pt * sy)))

    parts = []
    for _mid, line in lines:
        line.sort(key=lambda w: w[0])
        x0, x1 = int((line[0][0] - 1) * sx), int((line[-1][2] + 1) * sx) + 1
        top, bottom = cut(_mid - pitch / 2, x0, x1), cut(_mid + pitch / 2, x0, x1)
        chunk = [line[0]]
        for wd in line[1:] + [None]:
            if wd is None or wd[2] - chunk[0][0] > max_pt:
                parts.append(page_image.crop((int((chunk[0][0] - 1) * sx), top,
                                              int((chunk[-1][2] + 1) * sx) + 1, bottom)))
                chunk = []
            if wd is not None:
                chunk.append(wd)
    width = max(max(p.width for p in parts), int(max_pt * sx))
    out = Image.new("RGB", (width, sum(p.height for p in parts)), "white")
    y = 0
    for part in parts:
        out.paste(part, (0, y))
        y += part.height
    return out
