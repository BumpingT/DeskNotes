"""
DeskNotes Server — Pure stdlib HTTP server (no external deps)
Supports: register, login, accounts/todos/attachments CRUD, reports

Run:  python server/main.py
Then: client connects to http://localhost:8765
"""
import os, sys, json, sqlite3, hashlib, hmac, base64, uuid, datetime, http.server, urllib.parse, mimetypes, shutil, tempfile, threading, re, io, random, string, time as _time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ─── Resolve base directory ───
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ─── Config ───
HOST = "0.0.0.0"
PORT = 8765

# ─── Database (stable path: %APPDATA% for EXE, server_data/ for source) ───
if getattr(sys, 'frozen', False):
    DB_DIR = os.path.join(os.environ.get('APPDATA', BASE_DIR), "DeskNotes-Server")
else:
    DB_DIR = os.path.join(BASE_DIR, "server_data")
DB_PATH = os.path.join(DB_DIR, "desknotes_server.db")
TEMP_DIR = os.path.join(tempfile.gettempdir(), "DeskNotesServer")

# ─── CAPTCHA store ───
_captcha_store = {}
_captcha_lock = threading.Lock()

def _gen_captcha():
    """Generate captcha image bytes and code."""
    global _captcha_store
    from PIL import Image, ImageDraw, ImageFont
    # Clean expired
    now = _time.time()
    with _captcha_lock:
        _captcha_store = {k:v for k,v in _captcha_store.items() if now - v < 300}
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    w, h = 130, 46
    img = Image.new('RGB', (w, h), (25, 25, 55))
    draw = ImageDraw.Draw(img)
    for _ in range(5):
        draw.line([(random.randint(0,w), random.randint(0,h)), (random.randint(0,w), random.randint(0,h))], fill=(60,60,120), width=1)
    for _ in range(30):
        draw.point((random.randint(0,w), random.randint(0,h)), fill=(80,80,140))
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except:
        font = ImageFont.load_default()
    x = 10
    for ch in code:
        ch_img = Image.new('RGBA', (30, 40), (0,0,0,0))
        ImageDraw.Draw(ch_img).text((2, 0), ch, fill=(160,190,255), font=font)
        ch_img = ch_img.rotate(random.randint(-20,20), expand=1, fillcolor=(0,0,0,0))
        img.paste(ch_img, (x, random.randint(3,10)), ch_img)
        x += 28
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    with _captcha_lock:
        _captcha_store[code] = _time.time()
    return buf.getvalue(), code

def _verify_captcha(code):
    """Check and consume a captcha code."""
    with _captcha_lock:
        if code in _captcha_store and _time.time() - _captcha_store[code] < 300:
            del _captcha_store[code]
            return True
    return False

# ─── Persistent SECRET_KEY (alongside database) ───
SECRET_KEY_PATH = os.path.join(DB_DIR, ".secret_key")
def _load_or_create_secret():
    if os.path.exists(SECRET_KEY_PATH):
        with open(SECRET_KEY_PATH, "r") as f:
            return f.read().strip()
    key = base64.b64encode(os.urandom(32)).decode()
    os.makedirs(os.path.dirname(SECRET_KEY_PATH), exist_ok=True)
    with open(SECRET_KEY_PATH, "w") as f:
        f.write(key)
    return key
SECRET_KEY = _load_or_create_secret()

# ─── Admin password (from env or default) ───
ADMIN_PASSWORD = os.environ.get("DESKNOTES_ADMIN_PASSWORD", "admin123")
_ADMIN_TOKEN_STORE = {}
_ADMIN_TOKEN_LOCK = threading.Lock()

def _make_admin_token():
    t = base64.b64encode(os.urandom(24)).decode()
    exp = _time.time() + 28800  # 8 hours
    with _ADMIN_TOKEN_LOCK:
        _ADMIN_TOKEN_STORE[t] = exp
    return t

def _verify_admin_token(t):
    with _ADMIN_TOKEN_LOCK:
        exp = _ADMIN_TOKEN_STORE.get(t)
        if exp and _time.time() < exp:
            return True
        if exp:
            del _ADMIN_TOKEN_STORE[t]
    return False


