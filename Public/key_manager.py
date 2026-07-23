"""
DeskNotes — DPAPI-protected encryption key management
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
    _fields_ = [("cbData", ctypes.c_ulong), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def dpapi_encrypt(data: bytes) -> bytes:
    """Encrypt data using Win32 DPAPI (CryptProtectData)."""
    kernel32 = ctypes.windll.kernel32
    crypt32 = ctypes.windll.crypt32
    CRYPTPROTECT_UI_FORBIDDEN = 0x01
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
            kernel32.LocalFree(blob_out.pbData)


def dpapi_decrypt(data: bytes) -> bytes:
    """Decrypt data using Win32 DPAPI (CryptUnprotectData)."""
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
    kf = get_key_file_path()
    if os.path.exists(kf):
        with open(kf, "rb") as f:
            protected = f.read()
        try:
            return dpapi_decrypt(protected).decode("ascii")
        except Exception:
            _log.warning("DPAPI decrypt failed, regenerating key")
            os.unlink(kf)
            return load_or_create_encryption_key()
    raw = uuid.uuid4().hex + str(os.urandom(32))
    key = base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode()
    with open(kf, "wb") as f:
        f.write(dpapi_encrypt(key.encode("ascii")))
    _log.info("Encryption key created and protected with DPAPI")
    return key
