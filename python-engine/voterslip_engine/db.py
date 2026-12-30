import os
import sqlite3
import hashlib
import tempfile

APP_DIR = os.path.join(os.path.expanduser("~"), ".voterslip_pro")
DB_PATH = os.path.join(APP_DIR, "voterslip.db")
CROPS_DIR = os.path.join(APP_DIR, "crops")

def ensure_dirs():
    os.makedirs(APP_DIR, exist_ok=True)
    os.makedirs(CROPS_DIR, exist_ok=True)

class ClosingSQLiteConnection(sqlite3.Connection):
    """SQLite context manager that commits/rolls back and always releases the file handle.

    sqlite3.Connection.__exit__ commits or rolls back but does not close the
    connection. On Windows this can keep temporary settings.db files locked
    after a test/context exits. Close deterministically after the transaction.
    """
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def get_conn():
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH, factory=ClosingSQLiteConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    # A bounded 16 MiB page cache leaves headroom for image and PDF buffers on 8 GiB machines.
    conn.execute("PRAGMA cache_size=-16384;")
    conn.execute("PRAGMA mmap_size=268435456;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn

def init_db():
    conn = get_conn()
    try:
        with conn:
            conn.executescript('''
            CREATE TABLE IF NOT EXISTS imports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_hash TEXT UNIQUE NOT NULL,
                file_name TEXT NOT NULL,
                district TEXT NOT NULL,
                upazila TEXT NOT NULL,
                union_name TEXT NOT NULL,
                ward TEXT NOT NULL,
                polling_center TEXT DEFAULT '',
                election_date TEXT DEFAULT '',
                voter_area TEXT NOT NULL,
                gender TEXT NOT NULL CHECK(gender IN ('male', 'female')),
                total_pages INTEGER DEFAULT 0,
                total_crops INTEGER DEFAULT 0,
                source_path TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS voter_crops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                import_id INTEGER NOT NULL,
                page_num INTEGER NOT NULL,
                slot_index INTEGER NOT NULL,
                image_path TEXT NOT NULL,
                original_serial TEXT DEFAULT '',
                crop_geometry TEXT DEFAULT '{}',
                manual_adjusted INTEGER DEFAULT 0,
                FOREIGN KEY (import_id) REFERENCES imports(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_crops_import ON voter_crops(import_id, slot_index);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_crops_import_slot_unique ON voter_crops(import_id, slot_index);

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                position TEXT DEFAULT '',
                symbol_name TEXT DEFAULT '',
                slogan_top TEXT DEFAULT '',
                slogan_bottom TEXT DEFAULT '',
                photo_path TEXT DEFAULT '',
                symbol_path TEXT DEFAULT '',
                template_path TEXT DEFAULT '',
                template_layout TEXT DEFAULT '{}',
                election_date TEXT DEFAULT '',
                election_title TEXT DEFAULT '',
                area_name TEXT DEFAULT '',
                party_line TEXT DEFAULT '',
                symbol_slogan TEXT DEFAULT '',
                printer_credit TEXT DEFAULT '',
                theme_accent TEXT DEFAULT '#0f172a',
                theme_soft TEXT DEFAULT '#f1f5f9',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );


            CREATE TABLE IF NOT EXISTS export_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER DEFAULT 0,
                candidate_name TEXT DEFAULT '',
                template_name TEXT DEFAULT '',
                output_path TEXT NOT NULL,
                total_slips INTEGER DEFAULT 0,
                total_pages INTEGER DEFAULT 0,
                print_mode TEXT DEFAULT 'normal',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_export_jobs_created ON export_jobs(created_at DESC);

            CREATE TABLE IF NOT EXISTS house_voters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                crop_id INTEGER NOT NULL UNIQUE,
                import_id INTEGER NOT NULL,
                serial TEXT NOT NULL DEFAULT '',
                name TEXT NOT NULL DEFAULT '',
                voter_no TEXT NOT NULL DEFAULT '',
                father TEXT NOT NULL DEFAULT '',
                mother TEXT NOT NULL DEFAULT '',
                occupation TEXT NOT NULL DEFAULT '',
                birth_date TEXT NOT NULL DEFAULT '',
                address TEXT NOT NULL DEFAULT '',
                house_name TEXT NOT NULL DEFAULT '',
                raw_text TEXT NOT NULL DEFAULT '',
                confidence REAL NOT NULL DEFAULT 0,
                source_type TEXT NOT NULL DEFAULT '',
                verified INTEGER NOT NULL DEFAULT 0 CHECK(verified IN (0,1)),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (crop_id) REFERENCES voter_crops(id) ON DELETE CASCADE,
                FOREIGN KEY (import_id) REFERENCES imports(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_house_voters_import ON house_voters(import_id);
            CREATE INDEX IF NOT EXISTS idx_house_voters_house ON house_voters(house_name);
            CREATE INDEX IF NOT EXISTS idx_house_voters_verified ON house_voters(verified);
            CREATE TABLE IF NOT EXISTS page_ocr_cache (
                import_id INTEGER NOT NULL,
                page_num INTEGER NOT NULL,
                words_json TEXT NOT NULL DEFAULT '[]',
                word_count INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (import_id, page_num),
                FOREIGN KEY (import_id) REFERENCES imports(id) ON DELETE CASCADE
            );
            ''')
            cols = [r[1] for r in conn.execute("PRAGMA table_info(imports)").fetchall()]
            if "polling_center" not in cols:
                conn.execute("ALTER TABLE imports ADD COLUMN polling_center TEXT DEFAULT ''")
            if "source_path" not in cols:
                conn.execute("ALTER TABLE imports ADD COLUMN source_path TEXT DEFAULT ''")
            if "election_date" not in cols:
                conn.execute("ALTER TABLE imports ADD COLUMN election_date TEXT DEFAULT ''")
            crop_cols = [r[1] for r in conn.execute("PRAGMA table_info(voter_crops)").fetchall()]
            if "original_serial" not in crop_cols:
                conn.execute("ALTER TABLE voter_crops ADD COLUMN original_serial TEXT DEFAULT ''")
            if "crop_geometry" not in crop_cols:
                conn.execute("ALTER TABLE voter_crops ADD COLUMN crop_geometry TEXT DEFAULT '{}'")
            if "manual_adjusted" not in crop_cols:
                conn.execute("ALTER TABLE voter_crops ADD COLUMN manual_adjusted INTEGER DEFAULT 0")
            # Remove the retired HTML Slip Template subsystem from upgraded databases.
            conn.execute("DROP TABLE IF EXISTS html_templates")
            candidate_cols = [r[1] for r in conn.execute("PRAGMA table_info(candidates)").fetchall()]
            if "html_template_id" in candidate_cols:
                conn.execute("ALTER TABLE candidates DROP COLUMN html_template_id")
                candidate_cols = [r[1] for r in conn.execute("PRAGMA table_info(candidates)").fetchall()]
            if "template_path" not in candidate_cols:
                conn.execute("ALTER TABLE candidates ADD COLUMN template_path TEXT DEFAULT ''")
            if "template_layout" not in candidate_cols:
                conn.execute("ALTER TABLE candidates ADD COLUMN template_layout TEXT DEFAULT '{}'")
            candidate_additions = {
                "election_title": "TEXT DEFAULT ''",
                "area_name": "TEXT DEFAULT ''",
                "party_line": "TEXT DEFAULT ''",
                "symbol_slogan": "TEXT DEFAULT ''",
                "printer_credit": "TEXT DEFAULT ''",
                "theme_accent": "TEXT DEFAULT '#0f172a'",
                "theme_soft": "TEXT DEFAULT '#f1f5f9'",
            }
            for column, definition in candidate_additions.items():
                if column not in candidate_cols:
                    conn.execute(f"ALTER TABLE candidates ADD COLUMN {column} {definition}")
            conn.execute('''CREATE INDEX IF NOT EXISTS idx_imports_geo
                ON imports(district, upazila, union_name, ward, polling_center, voter_area, gender)''')
    finally:
        conn.close()

def compute_file_hash(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(2 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def get_setting(key: str, default: str = "") -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
        return str(row[0]) if row else default

def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute("INSERT INTO app_settings(key,value) VALUES(?,?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


def backup_database(output_path: str) -> dict:
    destination = os.path.abspath(os.path.expanduser(output_path))
    if os.path.realpath(destination) == os.path.realpath(DB_PATH):
        raise ValueError("ব্যাকআপের গন্তব্য ডাটাবেস ফাইল হতে পারবে না")
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    fd, staged_path = tempfile.mkstemp(prefix=".voterslip-backup-", suffix=".db",
                                       dir=os.path.dirname(destination))
    os.close(fd)
    try:
        source = sqlite3.connect(DB_PATH)
        backup = sqlite3.connect(staged_path)
        try:
            source.backup(backup)
        finally:
            backup.close()
            source.close()
        os.replace(staged_path, destination)
    finally:
        if os.path.exists(staged_path):
            os.remove(staged_path)
    return {"output_path": destination}

def restore_database(input_path: str) -> dict:
    source_path = os.path.abspath(os.path.expanduser(input_path))
    if not os.path.isfile(source_path) or os.path.realpath(source_path) == os.path.realpath(DB_PATH):
        raise ValueError("সঠিক VoterSlip ডাটাবেস ব্যাকআপ নির্বাচন করুন")

    required_tables = {"imports", "voter_crops", "candidates", "app_settings"}
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    source = sqlite3.connect(source_path)
    try:
        source.row_factory = sqlite3.Row
        integrity = source.execute("PRAGMA integrity_check").fetchone()[0]
        tables = {row[0] for row in source.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        if integrity != "ok" or not required_tables.issubset(tables):
            raise ValueError("ব্যাকআপ ফাইলটি অখণ্ড বা সমর্থিত VoterSlip ডাটাবেস নয়")
        fd, staged_path = tempfile.mkstemp(prefix=".voterslip-restore-", suffix=".db",
                                           dir=os.path.dirname(os.path.abspath(DB_PATH)))
        os.close(fd)
        try:
            staged = sqlite3.connect(staged_path)
            try:
                source.backup(staged)
            finally:
                staged.close()
            current = sqlite3.connect(DB_PATH)
            try:
                current.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                current.close()
            os.replace(staged_path, DB_PATH)
            for suffix in ("-wal", "-shm"):
                sidecar = DB_PATH + suffix
                if os.path.exists(sidecar):
                    os.remove(sidecar)
        finally:
            if os.path.exists(staged_path):
                os.remove(staged_path)
    finally:
        source.close()
    return {"restored": True}
