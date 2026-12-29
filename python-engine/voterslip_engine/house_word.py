"""Verified, house-wise voter register extraction and Word export."""
from __future__ import annotations

import os
import re
import json
import shutil
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

import fitz
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from .db import get_conn

FIELDS = ("serial", "name", "voter_no", "father", "mother", "occupation", "birth_date", "address", "house_name")
LABELS = {
    "name": r"(?:নাম|নামঃ)\s*[:：]?\s*",
    "voter_no": r"(?:(?:ভোটার\s*)?নং|ভোটার\s*নম্বর|ভোটার\s*আইডি)\s*[:：]?\s*",
    "father": r"(?:পিতা|পিতার\s*নাম)\s*[:：]?\s*",
    "mother": r"(?:মাতা|মাতার\s*নাম)\s*[:：]?\s*",
    "occupation": r"(?:পেশা)\s*[:：]?\s*",
    "birth_date": r"(?:(?:জন্ম\s*)?তারিখ|জন্মতারিখ)\s*[:：]?\s*",
    "address": r"(?:ঠিকানা|বর্তমান\s*ঠিকানা|(?<![\u0980-\u09FF])না)\s*[:：]?\s*",
}
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
EN_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip(" \t\r\n:：|")


def _looks_corrupt_pdf_text(value: str) -> bool:
    """Detect legacy embedded-font mojibake that is non-empty but unusable."""
    text = str(value or "")
    # The uploaded Bangladesh voter-list PDF uses a legacy embedded font map;
    # PyMuPDF emits Latin symbols such as Ï/Ú in place of Bengali glyphs.
    return any(char in text for char in ("Ï", "Ú", "Ð", "Ø", "Þ", "Ý"))


def _house_from_address(address: str) -> str:
    address = _clean(address)
    if not address:
        return ""
    # Address formats commonly begin with the bari/house name, followed by village/upazila/district.
    first = re.split(r"[,،;；|]", address, maxsplit=1)[0].strip()
    return first or address


