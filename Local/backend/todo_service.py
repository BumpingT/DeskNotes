"""
DeskNotes — Todo CRUD service
DeskNotes — 待办事项增删改查服务
"""
import json
import traceback
from backend.database import get_connection
from backend.logger import get_logger

_log = get_logger()


def get_all(filter_text: str = "", limit: int = 0, offset: int = 0) -> str:
    """Return JSON array of todos. limit=0 means no limit."""
    """获取所有待办事项，返回 JSON 数组。limit=0 表示不限制。"""
    conn = get_connection()
    where_clause = ""
    params = []
    if filter_text:
        kw = f"%{filter_text}%"
        where_clause = "WHERE title LIKE ? OR description LIKE ?"
        params = [kw, kw]

    sql = f"""SELECT id, title, description, priority, completed, status, started_at, completed_at, due_date, created_at, sort_order
              FROM todos {where_clause}
              ORDER BY completed ASC, sort_order ASC, created_at DESC"""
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
        result.append({
            "id": r["id"],
            "title": r["title"],
            "description": r["description"],
            "priority": r["priority"],    # 0=低, 1=中, 2=高
            "completed": r["completed"],
            "started_at": r["started_at"] if "started_at" in r.keys() else None,
            "completed_at": r["completed_at"] if "completed_at" in r.keys() else None,
            "status": r["status"] if r["status"] is not None else "active",
            "due_date": r["due_date"],
            "created_at": r["created_at"],
            "sort_order": r["sort_order"],
        })
    return json.dumps(result, ensure_ascii=False)


def get_count(filter_text: str = "") -> int:
    """Return total number of todos matching filter."""
    """返回匹配筛选条件的待办事项总数。"""
    conn = get_connection()
    if filter_text:
        kw = f"%{filter_text}%"
        cnt = conn.execute(
            "SELECT COUNT(*) as c FROM todos WHERE title LIKE ? OR description LIKE ?",
            (kw, kw),
        ).fetchone()["c"]
    else:
        cnt = conn.execute("SELECT COUNT(*) as c FROM todos").fetchone()["c"]
    conn.close()
    return cnt


def create(data: dict) -> str:
    """Create todo, return JSON {success, id}. New items appear at top (sort_order=0)."""
    """创建待办事项，返回 JSON {success, id}。新事项排在最上面（sort_order=0）。"""
    title = data.get("title", "")
    conn = get_connection()
    try:
        # New items get sort_order=0 so they appear first (sorted ASC, then by created_at DESC)
        # 新事项 sort_order=0，升序排列时排在前面，同级再按创建时间倒序
        cur = conn.execute(
            "INSERT INTO todos (title, description, priority, due_date, sort_order) VALUES (?, ?, ?, ?, 0)",
            (title, data.get("description", ""),
             int(data.get("priority", 1)), data.get("due_date", None)),
        )
        conn.commit()
        new_id = cur.lastrowid
        _log.info(f"Todo created: #{new_id} '{title}'")
        conn.close()
        return json.dumps({"success": True, "id": new_id}, ensure_ascii=False)
    except Exception as e:
        conn.close()
        _log.error(f"Create todo failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


def update(id: int, data: dict) -> str:
    """Update todo, return JSON {success}."""
    """更新待办事项，返回 JSON {success}。"""
    conn = get_connection()
    conn.execute(
        """UPDATE todos SET title=?, description=?, priority=?, due_date=?, started_at=? WHERE id=?""",
        (data.get("title", ""), data.get("description", ""),
         int(data.get("priority", 1)), data.get("due_date", None), data.get("started_at", None), id),
    )
    conn.commit()
    conn.close()
    _log.info(f"Todo updated: #{id}")
    return json.dumps({"success": True}, ensure_ascii=False)


def toggle(id: int) -> str:
    """Toggle completed status, return JSON {success, completed, completed_at}."""
    """切换待办事项的完成状态，返回 JSON {success, completed, completed_at}。"""
    conn = get_connection()
    row = conn.execute("SELECT completed, status, started_at FROM todos WHERE id=?", (id,)).fetchone()
    if not row:
        conn.close()
        _log.warning(f"Toggle failed: todo #{id} not found")
        return json.dumps({"success": False, "error": "not found"}, ensure_ascii=False)

    cur_status = row["status"] if "status" in row.keys() else ("completed" if row["completed"] else "active")
    status_cycle = {"active": "in_progress", "in_progress": "completed", "completed": "active"}
    new_status = status_cycle.get(cur_status, "active")
    orig_started_at = row["started_at"] if "started_at" in row.keys() else None
    completed_at = None
    from datetime import datetime
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if new_status == "in_progress":
        conn.execute(
            "UPDATE todos SET completed=0, status=?, started_at=?, completed_at=NULL WHERE id=?",
            (new_status, now_str, id),
        )
    elif new_status == "completed":
        conn.execute(
            "UPDATE todos SET completed=1, status=?, completed_at=? WHERE id=?",
            (new_status, now_str, id),
        )
    else:
        conn.execute(
            "UPDATE todos SET completed=0, status=?, started_at=NULL, completed_at=NULL WHERE id=?",
            (new_status, id),
        )
    conn.commit()
    conn.close()
    status_label = "完成" if new_status else "取消完成"
    _log.info(f"Todo #{id} {status_label}")
    return json.dumps({
        "success": True,
        "completed": 1 if new_status == "completed" else 0,
        "status": new_status,
        "completed_at": now_str if new_status == "completed" else None,
        "started_at": now_str if new_status == "in_progress" else orig_started_at,
    }, ensure_ascii=False)


def delete(id: int) -> str:
    """Delete todo, return JSON {success}. Returns error if not found."""
    """删除待办事项，返回 JSON {success}。若不存在则返回错误。"""
    conn = get_connection()
    cur = conn.execute("DELETE FROM todos WHERE id=?", (id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        _log.warning(f"Todo delete: #{id} not found")
        return json.dumps({"success": False, "error": "记录不存在"}, ensure_ascii=False)
    _log.info(f"Todo deleted: #{id}")
    return json.dumps({"success": True}, ensure_ascii=False)


def reorder(ordered_ids: list) -> str:
    """
    Reorder todos by assigning sequential sort_order values.
    ordered_ids: list of todo IDs in desired order.
    Returns JSON {success}.

    根据传入的 ID 列表重新排序待办事项。
    ordered_ids: 按目标顺序排列的待办 ID 列表。
    返回 JSON {success}。
    """
    conn = get_connection()
    try:
        for idx, tid in enumerate(ordered_ids):
            conn.execute(
                "UPDATE todos SET sort_order=? WHERE id=?",
                ((idx + 1) * 10, tid),   # 每次递增 10，方便后续插入
            )
        conn.commit()
        _log.info(f"Todos reordered: {len(ordered_ids)} items")
        conn.close()
        return json.dumps({"success": True}, ensure_ascii=False)
    except Exception as e:
        conn.rollback()
        conn.close()
        _log.error(f"Reorder failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
