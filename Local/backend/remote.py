"""
DeskNotes — Remote HTTP client (replaces local SQLite when in server mode)
"""
import json, urllib.request, urllib.error, base64, os

_token = None
_server_url = ""


def configure(url: str):
    global _server_url
    _server_url = url.rstrip("/")


def set_token(t: str):
    global _token
    _token = t


def get_token():
    return _token


def _headers():
    h = {"Content-Type": "application/json"}
    if _token:
        h["Authorization"] = f"Bearer {_token}"
    return h


def _request(method, path, body=None):
    url = f"{_server_url}{path}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8")
            print(f"[DEBUG] _request {method} {path} -> {text[:300]}")
            return json.loads(text)
    except urllib.error.HTTPError as e:
        err = {}
        try:
            body = e.read().decode("utf-8")
            print(f"[DEBUG] _request HTTPError {e.code} {path} -> {body[:300]}")
            err = json.loads(body)
        except Exception:
            err = {"error": f"HTTP {e.code}"}
        return {"success": False, "error": err.get("error", str(e))}
    except Exception as e:
        print(f"[DEBUG] _request {method} {path} Exception: {e}")
        return {"success": False, "error": str(e)}


def _request_raw(method, path, body=None):
    """For file downloads (returns bytes)."""
    url = f"{_server_url}{path}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()
    except Exception:
        return None


# ─── Auth ───
def register(username, password, captcha=""):
    return _request("POST", "/api/auth/register", {"username": username, "password": password, "captcha": captcha})

def login(username, password):
    return _request("POST", "/api/auth/login", {"username": username, "password": password})

# ─── Accounts ───
def get_accounts(filter_text=""):
    return _request("GET", f"/api/accounts?filter_text={urllib.parse.quote(filter_text)}" if filter_text else "/api/accounts")

def create_account(data):
    return _request("POST", "/api/accounts", data)

def update_account(id, data):
    return _request("PUT", f"/api/accounts/{id}", data)

def delete_account(id):
    return _request("DELETE", f"/api/accounts/{id}")

# ─── Todos ───
def get_todos(filter_text=""):
    return _request("GET", f"/api/todos?filter_text={urllib.parse.quote(filter_text)}" if filter_text else "/api/todos")

def create_todo(data):
    return _request("POST", "/api/todos", data)

def update_todo(id, data):
    return _request("PUT", f"/api/todos/{id}", data)

def toggle_todo(id):
    return _request("DELETE", f"/api/todos/{id}/toggle")

def delete_todo(id):
    return _request("DELETE", f"/api/todos/{id}")

def reorder_todos(ids):
    return _request("POST", "/api/todos/reorder", {"ids": ids})

# ─── Attachments ───
def get_attachments(account_id=0, todo_id=0):
    q = []
    if account_id: q.append(f"account_id={account_id}")
    if todo_id: q.append(f"todo_id={todo_id}")
    qs = "?" + "&".join(q) if q else ""
    return _request("GET", f"/api/attachments{qs}")

def upload_attachment(filename, file_data, account_id=None, todo_id=None):
    import base64 as b64
    data = {"filename": filename, "file_data": b64.b64encode(file_data).decode(), "mime_type": ""}
    if account_id: data["account_id"] = account_id
    if todo_id: data["todo_id"] = todo_id
    return _request("POST", "/api/attachments", data)

def open_attachment(id):
    raw = _request_raw("GET", f"/api/attachments/{id}/data")
    return raw

def delete_attachment(id):
    return _request("DELETE", f"/api/attachments/{id}")

# ─── Reports ───
def generate_report(report_type="weekly"):
    return _request("GET", f"/api/reports?type={report_type}")

def generate_report_custom(start, end):
    return _request("GET", f"/api/reports/custom?start={start}&end={end}")

# ─── Health ───
def health():
    return _request("GET", "/api/health")

# ─── Share ───
def get_users():
    return _request("GET", "/api/users")

def share_account(id, user_ids):
    return _request("POST", f"/api/accounts/{id}/share", {"user_ids": user_ids})

def share_todo(id, user_ids):
    return _request("POST", f"/api/todos/{id}/share", {"user_ids": user_ids})

def share_knowledge(id, user_ids):
    return _request("POST", f"/api/knowledge/{id}/share", {"user_ids": user_ids})

def export_knowledge(id, fmt):
    return _request("GET", f"/api/knowledge/{id}/export?format={fmt}")

# ─── Poll ───
def poll_updates():
    return _request("GET", "/api/poll")

# ─── Knowledge Base ───
def get_knowledge_tree():
    return _request("GET", "/api/knowledge/tree")

def get_knowledge_docs(parent_id=0, filter_text=""):
    params = []
    if parent_id:
        params.append(f"parent_id={parent_id}")
    if filter_text:
        params.append(f"filter_text={urllib.parse.quote(filter_text)}")
    qs = "?" + "&".join(params) if params else ""
    return _request("GET", f"/api/knowledge{qs}")

def get_knowledge_doc(id):
    return _request("GET", f"/api/knowledge/{id}/data")

def get_knowledge_count(filter_text=""):
    params = []
    if filter_text:
        params.append(f"filter_text={urllib.parse.quote(filter_text)}")
    qs = "?" + "&".join(params) if params else ""
    result = _request("GET", f"/api/knowledge/count{qs}")
    if isinstance(result, dict) and "total" in result:
        return result
    return {"total": 0}

def create_knowledge(data):
    return _request("POST", "/api/knowledge", data)

def update_knowledge(id, data):
    return _request("PUT", f"/api/knowledge/{id}", data)

def delete_knowledge(id):
    return _request("DELETE", f"/api/knowledge/{id}")

def move_knowledge(id, new_parent_id=None):
    return _request("POST", "/api/knowledge/move", {"id": id, "parent_id": new_parent_id})
