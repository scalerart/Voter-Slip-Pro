import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from voterslip_engine import db, rpc


class CandidateRpcTests(unittest.TestCase):
    def test_get_candidates_returns_saved_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = os.path.join(directory, "voterslip-test.db")
            crops_path = os.path.join(directory, "crops")
            with patch.object(db, "APP_DIR", directory), \
                 patch.object(db, "DB_PATH", db_path), \
                 patch.object(db, "CROPS_DIR", crops_path):
                db.init_db()
                with db.get_conn() as conn:
                    conn.execute(
                        "INSERT INTO candidates (name, position, symbol_name) VALUES (?, ?, ?)",
                        ("পরীক্ষামূলক প্রার্থী", "চেয়ারম্যান", "নৌকা"),
                    )
                result = rpc.handle_request("get_candidates", {})
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]["name"], "পরীক্ষামূলক প্রার্থী")
                self.assertEqual(result[0]["position"], "চেয়ারম্যান")
                self.assertEqual(result[0]["symbol_name"], "নৌকা")


    def test_batch_rpc_does_not_apply_single_pdf_metadata_overrides(self):
        with patch.object(rpc, "generate_batch_pdfs", return_value={"files_generated": 2}) as mocked:
            result = rpc.handle_request("generate_batch_pdfs", {
                "import_ids": [1, 2], "candidate_id": 3, "output_dir": "out",
                "polling_center": "একটি নির্বাচিত কেন্দ্র", "voter_area": "একটি এলাকা", "ward": "৭"
            })
        self.assertEqual(result["files_generated"], 2)
        kwargs = mocked.call_args.kwargs
        self.assertIsNone(kwargs["polling_center_override"])
        self.assertIsNone(kwargs["voter_area_override"])
        self.assertIsNone(kwargs["ward_override"])

    def test_word_export_preserves_manual_review_warning_from_exporter(self):
        calls = []
        expected = {"output_path": "out.docx", "total_voters": 869,
                    "total_houses": 43, "auto_checked": 0, "needs_attention": 869,
                    "incomplete_records": 0, "duplicate_voter_numbers": 0,
                    "manual_verification_required": True}
        def fake_extract(ids, force=False, after_crop_id=0, batch_size=120):
            calls.append(("extract", ids, force, after_crop_id, batch_size))
            return {"processed": 0, "inserted": 0, "last_crop_id": 99, "has_more": False}
        def fake_export(path, ids):
            calls.append(("export", path, ids))
            return dict(expected)
        with patch.object(rpc, "extract_house_records", side_effect=fake_extract), \
             patch.object(rpc, "export_house_word", side_effect=fake_export):
            result = rpc.handle_request("export_house_word", {
                "output_path": "out.docx", "import_ids": [4, 5]
            })
        self.assertEqual(calls, [("extract", [4, 5], False, 0, 30), ("export", "out.docx", [4, 5])])
        self.assertEqual(result["total_voters"], 869)
        self.assertEqual(result["needs_attention"], 869)
        self.assertTrue(result["manual_verification_required"])

    def test_word_export_skips_duplicate_scan_when_ui_confirms_extraction_complete(self):
        with patch.object(rpc, "extract_house_records") as mocked_extract, \
             patch.object(rpc, "export_house_word", return_value={"output_path": "out.docx"}) as mocked_export:
            rpc.handle_request("export_house_word", {
                "output_path": "out.docx", "import_ids": [7], "extraction_complete": True
            })
        mocked_extract.assert_not_called()
        mocked_export.assert_called_once_with("out.docx", [7])

    def test_word_export_extracts_all_chunks_before_export(self):
        calls = []
        chunks = [
            {"last_crop_id": 120, "has_more": True, "processed": 120},
            {"last_crop_id": 240, "has_more": False, "processed": 120},
        ]
        def fake_extract(ids, force=False, after_crop_id=0, batch_size=120):
            calls.append((after_crop_id, batch_size))
            return chunks[len(calls) - 1]
        with patch.object(rpc, "extract_house_records", side_effect=fake_extract), \
             patch.object(rpc, "export_house_word", return_value={"output_path": "out.docx"}):
            rpc.handle_request("export_house_word", {"output_path": "out.docx", "import_ids": [7]})
        self.assertEqual(calls, [(0, 30), (120, 30)])

    def test_house_voter_page_rpc_forwards_bounded_query(self):
        expected = {"items": [{"id": 9}], "total": 51, "auto_checked": 40, "needs_attention": 11}
        with patch.object(rpc, "get_house_records_page", return_value=expected) as mocked:
            result = rpc.handle_request("get_house_voters_page", {
                "import_ids": [2, 3], "offset": 30, "limit": 30, "search": "রহিম"
            })
        self.assertEqual(result, expected)
        mocked.assert_called_once_with([2, 3], offset=30, limit=30, search="রহিম")

    def test_get_candidates_returns_empty_list_when_no_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = os.path.join(directory, "voterslip-test.db")
            with patch.object(db, "APP_DIR", directory), \
                 patch.object(db, "DB_PATH", db_path), \
                 patch.object(db, "CROPS_DIR", os.path.join(directory, "crops")):
                db.init_db()
                self.assertEqual(rpc.handle_request("get_candidates", {}), [])


if __name__ == "__main__":
    unittest.main()
