"""
DeskNotes — DPAPI-protected encryption key management
DeskNotes — DPAPI 保护的加密密钥管理
"""
import os
import base64
import hashlib
import uuid
import ctypes

from backend.logger import get_logger
from app_paths import get_key_file_path

_log = get_logger()


class DATA_BLOB(ctypes.Structure):
    """Win32 DATA_BLOB 结构体，用于 DPAPI 加解密。"""
    _fields_ = [("cbData", ctypes.c_ulong), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def dpapi_encrypt(data: bytes) -> bytes:
    """Encrypt data using Win32 DPAPI (CryptProtectData)."""
    """使用 Win32 DPAPI (CryptProtectData) 加密数据。"""
    kernel32 = ctypes.windll.kernel32
    crypt32 = ctypes.windll.crypt32
    CRYPTPROTECT_UI_FORBIDDEN = 0x01  # 禁止弹出 UI 提示
    blob_in = DATA_BLOB(len(data), ctypes.cast(data, ctypes.POINTER(ctypes.c_byte)))
    blob_out = DATA_BLOB()
    try:
        ret = crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None,
            CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out)
        )
        if not ret:
            raise ctypes.WinError()
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        if blob_out.pbData:
            kernel32.LocalFree(blob_out.pbData)  # 释放 DPAPI 分配的缓冲区


def dpapi_decrypt(data: bytes) -> bytes:
    """Decrypt data using Win32 DPAPI (CryptUnprotectData)."""
    """使用 Win32 DPAPI (CryptUnprotectData) 解密数据。"""
    kernel32 = ctypes.windll.kernel32
    crypt32 = ctypes.windll.crypt32
    CRYPTPROTECT_UI_FORBIDDEN = 0x01
    blob_in = DATA_BLOB(len(data), ctypes.cast(data, ctypes.POINTER(ctypes.c_byte)))
    blob_out = DATA_BLOB()
    try:
        ret = crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None,
            CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out)
        )
        if not ret:
            raise ctypes.WinError()
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        if blob_out.pbData:
            kernel32.LocalFree(blob_out.pbData)


def load_or_create_encryption_key() -> str:
    """Load the DPAPI-protected encryption key, or create a new one."""
    """加载 DPAPI 保护的加密密钥，如果不存在则创建新密钥。"""
    kf = get_key_file_path()
    if os.path.exists(kf):
        with open(kf, "rb") as f:
            protected = f.read()
        try:
            return dpapi_decrypt(protected).decode("ascii")
        except Exception:
            _log.warning("DPAPI decrypt failed, regenerating key")
            os.unlink(kf)
            return load_or_create_encryption_key()  # 递归：删除后重新创建
    raw = uuid.uuid4().hex + str(os.urandom(32))
    key = base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode()
    with open(kf, "wb") as f:
        f.write(dpapi_encrypt(key.encode("ascii")))  # DPAPI 加密后写入文件
    _log.info("Encryption key created and protected with DPAPI")
    return key
