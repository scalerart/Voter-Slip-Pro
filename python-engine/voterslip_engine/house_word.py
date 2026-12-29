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
    "voter_no": r"(?:ভোটার\s*(?:নং|নম্বর)|ভোটার\s*আইডি)\s*[:：]?\s*",
    "father": r"(?:পিতা|পিতার\s*নাম)\s*[:：]?\s*",
    "mother": r"(?:মাতা|মাতার\s*নাম)\s*[:：]?\s*",
    "occupation": r"(?:পেশা)\s*[:：]?\s*",
    "birth_date": r"(?:জন্ম\s*তারিখ|জন্মতারিখ)\s*[:：]?\s*",
    "address": r"(?:ঠিকানা|বর্তমান\s*ঠিকানা)\s*[:：]?\s*",
}
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
EN_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip(" \t\r\n:：|")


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
    if result["voter_no"]:
        digits = re.sub(r"[^0-9]", "", result["voter_no"].translate(BN_DIGITS))
        if digits:
            result["voter_no"] = digits.translate(EN_TO_BN)
    if result["birth_date"]:
        result["birth_date"] = re.sub(r"[0-9]", lambda m: m.group().translate(EN_TO_BN),
                                      result["birth_date"].translate(BN_DIGITS))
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
        [binary, "stdin", "stdout", "-l", "ben+eng", "--psm", "6", "tsv"],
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


