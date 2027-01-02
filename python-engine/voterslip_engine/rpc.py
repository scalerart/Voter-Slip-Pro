import os
import shutil
import hashlib
import json
import re
from pathlib import Path
import fitz
from PIL import Image
from .db import (
    init_db, get_conn, CROPS_DIR, get_setting, set_setting, APP_DIR,
    backup_database, restore_database,
)
from .importer import import_voter_pdf, preview_voter_pdf, preview_crop_samples, preview_voter_crop
from .generate import generate_slips_pdf, generate_batch_pdfs
from .house_word import extract_records as extract_house_records, get_records as get_house_records, get_records_page as get_house_records_page, get_record_source as get_house_record_source, save_record as save_house_record, export_house_word
from .bulk_import import bulk_import_folder
from .digits import bengali_digits

init_db()

def handle_request(method: str, params: dict):
    if method == "ping":
        return {"ok": True}

    if method == "bulk_import_folder":
        return bulk_import_folder(params.get("folder_path", ""),
            skip_first_page=bool(params.get("skip_first_page", True)),
            dpi=int(params.get("dpi", 155)))

    if method == "extract_house_voters":
        return extract_house_records(params.get("import_ids", []), force=bool(params.get("force", False)), after_crop_id=int(params.get("after_crop_id", 0)), batch_size=int(params.get("batch_size", 120)))

    if method == "get_house_voters":
        return get_house_records(params.get("import_ids"), include_raw_text=bool(params.get("include_raw_text", False)))

    if method == "get_house_voters_page":
        return get_house_records_page(
            params.get("import_ids"),
            offset=int(params.get("offset", 0)),
            limit=int(params.get("limit", 30)),
            search=str(params.get("search", "")),
        )

    if method == "get_house_voter_source":
        return get_house_record_source(int(params.get("id", 0)))

    if method == "save_house_voter":
        return save_house_record(params)

    if method == "export_house_word":
        # The UI performs extraction through bounded, progress-reporting RPC
        # calls before invoking Word export. Avoid repeating a full 50k-row
        # extraction scan inside this single export request. Legacy callers
        # retain the safe auto-extraction path unless they confirm completion.
        selected_ids = params.get("import_ids") or []
        if selected_ids and not bool(params.get("extraction_complete", False)):
            cursor = 0
            while True:
                extraction = extract_house_records(selected_ids, force=False, after_crop_id=cursor, batch_size=30)
                if not extraction.get("has_more"):
                    break
                next_cursor = int(extraction.get("last_crop_id", cursor))
                if next_cursor <= cursor:
                    raise RuntimeError("Word export extraction stopped before all voter records were processed")
                cursor = next_cursor
        result = export_house_word(params.get("output_path", ""), selected_ids or None)
        # Preserve the exporter QA result; never overwrite review warnings.
        return result

    if method == "get_settings":
        return {
            "storage_root": get_setting("storage_root", os.path.join(APP_DIR, "data")),
            "font_family": os.path.basename(get_setting("pdf_font_path", "") or "NotoSansBengali-Regular.ttf"),
            "pdf_font_path": get_setting("pdf_font_path", ""),
            "quality_dpi": int(get_setting("quality_dpi", "100")),
            "default_page_size": get_setting("default_page_size", "A4"),
            "default_orientation": get_setting("default_orientation", "auto"),
            "default_per_page": int(get_setting("default_per_page", "4")),
            "default_print_mode": get_setting("default_print_mode", "normal"),
        }


    if method == "select_builtin_pdf_font":
        font_files = {
            "hind": "HindSiliguri-Regular.ttf",
            "noto_sans": "NotoSansBengali-Regular.ttf",
            "bold": "NotoSansBengali-Bold.ttf",
            "noto_serif": "NotoSerifBengali-Regular.ttf",
            "baloo": "BalooDa2.ttf",
            "tiro": "TiroBangla-Regular.ttf",
            "kalpurush": "Kalpurush.ttf",
        }
        font_key = str(params.get("font_key", "noto_sans"))
        if font_key not in font_files:
            raise ValueError("সমর্থিত বাংলা ফন্ট নির্বাচন করুন")
        filename = font_files[font_key]
        bundled_font = Path(__file__).resolve().parent / "fonts" / filename
        if not bundled_font.is_file():
            raise FileNotFoundError(f"{filename} ফন্টটি পাওয়া যায়নি। Setup চালিয়ে Font Pack ইনস্টল করুন।")
        font_dir = Path(APP_DIR) / "fonts"
        font_dir.mkdir(parents=True, exist_ok=True)
        target_font = font_dir / filename
        if not target_font.exists() or target_font.stat().st_size != bundled_font.stat().st_size:
            shutil.copy2(bundled_font, target_font)
        set_setting("pdf_font_path", str(target_font))
        return {"font_path": str(target_font), "font_name": filename, "saved": True}

    if method == "set_pdf_font":
        source = Path(str(params.get("font_path", "")).strip()).expanduser().resolve()
        if not source.is_file() or source.suffix.lower() not in {".ttf", ".otf"}:
            raise ValueError("PDF ফন্ট হিসেবে একটি বৈধ TTF বা OTF ফাইল নির্বাচন করুন")
        if source.stat().st_size > 30 * 1024 * 1024:
            raise ValueError("ফন্ট ফাইল ৩০ MB-এর বেশি হতে পারবে না")
        font_dir = Path(APP_DIR) / "fonts"
        font_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
        target = font_dir / f"custom-{digest}{source.suffix.lower()}"
        if not target.exists():
            shutil.copy2(source, target)
        set_setting("pdf_font_path", str(target))
        return {"font_path": str(target), "font_name": source.name, "saved": True}

    if method == "save_pdf_settings":
        quality_dpi = int(params.get("quality_dpi", 100))
        page_size = str(params.get("default_page_size", "A4")).upper()
        orientation = str(params.get("default_orientation", "auto")).lower()
        per_page = int(params.get("default_per_page", 4))
        print_mode = str(params.get("default_print_mode", "normal")).strip().lower().replace("-", "_")
        if quality_dpi not in {75, 100, 150, 200, 300}:
            raise ValueError("PDF মান 75, 100, 150, 200 অথবা 300 DPI হতে হবে")
        if page_size not in {"A4", "LEGAL", "LETTER"}:
            raise ValueError("অসমর্থিত পেজ সাইজ")
        if orientation not in {"auto", "portrait", "landscape"}:
            raise ValueError("অসমর্থিত পেজ অভিমুখ")
        if per_page not in {1, 2, 4, 6, 8, 10}:
            raise ValueError("প্রতি পৃষ্ঠায় স্লিপের সংখ্যা সঠিক নয়")
        if print_mode not in {"normal", "cut_stack"}:
            raise ValueError("Print mode Normal অথবা Cut & Stack হতে হবে")
        with get_conn() as conn:
            conn.executemany(
                "INSERT INTO app_settings(key,value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                [
                    ("quality_dpi", str(quality_dpi)),
                    ("default_page_size", page_size),
                    ("default_orientation", orientation),
                    ("default_per_page", str(per_page)),
                    ("default_print_mode", print_mode),
                ],
            )
        return {"saved": True}

    if method == "backup_database":
        return backup_database(params["output_path"])

    if method == "restore_database":
        result = restore_database(params["input_path"])
        init_db()
        return result

    if method == "set_storage_root":
        root = str(params.get("storage_root", "")).strip()
        if not root:
            raise ValueError("সংরক্ষণের ড্রাইভ/ফোল্ডার নির্বাচন করুন")
        path = Path(root).expanduser().resolve()
        path.mkdir(parents=True, exist_ok=True)
        if not path.is_dir():
            raise ValueError("নির্বাচিত সংরক্ষণ ফোল্ডারটি ব্যবহারযোগ্য নয়")
        set_setting("storage_root", str(path))
        return {"storage_root": str(path), "saved": True}

    if method == "get_stats":
        with get_conn() as conn:
            imp_count = conn.execute("SELECT COUNT(*) FROM imports").fetchone()[0]
            crop_count = conn.execute("SELECT COALESCE(SUM(total_crops), 0) FROM imports").fetchone()[0]
            cand_count = conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
            job_count = conn.execute("SELECT COUNT(*) FROM export_jobs").fetchone()[0]
            return {"imports": imp_count, "crops": crop_count, "candidates": cand_count, "exports": job_count}

    if method == "get_export_jobs":
        with get_conn() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM export_jobs ORDER BY id DESC LIMIT 100"
            ).fetchall()]

    if method == "record_export_job":
        output_path = str(params.get("output_path", "")).strip()
        if not output_path or not os.path.isfile(output_path):
            raise FileNotFoundError("Export PDF ফাইল পাওয়া যায়নি; History-তে সংরক্ষণ করা হয়নি")
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO export_jobs(candidate_id,candidate_name,template_name,output_path,total_slips,total_pages,print_mode) VALUES(?,?,?,?,?,?,?)",
                (int(params.get("candidate_id",0)), str(params.get("candidate_name","")),
                 str(params.get("template_name","")), output_path, int(params.get("total_slips",0)),
                 int(params.get("total_pages",0)), str(params.get("print_mode","normal")))
            )
            return {"id": cur.lastrowid, "saved": True}

    if method in ("delete_imports", "delete_export_jobs"):
        single = method[:-1]
        deleted, failed = 0, []
        for item in [int(i) for i in params.get("ids", [])]:
            try:
                handle_request(single, {"id": item, "delete_file": params.get("delete_file", True)})
                deleted += 1
            except Exception as exc:
                failed.append({"id": item, "error": str(exc)})
        return {"deleted": deleted, "failed": failed}

    if method == "delete_export_job":
        job_id = int(params["id"])
        delete_file = bool(params.get("delete_file", True))
        with get_conn() as conn:
            row = conn.execute("SELECT output_path FROM export_jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                raise ValueError("PDF Job পাওয়া যায়নি")
            conn.execute("DELETE FROM export_jobs WHERE id=?", (job_id,))
        removed_file = False
        output_path = str(row["output_path"] or "")
        if delete_file and output_path and os.path.isfile(output_path):
            try:
                os.remove(output_path)
                removed_file = True
            except OSError as exc:
                raise OSError(f"Job মুছে গেছে, কিন্তু PDF ফাইল মুছতে পারেনি: {exc}")
        return {"deleted": True, "file_deleted": removed_file}

    if method == "search_voter_serial":
        raw = str(params.get("serial", "")).strip()
        trans = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
        digits = re.sub(r"[^0-9]", "", raw.translate(trans))
        if not digits:
            return []
        normalized = digits.lstrip("0") or "0"
        with get_conn() as conn:
            rows = conn.execute("""
                SELECT c.id AS crop_id, c.original_serial, c.page_num, c.crop_geometry,
                       i.id AS import_id, i.file_name, i.source_path, i.district, i.upazila,
                       i.union_name, i.ward, i.polling_center, i.voter_area, i.gender
                FROM voter_crops c JOIN imports i ON i.id=c.import_id
                WHERE TRIM(COALESCE(c.original_serial,'')) <> ''
                ORDER BY i.id DESC, c.slot_index ASC
            """)
            results=[]
            for row in rows:
                value=re.sub(r"[^0-9]", "", str(row["original_serial"] or "").translate(trans))
                if (value.lstrip("0") or "0") == normalized:
                    results.append(dict(row))
                    if len(results) >= 50: break
        return results

    if method == "preview_voter_serial":
        crop_id = int(params["crop_id"])
        with get_conn() as conn:
            row = conn.execute("""
                SELECT c.original_serial, c.page_num, c.crop_geometry, i.source_path
                FROM voter_crops c JOIN imports i ON i.id=c.import_id WHERE c.id=?
            """, (crop_id,)).fetchone()
        if not row:
            raise ValueError("ভোটার সিরিয়াল রেকর্ড পাওয়া যায়নি")
        return {
            "serial": str(row["original_serial"] or ""),
            "page_num": int(row["page_num"]),
            "data_url": preview_voter_crop(str(row["source_path"]), int(row["page_num"]),
                                            json.loads(row["crop_geometry"] or "{}"), 200),
        }

    if method == "get_imports":
        with get_conn() as conn:
            rows = conn.execute("""
                SELECT i.*,
                    (SELECT COUNT(*) FROM voter_crops c
                     WHERE c.import_id=i.id AND TRIM(COALESCE(c.original_serial, '')) <> '') AS serial_verified_count,
                    (SELECT COUNT(*) FROM voter_crops c
                     WHERE c.import_id=i.id AND TRIM(COALESCE(c.original_serial, '')) = '') AS serial_unverified_count,
                    (SELECT COUNT(*) FROM (
                        SELECT original_serial FROM voter_crops c
                        WHERE c.import_id=i.id AND TRIM(COALESCE(c.original_serial, '')) <> ''
                        GROUP BY original_serial HAVING COUNT(*) > 1
                    )) AS duplicate_serial_count
                FROM imports i
                ORDER BY union_name, ward, polling_center, gender, id DESC
            """).fetchall()
            return [dict(r) for r in rows]

    if method == "update_import_metadata":
        import_id = int(params["import_id"])
        values = (
            str(params.get("district", "")).strip(),
            str(params.get("upazila", "")).strip(),
            str(params.get("union_name", "")).strip(),
            bengali_digits(str(params.get("ward", "")).strip()),
            str(params.get("polling_center", "")).strip(),
            str(params.get("voter_area", "")).strip(),
            str(params.get("gender", "male")).strip().lower(),
            import_id,
        )
        if not all(values[:4]) or not values[5] or values[6] not in {"male", "female"}:
            raise ValueError("জেলা, উপজেলা, ইউনিয়ন, ওয়ার্ড ও ভোটার এলাকা পূরণ করুন")
        with get_conn() as conn:
            cur = conn.execute(
                "UPDATE imports SET district=?, upazila=?, union_name=?, ward=?, polling_center=?, voter_area=?, gender=? WHERE id=?",
                values,
            )
            if cur.rowcount != 1:
                raise ValueError("নির্বাচিত ভোটার তালিকা পাওয়া যায়নি")
        return {"updated": True, "import_id": import_id}

    if method == "get_import_crops":
        import_id = int(params["import_id"])
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT id, page_num, slot_index, original_serial, crop_geometry, "
                "manual_adjusted, image_path FROM voter_crops "
                "WHERE import_id=? ORDER BY page_num ASC, slot_index ASC",
                (import_id,)
            ).fetchall()
        return [dict(row) for row in rows]

    if method == "update_crop_geometry":
        """Persist crop coordinates only; never create per-voter image files."""
        crop_id = int(params["crop_id"])
        geometry = params.get("geometry")
        if not isinstance(geometry, dict):
            raise ValueError("ভোটার ক্রপের geometry সঠিক নয়")
        x = float(geometry["x"])
        y = float(geometry["y"])
        w = float(geometry["w"])
        h = float(geometry["h"])
        if not (0 <= x <= 1 and 0 <= y <= 1 and w > 0 and h > 0 and x + w <= 1 and y + h <= 1):
            raise ValueError("ক্রপের সীমা PDF পৃষ্ঠার বাইরে")
        with get_conn() as conn:
            row = conn.execute(
                "SELECT c.id, i.source_path FROM voter_crops c "
                "JOIN imports i ON i.id=c.import_id WHERE c.id=?", (crop_id,)
            ).fetchone()
            if not row:
                raise ValueError("ভোটার ক্রপ পাওয়া যায়নি")
            source_path = str(row["source_path"] or "")
            if not source_path or not os.path.isfile(source_path):
                raise FileNotFoundError("মূল ভোটার PDF পাওয়া যায়নি")
            conn.execute(
                "UPDATE voter_crops SET crop_geometry=?, manual_adjusted=1 WHERE id=?",
                (json.dumps({"x": x, "y": y, "w": w, "h": h}, ensure_ascii=False), crop_id),
            )
        return {"updated": True, "crop_id": crop_id, "image_saved": False}

    if method == "delete_import":
        with get_conn() as conn:
            row = conn.execute("SELECT file_hash, source_path FROM imports WHERE id = ?", (params["id"],)).fetchone()
            conn.execute("DELETE FROM imports WHERE id = ?", (params["id"],))
            if row:
                source_path = str(row["source_path"] or "")
                if source_path:
                    record_dir = Path(source_path).parent
                    # New imports keep original PDF and crop folder together.
                    if record_dir.name == row["file_hash"][:16]:
                        shutil.rmtree(record_dir, ignore_errors=True)
                    elif os.path.isfile(source_path):
                        try:
                            os.remove(source_path)
                        except OSError:
                            pass
            return {"deleted": True}

    if method == "preview_crop_samples":
        return preview_crop_samples(
            file_path=params["file_path"],
            skip_first_page=bool(params.get("skip_first_page", True)),
            sample_count=int(params.get("sample_count", 1)),
        )

    if method == "preview_voter_pdf":
        return preview_voter_pdf(
            file_path=params["file_path"],
            skip_first_page=bool(params.get("skip_first_page", True)),
            dpi=int(params.get("dpi", 100)),
            cols=int(params.get("cols", 0)),
            rows=int(params.get("rows", 0)),
            margin_top_pct=float(params.get("margin_top_pct", 0.08)),
            margin_bottom_pct=float(params.get("margin_bottom_pct", 0.06)),
            margin_left_pct=float(params.get("margin_left_pct", 0.03)),
            margin_right_pct=float(params.get("margin_right_pct", 0.03)),
        )

    if method == "export_import_pdf":
        with get_conn() as conn:
            row = conn.execute(
                "SELECT file_name, source_path FROM imports WHERE id = ?", (int(params["id"]),)
            ).fetchone()
        if not row:
            raise ValueError("ইম্পোর্ট রেকর্ড পাওয়া যায়নি")
        source_path = str(row["source_path"] or "")
        if not source_path or not os.path.isfile(source_path):
            raise FileNotFoundError("সংরক্ষিত মূল PDF পাওয়া যায়নি")
        output_path = str(params["output_path"])
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        shutil.copy2(source_path, output_path)
        return {"output_path": output_path, "file_name": row["file_name"]}

    if method == "import_pdf":
        return import_voter_pdf(
            file_path=params["file_path"],
            district=params["district"],
            upazila=params["upazila"],
            union_name=params["union_name"],
            ward=params["ward"],
            polling_center=params.get("polling_center", ""),
            voter_area=params["voter_area"],
            gender=params["gender"],
            cols=int(params.get("cols", 3)),
            rows=int(params.get("rows", 5)),
            skip_first_page=bool(params.get("skip_first_page", True)),
            dpi=int(params.get("dpi", 155)),
            crop_top_pct=float(params.get("crop_top_pct", 0.03)),
            crop_bottom_pct=float(params.get("crop_bottom_pct", 0.03)),
            crop_left_pct=float(params.get("crop_left_pct", 0.025)),
            crop_right_pct=float(params.get("crop_right_pct", 0.025)),
            auto_trim_crop=bool(params.get("auto_trim_crop", True)),
        )

    if method == "get_candidates":
        # Return candidate profiles in stable, newest-first order for the UI.
        # The renderer calls this during startup; omitting this RPC caused
        # Electron to report "Unknown method: get_candidates" on Import PDF.
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM candidates ORDER BY id DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    if method == "save_candidate":
        with get_conn() as conn:
            values = (
                params["name"], params.get("position", ""), params.get("symbol_name", ""),
                params.get("slogan_top", ""), params.get("slogan_bottom", ""),
                params.get("photo_path", ""), params.get("symbol_path", ""),
                params.get("template_path", ""), params.get("template_layout", "{}"),
                params.get("election_date", ""),
                params.get("election_title", ""), params.get("area_name", ""),
                params.get("party_line", ""), params.get("symbol_slogan", ""),
                params.get("printer_credit", ""), params.get("theme_accent", "#0f172a"),
                params.get("theme_soft", "#f1f5f9")
            )
            if not str(values[0]).strip():
                raise ValueError("প্রার্থীর নাম লিখুন")
            candidate_key = tuple(str(value or "").strip().casefold()
                                  for value in (values[0], values[1], values[2]))
            for existing in conn.execute(
                "SELECT id, name, position, symbol_name FROM candidates"
            ).fetchall():
                if params.get("id") and int(existing["id"]) == int(params["id"]):
                    continue
                existing_key = tuple(str(existing[field] or "").strip().casefold()
                                     for field in ("name", "position", "symbol_name"))
                if candidate_key == existing_key:
                    raise ValueError("একই নাম, পদবী ও প্রতীকের প্রার্থী আগে থেকেই রয়েছে")
            if params.get("id"):
                conn.execute("""UPDATE candidates SET name=?, position=?, symbol_name=?, slogan_top=?,
                    slogan_bottom=?, photo_path=?, symbol_path=?, template_path=?, template_layout=?,
                    election_date=?, election_title=?, area_name=?, party_line=?,
                    symbol_slogan=?, printer_credit=?, theme_accent=?, theme_soft=? WHERE id=?""",
                    (*values, int(params["id"])))
                return {"id": int(params["id"]), "updated": True}
            cur = conn.execute("""INSERT INTO candidates
                (name, position, symbol_name, slogan_top, slogan_bottom, photo_path, symbol_path,
                 template_path, template_layout, election_date, election_title,
                 area_name, party_line, symbol_slogan, printer_credit, theme_accent, theme_soft)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", values)
            return {"id": cur.lastrowid, "updated": False}

    if method == "delete_candidate":
        with get_conn() as conn:
            conn.execute("DELETE FROM candidates WHERE id = ?", (params["id"],))
            return {"deleted": True}

    if method == "generate_pdf":
        return generate_slips_pdf(
            import_id=int(params["import_id"]),
            candidate_id=int(params["candidate_id"]),
            output_path=params["output_path"],
            per_page=int(params.get("per_page", 4)),
            page_size_name=params.get("page_size", "A4"),
            polling_center=params.get("polling_center"),
            voter_area_override=params.get("voter_area"),
            ward_override=params.get("ward"),
            margin_mm=float(params.get("margin_mm", 5.0)),
            gap_mm=float(params.get("gap_mm", 2.0)),
            orientation=params.get("orientation", "auto"),
            quality_dpi=int(params.get("quality_dpi", get_setting("quality_dpi", "100"))),
            print_mode=params.get("print_mode", get_setting("default_print_mode", "normal")),
        )

    if method == "generate_batch_pdfs":
        return generate_batch_pdfs(
            import_ids=params.get("import_ids", []),
            candidate_id=int(params["candidate_id"]),
            output_dir=params["output_dir"],
            per_page=int(params.get("per_page", 4)),
            page_size_name=params.get("page_size", "A4"),
            # Batch mode is deliberately bound to each import's own metadata.
            # Single-PDF editor overrides must never leak across selected imports.
            polling_center_override=None,
            voter_area_override=None,
            ward_override=None,
            margin_mm=float(params.get("margin_mm", 5.0)),
            gap_mm=float(params.get("gap_mm", 2.0)),
            orientation=params.get("orientation", "auto"),
            quality_dpi=int(params.get("quality_dpi", get_setting("quality_dpi", "100"))),
            print_mode=params.get("print_mode", get_setting("default_print_mode", "normal")),
        )

    raise ValueError(f"Unknown method: {method}")