def get_conn():
    os.makedirs(DB_DIR, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db():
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
        CREATE TABLE IF NOT EXISTS shares (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_type TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            shared_with_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            parent_id INTEGER DEFAULT NULL REFERENCES knowledge(id) ON DELETE CASCADE,
            title TEXT NOT NULL, content TEXT DEFAULT '', is_folder INTEGER DEFAULT 0,
            sort_order REAL DEFAULT 0, tags TEXT DEFAULT '', file_format TEXT DEFAULT 'md',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    # Add file_format column for older databases
    try:
        c.execute("ALTER TABLE knowledge ADD COLUMN file_format TEXT DEFAULT 'md'")
    except Exception:
        pass
    c.commit()
    c.close()
    os.makedirs(TEMP_DIR, exist_ok=True)


# ─── Auth ───
def hash_pw(pw):
    s = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), s, 100000)
    return base64.b64encode(s + dk).decode()

def verify_pw(stored, provided):
    raw = base64.b64decode(stored)
    s, dk = raw[:16], raw[16:]
    check = hashlib.pbkdf2_hmac("sha256", provided.encode(), s, 100000)
    return hmac.compare_digest(dk, check)

def make_token(uid, name):
    p = json.dumps({"uid": uid, "name": name, "exp": (datetime.datetime.now() + datetime.timedelta(days=30)).isoformat()})
    sig = hmac.new(SECRET_KEY.encode(), p.encode(), "sha256").hexdigest()
    return base64.b64encode(f"{p}.{sig}".encode()).decode()

def verify_token(token):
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


