"""Memory-bounded PDF importer for VoterSlip Pro."""
from __future__ import annotations

import os
import re
import shutil
import time
import base64
import json
import tempfile
from io import BytesIO
from pathlib import Path

import fitz
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageDraw

from .db import APP_DIR, CROPS_DIR, compute_file_hash, get_conn, get_setting
from .digits import bengali_digits

INSERT_BATCH_SIZE = 500


def _save_borderless_voter_crop(
    pix, image_path: Path, auto_trim: bool = True,
    remove_edge_rules: bool = False, clarity: bool = True,
) -> None:
    """Save a clean, border-free voter crop without cutting printed glyphs.

    Text-layer crops are rendered from the PDF at preview resolution. We trim only
    near-white paper, preserve a small white safety margin, suppress long
    straight cell rules at the outer edge, and apply restrained sharpening.
    The original source PDF is never modified.
    """
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if remove_edge_rules and image.width > 20 and image.height > 20:
        gray = ImageOps.grayscale(image)
        px = gray.load()
        draw = ImageDraw.Draw(image)
        band_y = max(14, int(image.height * 0.08))
        band_x = max(14, int(image.width * 0.04))
        # Remove only near-edge rules that span almost the full crop width/height.
        for y in range(min(band_y, image.height)):
            if sum(gray.crop((0, y, image.width, y + 1)).histogram()[:225]) / image.width > 0.72:
                draw.line((0, y, image.width - 1, y), fill=(255, 255, 255), width=3)
        for y in range(max(0, image.height - band_y), image.height):
            if sum(gray.crop((0, y, image.width, y + 1)).histogram()[:225]) / image.width > 0.72:
                draw.line((0, y, image.width - 1, y), fill=(255, 255, 255), width=3)
        for x in range(min(band_x, image.width)):
            if sum(gray.crop((x, 0, x + 1, image.height)).histogram()[:225]) / image.height > 0.72:
                draw.line((x, 0, x, image.height - 1), fill=(255, 255, 255), width=3)
        for x in range(max(0, image.width - band_x), image.width):
            if sum(gray.crop((x, 0, x + 1, image.height)).histogram()[:225]) / image.height > 0.72:
                draw.line((x, 0, x, image.height - 1), fill=(255, 255, 255), width=3)

    gray = ImageOps.grayscale(image)
    mask = gray.point(lambda value: 255 if value < 244 else 0)
    if image.width > 12 and image.height > 12:
        # Ignore the outer raster edge where the original table rule may sit.
        mask.paste(0, (0, 0, image.width, 3))
        mask.paste(0, (0, image.height - 3, image.width, image.height))
        mask.paste(0, (0, 0, 3, image.height))
        mask.paste(0, (image.width - 3, 0, image.width, image.height))
    bbox = mask.getbbox()
    if auto_trim and bbox:
        left, top, right, bottom = bbox
        # A small safety inset preserves Bengali marks without touching neighbors.
        pad = 5  # small white safety margin; preserves glyphs without touching neighbours
        image = image.crop((max(0, left-pad), max(0, top-pad),
                            min(image.width, right+pad), min(image.height, bottom+pad)))
    if clarity:
        image = ImageOps.autocontrast(image, cutoff=0.25)
        image = ImageEnhance.Contrast(image).enhance(1.08)
        image = image.filter(ImageFilter.UnsharpMask(radius=1.2, percent=115, threshold=3))
    image_path.parent.mkdir(parents=True, exist_ok=True)
    if image_path.suffix.lower() == ".png":
        image.save(str(image_path), format="PNG", optimize=True, dpi=(300, 300))
    else:
        image.save(str(image_path), format="JPEG", quality=98, subsampling=0, optimize=True, dpi=(300, 300))



