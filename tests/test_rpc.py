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
