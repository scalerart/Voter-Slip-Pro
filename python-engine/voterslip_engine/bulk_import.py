"""Folder-level voter PDF import with first-page metadata classification."""
from __future__ import annotations
import re, shutil, subprocess, tempfile, time
from pathlib import Path
import fitz
from .db import compute_file_hash, get_conn
from .importer import import_voter_pdf

_BN_DIGITS = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')
_LABELS = {
    'district': r'(?:জেলা|district)',
    'upazila': r'(?:উপজেলা|থানা|upazila)',
    'union_name': r'(?:ইউনিয়ন|ইউনিয়ন|union)',
    'ward': r'(?:ওয়ার্ড\s*(?:নং|নম্বর)?|ওয়ার্ড\s*(?:নং|নম্বর)?|ward\s*(?:no\.?)?)',
    'polling_center': r'(?:ভোট\s*কেন্দ্র|ভোটকেন্দ্র|কেন্দ্রের\s*নাম|polling\s*centre|polling\s*center)',
    'voter_area': r'(?:ভোটার\s*এলাকা|এলাকার\s*নাম|গ্রাম|মহল্লা|voter\s*area|village)',
}

def _clean(value: str) -> str:
    value = re.sub(r'\s+', ' ', str(value or '')).strip(' :-：।,;')
    return value[:160]