def _parse_record(raw_text: str, fallback_serial: str = "") -> dict:
    text = str(raw_text or "").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    # Join wrapped lines only where a field value continues; retain field labels as delimiters.
    labels = {key: re.compile(pattern, re.I) for key, pattern in LABELS.items()}
    found = []
    for key, pattern in labels.items():
        for match in pattern.finditer(text):
            found.append((match.start(), match.end(), key))
    found.sort()
    result = {field: "" for field in FIELDS}
    serial = _clean(fallback_serial)
    if not serial:
        m = re.search(r"(?<!\d)([০-৯0-9]{1,8})\s*[.।)]", text)
        if m:
            serial = m.group(1)
    result["serial"] = serial
    for index, (start, value_start, key) in enumerate(found):
        end = found[index + 1][0] if index + 1 < len(found) else len(text)
        value = _clean(text[value_start:end])
        if key != "address":
            value = re.sub(r"[,，;；]+$", "", value).strip()
        result[key] = value
    # Prefer the digits on the actual voter-number line. A field-span parser
    # can otherwise accidentally absorb a trailing OCR artifact from the next line.
    voter_line_digits = ""
    for line in text.splitlines():
        label_match = re.search(r"(?:নং|নম্বর|ভোটার)", line)
        if label_match:
            # Ignore OCR noise before the label (e.g. "17 নং" where 17 is
            # a misread serial), and read only the value after the label.
            candidate = _digits(line[label_match.end():])
            if len(candidate) in {10, 12, 13, 17}:
                voter_line_digits = candidate
                break
    if not voter_line_digits:
        # Some OCR layouts place the number on the line immediately after a
        # damaged "নং" label. Accept only an exact known width, never a prefix.
        for line in text.splitlines():
            candidate = _digits(line)
            if len(candidate) in {10, 12, 13, 17}:
                voter_line_digits = candidate
                break
    if voter_line_digits:
        result["voter_no"] = voter_line_digits.translate(EN_TO_BN)
    else:
        result["voter_no"] = ""
    if result["birth_date"]:
        result["birth_date"] = re.sub(r"[0-9]", lambda m: m.group().translate(EN_TO_BN),
                                      result["birth_date"].translate(BN_DIGITS))

    # Trim OCR label debris accidentally captured at field boundaries.
    if result["name"]:
        result["name"] = re.sub(r"\s+[A-Za-z]{1,4}\W*$", "", result["name"], flags=re.I).strip()
    if result["occupation"]:
        result["occupation"] = re.sub(r"^[^\u0980-\u09FF0-9]+", "", result["occupation"]).strip(" ,;:-")
    if result["birth_date"]:
        dm = re.search(r"[০-৯0-9]{1,2}\s*[/.-]\s*[০-৯0-9]{1,2}\s*[/.-]\s*[০-৯0-9]{4}", result["birth_date"])
        if dm:
            result["birth_date"] = dm.group(0)
    if result["father"]:
        result["father"] = re.sub(r"^[I|l:：]+\s*", "", result["father"]).strip()
    if result["mother"]:
        result["mother"] = re.sub(r"^[I|l:：]+\s*", "", result["mother"]).strip()

    # OCR can misread short Bengali labels (e.g. পিতা -> I, ভোটার -> TT).
    # Recover fields conservatively from the standard voter-card line order:
    # name, voter number, father, mother, occupation/date, address.
    lines = [_clean(line) for line in text.splitlines() if _clean(line)]
    if not result["name"]:
        for line in lines[:3]:
            name_match = re.search(r"(?:নাম|নামঃ)\s*[:：]?\s*(.+)$", line)
            if name_match:
                result["name"] = _clean(name_match.group(1))
                break
    voter_line_index = -1
    if not result["voter_no"]:
        for idx, line in enumerate(lines):
            if re.search(r"নং|নম্বর|ভোটার", line):
                digits = _digits(line)
                if len(digits) in {10, 12, 13, 17}:
                    result["voter_no"] = digits.translate(EN_TO_BN)
                    voter_line_index = idx
                    break
        if not result["voter_no"]:
            for idx, line in enumerate(lines):
                digits = _digits(line)
                if len(digits) in {10, 12, 13, 17}:
                    result["voter_no"] = digits.translate(EN_TO_BN)
                    voter_line_index = idx
                    break
    else:
        for idx, line in enumerate(lines):
            if re.search(r"নং|নম্বর|ভোটার", line) and len(_digits(line)) >= 10:
                voter_line_index = idx
                break

    if voter_line_index >= 0:
        following = lines[voter_line_index + 1:]
        plain_values = []
        address_started = False
        for line in following:
            if re.search(r"ঠিকানা|না\s*[:：]", line) or ("," in line and re.search(r"বাড়|বাড়|পাটওয়ারী|বেপারী|হাওলাদার", line)):
                address_started = True
                continue
            if address_started or re.search(r"পেশা|জন্ম|তারিখ", line):
                continue
            value = re.sub(r"^(?:পিতা|পিতার নাম|মাতা|মাতার নাম)\s*[:：]?\s*", "", line)
            value = re.sub(r"^[I|l:：]+\s*", "", value).strip()
            if value and not re.search(r"কর্তন করা হয়েছে", value):
                plain_values.append(value)
        if not result["father"] and plain_values:
            result["father"] = plain_values[0]
        if not result["mother"] and len(plain_values) > 1:
            result["mother"] = plain_values[1]

    if not result["birth_date"]:
        date_match = re.search(r"([০-৯0-9]{1,2}\s*[/.-]\s*[০-৯0-9]{1,2}\s*[/.-]\s*[০-৯0-9]{4})", text)
        if date_match:
            result["birth_date"] = re.sub(r"[0-9]", lambda m: m.group().translate(EN_TO_BN),
                                          date_match.group(1).translate(BN_DIGITS))
    if not result["occupation"]:
        for line in lines:
            if re.search(r"জন্ম|তারিখ", line) and re.search(r"[/.-]\s*[০-৯0-9]{4}", line):
                before_date = re.split(r"(?:জন্ম\s*)?তারিখ\s*[:：]?", line, maxsplit=1)[0]
                before_date = re.sub(r"^পেশা\s*[:：]?\s*", "", before_date)
                before_date = re.sub(r"^[^ঀ-৿]+", "", before_date)
                result["occupation"] = _clean(before_date.strip(" ,;:-"))
                if result["occupation"]:
                    break
    if not result["address"]:
        for line in reversed(lines):
            candidate = re.sub(r"^(?:ঠিকানা|বর্তমান ঠিকানা)\s*[:：]?\s*", "", line)
            if "," in candidate and re.search(r"বাড়|বাড়|বাড়ি|বাড়ি|হাওলাদার|পাটওয়ারী|বেপারী|ভূইয়া", candidate):
                result["address"] = _clean(candidate)
                break

    result["house_name"] = _house_from_address(result["address"])
    return result


