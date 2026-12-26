"""Prepare on-demand crop assets and shared candidate data for HTML slip rendering."""
from __future__ import annotations
import os, json, tempfile, shutil
from collections import OrderedDict
from pathlib import Path
import fitz
from PIL import Image
from .db import get_conn, APP_DIR
from .layout import compute_cut_stack_print_indices


def list_templates():
    with get_conn() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT id,name,design_key,is_builtin FROM html_templates ORDER BY id"
        ).fetchall()]


def prepare_html_template_job(params: dict) -> dict:
    import_ids = list(dict.fromkeys(int(v) for v in params.get("import_ids", []) if int(v) > 0))
    if not import_ids and params.get("import_id"):
        import_ids = [int(params["import_id"])]
    if not import_ids:
        raise ValueError("HTML Template Export-এর জন্য ভোটার তালিকা নির্বাচন করুন")
    candidate_id = int(params["candidate_id"])
    per_page = int(params.get("per_page", 4))
    if per_page not in {1, 2, 4, 6, 8, 10}:
        raise ValueError("প্রতি পৃষ্ঠায় স্লিপের সংখ্যা সঠিক নয়")
    print_mode = str(params.get("print_mode", "normal")).replace("-", "_")
    if print_mode not in {"normal", "cut_stack"}:
        raise ValueError("Print mode সঠিক নয়")
    with get_conn() as conn:
        cand = conn.execute("SELECT * FROM candidates WHERE id=?", (candidate_id,)).fetchone()
        if not cand:
            raise ValueError("প্রার্থী পাওয়া যায়নি")
        template_id = int(cand["html_template_id"] or 1)
        template = conn.execute("SELECT * FROM html_templates WHERE id=?", (template_id,)).fetchone()
        if not template:
            raise ValueError("নির্বাচিত HTML Template পাওয়া যায়নি")
        imports = conn.execute(
            f"SELECT * FROM imports WHERE id IN ({','.join('?' for _ in import_ids)}) ORDER BY id",
            import_ids
        ).fetchall()
        if len(imports) != len(import_ids):
            raise ValueError("এক বা একাধিক ভোটার তালিকা পাওয়া যায়নি")
        all_rows = []
        for imp in imports:
            rows = conn.execute(
                "SELECT page_num,slot_index,original_serial,crop_geometry FROM voter_crops "
                "WHERE import_id=? ORDER BY slot_index ASC", (imp["id"],)
            ).fetchall()
            if print_mode == "cut_stack":
                order = compute_cut_stack_print_indices(len(rows), per_page)
                rows = [rows[i] for i in order]
            for row in rows:
                all_rows.append((dict(imp), dict(row)))
    job_dir = Path(tempfile.mkdtemp(prefix="voterslip-html-", dir=APP_DIR))
    records = []
    doc_cache = {}
    # Keep only two rendered source pages in memory; a 111-page PDF must not
    # retain hundreds of megabytes while temporary voter crops are exported.
    page_cache = OrderedDict()
    dpi = max(90, min(180, int(params.get("quality_dpi", 150))))
    try:
        for index, (imp, row) in enumerate(all_rows):
            source_path = str(imp.get("source_path") or "")
            if not source_path or not os.path.isfile(source_path):
                raise FileNotFoundError(f"মূল PDF পাওয়া যায়নি: {imp.get('file_name','')}")
            if source_path not in doc_cache:
                doc_cache[source_path] = fitz.open(source_path)
            doc = doc_cache[source_path]
            page_no = int(row["page_num"]) - 1
            if page_no < 0 or page_no >= len(doc):
                raise ValueError(f"PDF পৃষ্ঠা পাওয়া যায়নি: {row['page_num']}")
            key = (source_path, page_no)
            if key in page_cache:
                page_image = page_cache.pop(key)
                page_cache[key] = page_image
            else:
                page = doc[page_no]
                scale = dpi / 72.0
                pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False, annots=False)
                page_image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                page_cache[key] = page_image
                if len(page_cache) > 2:
                    _, old_image = page_cache.popitem(last=False)
                    old_image.close()
            geometry = json.loads(row.get("crop_geometry") or "{}")
            x0 = max(0, int(page_image.width * float(geometry.get("x", 0))))
            y0 = max(0, int(page_image.height * float(geometry.get("y", 0))))
            x1 = min(page_image.width, int(page_image.width * (float(geometry.get("x", 0)) + float(geometry.get("w", 1)))) )
            y1 = min(page_image.height, int(page_image.height * (float(geometry.get("y", 0)) + float(geometry.get("h", 1)))) )
            if x1 <= x0 or y1 <= y0:
                raise ValueError(f"ভোটার {index + 1}-এর Crop Geometry ভুল")
            crop = page_image.crop((x0, y0, x1, y1))
            crop_path = job_dir / f"voter-{index+1:06d}.jpg"
            crop.save(crop_path, "JPEG", quality=90, optimize=True, progressive=True)
            crop.close()
            records.append({
                "voterSerial": str(row.get("original_serial") or ""),
                "voterName": "", "voterNo": "", "voterFather": "", "voterMother": "",
                "voterOccupation": "", "voterDob": "", "voterAddress": "",
                "cropPath": str(crop_path),
                "pollingCenter": str(imp.get("polling_center") or ""),
                "voterArea": str(imp.get("voter_area") or ""),
                "wardNo": str(imp.get("ward") or ""),
            })
        candidate = {key: (cand[key] if key in cand.keys() else "") for key in (
            "name", "position", "symbol_name", "slogan_top", "slogan_bottom", "photo_path",
            "symbol_path", "election_date", "election_title", "area_name", "party_line",
            "symbol_slogan", "printer_credit", "theme_accent", "theme_soft"
        )}
        if not candidate.get("area_name") and imports:
            candidate["area_name"] = str(imports[0]["union_name"] or "")
        if candidate.get("election_date"):
            raw_date = str(candidate["election_date"])
            import re
            match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw_date)
            if match:
                year, month, day = match.groups()
                candidate["election_date"] = f"{day}-{month}-{year}".translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
        return {
            "job_dir": str(job_dir), "records": records, "candidate": candidate,
            "template_id": template_id, "design_key": int(template["design_key"]),
            "template_name": str(template["name"]), "per_page": per_page,
            "page_size": str(params.get("page_size", "A4")),
            "orientation": str(params.get("orientation", "portrait")),
            "print_mode": print_mode,
        }
    except Exception:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    finally:
        for image in page_cache.values():
            image.close()
        for doc in doc_cache.values():
            doc.close()


def cleanup_html_template_job(job_dir: str):
    path = Path(str(job_dir or "")).resolve()
    root = Path(APP_DIR).resolve()
    if path.parent != root or not path.name.startswith("voterslip-html-"):
        raise ValueError("Invalid HTML render job path")
    shutil.rmtree(path, ignore_errors=True)
    return {"cleaned": True}
