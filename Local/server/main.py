"""
DeskNotes Server — Pure stdlib HTTP server (no external deps)
DeskNotes 服务端 — 纯标准库 HTTP 服务器（无外部依赖）

Supports: register, login, accounts/todos/attachments CRUD, reports
支持：注册、登录、账号/待办/附件增删改查、报表

Run:  python server/main.py
Then: client connects to http://localhost:8765
"""
import os, sys, json, sqlite3, hashlib, hmac, base64, uuid, datetime, http.server, urllib.parse, mimetypes, shutil, tempfile, threading
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ─── Config（配置） ───
HOST = "0.0.0.0"
PORT = 8765

# ─── Persistent SECRET_KEY（持久化密钥） ───
SECRET_KEY_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "server_data", ".secret_key")
def _load_or_create_secret():
    """加载或创建持久化的 HMAC 签名密钥。"""
    if os.path.exists(SECRET_KEY_PATH):
        with open(SECRET_KEY_PATH, "r") as f:
            return f.read().strip()
    key = base64.b64encode(os.urandom(32)).decode()
    os.makedirs(os.path.dirname(SECRET_KEY_PATH), exist_ok=True)
    with open(SECRET_KEY_PATH, "w") as f:
        f.write(key)
    return key
SECRET_KEY = _load_or_create_secret()

# ─── Database（数据库） ───
DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server_data")
DB_PATH = os.path.join(DB_DIR, "desknotes_server.db")
TEMP_DIR = os.path.join(tempfile.gettempdir(), "DeskNotesServer")


def get_conn():
    """获取服务端数据库连接。"""
    os.makedirs(DB_DIR, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db():
    """初始化数据库表结构（users, accounts, todos, attachments）。"""
    c = get_conn()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            platform TEXT NOT NULL, username TEXT NOT NULL, password TEXT NOT NULL,
            note TEXT DEFAULT '', tags TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL, description TEXT DEFAULT '', priority INTEGER DEFAULT 1,
            completed INTEGER DEFAULT 0, due_date TEXT DEFAULT NULL,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            completed_at TEXT DEFAULT NULL, sort_order REAL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            filename TEXT NOT NULL, mime_type TEXT DEFAULT '', file_size INTEGER DEFAULT 0,
            file_data BLOB NOT NULL,
            account_id INTEGER DEFAULT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            todo_id INTEGER DEFAULT NULL REFERENCES todos(id) ON DELETE CASCADE,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            parent_id INTEGER DEFAULT NULL REFERENCES knowledge(id) ON DELETE CASCADE,
            title TEXT NOT NULL, content TEXT DEFAULT '', is_folder INTEGER DEFAULT 0,
            sort_order REAL DEFAULT 0, tags TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    c.commit()
    c.close()
    os.makedirs(TEMP_DIR, exist_ok=True)


# ─── Auth（认证） ───
def hash_pw(pw):
    """PBKDF2-SHA256 密码哈希。"""
    s = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), s, 100000)
    return base64.b64encode(s + dk).decode()

def verify_pw(stored, provided):
    """验证密码。"""
    raw = base64.b64decode(stored)
    s, dk = raw[:16], raw[16:]
    check = hashlib.pbkdf2_hmac("sha256", provided.encode(), s, 100000)
    return hmac.compare_digest(dk, check)

def make_token(uid, name):
    """创建 HMAC 签名的认证令牌（30天有效）。"""
    p = json.dumps({"uid": uid, "name": name, "exp": (datetime.datetime.now() + datetime.timedelta(days=30)).isoformat()})
    sig = hmac.new(SECRET_KEY.encode(), p.encode(), "sha256").hexdigest()
    return base64.b64encode(f"{p}.{sig}".encode()).decode()

def verify_token(token):
    """验证令牌，返回载荷数据或 None。"""
    try:
        raw = base64.b64decode(token).decode()
        p, sig = raw.rsplit(".", 1)
        exp = hmac.new(SECRET_KEY.encode(), p.encode(), "sha256").hexdigest()
        if not hmac.compare_digest(sig, exp):
            return None
        d = json.loads(p)
        if datetime.datetime.fromisoformat(d["exp"]) < datetime.datetime.now():
            return None
        return d
    except Exception:
        return None