# ─── HTTP Handler ───
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # quiet

    def _send(self, code, data, ct="application/json"):
        if isinstance(data, (dict, list)):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        elif isinstance(data, str):
            body = data.encode("utf-8")
        else:
            body = data  # bytes
        self.send_response(code)
        self.send_header("Content-Type", ct)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type,Authorization")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

    def _user(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return verify_token(auth[7:])
        return None

    def _require_user(self):
        u = self._user()
        if not u:
            self._send(401, {"error": "未登录或令牌已过期"})
        return u

    def do_OPTIONS(self):
        self._send(204, "")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        qs = dict(urllib.parse.parse_qsl(parsed.query))

        # Public endpoints (no auth)
        if path == "/api/health":
            self._send(200, {"status": "ok"})
            return
        if path == "/api/captcha":
            png, code = _gen_captcha()
            self._send(200, png, ct="image/png")
            return

        # Admin page (no auth)
        if path == "/admin":
            self._serve_admin_page()
            return

        # All other API routes require auth
        if not path.startswith("/api/"):
            self._send(404, {"error": "not found"})
            return

        # Admin stats API (admin token auth)
        if path == "/api/admin/stats":
            self._admin_stats()
            return
        if path == "/api/admin/stats/trend":
            self._admin_trend()
            return
        if path.startswith("/api/admin/user/") and path.endswith("/detail"):
            uid = int(path.split("/")[4])
            self._admin_user_detail(uid)
            return
        if path.startswith("/api/admin/attachments/") and path.endswith("/data"):
            aid = int(path.split("/")[4])
            self._admin_attachment_data(aid)
            return
        if path == "/api/admin/events":
            self._admin_events()
            return

        u = self._require_user()
        if not u:
            return
        uid = u["uid"]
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
            elif path == "/api/users":
                self._get_users_for_share(uid)
            elif path == "/api/poll":
                self._poll(uid)
            elif path == "/api/knowledge":
                pid = int(qs.get("parent_id", 0) or 0)
                ft = qs.get("filter_text", "")
                self._list_knowledge(uid, pid, ft)
            elif path == "/api/knowledge/tree":
                self._get_knowledge_tree(uid)
            elif path.startswith("/api/knowledge/") and path.endswith("/data"):
                kid = int(path.split("/")[3])
                self._get_knowledge_doc(uid, kid)
            elif path.startswith("/api/knowledge/") and "/export" in path:
                kid = int(path.split("/")[3])
                fmt = qs.get("format", "txt")
                self._export_knowledge(uid, kid, fmt)
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path.rstrip("/")

        if path == "/api/auth/register":
            d = self._json()
            self._register(d)
        elif path == "/api/auth/login":
            d = self._json()
            self._login(d)
        elif path == "/api/admin/login":
            d = self._json()
            self._admin_login(d)
        elif path.startswith("/api/admin/users/") and path.endswith("/delete"):
            d = self._json()
            uid = int(path.split("/")[4])
            self._admin_delete_user_with_pwd(uid, d)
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
                elif path.startswith("/api/accounts/") and path.endswith("/share"):
                    d = self._json()
                    aid = int(path.split("/")[3])
                    self._share_account(uid, aid, d)
                elif path.startswith("/api/todos/") and path.endswith("/share"):
                    d = self._json()
                    tid = int(path.split("/")[3])
                    self._share_todo(uid, tid, d)
                elif path.startswith("/api/knowledge/") and path.endswith("/share"):
                    d = self._json()
                    kid = int(path.split("/")[3])
                    self._share_knowledge(uid, kid, d)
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
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        parts = path.split("/")
        if path.startswith("/api/admin/accounts/") and len(parts) == 5:
            d = self._json()
            self._admin_update_account(int(parts[4]), d)
            return
        if path.startswith("/api/admin/todos/") and len(parts) == 5:
            d = self._json()
            self._admin_update_todo(int(parts[4]), d)
            return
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
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        parts = path.split("/")
        if path.startswith("/api/admin/accounts/") and len(parts) == 5:
            self._admin_delete_account(int(parts[4]))
            return
        if path.startswith("/api/admin/todos/") and len(parts) == 5:
            self._admin_delete_todo(int(parts[4]))
            return
        if path.startswith("/api/admin/users/") and len(parts) == 5:
            self._admin_delete_user(int(parts[4]))
            return
        u = self._require_user()
        if not u: return
        uid = u["uid"]
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        parts = path.split("/")
        try:
            if path.startswith("/api/accounts/") and len(parts) == 4:
                self._delete_account(uid, int(parts[3]))
            elif path.startswith("/api/todos/") and (len(parts) == 4 or (len(parts) == 5 and parts[-1] == "toggle")):
                if parts[-1] == "toggle":
                    self._toggle_todo(uid, int(parts[3]))
                else:
                    self._delete_todo(uid, int(parts[3]))
            elif path.startswith("/api/attachments/") and len(parts) == 4:
                self._delete_attachment(uid, int(parts[3]))
            elif path.startswith("/api/knowledge/") and len(parts) == 4 and parts[3] != "tree" and parts[3] != "data":
                self._delete_knowledge(uid, int(parts[3]))
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})

    # ─── Auth handlers ───
    def _register(self, d):
        name, pw = d.get("username", ""), d.get("password", "")
        captcha = d.get("captcha", "")
        if len(name) < 2 or len(pw) < 4:
            self._send(400, {"error": "用户名至少2字符，密码至少4字符"})
            return
        if captcha and not _verify_captcha(captcha.upper()):
            self._send(400, {"error": "验证码错误或已过期"})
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

    # ─── Account handlers ───
    def _get_accounts(self, uid, ft):
        c = get_conn()
        # Own accounts
        sql = """SELECT a.id, a.platform, a.username, a.password, a.note, a.tags, a.created_at,
                        (SELECT COUNT(*) FROM attachments WHERE account_id = a.id) as attach_count
                 FROM accounts a WHERE a.user_id=?"""
        params = [uid]
        if ft:
            kw = f"%{ft}%"
            sql += " AND (a.platform LIKE ? OR a.username LIKE ? OR a.note LIKE ? OR a.tags LIKE ?)"
            params += [kw, kw, kw, kw]
        rows = c.execute(sql + " ORDER BY a.updated_at DESC", params).fetchall()
        result = [dict(r) for r in rows]
        # Shared with me
        share_sql = """SELECT a.id, a.platform, a.username, a.password, a.note, a.tags, a.created_at,
                        (SELECT COUNT(*) FROM attachments WHERE account_id = a.id) as attach_count,
                        (SELECT username FROM users WHERE id=s.owner_id) as shared_by
                 FROM accounts a JOIN shares s ON s.item_id=a.id AND s.item_type='account'
                 WHERE s.shared_with_user_id=? AND a.user_id!=?"""
        sparams = [uid, uid]
        if ft:
            share_sql += " AND (a.platform LIKE ? OR a.username LIKE ? OR a.note LIKE ? OR a.tags LIKE ?)"
            sparams += [kw, kw, kw, kw]
        srows = c.execute(share_sql + " ORDER BY a.updated_at DESC", sparams).fetchall()
        for r in srows:
            d = dict(r)
            d["shared"] = True
            d["shared_by"] = r["shared_by"]
            result.append(d)
        c.close()
        self._send(200, result)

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

    # ─── Todo handlers ───
    def _get_todos(self, uid, ft):
        c = get_conn()
        # Own todos
        sql = """SELECT id,title,description,priority,completed,due_date,created_at,sort_order
                 FROM todos WHERE user_id=?"""
        params = [uid]
        if ft:
            kw = f"%{ft}%"
            sql += " AND (title LIKE ? OR description LIKE ?)"
            params += [kw, kw]
        rows = c.execute(sql + " ORDER BY completed ASC,sort_order ASC,created_at DESC", params).fetchall()
        result = [dict(r) for r in rows]
        # Shared with me
        share_sql = """SELECT t.id,t.title,t.description,t.priority,t.completed,t.due_date,t.created_at,t.sort_order,
                        (SELECT username FROM users WHERE id=s.owner_id) as shared_by
                 FROM todos t JOIN shares s ON s.item_id=t.id AND s.item_type='todo'
                 WHERE s.shared_with_user_id=? AND t.user_id!=?"""
        sparams = [uid, uid]
        if ft:
            share_sql += " AND (t.title LIKE ? OR t.description LIKE ?)"
            sparams += [kw, kw]
        srows = c.execute(share_sql + " ORDER BY t.completed ASC,t.sort_order ASC,t.created_at DESC", sparams).fetchall()
        for r in srows:
            d = dict(r)
            d["shared"] = True
            d["shared_by"] = r["shared_by"]
            result.append(d)
        c.close()
        self._send(200, result)

    def _create_todo(self, uid, d):
        c = get_conn()
        row = c.execute("SELECT COALESCE(MAX(sort_order),0)+1 AS ns FROM todos WHERE user_id=?", (uid,)).fetchone()
        ns = row["ns"] if row else 1
        cur = c.execute("INSERT INTO todos (user_id,title,description,priority,due_date,sort_order) VALUES (?,?,?,?,?,?)", (uid, d.get("title",""), d.get("description",""), int(d.get("priority",1)), d.get("due_date"), ns))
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

    # ─── Attachment handlers ───
    def _get_attachments(self, uid, aid, tid):
        try:
            c = get_conn()
            if aid:
                # Own attachments
                rows = c.execute("SELECT id,filename,mime_type,file_size,account_id,todo_id,created_at FROM attachments WHERE user_id=? AND account_id=?", (uid, aid)).fetchall()
                result = [dict(r) for r in rows]
                # Check if this account is shared with me
                shared_acct = c.execute("SELECT id FROM shares WHERE item_type='account' AND item_id=? AND shared_with_user_id=?", (aid, uid)).fetchone()
                if shared_acct:
                    # Get attachments from the original owner
                    shared_rows = c.execute("SELECT id,filename,mime_type,file_size,account_id,todo_id,created_at FROM attachments WHERE account_id=? AND user_id!=?", (aid, uid)).fetchall()
                    result.extend([dict(r) for r in shared_rows])
            elif tid:
                rows = c.execute("SELECT id,filename,mime_type,file_size,account_id,todo_id,created_at FROM attachments WHERE user_id=? AND todo_id=?", (uid, tid)).fetchall()
                result = [dict(r) for r in rows]
                shared_todo = c.execute("SELECT id FROM shares WHERE item_type='todo' AND item_id=? AND shared_with_user_id=?", (tid, uid)).fetchone()
                if shared_todo:
                    shared_rows = c.execute("SELECT id,filename,mime_type,file_size,account_id,todo_id,created_at FROM attachments WHERE todo_id=? AND user_id!=?", (tid, uid)).fetchall()
                    result.extend([dict(r) for r in shared_rows])
            else:
                result = []
            c.close()
            self._send(200, result)
        except Exception as e:
            import traceback
            self._send(500, {"error": str(e) + " " + traceback.format_exc()})

    def _get_attachment_data(self, uid, aid):
        c = get_conn()
        # Check if own
        row = c.execute("SELECT id,filename,file_data FROM attachments WHERE id=? AND user_id=?", (aid, uid)).fetchone()
        if not row:
            # Check if shared via account
            row = c.execute("""SELECT a.id,a.filename,a.file_data FROM attachments a
                     JOIN shares s ON s.item_id=a.account_id AND s.item_type='account'
                     WHERE a.id=? AND s.shared_with_user_id=?""", (aid, uid)).fetchone()
        if not row:
            # Check if shared via todo
            row = c.execute("""SELECT a.id,a.filename,a.file_data FROM attachments a
                     JOIN shares s ON s.item_id=a.todo_id AND s.item_type='todo'
                     WHERE a.id=? AND s.shared_with_user_id=?""", (aid, uid)).fetchone()
        c.close()
        if not row: self._send(404, {"error":"not found"}); return
        self._send(200, row["file_data"], ct="application/octet-stream")

    def _upload_attachment(self, uid):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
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

    # ─── Share handlers ───
    def _get_users_for_share(self, uid):
        """Return all users except self for share picker."""
        c = get_conn()
        rows = c.execute("SELECT id, username FROM users WHERE id!=? ORDER BY username", (uid,)).fetchall()
        c.close()
        self._send(200, [dict(r) for r in rows])

    def _share_account(self, uid, aid, d):
        """Set which users can see this account. d = {user_ids: [2,3]} or empty array to unshare."""
        c = get_conn()
        # Verify ownership
        row = c.execute("SELECT id FROM accounts WHERE id=? AND user_id=?", (aid, uid)).fetchone()
        if not row: self._send(404, {"error":"not found"}); c.close(); return
        c.execute("DELETE FROM shares WHERE item_type='account' AND item_id=?", (aid,))
        for sid in d.get("user_ids", []):
            c.execute("INSERT INTO shares (item_type,item_id,owner_id,shared_with_user_id) VALUES ('account',?,?,?)", (aid, uid, sid))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _share_todo(self, uid, tid, d):
        c = get_conn()
        row = c.execute("SELECT id FROM todos WHERE id=? AND user_id=?", (tid, uid)).fetchone()
        if not row: self._send(404, {"error":"not found"}); c.close(); return
        c.execute("DELETE FROM shares WHERE item_type='todo' AND item_id=?", (tid,))
        for sid in d.get("user_ids", []):
            c.execute("INSERT INTO shares (item_type,item_id,owner_id,shared_with_user_id) VALUES ('todo',?,?,?)", (tid, uid, sid))
        c.commit(); c.close()

    def _share_knowledge(self, uid, kid, d):
        c = get_conn()
        user_ids = d.get("user_ids", [])
        for suid in user_ids:
            c.execute("INSERT INTO shares (item_type, item_id, owner_id, shared_with_user_id) VALUES (?,?,?,?)",
                      ("knowledge", kid, uid, suid))
        c.commit()
        c.close()
        self._send(200, {"success": True})
        self._send(200, {"success": True})

    # ─── Poll ───
    def _poll(self, uid):
        c = get_conn()
        ac = c.execute("SELECT COUNT(*) as c FROM accounts WHERE user_id=?", (uid,)).fetchone()["c"]
        tc = c.execute("SELECT COUNT(*) as c FROM todos WHERE user_id=?", (uid,)).fetchone()["c"]
        td = c.execute("SELECT COUNT(*) as c FROM todos WHERE user_id=? AND completed=1", (uid,)).fetchone()["c"]
        # Shared with me
        shared_ac = c.execute("SELECT COUNT(*) as c FROM shares WHERE shared_with_user_id=? AND item_type='account'", (uid,)).fetchone()["c"]
        shared_tc = c.execute("SELECT COUNT(*) as c FROM shares WHERE shared_with_user_id=? AND item_type='todo'", (uid,)).fetchone()["c"]
        c.close()
        self._send(200, {
            "accounts": ac, "todos": tc, "todos_done": td,
            "shared_accounts": shared_ac, "shared_todos": shared_tc,
        })

    # ─── Admin handlers ───
    def _serve_admin_page(self):
        admin_path = os.path.join(BASE_DIR, "frontend", "admin.html")
        if os.path.exists(admin_path):
            with open(admin_path, "r", encoding="utf-8") as f:
                html = f.read()
            self._send(200, html, ct="text/html; charset=utf-8")
        else:
            self._send(404, {"error": "admin page not found"})

    def _admin_login(self, d):
        pwd = d.get("password", "")
        if pwd == ADMIN_PASSWORD:
            self._send(200, {"success": True, "token": _make_admin_token()})
        else:
            self._send(401, {"error": "管理员密码错误"})

    def _admin_stats(self):
        auth = self.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not _verify_admin_token(token):
            self._send(401, {"error": "请先登录管理后台"})
            return
        c = get_conn()
        users = c.execute("SELECT id, username, created_at FROM users ORDER BY id").fetchall()
        user_list = []
        ta = 0; tt = 0; td = 0; taf = 0
        for u in users:
            uid = u["id"]
            ac = c.execute("SELECT COUNT(*) as c FROM accounts WHERE user_id=?", (uid,)).fetchone()["c"]
            tc = c.execute("SELECT COUNT(*) as c FROM todos WHERE user_id=?", (uid,)).fetchone()["c"]
            tdc = c.execute("SELECT COUNT(*) as c FROM todos WHERE user_id=? AND completed=1", (uid,)).fetchone()["c"]
            at = c.execute("SELECT COUNT(*) as c FROM attachments WHERE user_id=?", (uid,)).fetchone()["c"]
            accts = c.execute("SELECT platform, username, password FROM accounts WHERE user_id=?", (uid,)).fetchall()
            accts_list = [dict(r) for r in accts]
            # Add accounts shared TO this user
            shared_accts = c.execute("""SELECT a.platform, a.username, a.password, u.username as shared_by
                     FROM accounts a JOIN shares s ON s.item_id=a.id AND s.item_type='account'
                     JOIN users u ON u.id=s.owner_id
                     WHERE s.shared_with_user_id=?""", (uid,)).fetchall()
            for r in shared_accts:
                d = dict(r)
                d["shared"] = True
                accts_list.append(d)
            # Add todos shared TO this user
            shared_todos = c.execute("""SELECT t.title, t.priority, t.completed, u.username as shared_by
                     FROM todos t JOIN shares s ON s.item_id=t.id AND s.item_type='todo'
                     JOIN users u ON u.id=s.owner_id
                     WHERE s.shared_with_user_id=?""", (uid,)).fetchall()
            ta += ac; tt += tc; td += tdc; taf += at
            user_list.append({
                "id": uid, "username": u["username"], "created_at": u["created_at"],
                "accounts_count": ac + len(shared_accts),
                "todos_count": tc + len(shared_todos),
                "todos_done": tdc,
                "attachments_count": at,
                "accounts": accts_list,
                "shared_accounts": [dict(r) for r in shared_accts],
                "shared_todos": [dict(r) for r in shared_todos],
            })
        # Platform distribution (overall)
        plat_rows = c.execute("SELECT platform, COUNT(*) as cnt FROM accounts GROUP BY platform ORDER BY cnt DESC LIMIT 10").fetchall()
        # Storage usage
        storage_row = c.execute("SELECT SUM(file_size) as total FROM attachments").fetchone()
        storage_bytes = storage_row["total"] or 0
        c.close()
        self._send(200, {
            "stats": {
                "total_users": len(user_list), "total_accounts": ta,
                "total_todos": tt, "todos_completed": td,
                "total_attachments": taf, "storage_bytes": storage_bytes,
                "db_path": DB_PATH,
                "platform_distribution": [{"platform": r["platform"], "count": r["cnt"]} for r in plat_rows],
            },
            "users": user_list,
        })

    def _admin_require(self):
        """Check admin token, return True if valid."""
        auth = self.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not _verify_admin_token(token):
            self._send(401, {"error": "请先登录管理后台"})
            return False
        return True

    def _admin_trend(self):
        if not self._admin_require(): return
        c = get_conn()
        # Daily account/todo creation for last 14 days
        rows = c.execute("""SELECT date(created_at) as day, 'account' as typ FROM accounts
            UNION ALL SELECT date(created_at) as day, 'todo' as typ FROM todos
            ORDER BY day""").fetchall()
        from collections import defaultdict
        day_data = defaultdict(lambda: {"accounts": 0, "todos": 0})
        for r in rows:
            d = r["day"]
            if r["typ"] == "account": day_data[d]["accounts"] += 1
            else: day_data[d]["todos"] += 1
        trend = [{"date": k, "accounts": v["accounts"], "todos": v["todos"]} for k, v in sorted(day_data.items())]
        c.close()
        self._send(200, {"trend": trend[-30:]})

    def _admin_user_detail(self, uid):
        if not self._admin_require(): return
        c = get_conn()
        u = c.execute("SELECT id, username, created_at FROM users WHERE id=?", (uid,)).fetchone()
        if not u: self._send(404, {"error": "用户不存在"}); c.close(); return
        accts = c.execute("SELECT id, platform, username, password, note, tags, created_at FROM accounts WHERE user_id=?", (uid,)).fetchall()
        todos = c.execute("SELECT id, title, description, priority, completed, due_date, created_at, completed_at FROM todos WHERE user_id=? ORDER BY created_at DESC", (uid,)).fetchall()
        atts = c.execute("SELECT id, filename, mime_type, file_size, account_id, todo_id, created_at FROM attachments WHERE user_id=? ORDER BY created_at DESC", (uid,)).fetchall()
        shared_accts = c.execute("""SELECT a.id,a.platform,a.username,a.password,a.note,a.tags,a.created_at,u.username as shared_by
                 FROM accounts a JOIN shares s ON s.item_id=a.id AND s.item_type='account'
                 JOIN users u ON u.id=s.owner_id WHERE s.shared_with_user_id=?""", (uid,)).fetchall()
        shared_todos = c.execute("""SELECT t.id,t.title,t.description,t.priority,t.completed,t.due_date,t.created_at,t.completed_at,u.username as shared_by
                 FROM todos t JOIN shares s ON s.item_id=t.id AND s.item_type='todo'
                 JOIN users u ON u.id=s.owner_id WHERE s.shared_with_user_id=?""", (uid,)).fetchall()
        c.close()
        self._send(200, {
            "user": {"id": u["id"], "username": u["username"], "created_at": u["created_at"]},
            "accounts": [dict(r) for r in accts],
            "todos": [dict(r) for r in todos],
            "attachments": [dict(r) for r in atts],
            "shared_accounts": [dict(r) for r in shared_accts],
            "shared_todos": [dict(r) for r in shared_todos],
        })

    def _admin_update_account(self, aid, d):
        if not self._admin_require(): return
        c = get_conn()
        c.execute("UPDATE accounts SET platform=?,username=?,password=?,note=?,tags=?,updated_at=datetime('now','localtime') WHERE id=?",
            (d.get("platform",""), d.get("username",""), d.get("password",""), d.get("note",""), d.get("tags",""), aid))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _admin_delete_account(self, aid):
        if not self._admin_require(): return
        c = get_conn()
        c.execute("DELETE FROM accounts WHERE id=?", (aid,))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _admin_update_todo(self, tid, d):
        if not self._admin_require(): return
        c = get_conn()
        c.execute("UPDATE todos SET title=?,description=?,priority=?,due_date=? WHERE id=?",
            (d.get("title",""), d.get("description",""), int(d.get("priority",1)), d.get("due_date"), tid))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _admin_delete_todo(self, tid):
        if not self._admin_require(): return
        c = get_conn()
        c.execute("DELETE FROM todos WHERE id=?", (tid,))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _admin_delete_user(self, uid):
        if not self._admin_require(): return
        c = get_conn()
        c.execute("DELETE FROM shares WHERE owner_id=? OR shared_with_user_id=?", (uid, uid))
        c.execute("DELETE FROM users WHERE id=?", (uid,))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _admin_delete_user_with_pwd(self, uid, d):
        if d.get("password", "") != ADMIN_PASSWORD:
            self._send(403, {"error": "管理员密码错误"})
            return
        c = get_conn()
        c.execute("DELETE FROM shares WHERE owner_id=? OR shared_with_user_id=?", (uid, uid))
        c.execute("DELETE FROM users WHERE id=?", (uid,))
        c.commit(); c.close()
        self._send(200, {"success": True})

    def _admin_attachment_data(self, aid):
        if not self._admin_require(): return
        c = get_conn()
        row = c.execute("SELECT id,filename,file_data,mime_type FROM attachments WHERE id=?", (aid,)).fetchone()
        if not row: self._send(404, {"error":"not found"}); c.close(); return
        ct = row["mime_type"] or "application/octet-stream"
        self._send(200, row["file_data"], ct=ct)

    def _admin_events(self):
        """SSE endpoint for real-time admin updates."""
        qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
        token = qs.get("token", "")
        auth = self.headers.get("Authorization", "")
        if not token:
            token = auth[7:] if auth.startswith("Bearer ") else ""
        if not _verify_admin_token(token):
            self._send(401, {"error": "token invalid"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        import time as _time
        last_state = ""
        try:
            while True:
                c = get_conn()
                u = c.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
                a = c.execute("SELECT COUNT(*) as c FROM accounts").fetchone()["c"]
                t = c.execute("SELECT COUNT(*) as c FROM todos").fetchone()["c"]
                d = c.execute("SELECT COUNT(*) as c FROM todos WHERE completed=1").fetchone()["c"]
                at = c.execute("SELECT COUNT(*) as c FROM attachments").fetchone()["c"]
                c.close()
                state = f"{u},{a},{t},{d},{at}"
                if state != last_state:
                    last_state = state
                    msg = json.dumps({"type": "stats", "data": {
                        "total_users": u, "total_accounts": a,
                        "total_todos": t, "todos_completed": d,
                        "total_attachments": at,
                    }})
                    self.wfile.write(f"data: {msg}\n\n".encode())
                    self.wfile.flush()
                else:
                    _time.sleep(2)
                    self.wfile.write(": heartbeat\n\n".encode())
                    self.wfile.flush()
        except:
            pass

    # ─── Knowledge handlers ───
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
            f"SELECT id, parent_id, title, content, is_folder, sort_order, tags, file_format, created_at, updated_at FROM knowledge WHERE {where} ORDER BY sort_order ASC, updated_at DESC",
            params,
        ).fetchall()
        c.close()
        self._send(200, [dict(r) for r in rows])

    def _get_knowledge_doc(self, uid, kid):
        c = get_conn()
        row = c.execute(
            "SELECT id, parent_id, title, content, is_folder, sort_order, tags, file_format, created_at, updated_at FROM knowledge WHERE id=? AND user_id=?",
            (kid, uid),
        ).fetchone()
        c.close()
        if not row:
            self._send(404, {"success": False, "error": "Document not found"})
            return
        self._send(200, {"success": True, **dict(row)})

    def _create_knowledge(self, uid, d):
        title = d.get("title", "").strip()
        if not title:
            self._send(400, {"success": False, "error": "Title cannot be empty"})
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
            "INSERT INTO knowledge (user_id, parent_id, title, content, is_folder, sort_order, tags, file_format) VALUES (?,?,?,?,?,?,?,?)",
            (uid, parent_id, title, content, is_folder, d.get("sort_order", ns), tags, d.get("file_format", "md")),
        )
        c.commit()
        c.close()
        self._send(201, {"success": True, "id": cur.lastrowid})

    def _update_knowledge(self, uid, kid, d):
        c = get_conn()
        fields = []
        params = []
        for key in ("title", "content", "tags", "sort_order", "file_format"):
            if key in d:
                fields.append(f"{key}=?")
                params.append(d[key])
        if "parent_id" in d:
            fields.append("parent_id=?")
            params.append(d["parent_id"])
        if not fields:
            c.close()
            self._send(400, {"success": False, "error": "No fields to update"})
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
            self._send(400, {"success": False, "error": "Missing id"})
            return
        c = get_conn()
        c.execute(
            "UPDATE knowledge SET parent_id=?, updated_at=datetime('now','localtime') WHERE id=? AND user_id=?",
            (new_pid, kid, uid),
        )
        c.commit()
        c.close()
        self._send(200, {"success": True})

    def _export_knowledge(self, uid, kid, fmt):
        c = get_conn()
        row = c.execute("SELECT title, content FROM knowledge WHERE id=? AND user_id=?", (kid, uid)).fetchone()
        c.close()
        if not row:
            self._send(404, {"success": False, "error": "Not found"})
            return
        title = row["title"]
        content = row["content"]
        if fmt == "txt":
            self._send(200, {"success": True, "filename": title + ".txt", "content": content})
        else:
            self._send(200, {"success": True, "filename": title, "content": content})

    # ─── Report handlers ───
    def _generate_report(self, uid, rt):
        self._send(200, _build_report(uid, rt))

    def _generate_custom(self, uid, sd, ed):
        self._send(200, _build_report_custom(uid, sd, ed))


