"""
DeskNotes Server — Knowledge Base API
DeskNotes 服务端 — 知识库 API
"""
import json
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from server.database import get_connection
from server.routers.auth import verify_token

router = APIRouter()


def _get_user(token_data: dict = Depends(verify_token)):
    """从 JWT 令牌中提取用户 ID。"""
    return token_data["user_id"]


class KnowledgeData(BaseModel):
    """知识库数据请求体。"""
    title: str
    content: Optional[str] = ""
    parent_id: Optional[int] = None
    is_folder: Optional[int] = 0
    tags: Optional[str] = ""
    sort_order: Optional[int] = None


@router.get("/tree")
def get_tree(user_id: int = Depends(_get_user)):
    """获取文件夹目录树。"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, parent_id, title, sort_order FROM knowledge WHERE is_folder=1 AND user_id=? ORDER BY sort_order ASC, id ASC",
        (user_id,),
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

    return build_children(None)


@router.get("")
def list_knowledge(parent_id: int = 0, filter_text: str = "", user_id: int = Depends(_get_user)):
    """获取指定文件夹下的文档列表。"""
    conn = get_connection()
    params = [user_id]
    where_parts = ["is_folder=0", "user_id=?"]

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
    rows = conn.execute(
        f"""SELECT id, parent_id, title, content, is_folder, sort_order, tags, created_at, updated_at
            FROM knowledge WHERE {where}
            ORDER BY sort_order ASC, updated_at DESC""",
        params,
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/{knowledge_id}")
def get_knowledge(knowledge_id: int, user_id: int = Depends(_get_user)):
    """获取单个文档（含内容）。"""
    conn = get_connection()
    row = conn.execute(
        "SELECT id, parent_id, title, content, is_folder, sort_order, tags, created_at, updated_at FROM knowledge WHERE id=? AND user_id=?",
        (knowledge_id, user_id),
    ).fetchone()
    conn.close()
    if not row:
        return {"success": False, "error": "文档不存在"}
    return {"success": True, **dict(row)}


@router.post("")
def create_knowledge(data: KnowledgeData, user_id: int = Depends(_get_user)):
    """创建知识库文档或文件夹。"""
    title = data.title.strip()
    if not title:
        return {"success": False, "error": "标题不能为空"}

    conn = get_connection()
    if data.parent_id:
        row = conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_sort FROM knowledge WHERE parent_id=? AND user_id=?",
            (data.parent_id, user_id),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_sort FROM knowledge WHERE parent_id IS NULL AND user_id=?",
            (user_id,),
        ).fetchone()
    next_sort = row["next_sort"] if row else 1

    cur = conn.execute(
        "INSERT INTO knowledge (user_id, parent_id, title, content, is_folder, sort_order, tags) VALUES (?,?,?,?,?,?,?)",
        (user_id, data.parent_id, data.title, data.content, data.is_folder, data.sort_order or next_sort, data.tags),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"success": True, "id": new_id}


@router.put("/{knowledge_id}")
def update_knowledge(knowledge_id: int, data: KnowledgeData, user_id: int = Depends(_get_user)):
    """更新知识库文档或文件夹。"""
    conn = get_connection()
    fields = []
    params = []
    if data.title is not None:
        fields.append("title=?")
        params.append(data.title)
    if data.content is not None:
        fields.append("content=?")
        params.append(data.content)
    if data.tags is not None:
        fields.append("tags=?")
        params.append(data.tags)
    if data.sort_order is not None:
        fields.append("sort_order=?")
        params.append(data.sort_order)
    if data.parent_id is not None:
        fields.append("parent_id=?")
        params.append(data.parent_id)

    if not fields:
        conn.close()
        return {"success": False, "error": "没有需要更新的字段"}

    fields.append("updated_at=datetime('now','localtime')")
    params.extend([knowledge_id, user_id])
    conn.execute(
        f"UPDATE knowledge SET {', '.join(fields)} WHERE id=? AND user_id=?",
        params,
    )
    conn.commit()
    conn.close()
    return {"success": True}


@router.delete("/{knowledge_id}")
def delete_knowledge(knowledge_id: int, user_id: int = Depends(_get_user)):
    """删除知识库文档或文件夹（级联删除子项）。"""
    conn = get_connection()
    conn.execute("PRAGMA recursive_triggers=ON")
    conn.execute("DELETE FROM knowledge WHERE id=? AND user_id=?", (knowledge_id, user_id))
    conn.commit()
    conn.close()
    return {"success": True}


@router.post("/{knowledge_id}/move")
def move_knowledge(knowledge_id: int, new_parent_id: Optional[int] = None, user_id: int = Depends(_get_user)):
    """移动文档/文件夹到新的父文件夹。"""
    conn = get_connection()
    conn.execute(
        "UPDATE knowledge SET parent_id=?, updated_at=datetime('now','localtime') WHERE id=? AND user_id=?",
        (new_parent_id, knowledge_id, user_id),
    )
    conn.commit()
    conn.close()
    return {"success": True}
