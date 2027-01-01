"""Verified, house-wise voter register extraction and Word export."""
from __future__ import annotations

import os
import re
import json
import shutil
import subprocess
import tempfile
import time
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
from .digits import bengali_digits

FIELDS = ("serial", "name", "voter_no", "father", "mother", "occupation", "birth_date", "address", "house_name")
LABELS = {
    "name": r"(?:নাম|নামঃ)\s*[:：]?\s*",
    "voter_no": r"(?:ভোটার\s*(?:নং|নম্বর|আইডি))\s*[:：]?\s*",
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


_HOUSE_NUMBER_ONLY = re.compile(
    r"^(?:(?:বাড়ি|বাড়ি|বাড়ী|বাড়ী|ঘর|হোল্ডিং|হাউস)\s*"
    r"(?:(?:নং|নম্বর|নাম্বার)\s*)?[-:#：]?\s*"
    r"[০-৯0-9A-Za-z/-]+)$",
    re.IGNORECASE,
)

def _is_house_number_address(address: str) -> bool:
    """True when the first address segment is a numbered house, not a named bari."""
    address = _clean(address)
    if not address:
        return False
    first = re.split(r"[,،;；|]", address, maxsplit=1)[0].strip()
    return bool(_HOUSE_NUMBER_ONLY.fullmatch(re.sub(r"\s+", " ", first)))

def _house_from_address(address: str) -> str:
    address = _clean(address)
    if not address:
        return ""
    first = re.split(r"[,،;；|]", address, maxsplit=1)[0].strip()
    # Keep numbered-house identifiers in the address column; do not treat
    # "বাড়ি নং ১২" as a named household.
    if _is_house_number_address(address):
        return ""
    return first or address


_HOUSE_PREFIX = re.compile(r"^(?:বাড়ি|বাড়ি|বাড়ী|বাড়ী|ঘর|হোল্ডিং|হাউস)\s*(?:(?:নং|নম্বর|নাম্বার)\s*)?[-:#：]?\s*", re.I)
_HOUSE_SUFFIX = re.compile(r"\s*(?:বাড়ি|বাড়ি|বাড়ী|বাড়ী|এর\s+বাড়ি|র\s+বাড়ি)$", re.I)
_HOUSE_SPELLING = {
    "বাড়ী": "বাড়ি", "বাড়ী": "বাড়ি", "বাড়ি": "বাড়ি",
    "ব্যাপারী": "বেপারী", "বেপারী": "বেপারী",
    "পাটওয়ারী": "পাটওয়ারী", "পাটওয়ারী": "পাটওয়ারী",
    "হাওলাদার": "হাওলাদার", "হাওলাদারী": "হাওলাদার",
}


def _house_number_key(address: str) -> str:
    """Return a stable key for numbered houses; never collapse distinct numbers."""
    first = re.split(r"[,،;；|]", _clean(address), maxsplit=1)[0].strip()
    if not _is_house_number_address(first):
        return ""
    value = _HOUSE_PREFIX.sub("", first).strip().translate(BN_DIGITS).upper()
    value = re.sub(r"\s+", "", value)
    return value


def _normalize_house_name(value: str) -> str:
    """Normalize harmless Bengali spelling/format variants for household matching."""
    import unicodedata
    text = unicodedata.normalize("NFC", _clean(value)).casefold()
    text = text.replace("ঢ়", "ড়").replace("য়", "য়")
    text = re.sub(r"[.,;:：|()\[\]{}_\-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = _HOUSE_SUFFIX.sub("", text).strip()
    for source, target in _HOUSE_SPELLING.items():
        text = text.replace(source, target)
    # Normalize a possessive ending only on the final token (e.g. বেপারীর/বেপারী).
    words = text.split()
    if words and words[-1].endswith("র") and len(words[-1]) > 3:
        words[-1] = words[-1][:-1]
    return "".join(words)


def _house_names_match(left: str, right: str) -> bool:
    """Conservative fuzzy match: tolerate minor OCR/spelling drift, not shared surnames."""
    from difflib import SequenceMatcher
    a, b = _normalize_house_name(left), _normalize_house_name(right)
    if not a or not b:
        return False
    if a == b:
        return True
    # Require substantial whole-name similarity and a meaningful shared identity.
    ratio = SequenceMatcher(None, a, b).ratio()
    ignored = {"বাড়ি", "বাড়ী", "বাড়ি", "বাড়ী", "ঘর", "হোল্ডিং", "মোঃ", "মো", "মোসাঃ", "মোসাম্মৎ", "হাজী", "জনাব"}
    left_tokens = [w for w in re.findall(r"[\u0980-\u09FF]+", _clean(left)) if w not in ignored]
    right_tokens = [w for w in re.findall(r"[\u0980-\u09FF]+", _clean(right)) if w not in ignored]
    # The identifying first token must also agree; a shared surname alone is unsafe.
    if left_tokens and right_tokens and SequenceMatcher(None, left_tokens[0], right_tokens[0]).ratio() < 0.80:
        return False
    if min(len(a), len(b)) >= 9 and ratio >= 0.90:
        return True
    # Token-level comparison allows spacing variation but not a single shared family word.
    aw, bw = set(left_tokens), set(right_tokens)
    if len(aw) >= 2 and len(bw) >= 2:
        overlap = len(aw & bw) / max(len(aw), len(bw))
        return overlap >= 0.80 and ratio >= 0.84
    return False


def _house_match_block(value: str) -> str:
    """Return a conservative blocking key for fuzzy household matching."""
    ignored = {"বাড়ি", "বাড়ী", "বাড়ি", "বাড়ী", "ঘর", "হোল্ডিং",
               "মোঃ", "মো", "মোসাঃ", "মোসাম্মৎ", "হাজী", "জনাব"}
    tokens = [w for w in re.findall(r"[\u0980-\u09FF]+", _clean(value)) if w not in ignored]
    # _house_names_match also requires the first meaningful token to agree
    # closely. Blocking on its first two characters avoids comparing every
    # new household with every earlier household (quadratic behavior).
    return tokens[0][:2] if tokens else ""


def _group_house_records(records: list[dict]) -> list:
    """Group spelling variants under one canonical house, preserving numbered homes.

    Fuzzy comparisons are restricted to a locality + first-token block. This
    changes the common grouping path from O(houses^2) to near-linear behavior.
    """
    groups: dict[tuple, list] = {}
    labels: dict[tuple, str] = {}
    exact_names: dict[tuple, tuple] = {}
    fuzzy_blocks: dict[tuple, list] = defaultdict(list)
    # Stable source order makes canonical naming deterministic across runs.
    for record in records:
        locality = tuple(_clean(record.get(k, "")) for k in ("district", "upazila", "union_name", "ward"))
        address = _clean(record.get("address", ""))
        number = _house_number_key(address)
        house = _clean(record.get("house_name", ""))
        if number:
            key = (*locality, "number", number)
            label = f"বাড়ি নং {number.translate(EN_TO_BN)}"
        elif house:
            normalized = _normalize_house_name(house)
            exact_key = (*locality, normalized)
            key = exact_names.get(exact_key)
            if key is None:
                block = (*locality, _house_match_block(house))
                for candidate in fuzzy_blocks[block]:
                    if _house_names_match(house, labels[candidate]):
                        key = candidate
                        break
            if key is None:
                key = (*locality, "name", normalized)
                labels[key] = house
                fuzzy_blocks[(*locality, _house_match_block(house))].append(key)
            exact_names[exact_key] = key
            label = labels[key]
        else:
            # Unknown-house voters must not be silently merged into one household.
            key = (*locality, "unknown", str(record.get("id", record.get("crop_id", record.get("serial", "")))))
            label = "বাড়ির নাম/নম্বর উল্লেখ নেই"
        groups.setdefault(key, []).append(record)
        labels.setdefault(key, label)
    return [(labels[key], members) for key, members in groups.items()]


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
    """OCR a complete three-column voter page once with PSM 6.

    PSM 3 mis-assigned some mother/address rows across the three voter columns
    in the supplied Election Commission PDFs. PSM 6 preserves cell word boxes
    more reliably for this page layout.
    """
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
    if not parsed.get("house_name") and not _is_house_number_address(parsed.get("address", "")):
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
    # Tesseract confidence is a useful review signal, not a probability of
    # factual correctness. Cached page OCR keeps each word's original score.
    if ("ocr" in str(source_type).lower() or "tesseract" in str(source_type).lower()) and confidence < 45:
        warnings.append("OCR confidence কম; মূল PDF দেখে যাচাই করুন")
    # Deterministic structural score only; it is not an OCR probability or
    # proof that names/IDs match the Election Commission master database.
    fields = ("serial", "name", "voter_no", "father", "mother", "occupation", "birth_date", "address", "house_name")
    present = sum(bool(_clean(parsed.get(k, ""))) for k in fields)
    score = round((present / len(fields)) * 80 + (20 if not warnings else 0))
    return min(100, score), warnings


def extract_records(import_ids: list[int], force: bool = False, after_crop_id: int = 0, batch_size: int = 120) -> dict:
    """Extract all selected records, OCR once per page, then bulk-write to SQLite.

    Text-layer extraction is preferred. OCR supplements incomplete text-layer
    records. Database writes are batched to avoid opening a connection per voter.
    """
    started_at = time.perf_counter()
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
            WHERE i.id IN ({placeholders}) AND c.id > ?
            ORDER BY c.id
            LIMIT ?
        """, [*ids, max(0, int(after_crop_id)), max(20, min(300, int(batch_size)))]).fetchall()
        if force:
            conn.execute(f"DELETE FROM house_voters WHERE import_id IN ({placeholders})", ids)
            existing = set()
        else:
            # Only look up already-extracted IDs in this batch. Loading every
            # crop_id for a 50k-voter import on every batch is needless O(N^2)
            # memory/SQL work.
            batch_crop_ids = [int(r["crop_id"]) for r in rows]
            existing = set()
            if batch_crop_ids:
                batch_marks = ",".join("?" for _ in batch_crop_ids)
                existing = {int(r[0]) for r in conn.execute(
                    f"SELECT crop_id FROM house_voters WHERE crop_id IN ({batch_marks})",
                    batch_crop_ids
                ).fetchall()}
        # Restrict the OCR cache read to pages represented in this batch.
        # The former query loaded the entire selected import's word-box cache
        # into memory on every 120-record request.
        page_keys = sorted({(int(r["import_id"]), int(r["page_num"])) for r in rows})
        cache_rows = []
        if page_keys:
            cache_where = " OR ".join("(import_id=? AND page_num=?)" for _ in page_keys)
            cache_args = [value for pair in page_keys for value in pair]
            cache_rows = conn.execute(
                f"SELECT import_id, page_num, words_json FROM page_ocr_cache WHERE {cache_where}",
                cache_args
            ).fetchall()
    if not rows:
        if after_crop_id > 0:
            with get_conn() as conn:
                current = conn.execute(
                    f"SELECT COUNT(*), SUM(CASE WHEN verified=1 THEN 1 ELSE 0 END) FROM house_voters WHERE import_id IN ({placeholders})", ids
                ).fetchone()
            total = int(current[0] or 0)
            auto_checked_count = int(current[1] or 0)
            return {"processed": 0, "inserted": 0, "already_exists": 0, "total_records": total,
                    "auto_checked": auto_checked_count, "needs_attention": max(0, total-auto_checked_count),
                    "tesseract_available": bool(shutil.which("tesseract")), "cached_ocr_pages": 0,
                    "page_ocr_runs": 0, "crop_ocr_runs": 0, "elapsed_sec": round(time.perf_counter()-started_at, 2),
                    "last_crop_id": after_crop_id, "has_more": False,
                    "message": "নির্বাচিত তালিকার সব রেকর্ড প্রক্রিয়া সম্পন্ন হয়েছে।"}
        raise ValueError("নির্বাচিত তালিকায় কোনো ভোটার ক্রপ পাওয়া যায়নি")

    processed = skipped = 0
    pending = []
    page_ocr_runs = 0
    crop_ocr_runs = 0
    tesseract_available = bool(shutil.which("tesseract"))
    documents: dict[str, fitz.Document] = {}
    ocr_pages: dict[tuple[str, int], tuple[list[dict], float]] = {}
    cached_ocr = {}
    for cache_row in cache_rows:
        try:
            cached_ocr[(int(cache_row["import_id"]), int(cache_row["page_num"]))] = json.loads(cache_row["words_json"] or "[]")
        except (TypeError, ValueError, json.JSONDecodeError):
            # A damaged cache entry must trigger OCR again, not abort the job.
            continue
    new_ocr_cache: dict[tuple[int, int], list[dict]] = {}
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
                        page_ocr_runs += 1
                        new_ocr_cache[cache_key] = ocr_pages[key][0]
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

                # Performance policy: OCR the page once and reuse its cached word
                # boxes for every voter cell. Running Tesseract again on each
                # incomplete crop caused 2-3 process launches per voter and made
                # large lists appear frozen for many minutes. Incomplete fields
                # are retained with explicit warnings; focused crop OCR is kept
                # as a separate future/on-demand recovery operation, never an
                # automatic per-record pass during bulk extraction.
                best_score, best_warnings = _quality(parsed, confidence, source_type)
                # A single page OCR pass can miss small Bengali glyphs in a
                # dense three-column voter cell. Only low-quality cells get a
                # focused crop retry, so clean pages retain the fast page-cache
                # path while incomplete/invalid records receive extra recovery.
                needs_crop_retry = (
                    best_score < 80
                    or len(_digits(parsed.get("voter_no", ""))) not in {10, 12, 13, 17}
                    or (parsed.get("birth_date") and not _valid_date(parsed["birth_date"]))
                )
                if needs_crop_retry and tesseract_available:
                    crop_candidates = []
                    for crop_psm in (6, 11):
                        crop_text, crop_conf = _ocr_crop_text(page, rect, psm=crop_psm)
                        crop_ocr_runs += 1
                        if not crop_text.strip():
                            continue
                        crop_parsed = _parse_record(crop_text, fallback_serial)
                        if not text_is_corrupt:
                            # Preserve text-layer values; use focused OCR only
                            # to fill fields that the PDF text layer omitted.
                            for field in FIELDS:
                                if not _clean(crop_parsed.get(field, "")) and _clean(parsed.get(field, "")):
                                    crop_parsed[field] = parsed[field]
                        crop_parsed["serial"] = fallback_serial or crop_parsed.get("serial", "")
                        crop_parsed["house_name"] = _house_from_address(crop_parsed.get("address", "")) or _clean(crop_parsed.get("house_name", ""))
                        crop_score, crop_warnings = _quality(crop_parsed, crop_conf, "tesseract-crop")
                        crop_candidates.append((crop_score, crop_conf, crop_parsed, crop_text, crop_warnings))
                        # PSM 11 is a recovery layout; do not run it if PSM 6
                        # already produced a structurally complete candidate.
                        if crop_score >= 90 and not crop_warnings:
                            break
                    if crop_candidates:
                        crop_score, crop_conf, crop_parsed, crop_text, crop_warnings = max(
                            crop_candidates, key=lambda item: (item[0], item[1])
                        )
                        if crop_score > best_score or (crop_score == best_score and crop_conf > confidence):
                            parsed = crop_parsed
                            confidence = crop_conf
                            ocr_raw = (ocr_raw + "\n[FOCUSED OCR]\n" + crop_text).strip()
                            source_type += "+crop-recovery"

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

    # Persist page-level OCR word boxes so later extraction retries and Word
    # exports reuse the expensive OCR result instead of launching Tesseract again.
    if new_ocr_cache:
        with get_conn() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO page_ocr_cache (import_id, page_num, words_json, word_count) VALUES (?,?,?,?)",
                [(import_id, page_num, json.dumps(words, ensure_ascii=False), len(words))
                 for (import_id, page_num), words in new_ocr_cache.items()]
            )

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
        "page_ocr_runs": page_ocr_runs,
        "crop_ocr_runs": crop_ocr_runs,
        "elapsed_sec": round(time.perf_counter() - started_at, 2),
        "last_crop_id": int(rows[-1]["crop_id"]),
        "has_more": bool(len(rows) >= max(20, min(300, int(batch_size)))),
        "message": "ধাপে ধাপে তথ্য সংগ্রহ হয়েছে; একই পৃষ্ঠার OCR ফল পুনর্ব্যবহার ও ক্যাশে সংরক্ষণ করা হয়েছে।",
    }


def get_records(import_ids: list[int] | None = None, include_raw_text: bool = False) -> list[dict]:
    # Do not ship the often-large OCR source text for every voter to the React
    # renderer. It is fetched lazily only when the user opens a record's source
    # text panel.
    raw_column = ", h.raw_text" if include_raw_text else ""
    if import_ids:
        ids = sorted({int(v) for v in import_ids})
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        query = f"""
            SELECT h.id, h.crop_id, h.import_id, h.serial, h.name, h.voter_no,
                   h.father, h.mother, h.occupation, h.birth_date, h.address,
                   h.house_name, h.confidence, h.source_type, h.verified{raw_column},
                   c.page_num, c.slot_index, i.file_name, i.source_path,
                   i.district, i.upazila, i.union_name, i.ward,
                   i.polling_center, i.voter_area, i.gender
            FROM house_voters h JOIN imports i ON i.id=h.import_id
            JOIN voter_crops c ON c.id=h.crop_id
            WHERE h.import_id IN ({placeholders})
            ORDER BY h.import_id, h.serial
        """
        params = ids
    else:
        query = f"""
            SELECT h.id, h.crop_id, h.import_id, h.serial, h.name, h.voter_no,
                   h.father, h.mother, h.occupation, h.birth_date, h.address,
                   h.house_name, h.confidence, h.source_type, h.verified{raw_column},
                   c.page_num, c.slot_index, i.file_name, i.source_path,
                   i.district, i.upazila, i.union_name, i.ward,
                   i.polling_center, i.voter_area, i.gender
            FROM house_voters h JOIN imports i ON i.id=h.import_id
            JOIN voter_crops c ON c.id=h.crop_id
            ORDER BY i.district, i.upazila, i.union_name, i.ward, h.import_id, h.serial
        """
        params = []
    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]



def get_records_page(import_ids: list[int] | None = None, *, offset: int = 0, limit: int = 30, search: str = "") -> dict:
    """Return one bounded page of voter records plus database-side totals.

    The House-wise UI must not transfer all 50k records into the Electron
    renderer just to display 30 rows. Full records remain available to the
    document exporter through get_records().
    """
    offset = max(0, int(offset))
    limit = max(1, min(200, int(limit)))
    ids = sorted({int(value) for value in (import_ids or []) if int(value) > 0})
    if not ids:
        return {"items": [], "total": 0, "auto_checked": 0, "needs_attention": 0, "incomplete": 0}
    placeholders = ",".join("?" for _ in ids)
    params: list = list(ids)
    where = f"h.import_id IN ({placeholders})"
    term = str(search or "").strip()
    if term:
        # Search both Bengali and ASCII digit spellings so a user can type
        # either form regardless of how the source PDF stored the number.
        normalized_term = term.translate(BN_DIGITS)
        patterns = [f"%{term}%", f"%{normalized_term}%"]
        fields = ("h.serial", "h.name", "h.voter_no", "h.father", "h.mother", "h.house_name", "h.address")
        clauses = [f"{field} LIKE ?" for field in fields for _ in patterns]
        where += " AND (" + " OR ".join(clauses) + ")"
        params.extend(pattern for _field in fields for pattern in patterns)
    base = f"FROM house_voters h JOIN imports i ON i.id=h.import_id JOIN voter_crops c ON c.id=h.crop_id WHERE {where}"
    with get_conn() as conn:
        stats = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(CASE WHEN h.verified=1 THEN 1 ELSE 0 END),0), "
            "COALESCE(SUM(CASE WHEN h.serial='' OR h.name='' OR h.voter_no='' OR h.father='' "
            "OR h.mother='' OR h.occupation='' OR h.birth_date='' OR h.address='' THEN 1 ELSE 0 END),0) " + base,
            params
        ).fetchone()
        rows = conn.execute(
            "SELECT h.id, h.crop_id, h.import_id, h.serial, h.name, h.voter_no, "
            "h.father, h.mother, h.occupation, h.birth_date, h.address, h.house_name, "
            "h.confidence, h.source_type, h.verified, c.page_num, c.slot_index, "
            "i.file_name, i.source_path, i.district, i.upazila, i.union_name, i.ward, "
            "i.polling_center, i.voter_area, i.gender " + base +
            " ORDER BY h.import_id, h.serial LIMIT ? OFFSET ?",
            [*params, limit, offset]
        ).fetchall()
    total, checked, incomplete = (int(stats[0] or 0), int(stats[1] or 0), int(stats[2] or 0))
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "auto_checked": checked,
        "needs_attention": max(0, total - checked),
        "incomplete": incomplete,
    }

def get_record_source(record_id: int) -> dict:
    with get_conn() as conn:
        row = conn.execute("""
            SELECT h.id, h.raw_text, i.source_path
            FROM house_voters h JOIN imports i ON i.id=h.import_id
            WHERE h.id=?
        """, (int(record_id),)).fetchone()
    if not row:
        raise ValueError("ভোটার রেকর্ড পাওয়া যায়নি")
    return dict(row)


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
    missing = [
        r for r in records
        if not all(str(r.get(k) or "").strip() for k in FIELDS
                   if k != "house_name" or not _is_house_number_address(r.get("address", "")))
    ]

    # Merge minor OCR/spelling variants into one household. Locality remains part
    # of the key, numbered houses are keyed by their actual number, and unknown
    # houses remain separate to prevent accidental mass-merging.
    grouped = _group_house_records(records)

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
    set_font(subtitle.add_run(f"মোট ভোটার: {len(records)} জন  |  মোট বাড়ি: {len(grouped)}টি"), 9, True)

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

    for house, group_members in sorted(grouped, key=lambda item: sort_bengali(item[0])):
        members = sorted(group_members, key=lambda r: (
            int(re.sub(r"[^0-9]", "", str(r["serial"]).translate(BN_DIGITS)) or 0),
            str(r["serial"])
        ))
        heading = doc.add_paragraph()
        heading.paragraph_format.space_before = Pt(7)
        heading.paragraph_format.space_after = Pt(2)
        heading.paragraph_format.keep_with_next = True
        first_record = members[0]
        district = _clean(first_record.get("district", ""))
        upazila = _clean(first_record.get("upazila", ""))
        union_name = _clean(first_record.get("union_name", ""))
        ward = _clean(first_record.get("ward", ""))
        location = " / ".join(part for part in (district, upazila, union_name, f"ওয়ার্ড {bengali_digits(ward)}" if ward else "") if part)
        set_font(heading.add_run(f"বাড়ির নাম/নম্বর: {house}  |  মোট ভোটার: {len(members)} জন"), 9, True)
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
    return {"output_path": destination, "total_voters": len(records), "total_houses": len(grouped),
            "auto_checked": len(records) - len(unverified), "needs_attention": len(unverified),
            "incomplete_records": len(missing), "duplicate_voter_numbers": duplicate_count,
            "manual_verification_required": False, "unverified_records_included": len(unverified)}