def extract_records(import_ids: list[int]) -> dict:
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
        existing = {int(r[0]) for r in conn.execute(
            f"SELECT crop_id FROM house_voters WHERE import_id IN ({placeholders})", ids
        ).fetchall()}
    if not rows:
        raise ValueError("নির্বাচিত তালিকায় কোনো ভোটার ক্রপ পাওয়া যায়নি")
    extracted = inserted = skipped = 0
    tesseract_available = bool(shutil.which("tesseract"))
    documents = {}
    ocr_pages = {}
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
            geometry = json.loads(row["crop_geometry"] or "{}")
            page_index = int(row["page_num"]) - 1
            if page_index < 0 or page_index >= len(pdf):
                skipped += 1
                continue
            page = pdf[page_index]
            bounds = page.rect
            rect = fitz.Rect(
                bounds.x0 + float(geometry.get("x", 0)) * bounds.width,
                bounds.y0 + float(geometry.get("y", 0)) * bounds.height,
                bounds.x0 + (float(geometry.get("x", 0)) + float(geometry.get("w", 1))) * bounds.width,
                bounds.y0 + (float(geometry.get("y", 0)) + float(geometry.get("h", 1))) * bounds.height,
            ) & bounds
            raw = page.get_text("text", clip=rect, sort=True).strip()
            fallback_serial = str(row["original_serial"] or "")
            parsed = _parse_record(raw, fallback_serial)
            required_fields = ("name", "voter_no", "father", "mother", "occupation", "birth_date", "address")
            parsed_count = sum(bool(parsed.get(field)) for field in required_fields)
            confidence = 100.0 if raw else 0.0
            source_type = "pdf-text"
            # Some PDFs contain broken font maps: extracted text is non-empty but not readable.
            # In that case use one OCR pass per page and merge only fields missing from text extraction.
            if tesseract_available and (not raw or parsed_count < 5):
                ocr_key = (source, page_index)
                if ocr_key not in ocr_pages:
                    ocr_pages[ocr_key] = _ocr_page_words(page)
                ocr_raw, confidence = _ocr_words_in_rect(ocr_pages[ocr_key][0], rect)
                ocr_parsed = _parse_record(ocr_raw, fallback_serial)
                ocr_count = sum(bool(ocr_parsed.get(field)) for field in required_fields)
                if ocr_count > parsed_count:
                    # Prefer the OCR parse as a whole when it recognizes more labeled fields;
                    # mixing fragments from a broken PDF font map can silently corrupt names.
                    parsed = ocr_parsed
                    if fallback_serial:
                        parsed["serial"] = fallback_serial
                    raw = (raw + "\n[OCR]\n" + ocr_raw).strip() if raw else ocr_raw
                    source_type = "pdf-text+ocr" if parsed_count else "tesseract-page"
                elif not raw:
                    raw = ocr_raw
                    source_type = "tesseract-page"
            elif not raw:
                source_type = "needs-ocr"
            parsed["house_name"] = _house_from_address(parsed.get("address", ""))
            with get_conn() as conn:
                cur = conn.execute("""
                    INSERT OR IGNORE INTO house_voters
                    (crop_id, import_id, serial, name, voter_no, father, mother, occupation,
                     birth_date, address, house_name, raw_text, confidence, source_type, verified)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)
                """, (
                    crop_id, int(row["import_id"]), parsed["serial"], parsed["name"],
                    parsed["voter_no"], parsed["father"], parsed["mother"], parsed["occupation"],
                    parsed["birth_date"], parsed["address"], parsed["house_name"], raw,
                    round(confidence, 1), source_type
                ))
                if cur.rowcount == 1:
                    inserted += 1
            extracted += 1
    finally:
        for pdf in documents.values():
            pdf.close()
    return {
        "processed": extracted, "inserted": inserted, "already_exists": skipped,
        "tesseract_available": tesseract_available,
        "message": ("PDF-এর text layer থেকে তথ্য পড়া হয়েছে।" if not tesseract_available
                    else "PDF text layer এবং প্রয়োজনীয় ক্ষেত্রে Bengali OCR ব্যবহার করা হয়েছে।")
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
    if not values[0] or not values[1] or not values[2] or not values[8]:
        raise ValueError("ক্রমিক, নাম, ভোটার নম্বর ও বাড়ির নাম পূরণ করুন")
    voter_digits = re.sub(r"[^0-9]", "", values[2].translate(BN_DIGITS))
    if len(voter_digits) not in {10, 13, 17}:
        raise ValueError("ভোটার নম্বর ১০, ১৩ অথবা ১৭ সংখ্যার হতে হবে; মূল PDF দেখে যাচাই করুন")
    verified = 1 if bool(params.get("verified")) else 0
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
    unverified = [r for r in records if not int(r["verified"])]
    if unverified:
        raise ValueError(f"{len(unverified)} জন ভোটারের তথ্য এখনো যাচাই করা হয়নি। সব রেকর্ড যাচাই করে Verified করুন।")
    missing = [r for r in records if not all(str(r.get(k) or "").strip() for k in FIELDS)]
    if missing:
        raise ValueError(f"{len(missing)} জনের তথ্য অসম্পূর্ণ। আগে তথ্য পূরণ করুন।")

    # A house name may recur in another ward/union; include the full locality
    # in the grouping key so unrelated households are never merged.
    groups = defaultdict(list)
    for record in records:
        group_key = (
            _clean(record["district"]), _clean(record["upazila"]),
            _clean(record["union_name"]), _clean(record["ward"]),
            _clean(record["house_name"]),
        )
        groups[group_key].append(record)

    voter_numbers = defaultdict(list)
    for record in records:
        number = re.sub(r"[^0-9]", "", str(record["voter_no"]).translate(BN_DIGITS))
        if number:
            voter_numbers[number].append(record)
    duplicates = [items for items in voter_numbers.values() if len(items) > 1]
    if duplicates:
        sample = "; ".join(
            f"{items[0]['voter_no']} (সিরিয়াল {', '.join(str(x['serial']) for x in items[:5])})"
            for items in duplicates[:5]
        )
        raise ValueError("একই ভোটার নম্বর একাধিকবার পাওয়া গেছে। Word Export বন্ধ: " + sample)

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
            vals = [rec["serial"], rec["name"], rec["voter_no"], rec["father"],
                    rec["mother"], rec["occupation"], rec["birth_date"], rec["address"]]
            for idx, val in enumerate(vals):
                table.columns[idx].width = widths[idx]
                cells[idx].width = widths[idx]
                align = WD_ALIGN_PARAGRAPH.CENTER if idx in (0, 2, 6) else WD_ALIGN_PARAGRAPH.LEFT
                cell_text(cells[idx], val, False, 7.0, align)
            row_properties = table.rows[-1]._tr.get_or_add_trPr()
            row_properties.append(OxmlElement("w:cantSplit"))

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
    return {"output_path": destination, "total_voters": len(records), "total_houses": len(groups)}