# ─── Report helpers (server-side) ───
def _get_week_number(d):
    return d.isocalendar()[1]

def _account_stats(uid):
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
    sd, ed = _date_range(rt)
    return _build_core(uid, sd, ed, rt)

def _build_report_custom(uid, sd, ed):
    return _build_core(uid, sd, ed, "custom")

def _build_core(uid, sd, ed, rt="custom"):
    c = get_conn()
    # All incomplete todos (regardless of creation date)
    incomplete = c.execute("SELECT id,title,priority,completed,due_date,created_at,completed_at FROM todos WHERE user_id=? AND completed=0 ORDER BY created_at", (uid,)).fetchall()
    # Todos completed in period
    completed_in_period = c.execute("SELECT id,title,priority,completed,due_date,created_at,completed_at FROM todos WHERE user_id=? AND completed=1 AND date(completed_at)>=? AND date(completed_at)<=? ORDER BY completed_at", (uid, sd, ed)).fetchall()
    # Todos created in period (for creation count)
    created_in_period = c.execute("SELECT COUNT(*) as c FROM todos WHERE user_id=? AND date(created_at)>=? AND date(created_at)<=?", (uid, sd, ed)).fetchone()["c"]
    # Overdue
    overdue = c.execute("SELECT id,title,due_date FROM todos WHERE user_id=? AND due_date IS NOT NULL AND due_date<date('now') AND completed=0 ORDER BY due_date ASC", (uid,)).fetchall()
    c.close()
    
    # Combine: incomplete todos + completed-in-period todos
    rows = list(incomplete) + list(completed_in_period)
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
        "avg_completion_days": avgd, "created_count": created_in_period, "completed_count_in_period": done,
        "account_stats": _account_stats(uid), "trend": trend,
    }


# ─── Entry ───
def run_server(port=8765):
    """Start the DeskNotes HTTP server (blocking)."""
    global PORT
    PORT = port
    init_db()
    server = http.server.ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[DeskNotes] Server running on port {PORT}")
    print(f"   API:   http://localhost:{PORT}/api/")
    print(f"   Admin: http://localhost:{PORT}/admin/  (pwd: {ADMIN_PASSWORD})")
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