def _ink_bounds_on_page(page_image: Image.Image, clip: fitz.Rect, scale_x: float,
                        scale_y: float) -> fitz.Rect:
    """Tighten a text-block rectangle to printed glyphs, excluding cell rules."""
    px0 = max(0, int(round(clip.x0 * scale_x)))
    py0 = max(0, int(round(clip.y0 * scale_y)))
    px1 = min(page_image.width, int(round(clip.x1 * scale_x)))
    py1 = min(page_image.height, int(round(clip.y1 * scale_y)))
    if px1 <= px0 or py1 <= py0:
        return clip
    crop = page_image.crop((px0, py0, px1, py1))
    if crop.width < 8 or crop.height < 8:
        crop.close()
        return clip
    gray = ImageOps.grayscale(crop)
    px = gray.load()
    draw = ImageDraw.Draw(crop)
    band_y = max(5, int(crop.height * 0.08))
    band_x = max(5, int(crop.width * 0.04))
    # Suppress only long straight rules touching the crop's outer bands.
    for yy in list(range(min(band_y, crop.height))) + list(range(max(0, crop.height-band_y), crop.height)):
        if sum(gray.crop((0, yy, crop.width, yy + 1)).histogram()[:225]) / crop.width > 0.72:
            draw.line((0, yy, crop.width - 1, yy), fill=(255, 255, 255), width=3)
    for xx in list(range(min(band_x, crop.width))) + list(range(max(0, crop.width-band_x), crop.width)):
        if sum(gray.crop((xx, 0, xx + 1, crop.height)).histogram()[:225]) / crop.height > 0.72:
            draw.line((xx, 0, xx, crop.height - 1), fill=(255, 255, 255), width=3)
    mask = ImageOps.grayscale(crop).point(lambda value: 255 if value < 244 else 0)
    edge = 3
    mask.paste(0, (0, 0, crop.width, edge))
    mask.paste(0, (0, crop.height-edge, crop.width, crop.height))
    mask.paste(0, (0, 0, edge, crop.height))
    mask.paste(0, (crop.width-edge, 0, crop.width, crop.height))
    bbox = mask.getbbox()
    crop.close()
    if not bbox:
        return clip
    # Retain a small safety margin so Bengali vowel marks/diacritics are never cut.
    pad = 1  # do not re-introduce a cell rule erased at the crop edge
    left = max(0, px0 + bbox[0] - pad)
    top = max(0, py0 + bbox[1] - pad)
    right = min(page_image.width, px0 + bbox[2] + pad)
    bottom = min(page_image.height, py0 + bbox[3] + pad)
    return fitz.Rect(left / scale_x, top / scale_y, right / scale_x, bottom / scale_y)

def _serial_sort_value(serial: str) -> int | None:
    """Convert Bengali/ASCII serial digits to an integer for stable voter ordering."""
    digits = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
    normalized = str(serial or "").translate(digits)
    normalized = re.sub(r"[^0-9]", "", normalized)
    return int(normalized) if normalized else None


def _has_first_serial(text: str) -> bool:
    """Detect a page beginning at serial 1 regardless of zero-padding or digit script."""
    for match in _SERIAL_NAME_ANCHOR.finditer(str(text or "")):
        if _serial_sort_value(match.group(1)) == 1:
            return True
    return False


_SERIAL_NAME_ANCHOR = re.compile(
    r"(?m)^\s*([০-৯0-9]{1,8})\s*(?:[.,،।:：])?\s*নাম\s*[:：ঃ]"
)


def _text_voter_blocks(page, textpage=None):
    """Return complete text-layer voter blocks as (rect, serial).

    Text-layer PDFs expose each voter record as a separate text block. Using
    that block's ink bounds avoids fixed grid guesses, cell borders, adjacent
    voters and page decorations. Scanned/image-only PDFs use the legacy grid
    fallback instead.
    """
    found = []
    for block in page.get_text("blocks", textpage=textpage):
        if len(block) < 5:
            continue
        x0, y0, x1, y1, raw_text = block[:5]
        value = str(raw_text or "").replace("\x00", "")
        anchor = _SERIAL_NAME_ANCHOR.search(value)
        if not anchor:
            continue
        # Reject cancelled/partial entries. A real voter block must contain
        # a voter-number-like ID and an address field, not just a serial/name.
        voter_id = re.search(r"(?:[০-৯0-9]{10,13}|[০-৯0-9]{17})(?![০-৯0-9])", value)
        # Legacy voter numbers may be 10, 12, 13 or 17 digits. The 10-13
        # range includes 12-digit IDs; 17-digit IDs are accepted explicitly.
        if not voter_id or len(value.splitlines()) < 5 or x1 <= x0 or y1 <= y0:
            continue
        rect = fitz.Rect(x0, y0, x1, y1)
        if rect.is_empty or rect.is_infinite:
            continue
        found.append((rect, anchor.group(1)))
    found.sort(key=lambda item: (_serial_sort_value(item[1]) or 10**12, round(item[0].y0, 1), item[0].x0))
    return found


