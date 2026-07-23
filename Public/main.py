"""
DeskNotes — Desktop application entry point
Powered by PyWebView — data stored in %%APPDATA%%/DeskNotes/data/
"""
import os
import sys
import json
import traceback
import ctypes
import datetime
import threading
import uuid
import shutil
import tempfile
import mimetypes
import glob
import argparse

# ─── Fix console encoding on Windows (GBK can't handle certain Unicode) ───
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.database import init_db
from backend import account_service, todo_service, report_service
from backend import attachment_service, knowledge_service
from backend.logger import get_logger
from backend.crypto import encrypt as enc_fn, decrypt as dec_fn

from app_paths import (
    TEMP_DIR,
    cleanup_temp_dir,
    get_bg_color_file_path,
    get_log_file_path,
    generate_tray_icon,
)
from key_manager import load_or_create_encryption_key
from window_manager import (
    find_hwnd,
    apply_on_top,
    resize_window as win_resize,
    move_window as win_move,
    move_and_resize_window as win_move_resize,
    center_window as win_center,
    show_window,
)
from clipboard_utils import copy_to_clipboard as clip_copy
from backup_service import save_backup_dialog as _save_backup_dialog, save_text_file, import_backup_dialog as _import_backup_dialog

import webview


# ─── WebView2 Runtime check — show a clear message if missing ───
def _check_webview2() -> bool:
    """Return True if WebView2 Runtime is installed (fast checks first)."""
    # 1. Fast: check common install paths
    for env_var, rel_path in (
        ("PROGRAMFILES", r"Microsoft Edge WebView2\Application"),
        ("PROGRAMFILES(X86)", r"Microsoft Edge WebView2\Application"),
        ("PROGRAMFILES(X86)", r"Microsoft\EdgeWebView\Application"),
        ("LOCALAPPDATA", r"Microsoft\EdgeWebView\Application"),
    ):
        try:
            base = os.environ.get(env_var, "")
            if base and os.path.isdir(os.path.join(base, rel_path)):
                return True
        except Exception:
            pass

    # 2. Fast: check specific known WebView2 GUIDs
    _KNOWN_WV2_GUIDS = (
        "{F3017226-FE2A-4295-8BDF-00FB3A3A6E2E}",
        "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
    )
    try:
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for base_key in (
                r"SOFTWARE\Microsoft\EdgeUpdate\Clients",
                r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients",
            ):
                for guid in _KNOWN_WV2_GUIDS:
                    try:
                        with winreg.OpenKey(root, f"{base_key}\\{guid}") as key:
                            val, _ = winreg.QueryValueEx(key, "pv")
                            if val:
                                return True
                    except OSError:
                        continue
    except Exception:
        pass

    # 3. Fallback: enumerate ClientState keys (covers unknown GUIDs, limited)
    try:
        import winreg
        _WV2_PREFIX = "{F3017226-FE2A-4295-8BDF-"
        for root in (winreg.HKEY_LOCAL_MACHINE,):
            for base_key in (
                r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\ClientState",
                r"SOFTWARE\Microsoft\EdgeUpdate\ClientState",
            ):
                try:
                    with winreg.OpenKey(root, base_key) as parent:
                        for i in range(min(50, 1024)):
                            try:
                                child = winreg.EnumKey(parent, i)
                                if child.upper().startswith(_WV2_PREFIX):
                                    with winreg.OpenKey(parent, child) as key:
                                        val, _ = winreg.QueryValueEx(key, "pv")
                                        if val:
                                            return True
                            except OSError:
                                break
                except OSError:
                    continue
    except Exception:
        pass

    # 4. Last resort: try to load WebView2Loader.dll
    try:
        ctypes.windll.LoadLibrary("WebView2Loader.dll")
        return True
    except Exception:
        pass
    return False


_HAS_WEBVIEW2 = _check_webview2()

if not _HAS_WEBVIEW2:
    _MB_OK = 0
    _MB_ICONERROR = 16
    _msg = (
        "DeskNotes 需要 WebView2 Runtime 才能运行。\n\n"
        "请点击「确定」下载并安装 WebView2 Runtime，\n"
        "安装完成后重新打开 DeskNotes 即可。\n\n"
        "如果浏览器没有自动打开，请访问：\n"
        "https://developer.microsoft.com/zh-cn/microsoft-edge/webview2/"
    )
    ctypes.windll.user32.MessageBoxW(0, _msg, "缺少 WebView2 Runtime", _MB_OK | _MB_ICONERROR)
    try:
        os.system("start https://go.microsoft.com/fwlink/p/?LinkId=2124703")
    except Exception:
        pass
    sys.exit(1)


_log = get_logger()