# ─── HTTP Handler（HTTP 请求处理器） ───
class Handler(http.server.BaseHTTPRequestHandler):
    """基于标准库的 HTTP 请求处理类。"""

    def log_message(self, fmt, *args):
        pass  # 静默日志

    def _send(self, code, data, ct="application/json"):
        """发送 HTTP 响应。"""
        body = json.dumps(data, ensure_ascii=False).encode("utf-8") if isinstance(data, dict) else data
        self.send_response(code)
        self.send_header("Content-Type", ct)
        self.send_header("Access-Control-Allow-Origin", "*")           # CORS
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type,Authorization")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if isinstance(data, dict):
            self.wfile.write(body)
        else:
            self.wfile.write(data)

    def _json(self):
        """解析请求体的 JSON 数据。"""
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

    def _user(self):
        """从 Authorization 头中提取用户信息。"""
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return verify_token(auth[7:])
        return None

    def _require_user(self):
        """要求用户已登录，否则返回 401。"""
        u = self._user()
        if not u:
            self._send(401, {"error": "未登录或令牌已过期"})
        return u

    def do_OPTIONS(self):
        """处理 CORS 预检请求。"""
        self._send(204, "")

    def do_GET(self):
        """处理 GET 请求路由。"""
        u = self._require_user()
        if not u: return
        uid = u["uid"]
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        qs = dict(urllib.parse.parse_qsl(parsed.query))

        try:
            if path == "/api/accounts":
                ft = qs.get("filter_text", "")
                self._get_accounts(uid, ft)
            elif path == "/api/todos":
                ft = qs.get("filter_text", "")
                self._get_todos(uid, ft)
            elif path == "/api/attachments":
                aid = int(qs.get("account_id", 0) or 0)
                tid = int(qs.get("todo_id", 0) or 0)
                self._get_attachments(uid, aid, tid)
            elif path.startswith("/api/attachments/") and path.endswith("/data"):
                aid = int(path.split("/")[3])
                self._get_attachment_data(uid, aid)
            elif path == "/api/reports":
                rt = qs.get("type", "weekly")
                self._generate_report(uid, rt)
            elif path == "/api/reports/custom":
                sd = qs.get("start", "")
                ed = qs.get("end", "")
                self._generate_custom(uid, sd, ed)
            elif path == "/api/health":
                self._send(200, {"status": "ok"})
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})

    def do_POST(self):
        """处理 POST 请求路由。"""
        path = urllib.parse.urlparse(self.path).path.rstrip("/")

        if path == "/api/auth/register":
            d = self._json()
            self._register(d)
        elif path == "/api/auth/login":
            d = self._json()
            self._login(d)
        else:
            u = self._require_user()
            if not u: return
            uid = u["uid"]
            try:
                if path == "/api/accounts":
                    d = self._json()
                    self._create_account(uid, d)
                elif path == "/api/todos":
                    d = self._json()
                    self._create_todo(uid, d)
                elif path == "/api/todos/reorder":
                    d = self._json()
                    self._reorder_todos(uid, d.get("ids", []))
                elif path == "/api/attachments":
                    self._upload_attachment(uid)
                elif path == "/api/knowledge":
                    d = self._json()
                    self._create_knowledge(uid, d)
                elif path == "/api/knowledge/move":
                    d = self._json()
                    self._move_knowledge(uid, d)
                else:
                    self._send(404, {"error": "not found"})
            except Exception as e:
                self._send(500, {"error": str(e)})

    def do_PUT(self):
        """处理 PUT 请求路由。"""
        u = self._require_user()
        if not u: return
        uid = u["uid"]
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        parts = path.split("/")
        try:
            if path.startswith("/api/accounts/") and len(parts) == 4:
                d = self._json()
                self._update_account(uid, int(parts[3]), d)
            elif path.startswith("/api/todos/") and len(parts) == 4 and parts[3] != "reorder":
                d = self._json()
                self._update_todo(uid, int(parts[3]), d)
            elif path.startswith("/api/knowledge/") and len(parts) == 4 and parts[3] != "tree" and parts[3] != "move" and parts[3] != "data":
                d = self._json()
                self._update_knowledge(uid, int(parts[3]), d)
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})

    def do_DELETE(self):
        """处理 DELETE 请求路由。"""
        u = self._require_user()
        if not u: return
        uid = u["uid"]
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        parts = path.split("/")
        try:
            if path.startswith("/api/knowledge/") and len(parts) == 4 and parts[3] != "tree" and parts[3] != "data":
                self._delete_knowledge(uid, int(parts[3]))
            elif path.startswith("/api/accounts/") and len(parts) == 4:
                self._delete_account(uid, int(parts[3]))
            elif path.startswith("/api/todos/") and len(parts) == 4:
                if parts[-1] == "toggle":
                    self._toggle_todo(uid, int(parts[3]))
                else:
                    self._delete_todo(uid, int(parts[3]))
            elif path.startswith("/api/attachments/") and len(parts) == 4:
                self._delete_attachment(uid, int(parts[3]))
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})

    # ─── Auth handlers（认证处理） ───
    def _register(self, d):
        name, pw = d.get("username", ""), d.get("password", "")
        if len(name) < 2 or len(pw) < 4:
            self._send(400, {"error": "用户名至少2字符，密码至少4字符"})
            return
        c = get_conn()
        try:
            cur = c.execute("INSERT INTO users (username, password) VALUES (?,?)", (name, hash_pw(pw)))
            c.commit()
            self._send(201, {"success": True, "user_id": cur.lastrowid, "username": name, "token": make_token(cur.lastrowid, name)})
        except Exception:
            self._send(409, {"error": "用户名已存在"})
        finally:
            c.close()

    def _login(self, d):
        name, pw = d.get("username", ""), d.get("password", "")
        c = get_conn()
        row = c.execute("SELECT id, username, password FROM users WHERE username=?", (name,)).fetchone()
        c.close()
        if not row or not verify_pw(row["password"], pw):
            self._send(401, {"error": "用户名或密码错误"})
            return
        self._send(200, {"success": True, "user_id": row["id"], "username": row["username"], "token": make_token(row["id"], row["username"])})

    # ─── Account handlers（账号处理） ───
    def _get_accounts(self, uid, ft):
        c = get_conn()
        if ft:
            kw = f"%{ft}%"
            rows = c.execute("SELECT id,platform,username,password,note,tags,created_at FROM accounts WHERE user_id=? AND (platform LIKE ? OR username LIKE ? OR note LIKE ? OR tags LIKE ?) ORDER BY updated_at DESC", (uid, kw, kw, kw, kw)).fetchall()
        else:
            rows = c.execute("SELECT id,platform,username,password,note,tags,created_at FROM accounts WHERE user_id=? ORDER BY updated_at DESC", (uid,)).fetchall()
        c.close()
        self._send(200, [dict(r) for r in rows])

    def _create_account(self, uid, d):
        c = get_conn()
        cur = c.execute("INSERT INTO accounts (user_id,platform,username,password,note,tags) VALUES (?,?,?,?,?,?)", (uid, d.get("platform",""), d.get("username",""), d.get("password",""), d.get("note",""), d.get("tags","")))
        c.commit()
        c.close()
        self._send(201, {"success": True, "id": cur.lastrowid})

    def _update_account(self, uid, aid, d):
        c = get_conn()
        c.execute("UPDATE accounts SET platform=?,username=?,password=?,note=?,tags=?,updated_at=datetime('now','localtime') WHERE id=? AND user_id=?", (d.get("platform",""), d.get("username",""), d.get("password",""), d.get("note",""), d.get("tags",""), aid, uid))
        c.commit()
        c.close()
        self._send(200, {"success": True})

    def _delete_account(self, uid, aid):
        c = get_conn()
        c.execute("DELETE FROM accounts WHERE id=? AND user_id=?", (aid, uid))
        c.commit()
        c.close()
        self._send(200, {"success": True})

    # ─── Todo handlers（待办处理） ───
    def _get_todos(self, uid, ft):
        c = get_conn()
        if ft:
            kw = f"%{ft}%"
            rows = c.execute("SELECT id,title,description,priority,completed,due_date,created_at,sort_order FROM todos WHERE user_id=? AND (title LIKE ? OR description LIKE ?) ORDER BY completed ASC,sort_order ASC,created_at DESC", (uid, kw, kw)).fetchall()
        else:
            rows = c.execute("SELECT id,title,description,priority,completed,due_date,created_at,sort_order FROM todos WHERE user_id=? ORDER BY completed ASC,sort_order ASC,created_at DESC", (uid,)).fetchall()
        c.close()
        self._send(200, [dict(r) for r in rows])

    def _create_todo(self, uid, d):
        c = get_conn()
        # 新事项排在最上面（sort_order=0）
        cur = c.execute("INSERT INTO todos (user_id,title,description,priority,due_date,sort_order) VALUES (?,?,?,?,?,0)", (uid, d.get("title",""), d.get("description",""), int(d.get("priority",1)), d.get("due_date")))
        c.commit()
        c.close()
        self._send(201, {"success": True, "id": cur.lastrowid})

    def _update_todo(self, uid, tid, d):
        c = get_conn()
        c.execute("UPDATE todos SET title=?,description=?,priority=?,due_date=? WHERE id=? AND user_id=?", (d.get("title",""), d.get("description",""), int(d.get("priority",1)), d.get("due_date"), tid, uid))
        c.commit()
        c.close()
        self._send(200, {"success": True})

    def _toggle_todo(self, uid, tid):
        c = get_conn()
        row = c.execute("SELECT completed FROM todos WHERE id=? AND user_id=?", (tid, uid)).fetchone()
        if not row: self._send(404, {"error":"not found"}); c.close(); return
        ns = 0 if row["completed"] else 1
        ca = None
        if ns: ca = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"); c.execute("UPDATE todos SET completed=?,completed_at=? WHERE id=?", (ns, ca, tid))
        else: c.execute("UPDATE todos SET completed=?,completed_at=NULL WHERE id=?", (ns, tid))
        c.commit(); c.close()
        self._send(200, {"success": True, "completed": ns, "completed_at": ca})

    def _delete_todo(self, uid, tid):
        c = get_conn()
        c.execute("DELETE FROM todos WHERE id=? AND user_id=?", (tid, uid))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _reorder_todos(self, uid, ids):
        c = get_conn()
        for i, tid in enumerate(ids):
            c.execute("UPDATE todos SET sort_order=? WHERE id=? AND user_id=?", ((i+1)*10, tid, uid))
        c.commit(); c.close()
        self._send(200, {"success": True})

    # ─── Attachment handlers（附件处理） ───
    def _get_attachments(self, uid, aid, tid):
        c = get_conn()
        if aid:
            rows = c.execute("SELECT id,filename,mime_type,file_size,account_id,todo_id,created_at FROM attachments WHERE user_id=? AND account_id=?", (uid, aid)).fetchall()
        elif tid:
            rows = c.execute("SELECT id,filename,mime_type,file_size,account_id,todo_id,created_at FROM attachments WHERE user_id=? AND todo_id=?", (uid, tid)).fetchall()
        else:
            rows = []
        c.close()
        self._send(200, [dict(r) for r in rows])

    def _get_attachment_data(self, uid, aid):
        c = get_conn()
        row = c.execute("SELECT id,filename,file_data FROM attachments WHERE id=? AND user_id=?", (aid, uid)).fetchone()
        c.close()
        if not row: self._send(404, {"error":"not found"}); return
        self._send(200, row["file_data"], ct="application/octet-stream")

    def _upload_attachment(self, uid):
        ct = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ct:
            self._send(400, {"error":"need multipart"}); return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        # 暂时接受 JSON + base64 文件数据
        try:
            d = json.loads(raw)
        except:
            self._send(400, {"error":"send JSON {filename, file_data(base64), account_id?}"}); return
        import base64 as b64mod
        file_data = b64mod.b64decode(d["file_data"])
        fn = d.get("filename", "unnamed")
        mt = d.get("mime_type", mimetypes.guess_type(fn)[0] or "")
        aid = d.get("account_id")
        tid = d.get("todo_id")
        c = get_conn()
        cur = c.execute("INSERT INTO attachments (user_id,filename,mime_type,file_size,file_data,account_id,todo_id) VALUES (?,?,?,?,?,?,?)", (uid, fn, mt, len(file_data), file_data, aid, tid))
        c.commit()
        c.close()
        self._send(201, {"success": True, "id": cur.lastrowid})

    def _delete_attachment(self, uid, aid):
        c = get_conn()
        c.execute("DELETE FROM attachments WHERE id=? AND user_id=?", (aid, uid))
        c.commit(); c.close()
        self._send(200, {"success": True})

    # ─── Knowledge handlers（知识库处理） ───
    def _get_knowledge_tree(self, uid):
        c = get_conn()
        rows = c.execute(
            "SELECT id, parent_id, title, sort_order FROM knowledge WHERE is_folder=1 AND user_id=? ORDER BY sort_order ASC, id ASC",
            (uid,),
        ).fetchall()
        c.close()
        items = [{"id": r["id"], "parent_id": r["parent_id"], "title": r["title"], "sort_order": r["sort_order"]} for r in rows]
        cm = {}
        for item in items:
            pid = item["parent_id"]
            cm.setdefault(pid, []).append(item)

        def build(pid):
            res = []
            for item in sorted(cm.get(pid, []), key=lambda x: x["sort_order"]):
                res.append({"id": item["id"], "title": item["title"], "children": build(item["id"])})
            return res
        self._send(200, build(None))

    def _list_knowledge(self, uid, parent_id, ft):
        c = get_conn()
        params = [uid]
        wp = ["is_folder=0", "user_id=?"]
        if parent_id:
            wp.append("parent_id=?")
            params.append(parent_id)
        else:
            wp.append("parent_id IS NULL")
        if ft:
            kw = f"%{ft}%"
            wp.append("(title LIKE ? OR content LIKE ? OR tags LIKE ?)")
            params.extend([kw, kw, kw])
        where = " AND ".join(wp)
        rows = c.execute(
            f"SELECT id, parent_id, title, content, is_folder, sort_order, tags, created_at, updated_at FROM knowledge WHERE {where} ORDER BY sort_order ASC, updated_at DESC",
            params,
        ).fetchall()
        c.close()
        self._send(200, [dict(r) for r in rows])

    def _get_knowledge_doc(self, uid, kid):
        c = get_conn()
        row = c.execute(
            "SELECT id, parent_id, title, content, is_folder, sort_order, tags, created_at, updated_at FROM knowledge WHERE id=? AND user_id=?",
            (kid, uid),
        ).fetchone()
        c.close()
        if not row:
            self._send(404, {"success": False, "error": "文档不存在"})
            return
        self._send(200, {"success": True, **dict(row)})

    def _create_knowledge(self, uid, d):
        title = d.get("title", "").strip()
        if not title:
            self._send(400, {"success": False, "error": "标题不能为空"})
            return
        parent_id = d.get("parent_id")
        is_folder = 1 if d.get("is_folder") else 0
        tags = d.get("tags", "")
        content = d.get("content", "")
        c = get_conn()
        if parent_id:
            row = c.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS ns FROM knowledge WHERE parent_id=? AND user_id=?",
                (parent_id, uid),
            ).fetchone()
        else:
            row = c.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS ns FROM knowledge WHERE parent_id IS NULL AND user_id=?",
                (uid,),
            ).fetchone()
        ns = row["ns"] if row else 1
        cur = c.execute(
            "INSERT INTO knowledge (user_id, parent_id, title, content, is_folder, sort_order, tags) VALUES (?,?,?,?,?,?,?)",
            (uid, parent_id, title, content, is_folder, d.get("sort_order", ns), tags),
        )
        c.commit()
        c.close()
        self._send(201, {"success": True, "id": cur.lastrowid})

    def _update_knowledge(self, uid, kid, d):
        c = get_conn()
        fields = []
        params = []
        for key in ("title", "content", "tags", "sort_order"):
            if key in d:
                fields.append(f"{key}=?")
                params.append(d[key])
        if "parent_id" in d:
            fields.append("parent_id=?")
            params.append(d["parent_id"])
        if not fields:
            c.close()
            self._send(400, {"success": False, "error": "没有需要更新的字段"})
            return
        fields.append("updated_at=datetime('now','localtime')")
        params.extend([kid, uid])
        c.execute(f"UPDATE knowledge SET {', '.join(fields)} WHERE id=? AND user_id=?", params)
        c.commit()
        c.close()
        self._send(200, {"success": True})

    def _delete_knowledge(self, uid, kid):
        c = get_conn()
        c.execute("PRAGMA recursive_triggers=ON")
        c.execute("DELETE FROM knowledge WHERE id=? AND user_id=?", (kid, uid))
        c.commit()
        c.close()
        self._send(200, {"success": True})

    def _move_knowledge(self, uid, d):
        kid = d.get("id")
        new_pid = d.get("parent_id")
        if not kid:
            self._send(400, {"success": False, "error": "缺少 id"})
            return
        c = get_conn()
        c.execute(
            "UPDATE knowledge SET parent_id=?, updated_at=datetime('now','localtime') WHERE id=? AND user_id=?",
            (new_pid, kid, uid),
        )
        c.commit()
        c.close()
        self._send(200, {"success": True})

    # ─── Report handlers（报表处理） ───
    def _generate_report(self, uid, rt):
        self._send(200, _build_report(uid, rt))

    def _generate_custom(self, uid, sd, ed):
        self._send(200, _build_report_custom(uid, sd, ed))