def _ocr_voter_cell_specs(page, textpage):
    """Find 3-column scanned voter cells from OCR serial anchors.

    OCR is only a locator. The crop preserves the full source cell, including
    lines that Tesseract may not recognize correctly in Bengali scans.
    """
    rect = page.rect
    anchors = []
    for block in page.get_text("blocks", textpage=textpage):
        if len(block) < 5:
            continue
        x0, y0, x1, y1, raw = block[:5]
        match = _SERIAL_NAME_ANCHOR.search(str(raw or ""))
        if match and x1 > x0 and y1 > y0:
            anchors.append((float(x0), float(y0), match.group(1)))
    if not anchors:
        return []

    # These voter lists use three equal printable columns. Keep all three
    # columns even if OCR only recognizes an anchor in one of them.
    columns = 3
    content_left, content_right = rect.width * 0.025, rect.width * 0.975
    col_width = (content_right - content_left) / columns
    tolerance = rect.height * 0.018
    row_centers = []
    for value in sorted(item[1] for item in anchors):
        if not row_centers or abs(value - row_centers[-1]) > tolerance:
            row_centers.append(value)
        else:
            row_centers[-1] = (row_centers[-1] + value) / 2
    gaps = [b-a for a,b in zip(row_centers,row_centers[1:]) if b>a]
    row_height = sorted(gaps)[len(gaps)//2] if gaps else rect.height * 0.136
    row_height = max(rect.height * 0.075, min(rect.height * 0.19, row_height))
    specs = []
    for x, y, serial in anchors:
        relative_x = max(0.0, min(rect.width - 0.001, x - rect.x0))
        col = min(2, int(relative_x / (rect.width / 3)))
        row_y = min(row_centers, key=lambda value: abs(value-y))
        next_rows = [value for value in row_centers if value > row_y + tolerance]
        bottom = min(next_rows[0] - rect.height*0.006, row_y + row_height*0.96) if next_rows else row_y + row_height*0.96
        top = max(rect.y0, row_y - rect.height*0.012)
        x0 = content_left + col*col_width + col_width*0.012
        x1 = content_left + (col+1)*col_width - col_width*0.012
        clip = fitz.Rect(x0, top, x1, min(rect.y1, max(top+8, bottom)))
        if not clip.is_empty and not clip.is_infinite:
            specs.append((clip, serial, False))
    return specs


def _ocr_voter_grid_specs(page, textpage, first_record_page: bool):
    """Build all expected scanned voter cells and attach OCR serials where found.

    This intentionally keeps unrecognized cells as unverified crops instead of
    silently dropping a voter when OCR misses one serial or a Bengali glyph.
    The source-list format is 3 columns, 15 records on the first voter page,
    and 18 records on subsequent pages.
    """
    rect = page.rect
    anchors = []
    for block in page.get_text("blocks", textpage=textpage):
        if len(block) < 5:
            continue
        x0, y0, x1, y1, raw = block[:5]
        match = _SERIAL_NAME_ANCHOR.search(str(raw or ""))
        if match and x1 > x0 and y1 > y0:
            anchors.append((float(x0), float(y0), match.group(1)))
    if not anchors:
        return []
    columns = 3
    rows = 5 if first_record_page else 6
    page_top = 0.19 if first_record_page else 0.04
    cell_h = rect.height * 0.136
    content_left, content_right = rect.width * 0.03, rect.width * 0.97
    cell_w = (content_right - content_left) / columns
    serial_by_cell = {}
    for x, y, serial in anchors:
        col = min(columns-1, max(0, int(max(0, x-rect.x0) / (rect.width / columns))))
        row = min(rows-1, max(0, int(max(0, y-rect.y0-rect.height*page_top) / cell_h)))
        serial_by_cell[(row,col)] = serial
    specs = []
    for row in range(rows):
        for col in range(columns):
            x0 = content_left + col*cell_w + cell_w*0.018
            x1 = content_left + (col+1)*cell_w - cell_w*0.018
            y0 = rect.height*page_top + row*cell_h + rect.height*0.006
            y1 = min(rect.y1, rect.height*page_top + (row+1)*cell_h - rect.height*0.006)
            clip = fitz.Rect(x0,y0,x1,y1)
            specs.append((clip, serial_by_cell.get((row,col), ""), False))
    return specs


def _clean(value: str, field: str, required: bool = True) -> str:
    value = str(value or "").strip()
    if required and not value:
        raise ValueError(f"{field} ফাঁকা রাখা যাবে না")
    return value


def preview_voter_pdf(
    file_path: str,
    skip_first_page: bool = True,
    dpi: int = 100,
    cols: int = 0,
    rows: int = 0,
    margin_top_pct: float = 0.08,
    margin_bottom_pct: float = 0.06,
    margin_left_pct: float = 0.03,
    margin_right_pct: float = 0.03,
):
    """Render the first usable PDF page and expose the detected voter grid."""
    source = Path(file_path).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".pdf":
        raise FileNotFoundError(f"সঠিক PDF ফাইল পাওয়া যায়নি: {file_path}")
    doc = fitz.open(str(source))
    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise ValueError("পাসওয়ার্ড-সুরক্ষিত PDF প্রিভিউ করা যাচ্ছে না")
        start_page = 1 if skip_first_page and len(doc) > 1 else 0
        if start_page >= len(doc):
            start_page = 0
        # Skip blank separator pages and land on the first actual voter page.
        voter_page = None
        for candidate_no in range(start_page, len(doc)):
            candidate = doc[candidate_no]
            if _text_voter_blocks(candidate):
                voter_page = candidate_no
                break
            if candidate.rect.width > candidate.rect.height:
                try:
                    ocr_page_text = candidate.get_textpage_ocr(language=str(get_setting("ocr_languages", "ben+eng") or "ben+eng"), dpi=150, full=True)
                    if _ocr_voter_cell_specs(candidate, ocr_page_text):
                        voter_page = candidate_no
                        break
                except Exception:
                    pass
        if voter_page is not None:
            start_page = voter_page
        page = doc[start_page]
        rect = page.rect
        zoom = max(72, min(150, int(dpi))) / 72.0
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False, annots=False)
        preview = BytesIO()
        Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(
            preview, format="JPEG", quality=82, optimize=True
        )

        manual_grid = int(cols or 0) > 0 and int(rows or 0) > 0
        if manual_grid:
            page_cols, page_rows = int(cols), int(rows)
            top_pct = float(margin_top_pct)
            y1_pct = 1.0 - float(margin_bottom_pct)
        elif rect.width > rect.height:
            page_cols = 3
            page_text = page.get_text("text") or ""
            first_record_page = _has_first_serial(page_text)
            page_rows = 5 if first_record_page else 6
            top_pct = 0.19 if first_record_page else 0.04
            y1_pct = 0.86
        else:
            page_cols, page_rows = 3, 5
            top_pct = float(margin_top_pct)
            y1_pct = 1.0 - float(margin_bottom_pct)

        x0_pct = float(margin_left_pct)
        x1_pct = 1.0 - float(margin_right_pct)
        cell_w_pct = (x1_pct - x0_pct) / page_cols
        cell_h_pct = (y1_pct - top_pct) / page_rows
        cells = []
        for row in range(page_rows):
            for col in range(page_cols):
                cells.append({
                    "x": round((x0_pct + col * cell_w_pct) * 100, 3),
                    "y": round((top_pct + row * cell_h_pct) * 100, 3),
                    "w": round(cell_w_pct * 100, 3),
                    "h": round(cell_h_pct * 100, 3),
                })
        return {
            "page": start_page + 1,
            "total_pages": len(doc),
            "width": pix.width,
            "height": pix.height,
            "data_url": "data:image/jpeg;base64," + base64.b64encode(preview.getvalue()).decode("ascii"),
            "cells": cells,
        }
    finally:
        doc.close()


