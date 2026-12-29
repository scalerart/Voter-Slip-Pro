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


    def test_word_export_runs_idempotent_extraction_and_does_not_require_manual_verification(self):
        calls = []
        expected = {"output_path": "out.docx", "total_voters": 869,
                    "total_houses": 43, "auto_checked": 0, "needs_attention": 869,
                    "incomplete_records": 0, "duplicate_voter_numbers": 0}
        def fake_extract(ids, force=False):
            calls.append(("extract", ids, force))
            return {"processed": 0, "inserted": 0}
        def fake_export(path, ids):
            calls.append(("export", path, ids))
            return dict(expected)
        with patch.object(rpc, "extract_house_records", side_effect=fake_extract), \
             patch.object(rpc, "export_house_word", side_effect=fake_export):
            result = rpc.handle_request("export_house_word", {
                "output_path": "out.docx", "import_ids": [4, 5]
            })
        self.assertEqual(calls, [("extract", [4, 5], False), ("export", "out.docx", [4, 5])])
        self.assertEqual(result["total_voters"], 869)
        self.assertEqual(result["needs_attention"], 869)
        self.assertFalse(result["manual_verification_required"])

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
