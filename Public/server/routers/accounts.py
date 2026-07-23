"""
DeskNotes Server — Accounts API
"""
import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from server.database import get_connection
from server.routers.auth import verify_token

router = APIRouter()


def _get_user(token_data: dict = Depends(verify_token)):
    return token_data["user_id"]


class AccountData(BaseModel):
    platform: str
    username: str
    password: str
    note: Optional[str] = ""
    tags: Optional[str] = ""


@router.get("")
def list_accounts(filter_text: str = "", user_id: int = Depends(_get_user)):
    conn = get_connection()
    if filter_text:
        kw = f"%{filter_text}%"
        rows = conn.execute(
            """SELECT id, platform, username, password, note, tags, created_at
               FROM accounts WHERE user_id=? AND (platform LIKE ? OR username LIKE ? OR note LIKE ? OR tags LIKE ?)
               ORDER BY updated_at DESC""",
            (user_id, kw, kw, kw, kw),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT id, platform, username, password, note, tags, created_at
               FROM accounts WHERE user_id=? ORDER BY updated_at DESC""",
            (user_id,),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("")
def create_account(data: AccountData, user_id: int = Depends(_get_user)):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO accounts (user_id, platform, username, password, note, tags) VALUES (?,?,?,?,?,?)",
        (user_id, data.platform, data.username, data.password, data.note, data.tags),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"success": True, "id": new_id}


@router.put("/{account_id}")
def update_account(account_id: int, data: AccountData, user_id: int = Depends(_get_user)):
    conn = get_connection()
    conn.execute(
        """UPDATE accounts SET platform=?, username=?, password=?, note=?, tags=?,
           updated_at=datetime('now','localtime') WHERE id=? AND user_id=?""",
        (data.platform, data.username, data.password, data.note, data.tags, account_id, user_id),
    )
    conn.commit()
    conn.close()
    return {"success": True}


@router.delete("/{account_id}")
def delete_account(account_id: int, user_id: int = Depends(_get_user)):
    conn = get_connection()
    conn.execute("DELETE FROM accounts WHERE id=? AND user_id=?", (account_id, user_id))
    conn.commit()
    conn.close()
    return {"success": True}