def preview_crop_samples(file_path: str, skip_first_page: bool = True, sample_count: int = 1):
    """Return only a few representative, high-resolution voter crop previews."""
    source = Path(file_path).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".pdf":
        raise FileNotFoundError(f"সঠিক PDF ফাইল পাওয়া যায়নি: {file_path}")
    count = max(1, min(6, int(sample_count or 3)))
    results = []
    with fitz.open(str(source)) as doc:
        start_page = 1 if skip_first_page and len(doc) > 1 else 0
        for page_no in range(start_page, len(doc)):
            page = doc[page_no]
            blocks = _text_voter_blocks(page)
            crop_items = []
            if blocks:
                crop_items = [(rect, serial, True) for rect, serial in blocks]
            elif page.rect.width > page.rect.height:
                try:
                    ocr_page_text = page.get_textpage_ocr(language=str(get_setting("ocr_languages", "ben+eng") or "ben+eng"), dpi=180, full=True)
                    ocr_text = page.get_text("text", textpage=ocr_page_text) or ""
                    grid_specs = _ocr_voter_grid_specs(page, ocr_page_text, _has_first_serial(ocr_text))
                    crop_items = [(clip, serial, False) for clip, serial, _ in grid_specs if serial]
                except Exception:
                    crop_items = []
            for rect, serial, exact_text in crop_items:
                pad = 2.0 if exact_text else 0.0
                clip = fitz.Rect(max(page.rect.x0, rect.x0-pad), max(page.rect.y0, rect.y0-pad),
                                 min(page.rect.x1, rect.x1+pad), min(page.rect.y1, rect.y1+pad))
                pix = page.get_pixmap(matrix=fitz.Matrix(200/72, 200/72), clip=clip,
                                      alpha=False, annots=False)
                with tempfile.TemporaryDirectory(prefix="voterslip-preview-") as temp_dir:
                    sample_path = Path(temp_dir) / "sample.png"
                    _save_borderless_voter_crop(pix, sample_path, auto_trim=True,
                                                remove_edge_rules=True, clarity=True)
                    sample_bytes = sample_path.read_bytes()
                results.append({"serial": serial, "page": page_no+1,
                                "data_url": "data:image/png;base64," + base64.b64encode(sample_bytes).decode("ascii")})
                if len(results) >= count:
                    return {"samples": results, "sample_count": len(results), "total_limit": count}
    return {"samples": results, "sample_count": len(results), "total_limit": count}