# ─── Report helpers (server-side)（服务端报表辅助函数） ───
def _get_week_number(d):
    """返回 ISO 周数。"""
    return d.isocalendar()[1]

def _account_stats(uid):
    """获取账号统计信息（总数、新增、平台分布、标签等）。"""
    c = get_conn()
    total = c.execute("SELECT COUNT(*) as c FROM accounts WHERE user_id=?", (uid,)).fetchone()["c"]
    ms = datetime.datetime.now().strftime("%Y-%m-01")
    newm = c.execute("SELECT COUNT(*) as c FROM accounts WHERE user_id=? AND created_at >= ?", (uid, ms)).fetchone()["c"]
    wn = c.execute("SELECT COUNT(*) as c FROM accounts WHERE user_id=? AND note IS NOT NULL AND note != ''", (uid,)).fetchone()["c"]
    wa = c.execute("SELECT COUNT(*) as c FROM attachments WHERE user_id=?", (uid,)).fetchone()["c"]
    pr = c.execute("SELECT platform, COUNT(*) as cnt FROM accounts WHERE user_id=? GROUP BY platform ORDER BY cnt DESC", (uid,)).fetchall()
    tr = c.execute("SELECT tags FROM accounts WHERE user_id=? AND tags IS NOT NULL AND tags != ''", (uid,)).fetchall()
    tc = Counter()
    for r in tr:
        for t in r["tags"].split(","):
            t2 = t.strip()
            if t2: tc[t2] += 1
    ru = c.execute("SELECT platform, username, updated_at FROM accounts WHERE user_id=? ORDER BY updated_at DESC LIMIT 5", (uid,)).fetchall()
    c.close()
    return {
        "total": total, "new_this_month": newm, "with_notes": wn, "with_attachments": wa,
        "platform_distribution": [{"platform": r["platform"], "count": r["cnt"]} for r in pr],
        "top_tags": [{"tag": k, "count": v} for k, v in tc.most_common(10)],
        "recent_updates": [{"platform": r["platform"], "username": r["username"], "updated_at": r["updated_at"]} for r in ru],
    }

