"""
DeskNotes Server — Authentication (register, login, token)
DeskNotes 服务端 — 认证模块（注册、登录、令牌）
"""
import hashlib, hmac, base64, os, json, datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from server.database import get_connection

router = APIRouter()

SECRET_KEY = base64.b64encode(os.urandom(32)).decode()  # 运行时生成的随机密钥
TOKEN_EXPIRE_DAYS = 30  # 令牌有效期 30 天


class RegisterRequest(BaseModel):
    """注册请求体。"""
    username: str
    password: str

class LoginRequest(BaseModel):
    """登录请求体。"""
    username: str
    password: str


def _hash_password(password: str) -> str:
    """使用 PBKDF2-SHA256 对密码进行哈希。"""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
    return base64.b64encode(salt + dk).decode()

def _verify_password(stored: str, provided: str) -> bool:
    """验证密码与存储的哈希是否匹配。"""
    payload = base64.b64decode(stored)
    salt, dk = payload[:16], payload[16:]
    check = hashlib.pbkdf2_hmac("sha256", provided.encode(), salt, 100000)
    return hmac.compare_digest(dk, check)

def _create_token(user_id: int, username: str) -> str:
    """创建 HMAC 签名认证令牌。"""
    payload = json.dumps({
        "user_id": user_id,
        "username": username,
        "exp": (datetime.datetime.now() + datetime.timedelta(days=TOKEN_EXPIRE_DAYS)).isoformat(),
    }, ensure_ascii=False)
    # Simple HMAC-signed token (in prod use python-jose)
    # 简单的 HMAC 签名令牌（生产环境建议使用 python-jose）
    sig = hmac.new(SECRET_KEY.encode(), payload.encode(), "sha256").hexdigest()
    return base64.b64encode(f"{payload}.{sig}".encode()).decode()

def verify_token(token: str) -> dict:
    """Verify token and return user data. Raises on failure.
       验证令牌并返回用户数据。验证失败时抛出异常。"""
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
    """注册新用户。"""
    if len(req.username) < 2:
        raise HTTPException(status_code=400, detail="用户名至少 2 个字符")
    if len(req.password) < 4:
        raise HTTPException(status_code=400, detail="密码至少 4 个字符")
    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                           (req.username, _hash_password(req.password)))
        conn.commit()
        user_id = cur.lastrowid
        token = _create_token(user_id, req.username)
        return {"success": True, "user_id": user_id, "username": req.username, "token": token}
    except Exception:
        conn.close()
        raise HTTPException(status_code=409, detail="用户名已存在")
    finally:
        conn.close()


@router.post("/login")
def login(req: LoginRequest):
    """用户登录。"""
    conn = get_connection()
    row = conn.execute("SELECT id, username, password FROM users WHERE username=?", (req.username,)).fetchone()
    conn.close()
    if not row or not _verify_password(row["password"], req.password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = _create_token(row["id"], row["username"])
    return {"success": True, "user_id": row["id"], "username": row["username"], "token": token}