# ==================== JS API ====================
class DeskNotesAPI:
    def __init__(self, enc_key: str, server_url: str = ""):
        self._key = enc_key
        self._on_top = False
        self._locked = False
        self._lock_x = 0
        self._lock_y = 0
        self._lock_stop = threading.Event()
        self._drag_lock = threading.Event()  # pauses lock enforcement while dragging
        self._closing_from_dialog = False    # flag to bypass closing handler
        self._remote_mode = bool(server_url)
        self._server_url = server_url
        if self._remote_mode:
            from backend import remote
            remote.configure(server_url)
        else:
            account_service.set_master_password(self._key)

    def init_app(self):
        account_service.set_master_password(self._key)
        _log.info("App initialized")
        return json.dumps({"success": True}, ensure_ascii=False)

    # ==================== REMOTE MODE (local-only) ====================
    def is_remote(self):
        return json.dumps({"remote": self._remote_mode, "url": self._server_url})

    def poll_updates(self):
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.poll_updates(), ensure_ascii=False)
        return json.dumps({})

    def save_credentials(self, username: str, password: str) -> str:
        """Save login credentials to a local file (password encrypted with DPAPI)."""
        try:
            import os
            from key_manager import dpapi_encrypt
            import base64
            cred_dir = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), "DeskNotes-Public")
            os.makedirs(cred_dir, exist_ok=True)
            cred_path = os.path.join(cred_dir, "credentials.json")
            import json as _j
            enc_pwd = base64.b64encode(dpapi_encrypt(password.encode("utf-8"))).decode("ascii")
            with open(cred_path, "w", encoding="utf-8") as f:
                _j.dump({"username": username, "password": enc_pwd}, f)
            return json.dumps({"success": True}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    def load_credentials(self):
        """Load saved login credentials (password decrypted with DPAPI)."""
        try:
            import os
            from key_manager import dpapi_decrypt
            import base64
            cred_path = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), "DeskNotes-Public", "credentials.json")
            if os.path.exists(cred_path):
                import json as _j
                with open(cred_path, "r", encoding="utf-8") as f:
                    data = _j.load(f)
                if data.get("password"):
                    data["password"] = dpapi_decrypt(base64.b64decode(data["password"])).decode("utf-8")
                return json.dumps(data, ensure_ascii=False)
            return json.dumps({}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({}, ensure_ascii=False)

    def clear_credentials(self):
        try:
            import os
            cred_path = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), "DeskNotes-Public", "credentials.json")
            if os.path.exists(cred_path):
                os.remove(cred_path)
            return json.dumps({"success": True}, ensure_ascii=False)
        except Exception:
            return json.dumps({"success": False}, ensure_ascii=False)

    def remote_register(self, username: str, password: str, captcha: str = ""):
        from backend import remote
        result = remote.register(username, password, captcha)
        if result.get("success") and result.get("token"):
            remote.set_token(result["token"])
            self._remote_mode = True
        return json.dumps(result, ensure_ascii=False)

    def remote_login(self, username: str, password: str):
        from backend import remote
        result = remote.login(username, password)
        if result.get("success") and result.get("token"):
            remote.set_token(result["token"])
            self._remote_mode = True
        return json.dumps(result, ensure_ascii=False)

    def remote_logout(self):
        from backend import remote
        remote.set_token("")
        self._remote_mode = False
        return json.dumps({"success": True})

    def remote_reset_session(self):
        """Clear token only, keep remote mode — for clean re-login."""
        from backend import remote
        remote.set_token("")
        self.clear_credentials()
        return json.dumps({"success": True})

    # ==================== ACCOUNTS ====================
    def get_accounts(self, ft: str = "", limit: int = 0, offset: int = 0):
        if self._remote_mode:
            from backend import remote
            result = remote.get_accounts(ft)
            return json.dumps(result, ensure_ascii=False)
        return account_service.get_all(ft, limit, offset)

    def get_account_count(self, ft: str = ""):
        if self._remote_mode:
            from backend import remote
            result = remote.get_accounts(ft)
            accounts = result if isinstance(result, list) else []
            return json.dumps({"total": len(accounts)}, ensure_ascii=False)
        return json.dumps({"total": account_service.get_count(ft)}, ensure_ascii=False)

    def create_account(self, d: str):
        if self._remote_mode:
            from backend import remote
            result = remote.create_account(json.loads(d))
            return json.dumps(result, ensure_ascii=False)
        return account_service.create(json.loads(d))

    def update_account(self, id: int, d: str):
        if self._remote_mode:
            from backend import remote
            result = remote.update_account(id, json.loads(d))
            return json.dumps(result, ensure_ascii=False)
        return account_service.update(id, json.loads(d))

    def delete_account(self, id: int):
        if self._remote_mode:
            from backend import remote
            result = remote.delete_account(id)
            return json.dumps(result, ensure_ascii=False)
        return account_service.delete(id)

    # ==================== TODOS ====================
    def get_todos(self, ft: str = "", limit: int = 0, offset: int = 0):
        if self._remote_mode:
            from backend import remote
            result = remote.get_todos(ft)
            return json.dumps(result, ensure_ascii=False)
        return todo_service.get_all(ft, limit, offset)

    def get_todo_count(self, ft: str = ""):
        if self._remote_mode:
            from backend import remote
            result = remote.get_todos(ft)
            todos = result if isinstance(result, list) else []
            return json.dumps({"total": len(todos)}, ensure_ascii=False)
        return json.dumps({"total": todo_service.get_count(ft)}, ensure_ascii=False)

    def create_todo(self, d: str):
        if self._remote_mode:
            from backend import remote
            result = remote.create_todo(json.loads(d))
            return json.dumps(result, ensure_ascii=False)
        return todo_service.create(json.loads(d))

    def update_todo(self, id: int, d: str):
        if self._remote_mode:
            from backend import remote
            result = remote.update_todo(id, json.loads(d))
            return json.dumps(result, ensure_ascii=False)
        return todo_service.update(id, json.loads(d))

    def toggle_todo(self, id: int):
        if self._remote_mode:
            from backend import remote
            result = remote.toggle_todo(id)
            return json.dumps(result, ensure_ascii=False)
        return todo_service.toggle(id)

    def delete_todo(self, id: int):
        if self._remote_mode:
            from backend import remote
            result = remote.delete_todo(id)
            return json.dumps(result, ensure_ascii=False)
        return todo_service.delete(id)

    def reorder_todos(self, ids: str):
        if self._remote_mode:
            from backend import remote
            result = remote.reorder_todos(json.loads(ids))
            return json.dumps(result, ensure_ascii=False)
        return todo_service.reorder(json.loads(ids))

    # ==================== SHARE ====================
    def get_users_for_share(self):
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.get_users(), ensure_ascii=False)
        return json.dumps([], ensure_ascii=False)

    def share_account(self, id: int, user_ids: str):
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.share_account(id, json.loads(user_ids)), ensure_ascii=False)
        return json.dumps({"success": False, "error": "仅云端模式支持共享"}, ensure_ascii=False)

    def share_todo(self, id: int, user_ids: str):
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.share_todo(id, json.loads(user_ids)), ensure_ascii=False)
        return json.dumps({"success": False, "error": "仅云端模式支持共享"}, ensure_ascii=False)

    def share_knowledge(self, id: int, user_ids: str):
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.share_knowledge(id, json.loads(user_ids)), ensure_ascii=False)
        return json.dumps({"success": False, "error": "仅云端模式支持共享"}, ensure_ascii=False)

    # ==================== KNOWLEDGE BASE ====================
    def get_knowledge_tree(self):
        """Get folder tree."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.get_knowledge_tree(), ensure_ascii=False)
        return knowledge_service.get_tree()

    def get_knowledge_docs(self, parent_id: int = 0, ft: str = ""):
        """Get documents under a folder."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.get_knowledge_docs(parent_id, ft), ensure_ascii=False)
        return knowledge_service.get_docs(parent_id, ft)

    def get_knowledge_doc(self, id: int):
        """Get single document with content."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.get_knowledge_doc(id), ensure_ascii=False)
        return knowledge_service.get_doc(id)

    def get_knowledge_count(self, ft: str = ""):
        """Get document count."""
        if self._remote_mode:
            from backend import remote
            result = remote.get_knowledge_count(ft)
            return json.dumps({"total": result.get("total", 0)}, ensure_ascii=False)
        return json.dumps({"total": knowledge_service.get_count(ft)}, ensure_ascii=False)

    def create_knowledge(self, d: str):
        """Create document or folder."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.create_knowledge(json.loads(d)), ensure_ascii=False)
        return knowledge_service.create(json.loads(d))

    def update_knowledge(self, id: int, d: str):
        """Update document or folder."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.update_knowledge(id, json.loads(d)), ensure_ascii=False)
        return knowledge_service.update(id, json.loads(d))

    def delete_knowledge(self, id: int):
        """Delete document or folder (cascade for folders)."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.delete_knowledge(id), ensure_ascii=False)
        return knowledge_service.delete(id)

    def move_knowledge(self, id: int, new_parent_id: int):
        """Move document/folder to a new parent."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.move_knowledge(id, new_parent_id if new_parent_id else None), ensure_ascii=False)
        return knowledge_service.move(id, new_parent_id if new_parent_id else None)


    def export_knowledge_txt(self, id: int):
        """Export document as TXT."""
        if self._remote_mode:
            from backend import remote
            return json.dumps(remote.export_knowledge(id, "txt"), ensure_ascii=False)
        return knowledge_service.export_txt(id)

    def export_knowledge_docx(self, id: int):
        """Export document as DOCX."""
        if self._remote_mode:
            from backend import remote
            from backend.knowledge_export import build_docx_from_data
            doc = remote.get_knowledge_doc(id)
            if not doc.get("success"):
                return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)
            return build_docx_from_data(doc.get("title",""), doc.get("content",""))
        return knowledge_service.export_docx(id)

    def export_knowledge_xlsx(self, id: int):
        """Export document as XLSX."""
        if self._remote_mode:
            from backend import remote
            from backend.knowledge_export import build_xlsx
            doc = remote.get_knowledge_doc(id)
            if not doc.get("success"):
                return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)
            return build_xlsx(doc.get("title",""), doc.get("content",""), doc.get("tags",""), doc.get("created_at",""))
        return knowledge_service.export_xlsx(id)

    def export_knowledge_pptx(self, id: int):
        """Export document as PPTX."""
        if self._remote_mode:
            from backend import remote
            from backend.knowledge_export import build_pptx_from_data
            doc = remote.get_knowledge_doc(id)
            if not doc.get("success"):
                return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)
            return build_pptx_from_data(doc.get("title",""), doc.get("content",""))
        return knowledge_service.export_pptx(id)
    def import_knowledge_file(self, parent_id: int = 0):
        """Open file dialog, import TXT/DOCX/XLSX/PPTX as a knowledge document."""
        import webview, os
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        fp = window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("支持的文件 (*.txt;*.docx;*.xlsx;*.pptx)", "所有文件 (*.*)"),
        )
        if not fp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        if isinstance(fp, (tuple, list)):
            fp = fp[0]
        if not fp or not os.path.exists(fp):
            return json.dumps({"success": False, "error": "文件不存在"}, ensure_ascii=False)
        filename = os.path.basename(fp)
        try:
            with open(fp, "rb") as f:
                file_data = f.read()
            from backend.knowledge_export import import_file
            result = import_file(filename, file_data)
            if not result["success"]:
                return json.dumps(result, ensure_ascii=False)
            doc_data = {
                "title": result["title"],
                "content": result["content"],
                "tags": f"?{os.path.splitext(filename)[1]}??",
                "is_folder": False,
                "parent_id": parent_id if parent_id else None,
                "file_format": os.path.splitext(filename)[1].lower().replace(".", "") or "md",
            }
            if self._remote_mode:
                from backend import remote
                create_result = remote.create_knowledge(doc_data)
                doc_id = create_result.get("id")
            else:
                create_result = knowledge_service.create(doc_data)
                doc_id = json.loads(create_result).get("id")
            return json.dumps({"success": True, "id": doc_id, "title": result["title"]}, ensure_ascii=False)
        except Exception as e:
            _log.error(f"Import knowledge file failed: {e}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    def get_attachments(self, account_id: int = 0, todo_id: int = 0):
        if self._remote_mode:
            from backend import remote
            result = remote.get_attachments(account_id, todo_id)
            return json.dumps(result, ensure_ascii=False)
        return attachment_service.get_list(
            account_id if account_id else None,
            todo_id if todo_id else None,
        )

    def upload_attachment(self, account_id: int = 0, todo_id: int = 0):
        if self._remote_mode:
            from backend import remote
            window = webview.windows[0] if webview.windows else None
            if not window:
                return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
            fp = window.create_file_dialog(
                webview.OPEN_DIALOG,
                file_types=("所有文件 (*.*)",),
            )
            if not fp:
                return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
            if isinstance(fp, (tuple, list)):
                fp = fp[0]
            if not fp or not os.path.exists(fp):
                return json.dumps({"success": False, "error": "文件不存在"}, ensure_ascii=False)
            filename = os.path.basename(fp)
            with open(fp, "rb") as f:
                file_data = f.read()
            _log.info(f"Uploading attachment '{filename}' to server ({len(file_data)} bytes)")
            result = remote.upload_attachment(filename, file_data, account_id or None, todo_id or None)
            return json.dumps(result, ensure_ascii=False)
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        fp = window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("所有文件 (*.*)",),
        )
        if not fp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        if isinstance(fp, (tuple, list)):
            fp = fp[0]
        if not fp or not os.path.exists(fp):
            return json.dumps({"success": False, "error": "文件不存在"}, ensure_ascii=False)

        filename = os.path.basename(fp)
        file_size = os.path.getsize(fp)
        if file_size > attachment_service.MAX_FILE_SIZE:
            return json.dumps({"success": False, "error": "文件超过 50MB 限制"}, ensure_ascii=False)

        mime_type = mimetypes.guess_type(filename)[0] or ""
        with open(fp, "rb") as f:
            file_data = f.read()

        _log.info(f"Uploading attachment '{filename}' ({file_size} bytes)")
        return attachment_service.create(
            filename, mime_type, file_data,
            account_id if account_id else None,
            todo_id if todo_id else None,
        )

    def open_attachment(self, attachment_id: int, filename: str = ""):
        if self._remote_mode:
            from backend import remote
            file_data = remote.open_attachment(attachment_id)
            if not file_data:
                return json.dumps({"success": False, "error": "文件不存在或下载失败"}, ensure_ascii=False)
            if not filename:
                filename = "unnamed.bin"
            import webview
            window = webview.windows[0] if webview.windows else None
            if window:
                sp = window.create_file_dialog(
                    webview.SAVE_DIALOG,
                    save_filename=filename,
                    file_types=("所有文件 (*.*)",),
                )
                if sp:
                    save_path = sp[0] if isinstance(sp, (tuple, list)) else sp
                    try:
                        with open(save_path, "wb") as f:
                            f.write(file_data)
                        os.startfile(save_path)
                        _log.info(f"Remote attachment #{attachment_id} saved to {save_path}")
                        return json.dumps({"success": True}, ensure_ascii=False)
                    except Exception as e:
                        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
                return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        row = attachment_service.get_data(attachment_id)
        if not row:
            return json.dumps({"success": False, "error": "文件不存在"}, ensure_ascii=False)
        filename = row["filename"]
        file_data = row["file_data"]
        tmp_path = os.path.join(TEMP_DIR, f"{uuid.uuid4().hex[:12]}_{filename}")
        with open(tmp_path, "wb") as f:
            f.write(file_data)
        os.startfile(tmp_path)
        _log.info(f"Attachment #{attachment_id} opened: {tmp_path}")
        return json.dumps({"success": True}, ensure_ascii=False)

    def delete_attachment(self, attachment_id: int):
        if self._remote_mode:
            from backend import remote
            result = remote.delete_attachment(attachment_id)
            return json.dumps(result, ensure_ascii=False)
        return attachment_service.delete(attachment_id)

    def get_attachment_counts(self, account_ids_json: str):
        if self._remote_mode:
            return json.dumps({}, ensure_ascii=False)
        account_ids = json.loads(account_ids_json) if account_ids_json else []
        return attachment_service.get_counts(account_ids=account_ids)

    # ==================== OCR ====================
    def recognize_image(self, attachment_id: int) -> str:
        """Run OCR on an attachment image and return recognized text."""
        from backend.ocr_service import recognize
        if self._remote_mode:
            from backend import remote
            file_data = remote.open_attachment(attachment_id)
            if not file_data:
                return json.dumps({"success": False, "error": "文件不存在或下载失败"}, ensure_ascii=False)
            # Get filename from attachment list
            atts = remote.get_attachments(0, 0)
            filename = "image.png"
            if isinstance(atts, list):
                for a in atts:
                    if a.get("id") == attachment_id:
                        filename = a.get("filename", "image.png")
                        break
            _log.info(f"Running OCR on remote attachment #{attachment_id}: {filename}")
            result = recognize(file_data, filename=filename)
            if result.startswith("[OCR_ERROR]"):
                return json.dumps({"success": False, "error": result[11:]}, ensure_ascii=False)
            return json.dumps({"success": True, "text": result}, ensure_ascii=False)
        row = attachment_service.get_data(attachment_id)
        if not row:
            return json.dumps({"success": False, "error": "文件不存在"}, ensure_ascii=False)
        # sqlite3.Row does not have .get(), use bracket + dict() for safety
        row_dict = dict(row)
        file_data = row_dict.get("file_data")
        if not file_data:
            return json.dumps({"success": False, "error": "文件数据为空"}, ensure_ascii=False)
        _log.info(f"Running OCR on attachment #{attachment_id}: {row_dict.get('filename')}")
        filename = row_dict.get('filename', 'image.png')
        result = recognize(file_data, filename=filename)
        if result.startswith("[OCR_ERROR]"):
            return json.dumps({"success": False, "error": result[11:]}, ensure_ascii=False)
        return json.dumps({"success": True, "text": result}, ensure_ascii=False)

    # ==================== REPORTS ====================
    def generate_report(self, rt: str = "weekly"):
        if self._remote_mode:
            from backend import remote
            result = remote.generate_report(rt)
            return json.dumps(result, ensure_ascii=False)
        return report_service.generate(rt)

    def generate_report_custom(self, start_date: str, end_date: str):
        if self._remote_mode:
            from backend import remote
            result = remote.generate_report_custom(start_date, end_date)
            return json.dumps(result, ensure_ascii=False)
        return report_service.generate_custom(start_date, end_date)

    def save_excel_report(self, report_type: str, start_date: str = "", end_date: str = "") -> str:
        """Generate report and save as .xlsx via save dialog."""
        import io
        import webview
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

        # 1. Get report data
        if self._remote_mode:
            from backend import remote
            if report_type == "custom" and start_date and end_date:
                data = remote.generate_report_custom(start_date, end_date)
            else:
                data = remote.generate_report(report_type)
        else:
            if report_type == "custom" and start_date and end_date:
                data = json.loads(report_service.generate_custom(start_date, end_date))
            else:
                data = json.loads(report_service.generate(report_type))

        # 2. Open save dialog
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        sp = window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=f"desknotes_report_{data.get('period', 'report').replace('/', '-')}.xlsx",
            file_types=("Excel 文件 (*.xlsx)", "全部文件 (*.*)"),
        )
        if not sp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        if isinstance(sp, (tuple, list)):
            sp = sp[0]

        try:
            wb = Workbook()
            hdr_fill = PatternFill("solid", fgColor="3B82F6")
            hdr_font_white = Font(bold=True, size=11, color="FFFFFF")
            sub_hdr_fill = PatternFill("solid", fgColor="E8EFFC")
            sub_hdr_font = Font(bold=True, size=11)
            thin_border = Border(
                left=Side(style="thin"), right=Side(style="thin"),
                top=Side(style="thin"), bottom=Side(style="thin"),
            )
            label_font = Font(bold=False, size=11)
            bold_font = Font(bold=True, size=11)

            def _auto_width(ws, min_width=8, max_width=50):
                """Auto-fit column widths based on content."""
                from openpyxl.utils import get_column_letter
                for col_cells in ws.columns:
                    max_len = 0
                    col_letter = get_column_letter(col_cells[0].column)
                    for cell in col_cells:
                        val = str(cell.value) if cell.value is not None else ""
                        # Estimate width: CJK chars count as ~2, ASCII as 1
                        w = sum(2 if ord(c) > 127 else 1 for c in val) + 2
                        if w > max_len:
                            max_len = w
                    ws.column_dimensions[col_letter].width = max(min_width, min(max_len, max_width))

            # ================================================================
            # Sheet 1: 统计概览
            # ================================================================
            ws = wb.active
            ws.title = "统计概览"

            ws.cell(1, 1, f"DeskNotes 报表 - {data.get('period', '')}").font = Font(bold=True, size=14)
            ws.merge_cells("A1:D1")
            ws.cell(1, 1).alignment = Alignment(horizontal="center")

            # ── 待办统计 ──
            r = 3
            ws.cell(r, 1, "▎待办统计").font = bold_font
            r += 1
            for c, h in enumerate(["指标", "数值"], 1):
                cell = ws.cell(r, c, h)
                cell.font = hdr_font_white
                cell.fill = hdr_fill
                cell.alignment = Alignment(horizontal="center")
                cell.border = thin_border
            r += 1

            todo_stats = [
                ("总事项", data.get("total", 0)),
                ("已完成", data.get("completed", 0)),
                ("未完成", data.get("pending", 0)),
                ("完成率", f"{data.get('rate', 0):.1f}%"),
                ("逾期数", data.get("overdue_count", 0)),
                ("周期内创建", data.get("created_count", data.get("total", 0))),
                ("周期内完成", data.get("completed_count_in_period", data.get("completed", 0))),
            ]
            if data.get("avg_completion_days") is not None:
                todo_stats.append(("平均完成天数", f"{data['avg_completion_days']:.1f} 天"))

            for i, (label, val) in enumerate(todo_stats):
                ws.cell(r + i, 1, label).border = thin_border
                ws.cell(r + i, 2, val).border = thin_border

            # ── 上期对比 ──
            prev_rate = data.get("prev_rate")
            if prev_rate is not None:
                r2 = r + len(todo_stats) + 1
                ws.cell(r2, 1, "▎上期对比").font = bold_font
                r2 += 1
                for c, h in enumerate(["指标", "数值"], 1):
                    cell = ws.cell(r2, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.alignment = Alignment(horizontal="center")
                    cell.border = thin_border
                ws.cell(r2 + 1, 1, "上期完成率").border = thin_border
                ws.cell(r2 + 1, 2, f"{prev_rate:.1f}%").border = thin_border
                cur_rate = data.get("rate", 0)
                diff = cur_rate - prev_rate
                diff_str = f"+{diff:.1f}%" if diff > 0 else f"{diff:.1f}%"
                ws.cell(r2 + 2, 1, "较上期变化").border = thin_border
                ws.cell(r2 + 2, 2, diff_str).border = thin_border

            # ── 优先级分布 ──
            pd_ = data.get("priority_distribution", {})
            if pd_:
                r3 = r + len(todo_stats) + (4 if prev_rate is not None else 1)
                ws.cell(r3, 1, "▎优先级分布").font = bold_font
                r3 += 1
                for c, h in enumerate(["优先级", "数量"], 1):
                    cell = ws.cell(r3, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.border = thin_border
                for i, (k, v) in enumerate([("高", pd_.get("high", 0)), ("中", pd_.get("medium", 0)), ("低", pd_.get("low", 0))]):
                    rr = r3 + 1 + i
                    ws.cell(rr, 1, k).border = thin_border
                    ws.cell(rr, 2, v).border = thin_border

            _auto_width(ws)

            # ================================================================
            # Sheet 2: 账号概览
            # ================================================================
            ws_acct = wb.create_sheet("账号概览")
            acct_stats = data.get("account_stats", {})

            # ── 账号统计 ──
            acct_row = 1
            ws_acct.cell(acct_row, 1, "▎账号统计").font = bold_font
            acct_row += 1
            for c, h in enumerate(["指标", "数值"], 1):
                cell = ws_acct.cell(acct_row, c, h)
                cell.font = hdr_font_white
                cell.fill = hdr_fill
                cell.alignment = Alignment(horizontal="center")
                cell.border = thin_border
            acct_row += 1

            acct_items = [
                ("账号总数", acct_stats.get("total", 0)),
                ("本月新增", acct_stats.get("new_this_month", 0)),
                ("含备注账号", acct_stats.get("with_notes", 0)),
                ("含附件账号", acct_stats.get("with_attachments", 0)),
            ]
            for i, (label, val) in enumerate(acct_items):
                ws_acct.cell(acct_row + i, 1, label).border = thin_border
                ws_acct.cell(acct_row + i, 2, val).border = thin_border

            # ── 平台分布 ──
            plat_dist = acct_stats.get("platform_distribution", [])
            if plat_dist:
                pr = acct_row + len(acct_items) + 1
                ws_acct.cell(pr, 1, "▎平台分布").font = bold_font
                pr += 1
                for c, h in enumerate(["平台", "数量"], 1):
                    cell = ws_acct.cell(pr, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.border = thin_border
                for i, p in enumerate(plat_dist):
                    ws_acct.cell(pr + 1 + i, 1, p.get("platform", "")).border = thin_border
                    ws_acct.cell(pr + 1 + i, 2, p.get("count", 0)).border = thin_border

            # ── 热门标签 ──
            top_tags = acct_stats.get("top_tags", [])
            if top_tags:
                tr = acct_row + len(acct_items) + (len(plat_dist) + 3 if plat_dist else 1)
                ws_acct.cell(tr, 1, "▎热门标签").font = bold_font
                tr += 1
                for c, h in enumerate(["标签", "次数"], 1):
                    cell = ws_acct.cell(tr, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.border = thin_border
                for i, t in enumerate(top_tags):
                    ws_acct.cell(tr + 1 + i, 1, t.get("tag", "")).border = thin_border
                    ws_acct.cell(tr + 1 + i, 2, t.get("count", 0)).border = thin_border

            # ── 最近更新 ──
            recent = acct_stats.get("recent_updates", [])
            if recent:
                rr = acct_row + len(acct_items) + (len(plat_dist) + 3 if plat_dist else 1) + (len(top_tags) + 3 if top_tags else 1)
                ws_acct.cell(rr, 1, "▎最近更新").font = bold_font
                rr += 1
                for c, h in enumerate(["平台", "用户名", "更新时间"], 1):
                    cell = ws_acct.cell(rr, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.border = thin_border
                for i, u in enumerate(recent):
                    ws_acct.cell(rr + 1 + i, 1, u.get("platform", "")).border = thin_border
                    ws_acct.cell(rr + 1 + i, 2, u.get("username", "")).border = thin_border
                    ws_acct.cell(rr + 1 + i, 3, u.get("updated_at", "")).border = thin_border

            _auto_width(ws_acct)

            # ================================================================
            # Sheet 3: 事项详情
            # ================================================================
            ws2 = wb.create_sheet("事项详情")
            detail_headers = ["ID", "标题", "优先级", "状态", "截止日期", "创建时间", "完成时间"]
            for c, h in enumerate(detail_headers, 1):
                cell = ws2.cell(1, c, h)
                cell.font = hdr_font_white
                cell.fill = hdr_fill
                cell.alignment = Alignment(horizontal="center")
                cell.border = thin_border

            prio_labels = {0: "低", 1: "中", 2: "高"}
            prio_colors = {
                0: PatternFill("solid", fgColor="E8F5E9"),  # 低 - 浅绿
                1: PatternFill("solid", fgColor="FFF8E1"),  # 中 - 浅黄
                2: PatternFill("solid", fgColor="FFEBEE"),  # 高 - 浅红
            }
            for i, t in enumerate(data.get("todos", [])):
                r = 2 + i
                prio = t.get("priority", 1)
                vals = [
                    t.get("id", ""),
                    t.get("title", ""),
                    prio_labels.get(prio, ""),
                    "已完成" if t.get("completed") else "未完成",
                    t.get("due_date", ""),
                    t.get("created_at", ""),
                    t.get("completed_at", "") or "",
                ]
                for c, v in enumerate(vals, 1):
                    cell = ws2.cell(r, c, v)
                    cell.border = thin_border
                    # Color the priority column
                    if c == 3:
                        cell.fill = prio_colors.get(prio, PatternFill())

            _auto_width(ws2)

            # ================================================================
            # Sheet: 账号列表
            # ================================================================
            ws_acct_list = wb.create_sheet("账号列表")
            acct_headers = ["ID", "平台", "用户名", "备注", "标签", "创建时间", "附件数"]
            for c, h in enumerate(acct_headers, 1):
                cell = ws_acct_list.cell(1, c, h)
                cell.font = hdr_font_white
                cell.fill = hdr_fill
                cell.alignment = Alignment(horizontal="center")
                cell.border = thin_border

            acct_data = json.loads(account_service.get_all(''))
            for i, a in enumerate(acct_data):
                r = 2 + i
                vals = [
                    a.get("id", ""),
                    a.get("platform", ""),
                    a.get("username", ""),
                    a.get("note", "") or "",
                    a.get("tags", "") or "",
                    a.get("created_at", "") or "",
                    a.get("attach_count", 0),
                ]
                for c, v in enumerate(vals, 1):
                    cell = ws_acct_list.cell(r, c, v)
                    cell.border = thin_border

            _auto_width(ws_acct_list)

            # ================================================================
            # Sheet 4: 逾期事项
            # ================================================================
            overdue = data.get("overdue_list", [])
            if overdue:
                ws3 = wb.create_sheet("逾期事项")
                for c, h in enumerate(["ID", "标题", "截止日期"], 1):
                    cell = ws3.cell(1, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.border = thin_border
                for i, o in enumerate(overdue):
                    r = 2 + i
                    ws3.cell(r, 1, o.get("id", "")).border = thin_border
                    ws3.cell(r, 2, o.get("title", "")).border = thin_border
                    ws3.cell(r, 3, o.get("due_date", "")).border = thin_border
                _auto_width(ws3)

            # ================================================================
            # Sheet 5: 完成率趋势 (仅周报有数据)
            # ================================================================
            trend = data.get("trend", [])
            if trend:
                ws4 = wb.create_sheet("完成率趋势")
                for c, h in enumerate(["周期", "完成率(%)", "总事项"], 1):
                    cell = ws4.cell(1, c, h)
                    cell.font = hdr_font_white
                    cell.fill = hdr_fill
                    cell.alignment = Alignment(horizontal="center")
                    cell.border = thin_border
                for i, td in enumerate(trend):
                    r = 2 + i
                    ws4.cell(r, 1, td.get("label", "")).border = thin_border
                    ws4.cell(r, 2, td.get("rate", 0)).border = thin_border
                    ws4.cell(r, 3, td.get("total", 0)).border = thin_border
                _auto_width(ws4)

            # ================================================================
            # Sheet: 每日统计
            # ================================================================
            dr = data.get("date_range", {})
            ws5 = wb.create_sheet("每日统计")
            day_headers = ["日期", "创建事项", "已完成", "未完成", "完成率"]
            for c, h in enumerate(day_headers, 1):
                cell = ws5.cell(1, c, h)
                cell.font = hdr_font_white
                cell.fill = hdr_fill
                cell.alignment = Alignment(horizontal="center")
                cell.border = thin_border

            from backend.database import get_connection
            day_conn = get_connection()
            day_rows = day_conn.execute(
                """SELECT date(created_at) as day,
                          COUNT(*) as total,
                          SUM(CASE WHEN completed THEN 1 ELSE 0 END) as done
                   FROM todos
                   WHERE date(created_at) >= ? AND date(created_at) <= ?
                   GROUP BY day ORDER BY day""",
                (dr.get("start", ""), dr.get("end", "")),
            ).fetchall()
            day_conn.close()

            for i, d in enumerate(day_rows):
                r = 2 + i
                total = d["total"]
                done = d["done"]
                pending = total - done
                rate = f"{round(done / total * 100, 1)}%" if total > 0 else "-"
                for c, v in enumerate([d["day"], total, done, pending, rate], 1):
                    cell = ws5.cell(r, c, v)
                    cell.border = thin_border

            _auto_width(ws5)

            wb.save(sp)
            _log.info(f"Excel report saved: {sp}")
            return json.dumps({"success": True}, ensure_ascii=False)
        except Exception as e:
            _log.error(f"Excel export failed: {traceback.format_exc()}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    def save_export_file(self, file_data_b64: str, filename: str) -> str:
        """Save exported file via save dialog."""
        import base64, webview, os
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        ext = os.path.splitext(filename)[1].lower()
        ext_map = {".txt": ("文本文件 (*.txt)",), ".docx": ("Word 文档 (*.docx)",), ".xlsx": ("Excel 文件 (*.xlsx)",), ".pptx": ("PPT 文件 (*.pptx)",)}
        file_types = ext_map.get(ext, (f"{ext.upper()} 文件 (*{ext})",))
        sp = window.create_file_dialog(webview.SAVE_DIALOG, save_filename=filename, file_types=file_types + ("全部文件 (*.*)",))
        if not sp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        save_path = sp if isinstance(sp, str) else sp[0]
        try:
            with open(save_path, "wb") as f:
                f.write(base64.b64decode(file_data_b64))
            _log.info(f"Export saved: {save_path}")
            return json.dumps({"success": True, "path": save_path}, ensure_ascii=False)
        except Exception as e:
            _log.error(f"Save export failed: {e}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    # ==================== CLIPBOARD ====================
    def copy_to_clipboard(self, text: str):
        clip_copy(text)

    # ==================== WINDOW CONTROLS ====================
    def minimize_window(self):
        w = webview.windows[0] if webview.windows else None
        if w:
            w.minimize()

    def hide_to_tray(self):
        """Hide window to system tray."""
        w = webview.windows[0] if webview.windows else None
        if w:
            w.hide()
        return json.dumps({"success": True}, ensure_ascii=False)

    def reshow_window(self):
        """Restore window from tray."""
        w = webview.windows[0] if webview.windows else None
        if w:
            w.show()
        return json.dumps({"success": True}, ensure_ascii=False)

    def close_window(self):
        """Actually quit the app."""
        _log.info("User chose to exit")
        self._closing_from_dialog = True
        w = webview.windows[0] if webview.windows else None
        if w:
            w.destroy()

    # ==================== ALWAYS-ON-TOP ====================
    def _find_hwnd(self):
        return find_hwnd()

    def _apply_on_top(self, on_top: bool):
        hwnd = self._find_hwnd()
        return apply_on_top(hwnd, on_top)

    def toggle_on_top(self) -> str:
        self._on_top = not self._on_top
        ok = self._apply_on_top(self._on_top)
        return json.dumps({"success": ok, "on_top": self._on_top})

    def get_on_top(self) -> str:
        return json.dumps({"on_top": self._on_top})

    # ==================== WINDOW GEOMETRY ====================
    def resize_window(self, w: int, h: int, x: int = None, y: int = None) -> str:
        hwnd = self._find_hwnd()
        if x is not None and y is not None:
            ok = win_move_resize(hwnd, x, y, w, h)
        else:
            ok = win_resize(hwnd, w, h)
        return json.dumps({"success": ok})

    def move_window(self, x: int, y: int) -> str:
        if self._locked and not self._drag_lock.is_set():
            return json.dumps({"success": False, "error": "locked"}, ensure_ascii=False)
        hwnd = self._find_hwnd()
        ok = win_move(hwnd, x, y)
        return json.dumps({"success": ok})

    def center_window(self) -> str:
        hwnd = self._find_hwnd()
        ok = win_center(hwnd)
        return json.dumps({"success": ok}, ensure_ascii=False)

    # ==================== LOCK POSITION ====================
    def _enforce_lock(self):
        """Background daemon thread: keep window at locked position."""
        while not self._lock_stop.is_set():
            if self._locked and not self._drag_lock.is_set():
                hwnd = self._find_hwnd()
                if hwnd:
                    try:
                        ctypes.windll.user32.SetWindowPos(
                            hwnd, 0,
                            self._lock_x, self._lock_y,
                            0, 0,
                            0x0001 | 0x0004  # SWP_NOSIZE | SWP_NOZORDER
                        )
                    except Exception:
                        pass
            self._lock_stop.wait(0.05)

    def toggle_lock(self) -> str:
        self._locked = not self._locked
        if self._locked:
            try:
                hwnd = self._find_hwnd()
                if hwnd:
                    rect = ctypes.wintypes.RECT()
                    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    self._lock_x, self._lock_y = rect.left, rect.top
                # Start background enforcement
                self._lock_stop.clear()
                t = threading.Thread(target=self._enforce_lock, daemon=True)
                t.start()
            except Exception as e:
                _log.error(f"Lock failed: {e}")
        else:
            self._lock_stop.set()  # Stop enforcement
        return json.dumps({"success": True, "locked": self._locked})

    def set_dragging(self, dragging: bool) -> str:
        """Pause/resume lock enforcement during window drag."""
        if dragging:
            self._drag_lock.set()
        else:
            self._drag_lock.clear()
        return json.dumps({"success": True})

    # ==================== BACKGROUND COLOR ====================
    def set_bg_color(self, c: str) -> str:
        with open(get_bg_color_file_path(), "w") as f:
            f.write(c)
        return json.dumps({"success": True})

    def get_bg_color(self) -> str:
        bg_path = get_bg_color_file_path()
        if os.path.exists(bg_path):
            with open(bg_path) as f:
                c = f.read().strip()
        else:
            c = "#0f0f1a"
        return json.dumps({"color": c})

    # ==================== LOG FILE ====================
    def open_log_file(self):
        lp = get_log_file_path()
        if os.path.exists(lp):
            os.startfile(lp)
            return json.dumps({"success": True})
        return json.dumps({"success": False, "error": "日志文件不存在"}, ensure_ascii=False)

    # ==================== BACKUP / IMPORT ====================
    def save_backup_dialog(self) -> str:
        """Get save path via dialog, then export backup via service."""
        import webview
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        now = datetime.datetime.now()
        sp = window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=f"desknotes_backup_{now.strftime('%Y%m%d_%H%M%S')}.desk",
            file_types=("加密备份文件 (*.desk)", "全部文件 (*.*)"),
        )
        if not sp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        if isinstance(sp, (tuple, list)):
            sp = sp[0]
        try:
            return _save_backup_dialog(self._key, sp)
        except Exception as e:
            _log.error(f"Backup failed: {traceback.format_exc()}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    def save_text_file(self, content: str, default_name: str, filter_desc: str, filter_ext: str) -> str:
        return save_text_file(content, default_name, filter_desc, filter_ext)

    def import_backup_dialog(self) -> str:
        """Get file path via dialog, then import via service."""
        import webview
        window = webview.windows[0] if webview.windows else None
        if not window:
            return json.dumps({"success": False, "error": "窗口未就绪"}, ensure_ascii=False)
        fp = window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("加密备份文件 (*.desk)", "全部文件 (*.*)"),
        )
        if not fp:
            return json.dumps({"success": False, "error": "用户取消"}, ensure_ascii=False)
        if isinstance(fp, (tuple, list)):
            fp = fp[0]
        try:
            return _import_backup_dialog(self._key, fp)
        except Exception as e:
            _log.error(f"Import failed: {traceback.format_exc()}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


if __name__ == "__main__":
    # ─── Parse CLI arguments ───
    _parser = argparse.ArgumentParser(description="DeskNotes")
    _parser.add_argument("--server", type=str, default="",
                        help="Connect to other's server. Usage: --server http://192.168.1.100:8765")
    _parser.add_argument("--local", action="store_true",
                        help="Local mode (no server)")
    _parser.add_argument("--port", type=int, default=8765,
                        help="Server port (default: 8765)")
    _cli_args, _ = _parser.parse_known_args()
    _server_url = _cli_args.server.strip() if _cli_args.server else ""
    # ─── Auto-connect via DESKNOTES_SERVER env var ───
    if not _server_url:
        _env_server = os.environ.get("DESKNOTES_SERVER", "").strip()
        if _env_server:
            _server_url = _env_server
            print(f"[DeskNotes] Auto-connecting to DESKNOTES_SERVER: {_server_url}")
    # ─── Auto-connect via cloud_config.json (next to EXE) ───
    if not _server_url:
        _exe_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
        _config_path = os.path.join(_exe_dir, "cloud_config.json")
        if os.path.exists(_config_path):
            try:
                with open(_config_path, "r", encoding="utf-8") as _f:
                    _cfg = json.load(_f)
                _cfg_server = _cfg.get("server", "").strip()
                if _cfg_server:
                    _server_url = _cfg_server
                    print(f"[DeskNotes] Auto-connecting from cloud_config.json: {_server_url}")
            except Exception as _e:
                print(f"[DeskNotes] cloud_config.json read error: {_e}")
    _is_host = not _server_url and not _cli_args.local  # default: host mode

# Local mode: no embedded server


    cleanup_temp_dir()
    if not _server_url:
        init_db()

    # ─── Single-instance check (unique per mode) ───
    import ctypes
    _mode_tag = _server_url.replace(":", ".").replace("/", ".") if _server_url else "local"
    _MUTEX_NAME = f"DeskNotes_SingleInstance_{_mode_tag}"
    _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        _log.warning("Another DeskNotes instance is already running — exiting")
        ctypes.windll.kernel32.CloseHandle(_mutex)
        sys.exit(0)

    _log.info("DeskNotes starting..." + (f" (server mode: {_server_url})" if _server_url else ""))
    api = DeskNotesAPI(load_or_create_encryption_key(), server_url=_server_url)
    html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "index.html")
    icon_path = generate_tray_icon()

    # Pre-load theme (lightweight, not data)
    bg_path = get_bg_color_file_path()
    if os.path.exists(bg_path):
        with open(bg_path) as f:
            _bg_color = f.read().strip()
    else:
        _bg_color = "#0f0f1a"
    _is_light_theme = _bg_color in ('#f5f5f5', 'light')

    # Center the window on screen
    from window_manager import get_screen_size
    sw, sh = get_screen_size()
    win_w, win_h = 680, 650
    win_x = (sw - win_w) // 2
    win_y = (sh - win_h) // 2

    window = webview.create_window(
        title="DeskNotes",
        url=html_path,
        js_api=api,
        width=win_w, height=win_h,
        x=win_x, y=win_y,
        resizable=True,
        frameless=True,
        easy_drag=False,
        shadow=True,
        on_top=False,
        min_size=(520, 500),
        background_color='#0f0f1a',
    )

    from backend.tray import TrayIcon
    def _tray_exit():
        api._closing_from_dialog = True
        window.destroy()
    _tray = TrayIcon(
        icon_path=icon_path,
        on_show=lambda: api.reshow_window(),
        on_exit=_tray_exit,
    )
    _tray.start()

    # Lightweight init: only theme + pin state, no data injection
    def _on_loaded(
        _light=_is_light_theme,
        _on_top=api._on_top
    ):
        """Apply theme/pin on page load; data loads via JS API calls."""
        _log.info("_on_loaded called")
        try:
            api.init_app()
            js_extra = ""
            if _light:
                js_extra += "document.body.classList.add('theme-white');document.body.style.background='#f5f5f5';"
            if _on_top:
                js_extra += "document.getElementById('pinBtn').classList.add('active');document.getElementById('pinBtn').textContent='📍';"
            js = (
                js_extra +
                "var ls=document.getElementById('loginScreen');if(ls)ls.style.display='none';"
                "var ss=document.getElementById('startupSplash');"
                "if(ss){ss.classList.add('fade-out');"
                "setTimeout(function(){if(ss.parentNode)ss.parentNode.removeChild(ss);},600);}"
            )
            window.evaluate_js(js)
            _log.info("Data injected and rendered")
        except Exception as e:
            _log.error(f"Init error: {e}")
    window.events.loaded += _on_loaded

    # Intercept window close (taskbar / Alt+F4) — restore window and cancel
    def _on_closing():
        """Intercept window close: restore if minimized, then cancel.
        User can use the ✕ button inside the app to get the close dialog."""
        if api._closing_from_dialog:
            api._closing_from_dialog = False
            return True   # Allow close
        try:
            hwnd = api._find_hwnd()
            if hwnd:
                show_window(hwnd, 9)  # SW_RESTORE = 9
        except Exception:
            pass
        return False  # Cancel close

    webview.start(debug=False)

    # Properly clean up tray icon before exit
    try:
        _tray.stop()
    except Exception:
        pass
