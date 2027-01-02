import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python-engine"))
from voterslip_engine import house_word
from voterslip_engine.db import ClosingSQLiteConnection


class HouseWordTests(unittest.TestCase):
    SAMPLE = """০০০১. নাম: মোঃ শাহ আলম
ভোটার নং: ৫১০৪০৬২৯৯৮৩৪
পিতা: মোঃ সুজা মিয়া
মাতা: শুকুরের নেছা
পেশা: কৃষক, জন্ম তারিখ: ১২/০৪/১৯৭২
ঠিকানা: রহিম উদ্দিন বেপারীর বাড়ী, চরবগা, রায়পুর, লক্ষ্মীপুর"""

    def test_parse_bengali_voter_fields_and_house_name(self):
        row = house_word._parse_record(self.SAMPLE, "০০০১")
        self.assertEqual(row["serial"], "০০০১")
        self.assertEqual(row["name"], "মোঃ শাহ আলম")
        self.assertEqual(row["voter_no"], "৫১০৪০৬২৯৯৮৩৪")
        self.assertEqual(row["father"], "মোঃ সুজা মিয়া")
        self.assertEqual(row["mother"], "শুকুরের নেছা")
        self.assertEqual(row["occupation"], "কৃষক")
        self.assertEqual(row["birth_date"], "১২/০৪/১৯৭২")
        self.assertEqual(row["house_name"], "রহিম উদ্দিন বেপারীর বাড়ী")




    def test_house_number_only_voters_are_groupable(self):
        self.assertTrue(house_word._is_house_number_address("বাড়ি নং ১২"))
        self.assertTrue(house_word._is_house_number_address("হোল্ডিং নম্বর-০৫"))
        self.assertFalse(house_word._is_house_number_address("রহিম উদ্দিন বেপারীর বাড়ী"))
        row = house_word._parse_record(
            "০০০১. নাম: আব্দুল করিম\\nভোটার নং: ৫১০৪০৬২৯৯৮৩৪\\n"
            "পিতা: পিতা\\nমাতা: মাতা\\nপেশা: কৃষক, জন্ম তারিখ: ১২/০৪/১৯৭২\\n"
            "ঠিকানা: বাড়ি নং ১২, চরবগা, রায়পুর", "০০০১")
        self.assertEqual(row["house_name"], "")
        _, warnings = house_word._quality(row, 95, "ocr")
        self.assertNotIn("বাড়ির নাম নির্ধারণ করা যায়নি", warnings)

    def test_house_spelling_variants_merge_into_one_household(self):
        records = [
            {"id": 1, "district": "লক্ষ্মীপুর", "upazila": "রায়পুর", "union_name": "সোনাপুর", "ward": "৭", "house_name": "রহিম উদ্দিন বেপারীর বাড়ী", "address": "রহিম উদ্দিন বেপারীর বাড়ী, চরবগা", "serial": "০০০১"},
            {"id": 2, "district": "লক্ষ্মীপুর", "upazila": "রায়পুর", "union_name": "সোনাপুর", "ward": "৭", "house_name": "রহিম উদ্দিন ব্যাপারী বাড়ি", "address": "রহিম উদ্দিন ব্যাপারী বাড়ি, চরবগা", "serial": "০০০২"},
            {"id": 3, "district": "লক্ষ্মীপুর", "upazila": "রায়পুর", "union_name": "সোনাপুর", "ward": "৭", "house_name": "রহিম উদ্দিন বেপারী বাড়ী", "address": "রহিম উদ্দিন বেপারী বাড়ী, চরবগা", "serial": "০০০৩"},
        ]
        groups = house_word._group_house_records(records)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0][1]), 3)

    def test_numbered_houses_are_grouped_by_number_not_all_together(self):
        records = [
            {"id": 1, "district": "লক্ষ্মীপুর", "upazila": "রায়পুর", "union_name": "সোনাপুর", "ward": "৭", "house_name": "", "address": "বাড়ি নং ১২, চরবগা", "serial": "০০০১"},
            {"id": 2, "district": "লক্ষ্মীপুর", "upazila": "রায়পুর", "union_name": "সোনাপুর", "ward": "৭", "house_name": "", "address": "বাড়ী নম্বর-১২, চরবগা", "serial": "০০০২"},
            {"id": 3, "district": "লক্ষ্মীপুর", "upazila": "রায়পুর", "union_name": "সোনাপুর", "ward": "৭", "house_name": "", "address": "বাড়ি নং ১৩, চরবগা", "serial": "০০০৩"},
        ]
        groups = house_word._group_house_records(records)
        self.assertEqual(len(groups), 2)
        self.assertEqual(sorted(len(members) for _, members in groups), [1, 2])

    def test_similar_but_distinct_house_names_do_not_merge_on_shared_word(self):
        self.assertFalse(house_word._house_names_match("রহিম উদ্দিন বেপারী বাড়ি", "করিম উদ্দিন বেপারী বাড়ি"))
        self.assertFalse(house_word._house_names_match("মোঃ রহিম উদ্দিন বেপারী বাড়ি", "মোঃ করিম উদ্দিন বেপারী বাড়ি"))

    def test_page_ocr_uses_psm6_for_three_column_lists(self):
        import inspect
        source = inspect.getsource(house_word._ocr_page_words)
        self.assertIn('"6"', source)
        self.assertNotIn('"3", "tsv"', source)

    def test_export_reports_duplicate_voter_numbers_without_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "duplicates.sqlite")
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.executescript("""
                CREATE TABLE house_voters (
                    id INTEGER PRIMARY KEY, crop_id INTEGER, import_id INTEGER, serial TEXT,
                    name TEXT, voter_no TEXT, father TEXT, mother TEXT, occupation TEXT,
                    birth_date TEXT, address TEXT, house_name TEXT, raw_text TEXT,
                    confidence REAL, source_type TEXT, verified INTEGER
                );
                CREATE TABLE imports (
                    id INTEGER PRIMARY KEY, file_name TEXT, source_path TEXT, district TEXT, upazila TEXT,
                    union_name TEXT, ward TEXT, polling_center TEXT, voter_area TEXT, gender TEXT
                );
                CREATE TABLE voter_crops (id INTEGER PRIMARY KEY, page_num INTEGER, slot_index INTEGER);
                INSERT INTO imports VALUES (1,'list.pdf','source.pdf','লক্ষ্মীপুর','রায়পুর','সোনাপুর','৭','','চর বগা','male');
                INSERT INTO voter_crops VALUES (1,1,1);
                INSERT INTO voter_crops VALUES (2,1,2);
                INSERT INTO house_voters VALUES
                (1,1,1,'০০০১','শাহ আলম','৫১০৪০৬২৯৯৮৩৪','পিতা','মাতা','কৃষক','১২/০৪/১৯৭২','বাড়ি, গ্রাম','বাড়ি','',90,'pdf-text',1);
                INSERT INTO house_voters VALUES
                (2,2,1,'০০০২','অন্য নাম','৫১০৪০৬২৯৯৮৩৪','পিতা','মাতা','কৃষক','১২/০৪/১৯৭২','বাড়ি, গ্রাম','বাড়ি','',90,'pdf-text',1);
            """)
            conn.commit()
            conn.close()
            def test_conn():
                connection = sqlite3.connect(db_path, factory=ClosingSQLiteConnection)
                connection.row_factory = sqlite3.Row
                return connection
            with patch.object(house_word, "get_conn", test_conn):
                result = house_word.export_house_word(os.path.join(tmp, "duplicates.docx"), [1])
            self.assertTrue(os.path.isfile(result["output_path"]))
            self.assertEqual(result["total_voters"], 2)
            self.assertEqual(result["duplicate_voter_numbers"], 1)


    def test_parser_ignores_ocr_serial_noise_before_voter_number_label(self):
        raw = """০০০৬. নাম: বাবুল মিয়া
17 নং:
৫১০৪০৬৫০৮২৯৪
পিতা: নুরুল ইসলাম
মাতা: রহিমা
পেশা: ব্যবসা, জন্ম তারিখ: ০২/১২/১৯৬৫
ঠিকানা: নুরুল ইসলাম বাড়ি, চরবগা"""
        row = house_word._parse_record(raw, "০০০৬")
        self.assertEqual(row["voter_no"], "৫১০৪০৬৫০৮২৯৪")
        self.assertEqual(row["serial"], "০০০৬")

    def test_detects_legacy_font_map_corruption(self):
        self.assertTrue(house_word._looks_corrupt_pdf_text("Ïভাটার নং: ১২৩"))
        self.assertTrue(house_word._looks_corrupt_pdf_text("Ïভাটার নং: ৫১০৪১৯০০০০৯৩\nিপতা: Ïহদােয়ত উলËা\nÏপশা: গৃিহনী"))
        self.assertFalse(house_word._looks_corrupt_pdf_text(self.SAMPLE))

    def test_legacy_font_text_fails_safely_without_bengali_ocr(self):
        raw = "Ïভাটার নং: ৫১০৪১৯০০০০৯৩\nিপতা: Ïহদােয়ত উলËা"
        with self.assertRaisesRegex(RuntimeError, "ben.traineddata"):
            house_word._require_ocr_for_corrupt_text(raw, False)
        house_word._require_ocr_for_corrupt_text(raw, True)

    def test_low_confidence_ocr_is_flagged_for_manual_source_review(self):
        row = house_word._parse_record(self.SAMPLE, "০০০১")
        score, warnings = house_word._quality(row, 32.0, "tesseract-page")
        self.assertIn("OCR confidence কম; মূল PDF দেখে যাচাই করুন", warnings)
        self.assertLess(score, 100)

    def test_twelve_digit_legacy_voter_number_is_valid(self):
        row = house_word._parse_record(self.SAMPLE, "০০০১")
        self.assertEqual(len(house_word._digits(row["voter_no"])), 12)
        score, warnings = house_word._quality(row, 100, "pdf-text")
        self.assertNotIn("ভোটার নম্বরের দৈর্ঘ্য অস্বাভাবিক", warnings)
        self.assertGreaterEqual(score, 90)

    def test_ocr_words_are_assigned_only_to_their_voter_crop(self):
        from fitz import Rect
        words = [
            {"block": 1, "paragraph": 1, "line": 1, "x0": 10, "y0": 10, "x1": 20, "y1": 20, "text": "নাম:", "confidence": 90},
            {"block": 1, "paragraph": 1, "line": 1, "x0": 22, "y0": 10, "x1": 55, "y1": 20, "text": "শাহ", "confidence": 88},
            {"block": 1, "paragraph": 1, "line": 2, "x0": 210, "y0": 10, "x1": 250, "y1": 20, "text": "অন্য", "confidence": 75},
        ]
        text, confidence = house_word._ocr_words_in_rect(words, Rect(0, 0, 100, 100))
        self.assertEqual(text, "নাম: শাহ")
        self.assertEqual(confidence, 89)

    def test_export_does_not_require_manual_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "test.sqlite")
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.executescript("""
                CREATE TABLE house_voters (
                    id INTEGER PRIMARY KEY, crop_id INTEGER, import_id INTEGER, serial TEXT,
                    name TEXT, voter_no TEXT, father TEXT, mother TEXT, occupation TEXT,
                    birth_date TEXT, address TEXT, house_name TEXT, raw_text TEXT,
                    confidence REAL, source_type TEXT, verified INTEGER
                );
                CREATE TABLE imports (
                    id INTEGER PRIMARY KEY, file_name TEXT, source_path TEXT, district TEXT, upazila TEXT,
                    union_name TEXT, ward TEXT, polling_center TEXT, voter_area TEXT, gender TEXT
                );
                CREATE TABLE voter_crops (id INTEGER PRIMARY KEY, page_num INTEGER, slot_index INTEGER);
                INSERT INTO voter_crops VALUES (1, 1, 1);
                INSERT INTO imports VALUES (1,'list.pdf','source.pdf','লক্ষ্মীপুর','রায়পুর','সোনাপুর','৭','','চর বগা','male');
                INSERT INTO house_voters VALUES
                (1,1,1,'০০০১','মোঃ শাহ আলম','৫১০৪০৬২৯৯৮৩৪','মোঃ সুজা মিয়া',
                 'শুকুরের নেছা','কৃষক','১২/০৪/১৯৭২',
                 'রহিম উদ্দিন বেপারীর বাড়ী, চরবগা, রায়পুর, লক্ষ্মীপুর',
                 'রহিম উদ্দিন বেপারীর বাড়ী','raw',100,'pdf-text',0);
            """)
            conn.commit()
            conn.close()

            def test_conn():
                connection = sqlite3.connect(db_path, factory=ClosingSQLiteConnection)
                connection.row_factory = sqlite3.Row
                return connection
            with patch.object(house_word, "get_conn", test_conn):
                result = house_word.export_house_word(os.path.join(tmp, "out.docx"), [1])
            self.assertTrue(os.path.isfile(result["output_path"]))
            self.assertEqual(result["total_voters"], 1)
            self.assertEqual(result["needs_attention"], 1)


    def test_house_voter_page_query_is_bounded_and_reports_full_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "paged.sqlite")
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.executescript("""
                CREATE TABLE house_voters (
                    id INTEGER PRIMARY KEY, crop_id INTEGER, import_id INTEGER, serial TEXT,
                    name TEXT, voter_no TEXT, father TEXT, mother TEXT, occupation TEXT,
                    birth_date TEXT, address TEXT, house_name TEXT, confidence REAL,
                    source_type TEXT, verified INTEGER
                );
                CREATE TABLE imports (
                    id INTEGER PRIMARY KEY, file_name TEXT, source_path TEXT, district TEXT,
                    upazila TEXT, union_name TEXT, ward TEXT, polling_center TEXT, voter_area TEXT, gender TEXT
                );
                CREATE TABLE voter_crops (id INTEGER PRIMARY KEY, page_num INTEGER, slot_index INTEGER);
                INSERT INTO imports VALUES (1,'list.pdf','source.pdf','লক্ষ্মীপুর','রায়পুর','সোনাপুর','৭','','চরবগা','male');
            """)
            for index in range(1, 76):
                conn.execute("INSERT INTO voter_crops VALUES (?,?,?)", (index, 1, index))
                conn.execute("""INSERT INTO house_voters VALUES
                    (?,?,1,?,?,?,'পিতা','মাতা','কৃষক','১২/০৪/১৯৭২','রহিম বাড়ি','রহিম বাড়ি',90,'pdf-text',?)
                """, (index, index, str(index).zfill(4), f'ভোটার {index}', str(510400000000+index), int(index % 2 == 0)))
            conn.commit(); conn.close()
            def test_conn():
                connection = sqlite3.connect(db_path, factory=ClosingSQLiteConnection)
                connection.row_factory = sqlite3.Row
                return connection
            with patch.object(house_word, "get_conn", test_conn):
                first = house_word.get_records_page([1], offset=0, limit=30)
                second = house_word.get_records_page([1], offset=30, limit=30)
                filtered = house_word.get_records_page([1], offset=0, limit=30, search="ভোটার ৭৫")
            self.assertEqual(len(first["items"]), 30)
            self.assertEqual(len(second["items"]), 30)
            self.assertEqual(first["total"], 75)
            self.assertEqual(first["auto_checked"], 37)
            self.assertEqual(first["needs_attention"], 38)
            self.assertEqual(filtered["total"], 1)
            self.assertEqual(filtered["items"][0]["name"], "ভোটার 75")

    def test_bulk_extraction_uses_page_ocr_then_targeted_crop_recovery(self):
        import fitz
        from unittest.mock import Mock
        from voterslip_engine import db
        with tempfile.TemporaryDirectory() as directory:
            db_path = os.path.join(directory, "bulk-ocr.sqlite")
            source_path = os.path.join(directory, "source.pdf")
            Path(source_path).write_bytes(b"test-pdf-placeholder")
            with patch.object(db, "APP_DIR", directory), \
                 patch.object(db, "DB_PATH", db_path), \
                 patch.object(db, "CROPS_DIR", os.path.join(directory, "crops")):
                db.init_db()
                with db.get_conn() as conn:
                    cur = conn.execute("""INSERT INTO imports
                        (file_hash,file_name,district,upazila,union_name,ward,voter_area,gender,total_pages,source_path)
                        VALUES ('hash','source.pdf','জেলা','উপজেলা','ইউনিয়ন','১','এলাকা','male',1,?)""", (source_path,))
                    import_id = cur.lastrowid
                    for crop_id in (1, 2):
                        conn.execute("""INSERT INTO voter_crops
                            (id,import_id,page_num,slot_index,image_path,original_serial,crop_geometry)
                            VALUES (?,?,1,?,?,?,?)""",
                            (crop_id, import_id, crop_id, '', str(crop_id).zfill(4), '{"x":0,"y":0,"w":1,"h":1}'))

                class FakePage:
                    rect = fitz.Rect(0, 0, 600, 800)
                    def get_text(self, *args, **kwargs):
                        return "Ïভোটার নং: ১২৩"
                class FakeDocument:
                    def __len__(self): return 1
                    def __getitem__(self, index): return FakePage()
                    def close(self): pass

                page_ocr = Mock(return_value=([], 92.0))
                with patch.object(house_word.fitz, "open", return_value=FakeDocument()), \
                     patch.object(house_word.shutil, "which", return_value="tesseract"), \
                     patch.object(house_word, "_ocr_page_words", page_ocr), \
                     patch.object(house_word, "_ocr_words_in_rect", return_value=("নাম: পরীক্ষামূলক", 55.0)), \
                     patch.object(house_word, "_ocr_crop_text", return_value=(HouseWordTests.SAMPLE, 96.0)) as crop_ocr:
                    result = house_word.extract_records([import_id])
                self.assertEqual(page_ocr.call_count, 1)
                self.assertEqual(result["page_ocr_runs"], 1)
                self.assertEqual(crop_ocr.call_count, 2)
                self.assertEqual(result["crop_ocr_runs"], 2)
                self.assertEqual(result["processed"], 2)

    def test_export_all_869_unverified_records_without_manual_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "bulk.sqlite")
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.executescript("""
                CREATE TABLE house_voters (
                    id INTEGER PRIMARY KEY, crop_id INTEGER, import_id INTEGER, serial TEXT,
                    name TEXT, voter_no TEXT, father TEXT, mother TEXT, occupation TEXT,
                    birth_date TEXT, address TEXT, house_name TEXT, raw_text TEXT,
                    confidence REAL, source_type TEXT, verified INTEGER
                );
                CREATE TABLE imports (
                    id INTEGER PRIMARY KEY, file_name TEXT, source_path TEXT, district TEXT, upazila TEXT,
                    union_name TEXT, ward TEXT, polling_center TEXT, voter_area TEXT, gender TEXT
                );
                CREATE TABLE voter_crops (id INTEGER PRIMARY KEY, page_num INTEGER, slot_index INTEGER);
                INSERT INTO imports VALUES (1,'list.pdf','source.pdf','লক্ষ্মীপুর','রায়পুর','সোনাপুর','৭','','চর বগা','male');
            """)
            for index in range(1, 870):
                conn.execute("INSERT INTO voter_crops VALUES (?, ?, ?)", (index, (index-1)//10+1, (index-1)%10+1))
                conn.execute("""INSERT INTO house_voters VALUES
                    (?, ?, 1, ?, ?, ?, 'পিতা', 'মাতা', 'কৃষক', '১২/০৪/১৯৭২',
                     'রহিম বাড়ি, চরবগা', 'রহিম বাড়ি', 'raw', 40, 'tesseract-page', 0)""",
                    (index, index, str(index).zfill(4), f'ভোটার {index}', str(510400000000+index)))
            conn.commit(); conn.close()
            def test_conn():
                connection = sqlite3.connect(db_path, factory=ClosingSQLiteConnection)
                connection.row_factory = sqlite3.Row
                return connection
            output = os.path.join(tmp, "all-869.docx")
            with patch.object(house_word, "get_conn", test_conn):
                result = house_word.export_house_word(output, [1])
            self.assertTrue(os.path.isfile(output))
            self.assertEqual(result["total_voters"], 869)
            self.assertEqual(result["needs_attention"], 869)
            self.assertEqual(result["unverified_records_included"], 869)
            self.assertTrue(result["manual_verification_required"])
            from docx import Document
            document = Document(output)
            self.assertEqual(sum(len(table.rows)-1 for table in document.tables[1:]), 869)

    def test_save_record_accepts_twelve_digit_voter_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "save.sqlite")
            conn = sqlite3.connect(db_path)
            conn.executescript("""
                CREATE TABLE house_voters (
                    id INTEGER PRIMARY KEY, serial TEXT, name TEXT, voter_no TEXT,
                    father TEXT, mother TEXT, occupation TEXT, birth_date TEXT,
                    address TEXT, house_name TEXT, verified INTEGER, updated_at TEXT
                );
                INSERT INTO house_voters VALUES
                (1,'০০০১','নাম','৫১০৪০৬২৯৯৮৩৪','পিতা','মাতা','কৃষক','১২/০৪/১৯৭২',
                 'বাড়ি, গ্রাম','বাড়ি',0,'');
            """)
            conn.commit(); conn.close()
            def test_conn():
                connection = sqlite3.connect(db_path, factory=ClosingSQLiteConnection)
                connection.row_factory = sqlite3.Row
                return connection
            with patch.object(house_word, "get_conn", test_conn):
                result = house_word.save_record({
                    "id": 1, "serial": "০০০১", "name": "নাম", "voter_no": "৫১০৪০৬২৯৯৮৩৪",
                    "father": "পিতা", "mother": "মাতা", "occupation": "কৃষক",
                    "birth_date": "১২/০৪/১৯৭২", "address": "বাড়ি, গ্রাম", "house_name": "বাড়ি"
                })
            self.assertTrue(result["saved"])
            conn = sqlite3.connect(db_path)
            self.assertEqual(conn.execute("SELECT voter_no FROM house_voters WHERE id=1").fetchone()[0], "৫১০৪০৬২৯৯৮৩৪")
            conn.close()

    def test_export_creates_docx_grouped_by_house_after_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "test.sqlite")
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.executescript("""
                CREATE TABLE house_voters (
                    id INTEGER PRIMARY KEY, crop_id INTEGER, import_id INTEGER, serial TEXT,
                    name TEXT, voter_no TEXT, father TEXT, mother TEXT, occupation TEXT,
                    birth_date TEXT, address TEXT, house_name TEXT, raw_text TEXT,
                    confidence REAL, source_type TEXT, verified INTEGER
                );
                CREATE TABLE imports (
                    id INTEGER PRIMARY KEY, file_name TEXT, source_path TEXT, district TEXT, upazila TEXT,
                    union_name TEXT, ward TEXT, polling_center TEXT, voter_area TEXT, gender TEXT
                );
                CREATE TABLE voter_crops (id INTEGER PRIMARY KEY, page_num INTEGER, slot_index INTEGER);
                INSERT INTO voter_crops VALUES (1, 1, 1);
                INSERT INTO imports VALUES (1,'list.pdf','source.pdf','লক্ষ্মীপুর','রায়পুর','সোনাপুর','৭','','চর বগা','male');
                INSERT INTO house_voters VALUES
                (1,1,1,'০০০১','মোঃ শাহ আলম','৫১০৪০৬২৯৯৮৩৪','মোঃ সুজা মিয়া',
                 'শুকুরের নেছা','কৃষক','১২/০৪/১৯৭২',
                 'রহিম উদ্দিন বেপারীর বাড়ী, চরবগা, রায়পুর, লক্ষ্মীপুর',
                 'রহিম উদ্দিন বেপারীর বাড়ী','raw',100,'pdf-text',1);
            """)
            conn.commit()
            conn.close()
            def test_conn():
                connection = sqlite3.connect(db_path, factory=ClosingSQLiteConnection)
                connection.row_factory = sqlite3.Row
                return connection
            output = os.path.join(tmp, "out.docx")
            with patch.object(house_word, "get_conn", test_conn):
                result = house_word.export_house_word(output, [1])
            self.assertTrue(os.path.isfile(output))
            self.assertEqual(result["total_voters"], 1)
            self.assertEqual(result["total_houses"], 1)
            from docx import Document
            document = Document(output)
            self.assertTrue(any("রহিম উদ্দিন বেপারীর বাড়ী" in p.text for p in document.paragraphs))
            self.assertEqual(len(document.tables), 2)
            self.assertEqual(len(document.tables[0].rows), 3)


if __name__ == "__main__":
    unittest.main()
