"""
DeskNotes — Attachment service (files stored as BLOB in SQLite)
DeskNotes — 附件服务（文件以 BLOB 形式存储在 SQLite 中）

Files are uploaded via native file dialog, stored in the database,
and opened by extracting to a temp directory then launching the
system default application.
文件通过原生文件对话框上传，存储在数据库中，
打开时提取到临时目录，然后用系统默认程序打开。
"""
import json
from backend.database import get_connection
from backend.logger import get_logger

_log = get_logger()

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB 文件大小上限


def _row_to_dict(r):
    """Convert a sqlite3.Row to a dict, excluding the BLOB field."""
    """将 sqlite3.Row 转换为字典（排除 BLOB 字段）。"""
    return {
        "id": r["id"],
        "filename": r["filename"],
        "mime_type": r["mime_type"],
        "file_size": r["file_size"],
        "account_id": r["account_id"],
        "todo_id": r["todo_id"],
        "created_at": r["created_at"],
    }


def get_counts(account_ids=None, todo_ids=None):
    """Return attachment counts grouped by account_id or todo_id.
    返回按 account_id 或 todo_id 分组的附件数量。

    Returns JSON:  {"a_1": 3, "a_2": 0, "t_1": 1, ...}
    """
    conn = get_connection()
    result = {}

    if account_ids:
        ids = [int(x) for x in account_ids if x]
        if ids:
            ph = ",".join("?" * len(ids))
            rows = conn.execute(
                f"SELECT account_id, COUNT(*) as cnt FROM attachments WHERE account_id IN ({ph}) GROUP BY account_id",
                ids,
            ).fetchall()
            for r in rows:
                result[f"a{r['account_id']}"] = r["cnt"]
        # 为没有附件的 ID 补 0
        for aid in ids:
            key = f"a{aid}"
            result.setdefault(key, 0)

    if todo_ids:
        ids = [int(x) for x in todo_ids if x]
        if ids:
            ph = ",".join("?" * len(ids))
            rows = conn.execute(
                f"SELECT todo_id, COUNT(*) as cnt FROM attachments WHERE todo_id IN ({ph}) GROUP BY todo_id",
                ids,
            ).fetchall()
            for r in rows:
                result[f"t{r['todo_id']}"] = r["cnt"]
        for tid in ids:
            key = f"t{tid}"
            result.setdefault(key, 0)

    conn.close()
    return json.dumps(result, ensure_ascii=False)


def get_list(account_id=None, todo_id=None):
    """Return a list of attachments (without file_data) as JSON."""
    """获取附件列表（不含 file_data），返回 JSON。"""
    conn = get_connection()

    if account_id:
        rows = conn.execute(
            """SELECT id, filename, mime_type, file_size, account_id, todo_id, created_at
               FROM attachments WHERE account_id=? ORDER BY created_at DESC""",
            (account_id,),
        ).fetchall()
    elif todo_id:
        rows = conn.execute(
            """SELECT id, filename, mime_type, file_size, account_id, todo_id, created_at
               FROM attachments WHERE todo_id=? ORDER BY created_at DESC""",
            (todo_id,),
        ).fetchall()
    else:
        rows = []

    conn.close()
    return json.dumps([_row_to_dict(r) for r in rows], ensure_ascii=False)


def create(filename, mime_type, file_data, account_id=None, todo_id=None):
    """Insert a new attachment record.
    插入新的附件记录。

    Returns JSON:  {"success": true, "id": N}
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            """INSERT INTO attachments (filename, mime_type, file_size, file_data, account_id, todo_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (filename, mime_type, len(file_data), file_data, account_id, todo_id),
        )
        conn.commit()
        new_id = cur.lastrowid
        _log.info(f"Attachment saved: #{new_id} '{filename}' ({len(file_data)} bytes)")
        return json.dumps({"success": True, "id": new_id}, ensure_ascii=False)
    except Exception as e:
        conn.rollback()
        _log.error(f"Attachment save failed: {e}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        conn.close()


def get_data(attachment_id):
    """Fetch a single attachment's metadata + BLOB data.
    获取单个附件的元数据和 BLOB 数据。

    Returns a sqlite3.Row or None.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT id, filename, file_data FROM attachments WHERE id=?",
        (attachment_id,),
    ).fetchone()
    conn.close()
    return row


def delete(attachment_id):
    """Delete an attachment by ID.
    按 ID 删除附件。

    Returns JSON:  {"success": true}
    """
    conn = get_connection()
    try:
        conn.execute("DELETE FROM attachments WHERE id=?", (attachment_id,))
        conn.commit()
        _log.info(f"Attachment deleted: #{attachment_id}")
        return json.dumps({"success": True}, ensure_ascii=False)
    except Exception as e:
        conn.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        conn.close()
