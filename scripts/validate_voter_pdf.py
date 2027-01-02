#!/usr/bin/env python3
"""Validate voter serial anchors and page layout in a text-layer voter PDF.

This is a structural QA tool only. It does not decode legacy Bengali font maps,
verify names/IDs against an authoritative register, or replace Bengali OCR.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python-engine"))
from voterslip_engine.importer import _text_voter_blocks  # noqa: E402
from voterslip_engine.house_word import _serial_sort_value  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", help="Path to source voter-list PDF")
    parser.add_argument("--expected-total", type=int, default=None,
                        help="Expected voter count printed on the PDF cover page")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()

    path = Path(args.pdf).expanduser().resolve()
    if not path.is_file():
        parser.error(f"PDF পাওয়া যায়নি: {path}")

    page_rows: list[dict] = []
    serials: list[int] = []
    with fitz.open(path) as pdf:
        total_pages = len(pdf)
        for page_index, page in enumerate(pdf):
            blocks = _text_voter_blocks(page)
            page_serials = [_serial_sort_value(serial) for _, serial in blocks]
            page_serials = [value for value in page_serials if value is not None]
            if blocks:
                page_rows.append({
                    "page": page_index + 1,
                    "records": len(blocks),
                    "first_serial": min(page_serials) if page_serials else None,
                    "last_serial": max(page_serials) if page_serials else None,
                })
                serials.extend(page_serials)

    counts = Counter(serials)
    duplicates = sorted(value for value, count in counts.items() if count > 1)
    missing = []
    if counts:
        missing = sorted(set(range(min(counts), max(counts) + 1)) - set(counts))
    result = {
        "file": path.name,
        "total_pages": total_pages,
        "voter_records_detected": len(serials),
        "unique_serials": len(counts),
        "duplicate_serials": duplicates,
        "missing_serials_between_min_and_max": missing,
        "expected_total": args.expected_total,
        "expected_total_matches": (len(serials) == args.expected_total) if args.expected_total is not None else None,
        "record_pages": page_rows,
        "structural_check_only": True,
        "note": "Legacy Bengali font text may still require OCR; this report validates serial anchors and layout only.",
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"PDF পৃষ্ঠা: {result['total_pages']}")
        print(f"শনাক্ত ভোটার রেকর্ড: {result['voter_records_detected']}")
        print(f"স্বতন্ত্র সিরিয়াল: {result['unique_serials']}")
        print(f"ডুপ্লিকেট সিরিয়াল: {len(duplicates)}")
        print(f"সিরিয়ালের ফাঁক: {len(missing)}")
        if args.expected_total is not None:
            print(f"প্রত্যাশিত মোট: {args.expected_total} | মিলেছে: {'হ্যাঁ' if result['expected_total_matches'] else 'না'}")
        for row in page_rows:
            print(f"পৃষ্ঠা {row['page']}: {row['records']} জন (সিরিয়াল {row['first_serial']}–{row['last_serial']})")
        print("সতর্কতা: এটি কাঠামোগত পরীক্ষা; বাংলা নাম/ঠিকানার সত্যতা যাচাই নয়।")
    return 0 if not duplicates and (args.expected_total is None or len(serials) == args.expected_total) else 2


if __name__ == "__main__":
    raise SystemExit(main())
