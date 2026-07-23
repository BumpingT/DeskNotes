"""
DeskNotes — Knowledge Base CRUD service (folder tree + Markdown documents)
"""
import json
import traceback
from backend.database import get_connection
from backend.logger import get_logger

_log = get_logger()


def get_tree() -> str:
    """Return nested folder tree as JSON. Only folders (is_folder=1) are included."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, parent_id, title, sort_order FROM knowledge WHERE is_folder=1 ORDER BY sort_order ASC, id ASC"
    ).fetchall()
    conn.close()

    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "parent_id": r["parent_id"],
            "title": r["title"],
            "sort_order": r["sort_order"],
        })

    children_map = {}
    for item in items:
        pid = item["parent_id"]
        if pid not in children_map:
            children_map[pid] = []
        children_map[pid].append(item)

    def build_children(parent_id):
        result = []
        for item in sorted(children_map.get(parent_id, []), key=lambda x: x["sort_order"]):
            node = {
                "id": item["id"],
                "title": item["title"],
                "children": build_children(item["id"]),
            }
            result.append(node)
        return result

    tree = build_children(None)
    return json.dumps(tree, ensure_ascii=False)


def get_docs(parent_id: int = 0, filter_text: str = "") -> str:
    """Return JSON array of documents (non-folder items) under a parent folder."""
    conn = get_connection()
    params = []
    where_parts = ["is_folder=0"]

    if parent_id:
        where_parts.append("parent_id=?")
        params.append(parent_id)
    else:
        where_parts.append("parent_id IS NULL")

    if filter_text:
        kw = f"%{filter_text}%"
        where_parts.append("(title LIKE ? OR content LIKE ? OR tags LIKE ?)")
        params.extend([kw, kw, kw])

    where = " AND ".join(where_parts)
    sql = f"""SELECT id, parent_id, title, content, is_folder, sort_order, tags, file_format, created_at, updated_at
              FROM knowledge WHERE {where}
              ORDER BY sort_order ASC, updated_at DESC"""
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    result = []
    for r in rows:
        result.append({
            "id": r["id"],
            "parent_id": r["parent_id"],
            "title": r["title"],
            "content": r["content"],
            "sort_order": r["sort_order"],
            "tags": r["tags"],
            "file_format": r["file_format"] if "file_format" in r.keys() else "md",
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        })
    return json.dumps(result, ensure_ascii=False)


def get_doc(id: int) -> str:
    """Return a single document (including content) as JSON."""
    conn = get_connection()
    row = conn.execute(
        "SELECT id, parent_id, title, content, is_folder, sort_order, tags, file_format, created_at, updated_at FROM knowledge WHERE id=?",
        (id,),
    ).fetchone()
    conn.close()
    if not row:
        return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)
    return json.dumps({
        "success": True,
        "id": row["id"],
        "parent_id": row["parent_id"],
        "title": row["title"],
        "content": row["content"],
        "is_folder": row["is_folder"],
        "sort_order": row["sort_order"],
        "tags": row["tags"],
        "file_format": row["file_format"] if "file_format" in row.keys() else "md",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }, ensure_ascii=False)


def get_count(filter_text: str = "") -> int:
    """Return total number of documents matching filter."""
    conn = get_connection()
    if filter_text:
        kw = f"%{filter_text}%"
        cnt = conn.execute(
            "SELECT COUNT(*) as c FROM knowledge WHERE is_folder=0 AND (title LIKE ? OR content LIKE ? OR tags LIKE ?)",
            (kw, kw, kw),
        ).fetchone()["c"]
    else:
        cnt = conn.execute("SELECT COUNT(*) as c FROM knowledge WHERE is_folder=0").fetchone()["c"]
    conn.close()
    return cnt


def create(data: dict) -> str:
    """Create a document or folder, return JSON {success, id}."""
    title = data.get("title", "").strip()
    if not title:
        return json.dumps({"success": False, "error": "Title cannot be empty"}, ensure_ascii=False)

    parent_id = data.get("parent_id", None)
    is_folder = 1 if data.get("is_folder") else 0
    tags = data.get("tags", "")
    content = data.get("content", "")
    file_format = data.get("file_format", "md")

    conn = get_connection()
    try:
        if parent_id:
            row = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_sort FROM knowledge WHERE parent_id=?",
                (parent_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_sort FROM knowledge WHERE parent_id IS NULL",
            ).fetchone()
        next_sort = row["next_sort"] if row else 1

        cur = conn.execute(
            "INSERT INTO knowledge (parent_id, title, content, is_folder, sort_order, tags, file_format) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (parent_id, title, content, is_folder, next_sort, tags, file_format),
        )
        conn.commit()
        new_id = cur.lastrowid
        item_type = "folder" if is_folder else "document"
        _log.info(f"Knowledge {item_type} created: #{new_id} '{title}'")
        conn.close()
        return json.dumps({"success": True, "id": new_id}, ensure_ascii=False)
    except Exception as e:
        conn.close()
        _log.error(f"Create knowledge failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


def update(id: int, data: dict) -> str:
    """Update document/folder, return JSON {success}. Only updates provided fields."""
    conn = get_connection()
    try:
        fields = []
        params = []
        for key in ("title", "content", "tags", "sort_order", "file_format"):
            if key in data:
                fields.append(f"{key}=?")
                params.append(data[key])
        if "parent_id" in data:
            fields.append("parent_id=?")
            params.append(data["parent_id"])

        if not fields:
            conn.close()
            return json.dumps({"success": False, "error": "No fields to update"}, ensure_ascii=False)

        fields.append("updated_at=datetime('now','localtime')")
        params.append(id)
        sql = f"UPDATE knowledge SET {', '.join(fields)} WHERE id=?"
        conn.execute(sql, params)
        conn.commit()
        _log.info(f"Knowledge updated: #{id}")
        conn.close()
        return json.dumps({"success": True}, ensure_ascii=False)
    except Exception as e:
        conn.close()
        _log.error(f"Update knowledge #{id} failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


def delete(id: int) -> str:
    """Delete document/folder. Folders cascade-delete all children."""
    conn = get_connection()
    try:
        conn.execute("PRAGMA recursive_triggers=ON")
        cur = conn.execute("DELETE FROM knowledge WHERE id=?", (id,))
        conn.commit()
        conn.close()
        if cur.rowcount == 0:
            _log.warning(f"Knowledge delete: #{id} not found")
            return json.dumps({"success": False, "error": "Record not found"}, ensure_ascii=False)
        _log.info(f"Knowledge deleted: #{id}")
        return json.dumps({"success": True}, ensure_ascii=False)
    except Exception as e:
        conn.close()
        _log.error(f"Delete knowledge #{id} failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


def move(id: int, new_parent_id: int = None, sort_order: int = None) -> str:
    """Move document/folder to a new parent folder."""
    conn = get_connection()
    try:
        params = []
        if new_parent_id is not None:
            params.append(new_parent_id)
        else:
            params.append(None)
        sql = "UPDATE knowledge SET parent_id=?"
        if sort_order is not None:
            sql += ", sort_order=?"
            params.append(sort_order)
        sql += ", updated_at=datetime('now','localtime') WHERE id=?"
        params.append(id)
        conn.execute(sql, params)
        conn.commit()
        _log.info(f"Knowledge moved: #{id} to parent={new_parent_id}")
        conn.close()
        return json.dumps({"success": True}, ensure_ascii=False)
    except Exception as e:
        conn.close()
        _log.error(f"Move knowledge #{id} failed: {traceback.format_exc()}")
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)




# ─── Export functions（导出功能） ───
def export_txt(id: int) -> str:
    from backend.knowledge_export import export_txt as _et
    return _et(get_connection, id)

def export_docx(id: int) -> str:
    from backend.knowledge_export import export_docx as _ed
    return _ed(get_connection, id)

def export_xlsx(id: int) -> str:
    from backend.knowledge_export import export_xlsx as _ex
    return _ex(get_connection, id)

def export_pptx(id: int) -> str:
    from backend.knowledge_export import export_pptx as _ep
    return _ep(get_connection, id)