def _ocr_page_words(page: fitz.Page) -> tuple[list[dict], float]:
    """OCR a complete page once; crop-specific text is assembled from word boxes."""
    binary = shutil.which("tesseract")
    if not binary:
        return [], 0.0
    scale = 2.5  # 180 dpi; balances small Bengali glyphs and memory use.
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    png = pix.tobytes("png")
    proc = subprocess.run(
        [binary, "stdin", "stdout", "-l", "ben+eng", "--psm", "3", "tsv"],
        input=png, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError("Tesseract OCR ব্যর্থ: " + proc.stderr.decode("utf-8", "ignore")[:300])
    words, confs = [], []
    for line in proc.stdout.decode("utf-8", "replace").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12 or not parts[11].strip():
            continue
        try:
            confidence = float(parts[10])
            if confidence < 0:
                continue
            x, y, width, height = (float(parts[i]) / scale for i in (6, 7, 8, 9))
        except ValueError:
            continue
        words.append({
            "block": int(parts[2]), "paragraph": int(parts[3]), "line": int(parts[4]),
            "x0": x, "y0": y, "x1": x + width, "y1": y + height,
            "text": parts[11].strip(), "confidence": confidence,
        })
        confs.append(confidence)
    return words, (sum(confs) / len(confs) if confs else 0.0)


def _ocr_words_in_rect(words: list[dict], rect: fitz.Rect) -> tuple[str, float]:
    selected = [
        word for word in words
        if rect.contains(fitz.Point((word["x0"] + word["x1"]) / 2,
                                    (word["y0"] + word["y1"]) / 2))
    ]
    grouped = {}
    for word in selected:
        key = (word["block"], word["paragraph"], word["line"])
        grouped.setdefault(key, []).append(word)
    lines = [
        " ".join(item["text"] for item in sorted(items, key=lambda v: v["x0"]))
        for _, items in sorted(grouped.items())
    ]
    confidence_values = [item["confidence"] for item in selected]
    return "\n".join(lines), (
        sum(confidence_values) / len(confidence_values) if confidence_values else 0.0
    )



def _ocr_crop_text(page: fitz.Page, rect: fitz.Rect, psm: int = 6) -> tuple[str, float]:
    """Run focused OCR on a single voter cell only when page OCR is incomplete."""
    binary = shutil.which("tesseract")
    if not binary:
        return "", 0.0
    pix = page.get_pixmap(matrix=fitz.Matrix(3.0, 3.0), clip=rect, alpha=False, annots=False)
    proc = subprocess.run(
        [binary, "stdin", "stdout", "-l", "ben+eng", "--psm", str(psm), "tsv"],
        input=pix.tobytes("png"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45,
    )
    if proc.returncode != 0:
        return "", 0.0
    grouped = {}
    scores = []
    for line in proc.stdout.decode("utf-8", "replace").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12 or not parts[11].strip():
            continue
        try:
            confidence = float(parts[10])
            if confidence < 0:
                continue
            x, y = float(parts[6]), float(parts[7])
        except ValueError:
            continue
        key = (int(parts[2]), int(parts[3]), int(parts[4]))
        grouped.setdefault(key, []).append((x, y, parts[11].strip()))
        scores.append(confidence)
    lines = []
    for _, items in sorted(grouped.items(), key=lambda item: min(v[1] for v in item[1])):
        lines.append(" ".join(value for _, _, value in sorted(items)))
    return "\n".join(lines), (sum(scores) / len(scores) if scores else 0.0)


def _digits(value: str) -> str:
    return re.sub(r"[^0-9]", "", str(value or "").translate(BN_DIGITS))


def _valid_date(value: str) -> bool:
    raw = str(value or "").strip().translate(BN_DIGITS)
    match = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", raw)
    if not match:
        return False
    day, month, year = map(int, match.groups())
    return 1 <= day <= 31 and 1 <= month <= 12 and 1900 <= year <= 2100


def _quality(parsed: dict, confidence: float, source_type: str) -> tuple[int, list[str]]:
    """Structural quality checks; never claim OCR text is factually verified."""
    warnings = []
    if not parsed.get("serial"):
        warnings.append("ক্রমিক পাওয়া যায়নি")
    if len(_digits(parsed.get("voter_no", ""))) not in {10, 12, 13, 17}:
        warnings.append("ভোটার নম্বরের দৈর্ঘ্য অস্বাভাবিক")
    for field, label in (("name", "নাম"), ("father", "পিতার নাম"), ("mother", "মাতার নাম"),
                         ("occupation", "পেশা"), ("birth_date", "জন্ম তারিখ"), ("address", "ঠিকানা")):
        if not _clean(parsed.get(field, "")):
            warnings.append(f"{label} পাওয়া যায়নি")
    if parsed.get("birth_date") and not _valid_date(parsed["birth_date"]):
        warnings.append("জন্ম তারিখের বিন্যাস যাচাইযোগ্য নয়")
    if not parsed.get("house_name"):
        warnings.append("বাড়ির নাম নির্ধারণ করা যায়নি")
    if parsed.get("father") and parsed.get("mother") and _clean(parsed["father"]) == _clean(parsed["mother"]):
        warnings.append("পিতা ও মাতার তথ্য একই এসেছে")
    for field in ("name", "father", "mother"):
        value = _clean(parsed.get(field, ""))
        if re.search(r"\s+[A-Za-z]{1,3}$", value):
            warnings.append(f"{field} ফিল্ডে OCR-এর অতিরিক্ত অক্ষর থাকতে পারে")
    occupation = _clean(parsed.get("occupation", ""))
    if occupation and re.search(r"(.+)\s+\1$", occupation):
        warnings.append("পেশার তথ্য পুনরাবৃত্ত হয়েছে")
    for field in ("name", "father", "mother", "occupation"):
        value = _clean(parsed.get(field, ""))
        if re.search(r"(?:ভোটার\s*)?নং\s*[:：]?\s*[০-৯0-9]{5,}|ঠিকানা\s*[:：]", value):
            warnings.append(f"{field} ফিল্ডে অন্য তথ্য মিশে গেছে")
    # Deterministic structural score only; it is not an OCR probability or
    # proof that names/IDs match the Election Commission master database.
    fields = ("serial", "name", "voter_no", "father", "mother", "occupation", "birth_date", "address", "house_name")
    present = sum(bool(_clean(parsed.get(k, ""))) for k in fields)
    score = round((present / len(fields)) * 80 + (20 if not warnings else 0))
    return min(100, score), warnings


def extract_records(import_ids: list[int], force: bool = False) -> dict:
    """Extract all selected records, OCR once per page, then bulk-write to SQLite.

    Text-layer extraction is preferred. OCR supplements incomplete text-layer
    records. Database writes are batched to avoid opening a connection per voter.
    """
    ids = sorted({int(v) for v in import_ids if int(v) > 0})
    if not ids:
        raise ValueError("কমপক্ষে একটি ইম্পোর্ট করা ভোটার তালিকা নির্বাচন করুন")
    placeholders = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(f"""
            SELECT c.id AS crop_id, c.page_num, c.slot_index, c.original_serial,
                   c.crop_geometry, i.id AS import_id, i.source_path, i.file_name,
                   i.district, i.upazila, i.union_name, i.ward, i.polling_center,
                   i.voter_area, i.gender
            FROM voter_crops c JOIN imports i ON i.id=c.import_id
            WHERE i.id IN ({placeholders})
            ORDER BY i.id, c.page_num, c.slot_index
        """, ids).fetchall()
        if force:
            conn.execute(f"DELETE FROM house_voters WHERE import_id IN ({placeholders})", ids)
            existing = set()
        else:
            existing = {int(r[0]) for r in conn.execute(
                f"SELECT crop_id FROM house_voters WHERE import_id IN ({placeholders})", ids
            ).fetchall()}
        try:
            cache_rows = conn.execute(
                f"SELECT import_id, page_num, words_json FROM page_ocr_cache WHERE import_id IN ({placeholders})", ids
            ).fetchall()
        except Exception:
            cache_rows = []
    if not rows:
        raise ValueError("নির্বাচিত তালিকায় কোনো ভোটার ক্রপ পাওয়া যায়নি")

    processed = skipped = 0
    pending = []
    tesseract_available = bool(shutil.which("tesseract"))
    documents: dict[str, fitz.Document] = {}
    ocr_pages: dict[tuple[str, int], tuple[list[dict], float]] = {}
    cached_ocr = {(int(r["import_id"]), int(r["page_num"])): json.loads(r["words_json"] or "[]") for r in cache_rows}
    required_fields = ("name", "voter_no", "father", "mother", "occupation", "birth_date", "address")
    try:
        for row in rows:
            crop_id = int(row["crop_id"])
            if crop_id in existing:
                skipped += 1
                continue
            source = str(row["source_path"] or "")
            if not source or not os.path.isfile(source):
                skipped += 1
                continue
            if source not in documents:
                documents[source] = fitz.open(source)
            pdf = documents[source]
            page_index = int(row["page_num"]) - 1
            if page_index < 0 or page_index >= len(pdf):
                skipped += 1
                continue
            page = pdf[page_index]
            bounds = page.rect
            try:
                geometry = json.loads(row["crop_geometry"] or "{}")
                rect = fitz.Rect(
                    bounds.x0 + float(geometry.get("x", 0)) * bounds.width,
                    bounds.y0 + float(geometry.get("y", 0)) * bounds.height,
                    bounds.x0 + (float(geometry.get("x", 0)) + float(geometry.get("w", 1))) * bounds.width,
                    bounds.y0 + (float(geometry.get("y", 0)) + float(geometry.get("h", 1))) * bounds.height,
                ) & bounds
            except (TypeError, ValueError, json.JSONDecodeError):
                rect = bounds
            raw = page.get_text("text", clip=rect, sort=True).strip()
            fallback_serial = str(row["original_serial"] or "")
            if re.search(r"কর্তন\s*করা\s*হয়েছে|মাইগ্রেটেড", raw):
                skipped += 1
                continue
            text_is_corrupt = _looks_corrupt_pdf_text(raw)
            text_parsed = _parse_record(raw, fallback_serial) if not text_is_corrupt else {field: "" for field in FIELDS}
            parsed = dict(text_parsed)
            confidence = 100.0 if raw and not text_is_corrupt else 0.0
            source_type = "pdf-text" if raw and not text_is_corrupt else "needs-ocr"
            ocr_raw = ""

            cache_key = (int(row["import_id"]), page_index + 1)
            can_ocr = tesseract_available or cache_key in cached_ocr
            if can_ocr and (text_is_corrupt or not all(_clean(text_parsed.get(f, "")) for f in required_fields)):
                key = (source, page_index)
                if key not in ocr_pages:
                    if cache_key in cached_ocr:
                        ocr_pages[key] = (cached_ocr[cache_key], 0.0)
                    elif tesseract_available:
                        ocr_pages[key] = _ocr_page_words(page)
                    else:
                        ocr_pages[key] = ([], 0.0)
                page_ocr_raw, page_conf = _ocr_words_in_rect(ocr_pages[key][0], rect)
                if re.search(r"কর্তন\s*করা\s*হয়েছে|মাইগ্রেটেড", page_ocr_raw) or ("করা হয়েছে" in page_ocr_raw and not re.search(r"[০-৯0-9]{10,17}", page_ocr_raw)):
                    skipped += 1
                    continue
                page_ocr_parsed = _parse_record(page_ocr_raw, fallback_serial)
                if text_is_corrupt:
                    parsed = dict(page_ocr_parsed)
                else:
                    for field in FIELDS:
                        if not _clean(parsed.get(field, "")) and _clean(page_ocr_parsed.get(field, "")):
                            parsed[field] = page_ocr_parsed[field]
                ocr_raw = page_ocr_raw
                confidence = page_conf
                source_type = ("pdf-text+cached-ocr" if cache_key in cached_ocr else "pdf-text+ocr") if raw else ("cached-ocr" if cache_key in cached_ocr else "tesseract-page")

                # A focused pass runs only when the page-level parse still has
                # structural warnings (missing fields, invalid ID/date, or
                # conflicting parent fields). It is compared as a whole so a
                # broken text layer cannot contaminate otherwise clean OCR.
                best_score, best_warnings = _quality(parsed, confidence, source_type)
                if best_warnings and tesseract_available:
                    for psm in (6, 11):
                        crop_raw, crop_conf = _ocr_crop_text(page, rect, psm=psm)
                        if re.search(r"কর্তন\s*করা\s*হয়েছে|মাইগ্রেটেড", crop_raw) or ("করা হয়েছে" in crop_raw and not re.search(r"[০-৯0-9]{10,17}", crop_raw)):
                            skipped += 1
                            parsed = {}
                            source_type = "cancelled"
                            break
                        crop_parsed = _parse_record(crop_raw, fallback_serial)
                        candidate_score, candidate_warnings = _quality(crop_parsed, crop_conf, "tesseract-crop")
                        candidate_key = (len(candidate_warnings), -sum(bool(_clean(crop_parsed.get(f, ""))) for f in FIELDS), -candidate_score)
                        best_key = (len(best_warnings), -sum(bool(_clean(parsed.get(f, ""))) for f in FIELDS), -best_score)
                        if candidate_key < best_key:
                            parsed = dict(crop_parsed)
                            best_score, best_warnings = candidate_score, candidate_warnings
                            confidence = crop_conf
                            source_type = "pdf-text+crop-ocr" if raw else "tesseract-crop"
                            ocr_raw = (ocr_raw + f"\n[CROP OCR PSM{psm}]\n" + crop_raw).strip()
                        # PSM 11 is the alternate segmentation pass; run it only
                        # if PSM 6 left warnings after comparison.
                        if not best_warnings:
                            break
                        # Address often wraps into a second line; only then run
                        # sparse-text segmentation as a final targeted pass.
                        if psm == 6 and parsed.get("address") and _valid_date(parsed.get("birth_date", "")) and len(_digits(parsed.get("voter_no", ""))) in {10, 12, 13, 17}:
                            break

            if source_type == "cancelled":
                continue
            if fallback_serial:
                parsed["serial"] = fallback_serial
            parsed["house_name"] = _house_from_address(parsed.get("address", "")) or _clean(parsed.get("house_name", ""))
            score, warnings = _quality(parsed, confidence, source_type)
            # `verified` now means automated structural checks passed, not human
            # confirmation and not a guarantee that OCR has no character errors.
            auto_checked = int(not warnings and score >= 90)
            raw_bundle = raw
            if ocr_raw and ocr_raw not in raw_bundle:
                raw_bundle = (raw_bundle + "\n[OCR]\n" + ocr_raw).strip()
            if warnings:
                raw_bundle = (raw_bundle + "\n[AUTO-CHECK]\n" + "; ".join(warnings)).strip()
            pending.append((
                crop_id, int(row["import_id"]), parsed["serial"], parsed["name"],
                parsed["voter_no"], parsed["father"], parsed["mother"], parsed["occupation"],
                parsed["birth_date"], parsed["address"], parsed["house_name"], raw_bundle,
                round(score, 1), source_type, auto_checked
            ))
            processed += 1
    finally:
        for pdf in documents.values():
            pdf.close()

    inserted = 0
    if pending:
        with get_conn() as conn:
            conn.executemany("""
                INSERT OR IGNORE INTO house_voters
                (crop_id, import_id, serial, name, voter_no, father, mother, occupation,
                 birth_date, address, house_name, raw_text, confidence, source_type, verified)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, pending)
            inserted = max(0, conn.total_changes)

    # Summarize remaining quality warnings from the persisted batch.
    with get_conn() as conn:
        current = conn.execute(
            f"SELECT COUNT(*), SUM(CASE WHEN verified=1 THEN 1 ELSE 0 END) "
            f"FROM house_voters WHERE import_id IN ({placeholders})", ids
        ).fetchone()
    total = int(current[0] or 0)
    auto_checked_count = int(current[1] or 0)
    return {
        "processed": processed, "inserted": inserted, "already_exists": skipped,
        "total_records": total, "auto_checked": auto_checked_count,
        "needs_attention": max(0, total - auto_checked_count),
        "tesseract_available": tesseract_available or bool(cached_ocr),
        "cached_ocr_pages": len(cached_ocr),
        "message": "PDF Text Layer ও Bengali OCR দিয়ে তথ্য সংগ্রহ হয়েছে; বাতিল/মাইগ্রেটেড এন্ট্রি বাদ দেওয়া হয়েছে।",
    }


def get_records(import_ids: list[int] | None = None) -> list[dict]:
    with get_conn() as conn:
        if import_ids:
            ids = sorted({int(v) for v in import_ids})
            placeholders = ",".join("?" for _ in ids)
            rows = conn.execute(f"""
                SELECT h.*, c.page_num, c.slot_index, i.file_name, i.source_path,
                       i.district, i.upazila, i.union_name, i.ward,
                       i.polling_center, i.voter_area, i.gender
                FROM house_voters h JOIN imports i ON i.id=h.import_id
                JOIN voter_crops c ON c.id=h.crop_id
                WHERE h.import_id IN ({placeholders})
                ORDER BY h.import_id, h.serial
            """, ids).fetchall()
        else:
            rows = conn.execute("""
                SELECT h.*, c.page_num, c.slot_index, i.file_name, i.source_path,
                       i.district, i.upazila, i.union_name, i.ward,
                       i.polling_center, i.voter_area, i.gender
                FROM house_voters h JOIN imports i ON i.id=h.import_id
                JOIN voter_crops c ON c.id=h.crop_id
                ORDER BY i.district, i.upazila, i.union_name, i.ward, h.import_id, h.serial
            """).fetchall()
        return [dict(r) for r in rows]


def save_record(params: dict) -> dict:
    record_id = int(params.get("id", 0))
    values = [_clean(params.get(k, "")) for k in FIELDS]
    if not record_id:
        raise ValueError("ভোটার রেকর্ড আইডি পাওয়া যায়নি")
    # Older voter IDs in source lists may be 12 digits. Never discard or block
    # an OCR value solely because its length is outside the common patterns.
    # The export report will surface the structural warning automatically.
    values[2] = _digits(values[2]).translate(EN_TO_BN) if _digits(values[2]) else values[2]
    parsed = dict(zip(FIELDS, values))
    parsed["house_name"] = parsed["house_name"] or _house_from_address(parsed["address"])
    score, warnings = _quality(parsed, 100.0, "manual-edit")
    verified = int(not warnings and score >= 90)
    with get_conn() as conn:
        cur = conn.execute("""
            UPDATE house_voters SET serial=?, name=?, voter_no=?, father=?, mother=?,
                occupation=?, birth_date=?, address=?, house_name=?, verified=?,
                updated_at=CURRENT_TIMESTAMP
            WHERE id=?
        """, (*values, verified, record_id))
        if cur.rowcount != 1:
            raise ValueError("ভোটার রেকর্ড পাওয়া যায়নি")
    return {"saved": True, "id": record_id, "verified": bool(verified)}


def export_house_word(output_path: str, import_ids: list[int] | None = None) -> dict:
    destination = os.path.abspath(os.path.expanduser(output_path))
    if not destination.lower().endswith(".docx"):
        raise ValueError("Word ফাইলের এক্সটেনশন .docx হতে হবে")
    records = get_records(import_ids)
    if not records:
        raise ValueError("Word তৈরির জন্য কোনো ভোটার রেকর্ড নেই")
    # Export is never blocked by a manual-verification flag. Missing fields are
    # printed as an explicit placeholder; the generated report states the
    # machine-check limitations so incomplete OCR is not presented as fact.
    unverified = [r for r in records if not int(r.get("verified", 0) or 0)]
    missing = [r for r in records if not all(str(r.get(k) or "").strip() for k in FIELDS)]

    # A house name may recur in another ward/union; include the full locality
    # in the grouping key so unrelated households are never merged.
    groups = defaultdict(list)
    for record in records:
        group_key = (
            _clean(record["district"]), _clean(record["upazila"]),
            _clean(record["union_name"]), _clean(record["ward"]),
            _clean(record["house_name"]) or f"বাড়ির নাম পাওয়া যায়নি (সিরিয়াল {record['serial'] or record['id']})",
        )
        groups[group_key].append(record)

    voter_numbers = defaultdict(list)
    for record in records:
        number = re.sub(r"[^0-9]", "", str(record["voter_no"]).translate(BN_DIGITS))
        if number:
            voter_numbers[number].append(record)
    duplicates = [items for items in voter_numbers.values() if len(items) > 1]
    duplicate_count = sum(len(items) - 1 for items in duplicates)

    def sort_bengali(value: str):
        # Bengali Unicode collation approximation, deterministic for equal prefixes.
        order = "অআইঈউঊঋএঐওঔকখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়ািীুূৃেৈোৌ্‌ংঃঁ"
        rank = {ch: i for i, ch in enumerate(order)}
        normalized = __import__("unicodedata").normalize("NFC", value)
        return tuple(rank.get(ch, 1000 + ord(ch)) for ch in normalized if ch not in " -_")

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(1.3), Cm(1.3)
    section.left_margin, section.right_margin = Cm(1.0), Cm(1.0)
    section.header_distance = Cm(0.5)
    section.footer_distance = Cm(0.5)

    def set_font(run, size=7, bold=False):
        run.font.name = "Noto Sans Bengali"
        run.font.size = Pt(size)
        run.bold = bold
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.rFonts
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.insert(0, rfonts)
        for key in ("ascii", "hAnsi", "eastAsia", "cs"):
            rfonts.set(qn("w:" + key), "Noto Sans Bengali")

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(title.add_run("বাড়িভিত্তিক পূর্ণাঙ্গ ভোটার তালিকা"), 16, True)
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(subtitle.add_run(f"মোট ভোটার: {len(records)} জন  |  মোট বাড়ি: {len(groups)}টি"), 9, True)

    headers = ["ক্রমিক নং", "নাম", "ভোটার নং", "পিতা", "মাতা", "পেশা", "জন্ম তারিখ", "ঠিকানা"]
    widths = [Cm(1.0), Cm(2.55), Cm(2.35), Cm(2.25), Cm(2.15), Cm(1.45), Cm(1.5), Cm(4.75)]

    def cell_text(cell, text, bold=False, size=6.5, align=WD_ALIGN_PARAGRAPH.LEFT):
        cell.text = ""
        para = cell.paragraphs[0]
        para.alignment = align
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(0)
        para.paragraph_format.line_spacing = 1.0
        run = para.add_run(str(text or "—"))
        set_font(run, size, bold)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        tcpr = cell._tc.get_or_add_tcPr()
        margins = OxmlElement("w:tcMar")
        for side, val in (("top", 40), ("start", 45), ("bottom", 40), ("end", 45)):
            node = OxmlElement("w:" + side)
            node.set(qn("w:w"), str(val))
            node.set(qn("w:type"), "dxa")
            margins.append(node)
        tcpr.append(margins)

    for group_key in sorted(groups, key=lambda k: (sort_bengali(k[4]), k[0], k[1], k[2], k[3])):
        district, upazila, union_name, ward, house = group_key
        members = sorted(groups[group_key], key=lambda r: (
            int(re.sub(r"[^0-9]", "", str(r["serial"]).translate(BN_DIGITS)) or 0),
            str(r["serial"])
        ))
        heading = doc.add_paragraph()
        heading.paragraph_format.space_before = Pt(7)
        heading.paragraph_format.space_after = Pt(2)
        heading.paragraph_format.keep_with_next = True
        location = " / ".join(part for part in (district, upazila, union_name, f"ওয়ার্ড {ward}" if ward else "") if part)
        set_font(heading.add_run(f"বাড়ির নাম: {house}  |  মোট ভোটার: {len(members)} জন"), 9, True)
        if location:
            location_line = doc.add_paragraph()
            location_line.paragraph_format.space_after = Pt(1)
            set_font(location_line.add_run(f"এলাকা: {location}"), 7, False)
        table = doc.add_table(rows=1, cols=8)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        table.style = "Table Grid"
        for idx, label in enumerate(headers):
            table.columns[idx].width = widths[idx]
            table.rows[0].cells[idx].width = widths[idx]
            cell_text(table.rows[0].cells[idx], label, True, 6.5, WD_ALIGN_PARAGRAPH.CENTER)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), "DCE8F2")
            table.rows[0].cells[idx]._tc.get_or_add_tcPr().append(shd)
        trpr = table.rows[0]._tr.get_or_add_trPr()
        repeat = OxmlElement("w:tblHeader")
        repeat.set(qn("w:val"), "true")
        trpr.append(repeat)
        for rec in members:
            cells = table.add_row().cells
            vals = [rec.get("serial") or "তথ্য পাওয়া যায়নি", rec.get("name") or "তথ্য পাওয়া যায়নি",
                    rec.get("voter_no") or "তথ্য পাওয়া যায়নি", rec.get("father") or "তথ্য পাওয়া যায়নি",
                    rec.get("mother") or "তথ্য পাওয়া যায়নি", rec.get("occupation") or "তথ্য পাওয়া যায়নি",
                    rec.get("birth_date") or "তথ্য পাওয়া যায়নি", rec.get("address") or "তথ্য পাওয়া যায়নি"]
            for idx, val in enumerate(vals):
                table.columns[idx].width = widths[idx]
                cells[idx].width = widths[idx]
                align = WD_ALIGN_PARAGRAPH.CENTER if idx in (0, 2, 6) else WD_ALIGN_PARAGRAPH.LEFT
                cell_text(cells[idx], val, False, 7.0, align)
            row_properties = table.rows[-1]._tr.get_or_add_trPr()
            row_properties.append(OxmlElement("w:cantSplit"))

    quality_note = doc.add_paragraph()
    quality_note.paragraph_format.space_before = Pt(8)
    quality_note.paragraph_format.keep_together = True
    set_font(quality_note.add_run(
        f"স্বয়ংক্রিয় মান-পরীক্ষা: {len(records) - len(unverified)}টি কাঠামোগতভাবে সম্পূর্ণ; "
        f"{len(unverified)}টি রেকর্ডে সতর্কতা; অসম্পূর্ণ ক্ষেত্র {len(missing)}টি; "
        f"সম্ভাব্য ডুপ্লিকেট ভোটার নম্বর {duplicate_count}টি। "
        "OCR-ভিত্তিক নাম/নম্বর শতভাগ নির্ভুলতার নিশ্চয়তা নয়; কোনো তথ্য না পাওয়া গেলে তা অনুমান করে পূরণ করা হয়নি।"
    ), 7, False)

    # Page number footer keeps multi-page voter registers easy to collate after printing.
    for section in doc.sections:
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(footer.add_run("ভোটার তালিকা  |  পৃষ্ঠা "), 7, False)
        page_field = OxmlElement("w:fldSimple")
        page_field.set(qn("w:instr"), "PAGE")
        footer._p.append(page_field)

    os.makedirs(os.path.dirname(destination), exist_ok=True)
    temp = destination + ".tmp.docx"
    doc.save(temp)
    os.replace(temp, destination)
    return {"output_path": destination, "total_voters": len(records), "total_houses": len(groups),
            "auto_checked": len(records) - len(unverified), "needs_attention": len(unverified),
            "incomplete_records": len(missing), "duplicate_voter_numbers": duplicate_count,
            "manual_verification_required": False, "unverified_records_included": len(unverified)}
