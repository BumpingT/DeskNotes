"""
DeskNotes — Account CRUD service
DeskNotes — 账号增删改查服务
"""
import json
import traceback
from backend.database import get_connection
from backend.crypto import encrypt, decrypt
from backend.logger import get_logger

_MASTER_PASSWORD = None  # 运行时设置的主密码
_log = get_logger()


def set_master_password(pwd: str):
    """设置主密码（由前端在验证后调用）。"""
    global _MASTER_PASSWORD
    _MASTER_PASSWORD = pwd


def get_all(filter_text: str = "", limit: int = 0, offset: int = 0) -> str:
    """Return JSON array of accounts. limit=0 means no limit."""
    """获取所有账号，返回 JSON 数组。limit=0 表示不限制。"""
    conn = get_connection()
    where_clause = ""
    params = []
    if filter_text:
        kw = f"%{filter_text}%"
        where_clause = "WHERE a.platform LIKE ? OR a.username LIKE ? OR a.note LIKE ? OR a.tags LIKE ?"
        params = [kw, kw, kw, kw]

    sql = f"""SELECT a.id, a.platform, a.username, a.password, a.note, a.tags, a.created_at,
                     (SELECT COUNT(*) FROM attachments WHERE account_id = a.id) as attach_count
              FROM accounts a {where_clause}
              ORDER BY a.updated_at DESC"""
    if limit > 0:
        sql += " LIMIT ? OFFSET ?"
        rows = conn.execute(sql, params + [limit, offset]).fetchall()
    elif offset > 0:
        # limit=0 但 offset>0：用极大值作为 LIMIT 来配合 OFFSET 使用
        sql += " LIMIT 2147483647 OFFSET ?"
        rows = conn.execute(sql, params + [offset]).fetchall()
    else:
        rows = conn.execute(sql, params).fetchall()
    conn.close()

    result = []
    for r in rows:
        try:
            pwd_plain = decrypt(_MASTER_PASSWORD, r["password"]) if _MASTER_PASSWORD else r["password"]
        except ValueError as e:
            _log.error(f"Decrypt failed for account #{r['id']}: {e}")
            pwd_plain = "*** DECRYPT ERROR ***"
        except Exception as e:
            _log.error(f"Unexpected error reading account #{r['id']}: {traceback.format_exc()}")
            pwd_plain = "*** ERROR ***"
        result.append({
            "id": r["id"],
            "platform": r["platform"],
            "username": r["username"],
            "password": pwd_plain,
            "note": r["note"],
            "tags": r["tags"],
            "created_at": r["created_at"],
            "attach_count": r["attach_count"],  # 附件数量
        })
    return json.dumps(result, ensure_ascii=False)


def get_count(filter_text: str = "") -> int:
    """Return total number of accounts matching filter."""
    """返回匹配筛选条件的账号总数。"""
    conn = get_connection()
    if filter_text:
        kw = f"%{filter_text}%"
        cnt = conn.execute(
            "SELECT COUNT(*) as c FROM accounts WHERE platform LIKE ? OR username LIKE ? OR note LIKE ? OR tags LIKE ?",
            (kw, kw, kw, kw),
        ).fetchone()["c"]
    else:
        cnt = conn.execute("SELECT COUNT(*) as c FROM accounts").fetchone()["c"]
    conn.close()
    return cnt


def create(data: dict) -> str:
    """Create account, return JSON {success, id}."""
    """创建账号，返回 JSON {success, id}。"""
    platform = data.get("platform", "")
    username = data.get("username", "")
    try:
        encrypted_pwd = encrypt(_MASTER_PASSWORD, data.get("password", ""))
    except Exception as e:
        _log.error(f"Encrypt failed for new account '{platform}/{username}': {e}")
        return json.dumps({"success": False, "error": "加密失败"}, ensure_ascii=False)
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO accounts (platform, username, password, note, tags) VALUES (?, ?, ?, ?, ?)",
        (platform, username, encrypted_pwd,
         data.get("note", ""), data.get("tags", "")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    _log.info(f"Account created: #{new_id} '{platform}/{username}'")
    return json.dumps({"success": True, "id": new_id}, ensure_ascii=False)


def update(id: int, data: dict) -> str:
    """Update account, return JSON {success}."""
    """更新账号，返回 JSON {success}。"""
    platform = data.get("platform", "")
    username = data.get("username", "")
    try:
        encrypted_pwd = encrypt(_MASTER_PASSWORD, data.get("password", ""))
    except Exception as e:
        _log.error(f"Encrypt failed for account #{id} update: {e}")
        return json.dumps({"success": False, "error": "加密失败"}, ensure_ascii=False)
    conn = get_connection()
    conn.execute(
        """UPDATE accounts SET platform=?, username=?, password=?, note=?, tags=?,
           updated_at=datetime('now','localtime') WHERE id=?""",
        (platform, username, encrypted_pwd,
         data.get("note", ""), data.get("tags", ""), id),
    )
    conn.commit()
    conn.close()
    _log.info(f"Account updated: #{id} '{platform}/{username}'")
    return json.dumps({"success": True}, ensure_ascii=False)


def delete(id: int) -> str:
    """Delete account, return JSON {success}. Returns error if not found."""
    """删除账号，返回 JSON {success}。若不存在则返回错误。"""
    conn = get_connection()
    cur = conn.execute("DELETE FROM accounts WHERE id=?", (id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        _log.warning(f"Account delete: #{id} not found")
        return json.dumps({"success": False, "error": "记录不存在"}, ensure_ascii=False)
    _log.info(f"Account deleted: #{id}")
    return json.dumps({"success": True}, ensure_ascii=False)
