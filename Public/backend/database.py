"""
DeskNotes — SQLite database layer
Data stored in %APPDATA%/DeskNotes-Public/data/
"""
import sqlite3
import os


def _data_dir():
    appdata = os.environ.get('APPDATA') or os.path.expanduser('~')
    d = os.path.join(appdata, "DeskNotes-Public", "data")
    os.makedirs(d, exist_ok=True)
    return d


def _db_path():
    return os.path.join(_data_dir(), "desknotes.db")


def get_connection():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA auto_vacuum=1")
    return conn


def init_db():
    conn = get_connection()
    conn.close()
    conn2 = get_connection()
    c2 = conn2.cursor()
    c2.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            platform    TEXT NOT NULL,
            username    TEXT NOT NULL,
            password    TEXT NOT NULL,
            note        TEXT DEFAULT '',
            tags        TEXT DEFAULT '',
            created_at  TEXT DEFAULT (datetime('now','localtime')),
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    c2.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            title        TEXT NOT NULL,
            description  TEXT DEFAULT '',
            priority     INTEGER DEFAULT 1 CHECK(priority >= 0 AND priority <= 2),
            completed    INTEGER DEFAULT 0 CHECK(completed IN (0,1)),
            due_date     TEXT DEFAULT NULL,
            created_at   TEXT DEFAULT (datetime('now','localtime')),
            completed_at TEXT DEFAULT NULL
        )
    """)
    try:
        c2.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_accounts_unique ON accounts(platform, username)")
    except Exception:
        pass
    # Migration: add sort_order to todos if not exists
    try:
        c2.execute("ALTER TABLE todos ADD COLUMN sort_order REAL DEFAULT 0")
    except Exception:
        pass  # column already exists
    # Set default sort_order for existing rows
    c2.execute("UPDATE todos SET sort_order = id WHERE sort_order IS NULL OR sort_order = 0")
    # Create attachments table (files stored as BLOB)
    c2.execute("""
        CREATE TABLE IF NOT EXISTS attachments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            filename    TEXT NOT NULL,
            mime_type   TEXT DEFAULT '',
            file_size   INTEGER DEFAULT 0,
            file_data   BLOB NOT NULL,
            account_id  INTEGER DEFAULT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            todo_id     INTEGER DEFAULT NULL REFERENCES todos(id) ON DELETE CASCADE,
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    # Create knowledge table (folder tree + documents)
    c2.execute("""
        CREATE TABLE IF NOT EXISTS knowledge (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_id   INTEGER DEFAULT NULL REFERENCES knowledge(id) ON DELETE CASCADE,
            title       TEXT NOT NULL,
            content     TEXT DEFAULT '',
            is_folder   INTEGER DEFAULT 0,
            sort_order  REAL DEFAULT 0,
            tags        TEXT DEFAULT '',
            file_format TEXT DEFAULT 'md',
            created_at  TEXT DEFAULT (datetime('now','localtime')),
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    # Add file_format column for older databases
    try:
        c2.execute("ALTER TABLE knowledge ADD COLUMN file_format TEXT DEFAULT 'md'")
    except Exception:
        pass  # Column already exists
    try:
        c2.execute("ALTER TABLE todos ADD COLUMN status TEXT DEFAULT 'active'")
    except Exception:
        pass
    try:
        c2.execute("ALTER TABLE todos ADD COLUMN started_at TEXT DEFAULT NULL")
    except Exception:
        pass
    try:
        c2.execute("UPDATE todos SET status='active' WHERE status IS NULL AND completed=0")
    except Exception:
        pass
    try:
        c2.execute("UPDATE todos SET status='completed' WHERE completed=1 AND (status IS NULL OR status='')")
    except Exception:
        pass
    conn2.commit()
    conn2.close()
