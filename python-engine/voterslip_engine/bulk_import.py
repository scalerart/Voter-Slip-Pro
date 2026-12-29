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

def parse_first_page_metadata(text: str) -> dict:
    """Parse explicit first-page labels. Never infer geography from filename."""
    text = str(text or '').replace('\x00', '').translate(_BN_DIGITS)
    text = text.replace('ঃ', ':').replace('：', ':')
    labels = '|'.join(f'(?P<{key}>{pattern})' for key, pattern in _LABELS.items())
    # Capture each labelled value up to the next known label or line break.
    found = {}
    for key, pattern in _LABELS.items():
        m = re.search(rf'(?i)(?:^|[\s|,;])(?:{pattern})\s*[:：-]?\s*([^\r\n|;]+)', text)
        if m:
            value = _clean(m.group(1))
            # Remove any subsequent field label captured on the same line.
            for other in _LABELS.values():
                value = re.split(rf'(?i)\s+(?:{other})\s*[:：-]', value)[0]
            if value:
                found[key] = _clean(value)
    low = text.lower()
    if re.search(r'মহিলা\s*(?:ভোটার|তালিকা)?|নারী\s*ভোটার|female', low):
        found['gender'] = 'female'
    elif re.search(r'পুরুষ\s*(?:ভোটার|তালিকা)?|male\s*voter', low):
        found['gender'] = 'male'
    # A ward number may appear as a bare labelled numeral; normalize Bengali digits.
    if 'ward' in found:
        wm = re.search(r'\d{1,2}', found['ward'])
        found['ward'] = wm.group(0) if wm else found['ward']
    return found

def _read_first_page_text(pdf_path: Path) -> tuple[str, str]:
    with fitz.open(pdf_path) as doc:
        if not doc.page_count:
            return '', 'empty'
        text = doc[0].get_text('text') or ''
        if len(re.sub(r'\s', '', text)) >= 24:
            return text, 'text-layer'
        # OCR only the first page for classification. Use bundled/system Tesseract if present.
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
        with tempfile.TemporaryDirectory(prefix='voterslip-firstpage-') as tmp:
            image = Path(tmp) / 'first-page.png'
            pix.save(str(image))
            binary = shutil.which('tesseract')
            if not binary:
                return text, 'ocr-unavailable'
            try:
                run = subprocess.run([binary, str(image), 'stdout', '-l', 'ben+eng', '--psm', '6'],
                    capture_output=True, text=True, timeout=45, check=False,
                    encoding='utf-8', errors='replace')
                return (run.stdout or text), ('tesseract' if run.returncode == 0 else 'ocr-failed')
            except (subprocess.TimeoutExpired, OSError):
                return text, 'ocr-failed'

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
