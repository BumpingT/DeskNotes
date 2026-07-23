"""
DeskNotes — Backup and import helpers
"""
import json
import os
import datetime
import traceback

import webview

from backend import account_service, todo_service
from backend.database import get_connection
from backend.crypto import encrypt as enc_fn, decrypt as dec_fn
from backend.logger import get_logger

_log = get_logger()


def save_backup_dialog(enc_key: str, save_path: str = None) -> str:
    """Export encrypted backup to the given path.

    If save_path is None, opens a save dialog (legacy mode).
    Args:
        enc_key: Encryption key.
        save_path: Target file path. If None, opens a save dialog.
    """
    if save_path is None:
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        now = datetime.datetime.now()
        sp = window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=f"desknotes_backup_{now.strftime('%Y%m%d_%H%M%S')}.desk",
            file_types=("加密备份文件 (*.desk)", "全部文件 (*.*)"),
        )
        if not sp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
    else:
        sp = save_path

    try:
        data = {
            "version": 1,
            "exported_at": datetime.datetime.now().isoformat(),
            "accounts": json.loads(account_service.get_all()),
            "todos": json.loads(todo_service.get_all()),
        }
        enc = enc_fn(enc_key, json.dumps(data, ensure_ascii=False, default=str))
        with open(sp, "w", encoding="utf-8") as f:
            f.write(enc)
        return json.dumps({"success": True, "path": sp})
    except Exception as e:
        _log.error(f"Backup failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


def save_text_file(content: str, default_name: str, filter_desc: str, filter_ext: str) -> str:
    """Open a save dialog and write text content to a file."""
    window = webview.windows[0] if webview.windows else None
    if not window:
        return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)

    # Strip leading dot from filter_ext to avoid "*..ext" double-dot issue
    ext_clean = filter_ext.lstrip('.')
    sp = window.create_file_dialog(
        webview.SAVE_DIALOG,
        save_filename=default_name,
        file_types=(f"{filter_desc} (*.{ext_clean})", "All files (*.*)"),
    )
    if not sp:
        return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
    if isinstance(sp, (tuple, list)):
        sp = sp[0]

    try:
        with open(sp, "w", encoding="utf-8") as f:
            f.write(content)
        return json.dumps({"success": True, "path": sp})
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


def import_backup_dialog(enc_key: str, file_path: str = None) -> str:
    """Import an encrypted backup (.desk file) from the given path.

    If file_path is None, opens a file dialog (legacy mode).
    Args:
        enc_key: Encryption key.
        file_path: Source file path. If None, opens a file dialog.
    """
    if file_path is None:
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        fp = window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("加密备份文件 (*.desk)", "全部文件 (*.*)"),
        )
        if not fp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        if isinstance(fp, (tuple, list)):
            fp = fp[0]
    else:
        fp = file_path

    if not fp or not os.path.exists(fp):
        return json.dumps({"success": False, "error": "文件不存在"}, ensure_ascii=False)

    try:
        with open(fp, "r", encoding="utf-8-sig") as f:
            encrypted = f.read().strip("\ufeff\u00a0 \t\n\r")
        data = json.loads(dec_fn(enc_key, encrypted))
    except Exception as e:
        _log.error(f"Import decrypt failed: {e}")
        return json.dumps({"success": False, "error": "解密失败"}, ensure_ascii=False)

    conn = None
    try:
        conn = get_connection()
        cnt = {"accounts_added": 0, "accounts_skipped": 0, "todos_added": 0, "todos_skipped": 0}
        imported_accounts = []
        imported_todos = []
        for a in data.get("accounts", []):
            try:
                cur = conn.execute(
                    "INSERT INTO accounts (platform, username, password, note, tags, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        a["platform"],
                        a["username"],
                        enc_fn(enc_key, a.get("password", "")),
                        a.get("note", ""),
                        a.get("tags", ""),
                        a.get("created_at", datetime.datetime.now().isoformat()),
                        datetime.datetime.now().isoformat(),
                    ),
                )
                cnt["accounts_added"] += 1
                imported_accounts.append({
                    "id": cur.lastrowid,
                    "platform": a["platform"],
                    "username": a["username"],
                    "password": a.get("password", ""),
                    "note": a.get("note", ""),
                    "tags": a.get("tags", ""),
                    "created_at": a.get("created_at", datetime.datetime.now().isoformat()),
                    "updated_at": datetime.datetime.now().isoformat(),
                    "attach_count": 0,
                })
            except Exception:
                cnt["accounts_skipped"] += 1
        for t in data.get("todos", []):
            dup = conn.execute(
                "SELECT COUNT(*) FROM todos WHERE title=? AND created_at=?",
                (t["title"], t.get("created_at", ""))
            ).fetchone()[0]
            if dup > 0:
                cnt["todos_skipped"] += 1
                continue
            cur = conn.execute(
                "INSERT INTO todos (title, description, priority, completed, due_date, created_at, completed_at) VALUES (?,?,?,?,?,?,?)",
                (
                    t["title"],
                    t.get("description", ""),
                    t.get("priority", 1),
                    t.get("completed", 0),
                    t.get("due_date"),
                    t.get("created_at"),
                    t.get("completed_at"),
                ),
            )
            cnt["todos_added"] += 1
            imported_todos.append({
                "id": cur.lastrowid,
                "title": t["title"],
                "description": t.get("description", ""),
                "priority": t.get("priority", 1),
                "completed": t.get("completed", 0),
                "due_date": t.get("due_date"),
                "created_at": t.get("created_at"),
                "completed_at": t.get("completed_at"),
            })
        conn.commit()
        return json.dumps({"success": True, "imported_accounts": imported_accounts, "imported_todos": imported_todos, **cnt}, ensure_ascii=False)
    except Exception as e:
        if conn:
            conn.rollback()
        _log.error(f"Import failed: {e}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        if conn:
            conn.close()