def _first_match(patterns: tuple[str, ...], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        if match:
            value = _clean(match.group(1))
            if value:
                return value
    return ''

def _label_value(text: str, label_pattern: str, stop_pattern: str = '') -> str:
    """Read a labelled value on the same or immediately following OCR line."""
    match = re.search(rf'(?i)(?<!\S)(?:{label_pattern})\s*[:：.।\-]?\s*([^\r\n]*)', text)
    if not match:
        return ''
    value = _clean(match.group(1))
    if stop_pattern and value:
        value = re.split(stop_pattern, value, maxsplit=1, flags=re.IGNORECASE)[0]
    if value:
        return _clean(value)
    tail = text[match.end():]
    for line in tail.splitlines():
        candidate = _clean(line)
        if not candidate:
            continue
        if re.match(r'(?i)^(?:সিটি|পৌরসভা|ক্যান্টনমেন্ট|ওয়ার্ড|ওয়ার্ড|ভোটার|সর্বমোট|মোট)\b', candidate):
            return ''
        return candidate
    return ''

def parse_first_page_metadata(text: str) -> dict:
    """Parse Bangladesh EC cover pages; ignore filenames and use page-one labels."""
    text = str(text or '').replace('\x00', '').translate(_BN_DIGITS)
    text = text.replace('ঃ', ':').replace('：', ':').replace('\u200c', '').replace('\u200d', '')
    normalized = re.sub(r'[ \t]+', ' ', text)
    found: dict[str, str] = {}

    district = _label_value(normalized, r'জেলা|district', r'\s+(?:উপজেলা|থানা)')
    if district:
        found['district'] = district

    upazila = _label_value(normalized, r'উপজেলা\s*/\s*থানা|উপজেলা|থানা|upazila',
        r'\s+(?:সিটি|পৌরসভা|city\s+corporation|ইউনিয়ন|ইউনিয়ন|ওয়ার্ড|ওয়ার্ড)')
    if upazila:
        found['upazila'] = upazila

    union_name = _label_value(normalized,
        r'(?:ইউনিয়ন|ইউনিয়ন)\s*/\s*(?:পৌর\s*)?(?:ওয়ার্ড|ওয়ার্ড)(?:\s*/\s*ক্যান্টনমেন্ট\s*বোর্ড)?|(?:ইউনিয়ন|ইউনিয়ন)',
        r'\s+(?:ক্যান্টনমেন্ট\s*বোর্ড|ওয়ার্ড\s*(?:নম্বর|নং)|ওয়ার্ড\s*(?:নম্বর|নং))')
    if union_name:
        found['union_name'] = union_name

    # EC ward labels sometimes wrap their explanatory text and the digit onto
    # separate lines. Capture the first one/two digit value after that label.
    ward_match = re.search(
        r'(?:ওয়ার্ড|ওয়ার্ড)\s*(?:নম্বর|নং)\s*(?:\([^\r\n)]*\)\s*)?[:：.\-]?\s*([০-৯0-9]{1,2})',
        normalized, flags=re.IGNORECASE)
    if not ward_match:
        ward_match = re.search(r'(?im)^\s*ওয়ার্ড\s*(?:নম্বর|নং)?\s*\r?\n+\s*([০-৯0-9]{1,2})', normalized)
    if ward_match:
        found['ward'] = ward_match.group(1).translate(_BN_DIGITS)

    # Gender must come from the list's explicit title/label, not from voter
    # totals: EC cover pages commonly mention both male and female counts.
    gender_value = _label_value(normalized, r'\b(?:লিঙ্গ|gender)\b')
    if gender_value:
        gender_value_low = gender_value.lower()
        if re.search(r'মহিলা|নারী|female', gender_value_low):
            found['gender'] = 'female'
        elif re.search(r'পুরুষ|male', gender_value_low):
            found['gender'] = 'male'
    if 'gender' not in found:
        # Prefer the explicit cover title, e.g. "ভোটার তালিকা - (পুরুষ)".
        title_match = re.search(
            r'(?im)^\s*(?:ভোটার\s*তালিকা|electoral\s*roll)[^\r\n]{0,60}?(পুরুষ|মহিলা|নারী|male|female)',
            normalized)
        if title_match:
            token = title_match.group(1).lower()
            found['gender'] = 'female' if token in {'মহিলা', 'নারী', 'female'} else 'male'
    if 'gender' not in found:
        # Accept a gender-only phrase only when the opposite gender is absent.
        has_female = bool(re.search(r'মহিলা|নারী\s*ভোটার|female\s*voter', normalized, re.I))
        has_male = bool(re.search(r'পুরুষ\s*ভোটার|male\s*voter', normalized, re.I))
        if has_female != has_male:
            found['gender'] = 'female' if has_female else 'male'

    area = _label_value(normalized, r'ভোটার\s*এলাকা|voter\s*area',
        r'\s+(?:সর্বমোট|ভোটার\s*এলাকার\s*নম্বর|মোট\s*পুরুষ)')
    if area:
        found['voter_area'] = area
    center = _label_value(normalized,
        r'ভোট\s*কেন্দ্র|ভোটকেন্দ্র|কেন্দ্রের\s*নাম|polling\s*cent(?:er|re)')
    if center:
        found['polling_center'] = center
    return {key: val for key, val in found.items() if val}

def _ocr_first_page(doc: fitz.Document, page_index: int = 0) -> tuple[str, str]:
    """Run two light cover-page OCR layouts and merge their labelled fields.

    PSM 6 usually reads the EC table rows (upazila/ward) better; PSM 11
    usually separates the district heading and union value more cleanly.
    """
    binary = shutil.which('tesseract')
    if not binary:
        return '', 'ocr-unavailable'
    with tempfile.TemporaryDirectory(prefix='voterslip-firstpage-') as tmp:
        image = Path(tmp) / 'first-page.png'
        doc[page_index].get_pixmap(matrix=fitz.Matrix(220 / 72, 220 / 72), alpha=False).save(str(image))
        parsed_results: dict[str, dict] = {}
        for psm in ('6', '11'):
            try:
                run = subprocess.run(
                    [binary, str(image), 'stdout', '-l', 'ben+eng', '--psm', psm],
                    capture_output=True, text=True, timeout=60, check=False,
                    encoding='utf-8', errors='replace')
            except (subprocess.TimeoutExpired, OSError):
                continue
            if run.returncode == 0 and run.stdout:
                parsed_results[psm] = parse_first_page_metadata(run.stdout)
        if not parsed_results:
            return '', 'ocr-failed'

        p6, p11 = parsed_results.get('6', {}), parsed_results.get('11', {})
        # Prefer the source that most reliably reads each field in EC cover pages.
        merged = {
            'district': p11.get('district') or p6.get('district'),
            'upazila': p6.get('upazila') or p11.get('upazila'),
            'union_name': p11.get('union_name') or p6.get('union_name'),
            'ward': p6.get('ward') or p11.get('ward'),
            'gender': p11.get('gender') or p6.get('gender'),
            'voter_area': p11.get('voter_area') or p6.get('voter_area'),
            'polling_center': p11.get('polling_center') or p6.get('polling_center'),
        }
        # Reject obvious OCR bleed from adjacent cover-page columns.
        for key in ('district', 'upazila', 'union_name'):
            value = merged.get(key) or ''
            if key == 'upazila' and re.search(r'সিটি|পৌরসভা|কর্পোরেশন|/', value):
                alternative = p6.get(key) if key != 'upazila' else p6.get('upazila')
                if alternative and not re.search(r'সিটি|পৌরসভা|কর্পোরেশন|/', alternative):
                    merged[key] = alternative
                else:
                    merged[key] = ''
            if key == 'union_name' and re.search(r'পৌর\s*eas|ক্যান্টনমেন্ট|ওয়ার্ড\s*নম্বর', value, re.I):
                alternative = p6.get(key)
                if alternative and not re.search(r'পৌর\s*eas|ক্যান্টনমেন্ট|ওয়ার্ড\s*নম্বর', alternative, re.I):
                    merged[key] = alternative
                else:
                    merged[key] = ''
        labels = {'district':'জেলা', 'upazila':'উপজেলা', 'union_name':'ইউনিয়ন',
                  'ward':'ওয়ার্ড নং', 'voter_area':'ভোটার এলাকা',
                  'polling_center':'ভোট কেন্দ্র'}
        lines = [f'{labels[key]}: {value}' for key, value in merged.items() if value and key in labels]
        if merged.get('gender'):
            lines.insert(0, 'ভোটার তালিকা - (' + ('পুরুষ' if merged['gender'] == 'male' else 'মহিলা') + ')')
        method = 'tesseract-psm6+11' if len(parsed_results) == 2 else f'tesseract-psm{next(iter(parsed_results))}'
        return '\n'.join(lines), method

def _read_first_page_text(pdf_path: Path) -> tuple[str, str]:
    # Exact glyph decoding first; OCR only when it cannot supply every field.
    try:
        from .glyph_decoder import open_decoded, reorder
        with open_decoded(pdf_path) as decoded:
            exact = reorder(decoded[0].get_text("text"))
        meta = parse_first_page_metadata(exact)
        if "\ue000" not in exact and all(meta.get(k) for k in ("district", "upazila", "union_name", "ward", "gender")):
            return exact, "pdf-glyph"
    except Exception:
        pass
    with fitz.open(pdf_path) as doc:
        if not doc.page_count:
            return '', 'empty'
        text = doc[0].get_text('text') or ''
        required = ('district', 'upazila', 'union_name', 'ward', 'gender')
        parsed = parse_first_page_metadata(text)
        if all(parsed.get(key) for key in required):
            return text, 'text-layer'
        ocr_text, method = _ocr_first_page(doc)
        if ocr_text:
            ocr_parsed = parse_first_page_metadata(ocr_text)
            if sum(bool(ocr_parsed.get(key)) for key in required) >= sum(bool(parsed.get(key)) for key in required):
                return ocr_text, method
        return text, method if method != 'ocr-failed' else 'text-layer-incomplete'

def bulk_import_folder(folder_path: str, skip_first_page: bool = True, dpi: int = 155) -> dict:
    root = Path(folder_path).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f'সঠিক ফোল্ডার পাওয়া যায়নি: {folder_path}')
    files = sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() == '.pdf')
    started = time.perf_counter()
    report = {'found': len(files), 'imported': 0, 'duplicates': 0, 'skipped': 0,
              'failed': 0, 'items': [], 'elapsed_sec': 0.0}
    for path in files:
        item = {'file_name': path.name, 'status': 'skipped'}
        try:
            digest = compute_file_hash(str(path))
            with get_conn() as conn:
                old = conn.execute('SELECT id, district, upazila, union_name, ward, gender FROM imports WHERE file_hash=?', (digest,)).fetchone()
            if old:
                report['duplicates'] += 1
                item.update(status='duplicate', message='আগেই ইম্পোর্ট করা হয়েছে', import_id=int(old['id']))
                report['items'].append(item); continue
            first_text, method = _read_first_page_text(path)
            meta = parse_first_page_metadata(first_text)
            required = ('district', 'upazila', 'union_name', 'ward', 'gender')
            missing = [key for key in required if not meta.get(key)]
            if missing:
                report['skipped'] += 1
                item.update(status='needs_metadata', missing=missing, detection=method,
                            message='প্রথম পাতায় প্রয়োজনীয় পরিচয় স্পষ্টভাবে শনাক্ত হয়নি; ভুল শ্রেণিবিন্যাস এড়াতে বাদ')
                report['items'].append(item); continue
            # Voter area is optional in the schema but required by legacy import validation.
            area = meta.get('voter_area') or meta['union_name']
            result = import_voter_pdf(
                file_path=str(path), district=meta['district'], upazila=meta['upazila'],
                union_name=meta['union_name'], ward=meta['ward'],
                polling_center=meta.get('polling_center', ''), voter_area=area,
                gender=meta['gender'], cols=0, rows=0, skip_first_page=skip_first_page, dpi=dpi)
            if result.get('duplicate'):
                report['duplicates'] += 1
                item.update(status='duplicate', message=result.get('message', 'আগেই ইম্পোর্ট করা হয়েছে'))
            else:
                report['imported'] += 1
                item.update(status='imported', import_id=result.get('import_id'),
                    district=meta['district'], upazila=meta['upazila'], union=meta['union_name'],
                    ward=meta['ward'], gender=meta['gender'], detection=method,
                    total_crops=result.get('total_crops', 0))
        except Exception as exc:
            report['failed'] += 1
            item.update(status='failed', message=str(exc)[:400])
        report['items'].append(item)
    report['elapsed_sec'] = round(time.perf_counter() - started, 2)
    return report