def _date_range(rt):
    """返回报表的日期范围。"""
    now = datetime.datetime.now()
    if rt == "daily": return now.strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d")
    elif rt == "weekly":
        m = now - datetime.timedelta(days=now.weekday())
        return m.strftime("%Y-%m-%d"), (m+datetime.timedelta(days=6)).strftime("%Y-%m-%d")
    else:
        s = now.strftime("%Y-%m-01")
        if now.month == 12: e = datetime.date(now.year+1,1,1)-datetime.timedelta(days=1)
        else: e = datetime.date(now.year,now.month+1,1)-datetime.timedelta(days=1)
        return s, e.strftime("%Y-%m-%d")

def _build_report(uid, rt):
    """构建标准报表。"""
    sd, ed = _date_range(rt)
    return _build_core(uid, sd, ed, rt)

def _build_report_custom(uid, sd, ed):
    """构建自定义日期范围报表。"""
    return _build_core(uid, sd, ed, "custom")

def _build_core(uid, sd, ed, rt="custom"):
    """报表核心构建逻辑。"""
    c = get_conn()
    rows = c.execute("SELECT id,title,priority,completed,due_date,created_at,completed_at FROM todos WHERE user_id=? AND date(created_at)>=? AND date(created_at)<=? ORDER BY created_at", (uid, sd, ed)).fetchall()
    overdue = c.execute("SELECT id,title,due_date FROM todos WHERE user_id=? AND due_date IS NOT NULL AND due_date<date('now') AND completed=0 ORDER BY due_date ASC", (uid,)).fetchall()
    c.close()
    todos = [dict(r) for r in rows]
    total = len(todos)
    done = sum(1 for t in todos if t["completed"])
    pending = total - done
    rate = round(done/total*100,1) if total>0 else 0
    dt = [t for t in todos if t["completed"] and t["completed_at"] and t["created_at"]]
    avgd = 0
    if dt:
        ts = sum((datetime.datetime.strptime(t["completed_at"],"%Y-%m-%d %H:%M:%S")-datetime.datetime.strptime(t["created_at"],"%Y-%m-%d %H:%M:%S")).total_seconds() for t in dt)
        avgd = round(ts/len(dt)/86400,1)
    hi = sum(1 for t in todos if t["priority"]==2)
    md = sum(1 for t in todos if t["priority"]==1)
    lo = sum(1 for t in todos if t["priority"]==0)
    now = datetime.datetime.now()
    if rt == "daily": period = f"{now.strftime('%Y-%m-%d')}（日报）"
    elif rt == "weekly": period = f"{now.year}年第{_get_week_number(now)}周（周报）"
    elif rt == "monthly": period = f"{now.year}年{now.month}月（月报）"
    else: period = f"{sd} ~ {ed}（自定义）"
    trend = []
    if rt == "weekly":
        tm = now - datetime.timedelta(days=now.weekday())
        tc2 = get_conn()
        for i in range(8):
            mm = tm - datetime.timedelta(weeks=i)
            ss = mm+datetime.timedelta(days=6)
            rr = tc2.execute("SELECT completed FROM todos WHERE user_id=? AND date(created_at)>=? AND date(created_at)<=?", (uid, mm.strftime("%Y-%m-%d"), ss.strftime("%Y-%m-%d"))).fetchall()
            tr = len(rr)
            ra = 0
            if tr>0: ra = round(sum(1 for r in rr if r["completed"])/tr*100,1)
            trend.append({"label":f"{mm.month}/{mm.day}","rate":ra,"total":tr})
        tc2.close()
        trend.reverse()
    return {
        "period": period, "total": total, "completed": done, "pending": pending, "rate": rate,
        "priority_distribution": {"high": hi, "medium": md, "low": lo},
        "todos": todos, "date_range": {"start": sd, "end": ed},
        "overdue_count": len(overdue), "overdue_list": [dict(r) for r in overdue],
        "avg_completion_days": avgd, "created_count": total, "completed_count_in_period": done,
        "account_stats": _account_stats(uid), "trend": trend,
    }


# ─── Entry（入口） ───
def run_server(port=8765):
    """Start the DeskNotes HTTP server (blocking)."""
    """启动 DeskNotes HTTP 服务器（阻塞）。"""
    global PORT
    PORT = port
    init_db()
    server = http.server.HTTPServer((HOST, PORT), Handler)
    print(f"[DeskNotes] Server running at http://localhost:{PORT}")
    print(f"   API endpoints:")
    print(f"   POST /api/auth/register  - [注册]")
    print(f"   POST /api/auth/login     - [登录]")
    print(f"   GET/POST/PUT/DELETE /api/accounts/*")
    print(f"   GET/POST/PUT/DELETE /api/todos/*")
    print(f"   GET /api/knowledge/tree")
    print(f"   GET/POST/PUT/DELETE /api/knowledge/*")
    print(f"   GET /api/reports?type=weekly")
    print(f"   (Press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    import argparse
    _sp = argparse.ArgumentParser()
    _sp.add_argument("--port", type=int, default=8765)
    _sa, _ = _sp.parse_known_args()
    run_server(_sa.port)
