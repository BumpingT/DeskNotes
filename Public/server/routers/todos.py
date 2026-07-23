"""
DeskNotes Server — Todos API
"""
import json, datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from server.database import get_connection
from server.routers.auth import verify_token

router = APIRouter()


def _get_user(token_data: dict = Depends(verify_token)):
    return token_data["user_id"]


class TodoData(BaseModel):
    title: str
    description: Optional[str] = ""
    priority: Optional[int] = 1
    due_date: Optional[str] = None


@router.get("")
def list_todos(filter_text: str = "", user_id: int = Depends(_get_user)):
    conn = get_connection()
    if filter_text:
        kw = f"%{filter_text}%"
        rows = conn.execute(
            """SELECT id, title, description, priority, completed, due_date, created_at, sort_order
               FROM todos WHERE user_id=? AND (title LIKE ? OR description LIKE ?)
               ORDER BY completed ASC, sort_order ASC, created_at DESC""",
            (user_id, kw, kw),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT id, title, description, priority, completed, due_date, created_at, sort_order
               FROM todos WHERE user_id=? ORDER BY completed ASC, sort_order ASC, created_at DESC""",
            (user_id,),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("")
def create_todo(data: TodoData, user_id: int = Depends(_get_user)):
    conn = get_connection()
    row = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_sort FROM todos WHERE user_id=?",
                       (user_id,)).fetchone()
    next_sort = row["next_sort"] if row else 1
    cur = conn.execute(
        "INSERT INTO todos (user_id, title, description, priority, due_date, sort_order) VALUES (?,?,?,?,?,?)",
        (user_id, data.title, data.description, data.priority, data.due_date, next_sort),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"success": True, "id": new_id}


@router.put("/{todo_id}")
def update_todo(todo_id: int, data: TodoData, user_id: int = Depends(_get_user)):
    conn = get_connection()
    conn.execute(
        "UPDATE todos SET title=?, description=?, priority=?, due_date=? WHERE id=? AND user_id=?",
        (data.title, data.description, data.priority, data.due_date, todo_id, user_id),
    )
    conn.commit()
    conn.close()
    return {"success": True}


@router.post("/{todo_id}/toggle")
def toggle_todo(todo_id: int, user_id: int = Depends(_get_user)):
    conn = get_connection()
    row = conn.execute("SELECT completed FROM todos WHERE id=? AND user_id=?", (todo_id, user_id)).fetchone()
    if not row:
        conn.close()
        return {"success": False, "error": "not found"}
    new_status = 0 if row["completed"] else 1
    completed_at = None
    if new_status:
        completed_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE todos SET completed=?, completed_at=? WHERE id=?", (new_status, completed_at, todo_id))
    else:
        conn.execute("UPDATE todos SET completed=?, completed_at=NULL WHERE id=?", (new_status, todo_id))
    conn.commit()
    conn.close()
    return {"success": True, "completed": new_status, "completed_at": completed_at}


@router.delete("/{todo_id}")
def delete_todo(todo_id: int, user_id: int = Depends(_get_user)):
    conn = get_connection()
    conn.execute("DELETE FROM todos WHERE id=? AND user_id=?", (todo_id, user_id))
    conn.commit()
    conn.close()
    return {"success": True}


class ReorderData(BaseModel):
    ids: list


@router.post("/reorder")
def reorder_todos(data: ReorderData, user_id: int = Depends(_get_user)):
    conn = get_connection()
    for idx, tid in enumerate(data.ids):
        conn.execute("UPDATE todos SET sort_order=? WHERE id=? AND user_id=?", ((idx + 1) * 10, tid, user_id))
    conn.commit()
    conn.close()
    return {"success": True}
