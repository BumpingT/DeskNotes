"""
DeskNotes Server — Authentication (register, login, JWT)
"""
import hashlib, hmac, base64, os, json, datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from server.database import get_connection

router = APIRouter()

SECRET_KEY = base64.b64encode(os.urandom(32)).decode()
TOKEN_EXPIRE_DAYS = 30


class RegisterRequest(BaseModel):
    username: str
    password: str

class LoginRequest(BaseModel):
    username: str
    password: str


def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
    return base64.b64encode(salt + dk).decode()

def _verify_password(stored: str, provided: str) -> bool:
    payload = base64.b64decode(stored)
    salt, dk = payload[:16], payload[16:]
    check = hashlib.pbkdf2_hmac("sha256", provided.encode(), salt, 100000)
    return hmac.compare_digest(dk, check)

def _create_token(user_id: int, username: str) -> str:
    payload = json.dumps({
        "user_id": user_id,
        "username": username,
        "exp": (datetime.datetime.now() + datetime.timedelta(days=TOKEN_EXPIRE_DAYS)).isoformat(),
    }, ensure_ascii=False)
    # Simple HMAC-signed token (in prod use python-jose)
    sig = hmac.new(SECRET_KEY.encode(), payload.encode(), "sha256").hexdigest()
    return base64.b64encode(f"{payload}.{sig}".encode()).decode()

def verify_token(token: str) -> dict:
    """Verify token and return user data. Raises on failure."""
    try:
        decoded = base64.b64decode(token).decode()
        payload, sig = decoded.rsplit(".", 1)
        expected = hmac.new(SECRET_KEY.encode(), payload.encode(), "sha256").hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise ValueError("bad sig")
        data = json.loads(payload)
        if datetime.datetime.fromisoformat(data["exp"]) < datetime.datetime.now():
            raise ValueError("expired")
        return data
    except Exception:
        raise HTTPException(status_code=401, detail="无效的登录令牌")


@router.post("/register")
def register(req: RegisterRequest):
    if len(req.username) < 2:
        raise HTTPException(status_code=400, detail="用户名至少 2 个字符")
    if len(req.password) < 4:
        raise HTTPException(status_code=400, detail="密码至少 4 个字符")
    conn = None
    try:
        conn = get_connection()
        cur = conn.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                           (req.username, _hash_password(req.password)))
        conn.commit()
        user_id = cur.lastrowid
        token = _create_token(user_id, req.username)
        return {"success": True, "user_id": user_id, "username": req.username, "token": token}
    except Exception:
        raise HTTPException(status_code=409, detail="用户名已存在")
    finally:
        if conn:
            conn.close()


@router.post("/login")
def login(req: LoginRequest):
    conn = get_connection()
    row = conn.execute("SELECT id, username, password FROM users WHERE username=?", (req.username,)).fetchone()
    conn.close()
    if not row or not _verify_password(row["password"], req.password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = _create_token(row["id"], row["username"])
    return {"success": True, "user_id": row["id"], "username": row["username"], "token": token}