def preview_voter_crop(source_path: str, page_num: int, geometry: dict, dpi: int = 180) -> str:
    """Render one stored voter record as a borderless PNG preview."""
    source = Path(source_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError("মূল ভোটার PDF পাওয়া যায়নি")
    with fitz.open(str(source)) as doc:
        index = int(page_num) - 1
        if index < 0 or index >= len(doc):
            raise ValueError("ভোটারের PDF পৃষ্ঠা পাওয়া যায়নি")
        page = doc[index]
        scale = max(96, min(300, int(dpi))) / 72.0
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False, annots=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        x0 = max(0, int(round(image.width * float(geometry.get("x", 0)))))
        y0 = max(0, int(round(image.height * float(geometry.get("y", 0)))))
        x1 = min(image.width, int(round(image.width * (float(geometry.get("x", 0)) + float(geometry.get("w", 1))))))
        y1 = min(image.height, int(round(image.height * (float(geometry.get("y", 0)) + float(geometry.get("h", 1))))))
        if x1 <= x0 or y1 <= y0:
            image.close()
            raise ValueError("ভোটারের ক্রপ সীমানা সঠিক নয়")
        crop = image.crop((x0, y0, x1, y1))
        image.close()
        class CropPix:
            width, height = crop.size
            samples = crop.tobytes()
        with tempfile.TemporaryDirectory(prefix="voterslip-serial-preview-") as temp_dir:
            target = Path(temp_dir) / "voter.png"
            _save_borderless_voter_crop(CropPix(), target, auto_trim=True, remove_edge_rules=True, clarity=True)
            encoded = base64.b64encode(target.read_bytes()).decode("ascii")
        crop.close()
        return "data:image/png;base64," + encoded


def import_voter_pdf(
    file_path: str, district: str, upazila: str, union_name: str, ward: str,
    polling_center: str, voter_area: str, gender: str, cols: int = 0, rows: int = 0,
    skip_first_page: bool = True, dpi: int = 155,
    margin_top_pct: float = 0.08, margin_bottom_pct: float = 0.06,
    margin_left_pct: float = 0.03, margin_right_pct: float = 0.03,
    crop_top_pct: float = 0.03, crop_bottom_pct: float = 0.03,
    crop_left_pct: float = 0.025, crop_right_pct: float = 0.025,
    auto_trim_crop: bool = True,
):
    """Register one source PDF; persist voter geometry only, never per-voter image files."""
    started = time.perf_counter()
    source = Path(file_path).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".pdf":
        raise FileNotFoundError(f"সঠিক PDF ফাইল পাওয়া যায়নি: {file_path}")

    district = _clean(district, "জেলা")
    upazila = _clean(upazila, "উপজেলা")
    union_name = _clean(union_name, "ইউনিয়ন")
    ward = bengali_digits(_clean(ward, "ওয়ার্ড"))
    polling_center = _clean(polling_center, "ভোটকেন্দ্র", required=False)
    voter_area = _clean(voter_area, "ভোটার এলাকা")
    gender = str(gender or "").strip().lower()
    if gender not in {"male", "female"}:
        raise ValueError("লিঙ্গ অবশ্যই male অথবা female হতে হবে")
    cols, rows, dpi = int(cols or 0), int(rows or 0), int(dpi)
    manual_grid = cols > 0 and rows > 0
    if manual_grid and not (1 <= cols <= 10 and 1 <= rows <= 20):
        raise ValueError("Grid-এর কলাম/সারি সীমার বাইরে")
    if not (72 <= dpi <= 300):
        raise ValueError("DPI 72 থেকে 300-এর মধ্যে হতে হবে")
    for value in (
        margin_top_pct, margin_bottom_pct, margin_left_pct, margin_right_pct,
        crop_top_pct, crop_bottom_pct, crop_left_pct, crop_right_pct,
    ):
        if not 0 <= float(value) < 0.4:
            raise ValueError("PDF margin অবশ্যই 0 থেকে 0.4-এর মধ্যে হতে হবে")

    file_hash = compute_file_hash(str(source))
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id, district, upazila, union_name, ward, polling_center, voter_area, gender "
            "FROM imports WHERE file_hash = ?", (file_hash,)
        ).fetchone()
        if existing:
            gender_bn = "পুরুষ" if existing["gender"] == "male" else "মহিলা"
            return {
                "duplicate": True, "import_id": existing["id"],
                "message": (f"এই PDF আগেই ইম্পোর্ট করা হয়েছে: {existing['district']} / "
                            f"{existing['upazila']} / {existing['union_name']} / "
                            f"ওয়ার্ড {existing['ward']} / {gender_bn}")
            }

    def safe_segment(value: str) -> str:
        cleaned = re.sub(r'[\\/:*?"<>|]+', '_', str(value)).strip(' .')
        return cleaned[:80] or "অজানা"

    storage_root = Path(get_setting("storage_root", str(Path(APP_DIR) / "data"))).expanduser()
    gender_bn = "পুরুষ" if gender == "male" else "মহিলা"
    ward_bn_digits = bengali_digits(ward)
    ward_segment = "ওয়ার্ড-" + safe_segment(ward_bn_digits)
    record_dir = (storage_root / safe_segment(district) / safe_segment(upazila) /
                  safe_segment(union_name) / ward_segment /
                  (safe_segment(polling_center) if polling_center else "কেন্দ্র-অনির্ধারিত") /
                  gender_bn / file_hash[:16])
    # Give the archived PDF a predictable Bengali geographic name; keep the
    # source file's bytes unchanged and use its SHA-256 as the unique folder key.
    archive_filename = "_".join((safe_segment(district), safe_segment(upazila),
        safe_segment(union_name), ward_segment, gender_bn)) + ".pdf"
    record_dir.mkdir(parents=True, exist_ok=False)
    crop_batch: list[tuple[int, int, str, str, str]] = []
    total_crops = 0
    total_pages = 0
    # Exact text-layer records are stored by printed serial, not visual position.
    used_slot_indexes: set[int] = set()
    next_fallback_slot = 1_000_000_000
    serial_verified_count = 0
    unverified_order_count = 0
    ocr_pages_processed = 0
    import_id = None
    doc = None
    try:
        doc = fitz.open(str(source))
        if doc.is_encrypted and not doc.authenticate(""):
            raise ValueError("পাসওয়ার্ড-সুরক্ষিত PDF ইম্পোর্ট করা যাচ্ছে না")
        total_pages = len(doc)
        if total_pages == 0:
            raise ValueError("PDF-এ কোনো পৃষ্ঠা নেই")
        start_page = 1 if skip_first_page and total_pages > 1 else 0
        zoom = 72 / 72.0  # low-cost blank-cell probe; full-resolution render is deferred to export
        matrix = fitz.Matrix(zoom, zoom)

        # Reserve the unique file hash first. The DB transaction prevents a half-import.
        with get_conn() as conn:
            archived_source = record_dir / archive_filename
            if not archived_source.is_file():
                shutil.copy2(source, archived_source)
            cur = conn.execute(
                "INSERT INTO imports (file_hash, file_name, district, upazila, union_name, ward, "
                "polling_center, voter_area, gender, total_pages, total_crops, source_path) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                (file_hash, archive_filename, district, upazila, union_name, ward, polling_center,
                 voter_area, gender, total_pages, str(archived_source))
            )
            import_id = cur.lastrowid

            for page_no in range(start_page, total_pages):
                page = doc[page_no]
                rect = page.rect
                active_cells = None
                ocr_textpage = None
                ocr_crop_specs = None
                text_blocks = [] if manual_grid else (_text_voter_blocks(page) if rect.width > rect.height else [])
                # Scanned/image-only PDFs: use the bundled/system Tesseract through
                # MuPDF OCR when available. Text-layer PDFs never pay this cost.
                if not manual_grid and not text_blocks and rect.width > rect.height:
                    try:
                        ocr_lang = str(get_setting("ocr_languages", "ben+eng") or "ben+eng")
                        ocr_textpage = page.get_textpage_ocr(language=ocr_lang, dpi=180, full=True)
                        ocr_text = page.get_text("text", textpage=ocr_textpage) or ""
                        ocr_crop_specs = _ocr_voter_grid_specs(page, ocr_textpage, _has_first_serial(ocr_text))
                        if ocr_crop_specs:
                            ocr_pages_processed += 1
                        # Cache OCR word boxes produced during import. The house-wise
                        # Word workflow reuses these page results instead of OCRing
                        # every imported page a second time.
                        cached_words = []
                        for word in page.get_text("words", textpage=ocr_textpage):
                            if len(word) < 8 or not str(word[4]).strip():
                                continue
                            cached_words.append({
                                "block": int(word[5]), "paragraph": 0, "line": int(word[6]),
                                "x0": float(word[0]), "y0": float(word[1]),
                                "x1": float(word[2]), "y1": float(word[3]),
                                "text": str(word[4]).strip(), "confidence": 90.0,
                            })
                        if cached_words:
                            conn.execute(
                                "INSERT OR REPLACE INTO page_ocr_cache "
                                "(import_id, page_num, words_json, word_count) VALUES (?,?,?,?)",
                                (import_id, page_no + 1, json.dumps(cached_words, ensure_ascii=False), len(cached_words))
                            )
                    except Exception:
                        # Keep import usable for image-only PDFs even when Tesseract
                        # or Bengali traineddata is not installed; conservative grid
                        # fallback remains available and is flagged in the result.
                        ocr_textpage = None
                if text_blocks:
                    # Text-layer PDF: crop the exact voter text block with a
                    # generous safety inset, rather than the surrounding box.
                    crop_specs = []
                    safe_pad = 2.0  # tight white safety margin; text block excludes cell borders
                    for text_rect, serial in text_blocks:
                        clip = fitz.Rect(
                            max(rect.x0, text_rect.x0 - safe_pad),
                            max(rect.y0, text_rect.y0 - safe_pad),
                            min(rect.x1, text_rect.x1 + safe_pad),
                            min(rect.y1, text_rect.y1 + safe_pad),
                        )
                        crop_specs.append((clip, serial, True))
                    page_cols, page_rows = 0, len(crop_specs)
                elif ocr_crop_specs:
                    # Scanned PDF: OCR finds the serial anchors, while each crop
                    # preserves the full source cell (not merely OCR-recognized text).
                    crop_specs = ocr_crop_specs
                    page_cols, page_rows = 0, len(crop_specs)
                else:
                    crop_specs = None
                if text_blocks or ocr_crop_specs:
                    pass
                elif manual_grid:
                    page_cols, page_rows = cols, rows
                    top_pct = float(margin_top_pct)
                elif rect.width > rect.height:
                    # Use PDF text anchors to locate actual voter cells. Cancelled
                    # boxes that contain only a serial number (no "নাম:") are skipped.
                    page_cols = 3
                    page_text = page.get_text("text") or ""
                    first_record_page = _has_first_serial(page_text)
                    top_pct = 0.19 if first_record_page else 0.04
                    column_centers = [rect.width * ratio for ratio in (0.083, 0.364, 0.645)]
                    anchors = []
                    for block in page.get_text("dict").get("blocks", []):
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                value = str(span.get("text", ""))
                                match = _SERIAL_NAME_ANCHOR.match(value)
                                if match:
                                    sx, sy = span["bbox"][0], span["bbox"][1]
                                    col = min(range(3), key=lambda idx: abs(sx - column_centers[idx]))
                                    anchors.append((sy, col, match.group(1)))
                    if anchors:
                        # Cluster name anchors into rows, then use their column
                        # positions to build a sparse real-cell grid.  This skips
                        # cancelled/unused cells and never invents a neighbour crop.
                        sorted_ys = sorted(value for value, _, __ in anchors)
                        row_ys = []
                        for sy in sorted_ys:
                            if not row_ys or abs(sy - row_ys[-1]) > rect.height * 0.018:
                                row_ys.append(sy)
                        row_map = {
                            sy: min(range(len(row_ys)), key=lambda idx: abs(sy - row_ys[idx]))
                            for sy in sorted_ys
                        }
                        active_cells = set()
                        serial_map = {}
                        for sy, col, serial in anchors:
                            cell_key = (row_map[sy], col)
                            active_cells.add(cell_key)
                            serial_map[cell_key] = serial
                        page_rows = len(row_ys)
                        row_gaps = [
                            row_ys[index + 1] - row_ys[index]
                            for index in range(len(row_ys) - 1)
                        ]
                        row_h = max(rect.height * 0.136, float(min(row_gaps))) if row_gaps else rect.height * 0.136
                        first_row_y = row_ys[0] - rect.height * 0.018
                        if first_record_page:
                            top_pct = 0.19
                        else:
                            top_pct = 0.04
                    else:
                        # Image-only scans: conservative orientation-based fallback.
                        page_rows = 5 if first_record_page else 6
                else:
                    page_cols, page_rows = 3, 5
                    top_pct = float(margin_top_pct)
                if crop_specs is None:
                    x0 = rect.width * float(margin_left_pct)
                    x1 = rect.width * (1.0 - float(margin_right_pct))
                    y0 = rect.height * top_pct
                    if not manual_grid and rect.width > rect.height:
                        cell_h = rect.height * 0.136
                        y1 = y0 + cell_h * page_rows
                    else:
                        y1 = rect.height * (1.0 - float(margin_bottom_pct))
                        cell_h = (y1 - y0) / page_rows
                    cell_w = (x1 - x0) / page_cols
                    iterable = []
                    for row_no in range(page_rows):
                        for col_no in range(page_cols):
                            if active_cells is not None and (row_no, col_no) not in active_cells:
                                continue
                            px_left = cell_w * float(crop_left_pct)
                            px_right = cell_w * float(crop_right_pct)
                            py_top = cell_h * float(crop_top_pct)
                            py_bottom = cell_h * float(crop_bottom_pct)
                            clip = fitz.Rect(
                                x0 + col_no * cell_w + px_left,
                                y0 + row_no * cell_h + py_top,
                                x0 + (col_no + 1) * cell_w - px_right,
                                y0 + (row_no + 1) * cell_h - py_bottom
                            )
                            serial = serial_map.get((row_no, col_no), "") if active_cells is not None else ""
                            iterable.append((row_no, col_no, clip, serial, False))
                else:
                    iterable = [(idx, 0, spec[0], spec[1], bool(spec[2]) if len(spec) > 2 else True)
                                for idx, spec in enumerate(crop_specs)]

                page_text_raster = None
                raster_scale_x = raster_scale_y = 0.0
                if text_blocks:
                    # One page render serves every voter on the page; it is used
                    # only to calculate clean ink bounds, never saved as a voter image.
                    page_pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False, annots=False)
                    page_text_raster = Image.frombytes("RGB", (page_pix.width, page_pix.height), page_pix.samples)
                    raster_scale_x = page_pix.width / rect.width
                    raster_scale_y = page_pix.height / rect.height
                    del page_pix

                for row_no, col_no, clip, exact_serial, exact_text_block in iterable:
                    if exact_text_block and page_text_raster is not None:
                        clip = _ink_bounds_on_page(page_text_raster, clip, raster_scale_x, raster_scale_y)
                    # Text-layer blocks have already passed serial, voter-ID and
                    # multi-line completeness checks. Do not rasterize each one
                    # merely to prove it is nonblank; that was a major import cost.
                    if exact_text_block:
                        is_blank = False
                        pix = None
                    else:
                        pix = page.get_pixmap(matrix=matrix, clip=clip, alpha=False, annots=False)
                        samples = pix.samples
                        step = max(1, len(samples) // 4096)
                        sampled = samples[::step]
                        is_blank = not sampled or (sum(sampled) / len(sampled)) > 252.5
                    if not is_blank:
                        total_crops += 1
                        # Store only the source-PDF location and crop geometry.
                        # Individual voter image files are rendered on demand during slip export.
                        image_path = ""
                        original_serial = exact_serial or ""
                        crop_geometry = json.dumps({
                            "x": round((clip.x0 / rect.width), 6),
                            "y": round((clip.y0 / rect.height), 6),
                            "w": round((clip.width / rect.width), 6),
                            "h": round((clip.height / rect.height), 6),
                        }, ensure_ascii=False)
                        serial_value = _serial_sort_value(original_serial)
                        if serial_value is not None:
                            serial_verified_count += 1
                            slot_index = serial_value
                            if slot_index in used_slot_indexes:
                                raise ValueError(
                                    f"একই ক্রমিক নম্বর একাধিকবার পাওয়া গেছে: {original_serial} "
                                    "— ইমপোর্ট বন্ধ করা হয়েছে; PDF যাচাই করুন"
                                )
                        else:
                            unverified_order_count += 1
                            while next_fallback_slot in used_slot_indexes:
                                next_fallback_slot += 1
                            slot_index = next_fallback_slot
                            next_fallback_slot += 1
                        used_slot_indexes.add(slot_index)
                        crop_batch.append((page_no + 1, slot_index, image_path,
                                           original_serial, crop_geometry))
                    if pix is not None:
                        del pix
                if page_text_raster is not None:
                    page_text_raster.close()
                if len(crop_batch) >= INSERT_BATCH_SIZE:
                    conn.executemany(
                        "INSERT INTO voter_crops "
                        "(import_id, page_num, slot_index, image_path, original_serial, crop_geometry) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        [(import_id, p, s, path, serial, geometry)
                         for p, s, path, serial, geometry in crop_batch]
                    )
                    crop_batch.clear()
            if crop_batch:
                conn.executemany(
                    "INSERT INTO voter_crops "
                    "(import_id, page_num, slot_index, image_path, original_serial, crop_geometry) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    [(import_id, p, s, path, serial, geometry)
                     for p, s, path, serial, geometry in crop_batch]
                )
            conn.execute("UPDATE imports SET total_crops = ? WHERE id = ?", (total_crops, import_id))

        elapsed = round(time.perf_counter() - started, 2)
        return {
            "duplicate": False, "import_id": import_id, "total_pages": total_pages,
            "total_crops": total_crops, "elapsed_sec": elapsed,
            "serial_verified_count": serial_verified_count,
            "unverified_order_count": unverified_order_count,
            "ocr_pages_processed": ocr_pages_processed,
            "message": (
                f"{elapsed} সেকেন্ডে {total_crops}টি ভোটার ব্লক সেভ হয়েছে। "
                f"ক্রমিক যাচাইকৃত: {serial_verified_count}; "
                f"ম্যানুয়াল/Grid যাচাই প্রয়োজন: {unverified_order_count}"
            )
        }
    except Exception:
        if import_id is not None:
            with get_conn() as conn:
                conn.execute("DELETE FROM imports WHERE id = ?", (import_id,))
        shutil.rmtree(record_dir, ignore_errors=True)
        raise
    finally:
        if doc is not None:
            doc.close()
