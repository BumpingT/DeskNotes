"""
DeskNotes Server — Database setup (SQLite for local testing, swap to PostgreSQL for prod)
DeskNotes 服务端 — 数据库设置（本地使用 SQLite，生产环境可切换到 PostgreSQL）
"""
import sqlite3, os

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server_data")
DB_PATH = os.path.join(DB_DIR, "desknotes_server.db")


def get_connection():
    """获取服务端数据库连接（启用 WAL 模式和外键约束）。"""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")       # WAL 模式提升并发
    conn.execute("PRAGMA foreign_keys=ON")         # 启用外键
    return conn


def init_db():
    """初始化服务端数据库：创建 users、accounts、todos、attachments 表。"""
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT NOT NULL UNIQUE,
            password    TEXT NOT NULL,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS accounts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            platform    TEXT NOT NULL,
            username    TEXT NOT NULL,
            password    TEXT NOT NULL,
            note        TEXT DEFAULT '',
            tags        TEXT DEFAULT '',
            created_at  TEXT DEFAULT (datetime('now','localtime')),
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS todos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title        TEXT NOT NULL,
            description  TEXT DEFAULT '',
            priority     INTEGER DEFAULT 1,
            completed    INTEGER DEFAULT 0,
            due_date     TEXT DEFAULT NULL,
            created_at   TEXT DEFAULT (datetime('now','localtime')),
            completed_at TEXT DEFAULT NULL,
            sort_order   REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS attachments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            filename    TEXT NOT NULL,
            mime_type   TEXT DEFAULT '',
            file_size   INTEGER DEFAULT 0,
            file_data   BLOB NOT NULL,
            account_id  INTEGER DEFAULT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            todo_id     INTEGER DEFAULT NULL REFERENCES todos(id) ON DELETE CASCADE,
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS knowledge (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            parent_id   INTEGER DEFAULT NULL REFERENCES knowledge(id) ON DELETE CASCADE,
            title       TEXT NOT NULL,
            content     TEXT DEFAULT '',
            is_folder   INTEGER DEFAULT 0,
            sort_order  REAL DEFAULT 0,
            tags        TEXT DEFAULT '',
            created_at  TEXT DEFAULT (datetime('now','localtime')),
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()
    conn.close()
