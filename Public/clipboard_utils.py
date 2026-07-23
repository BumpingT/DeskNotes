"""
DeskNotes — Win32 clipboard helper
"""
import ctypes

from backend.logger import get_logger

_log = get_logger()


def copy_to_clipboard(text: str):
    """Copy text to the Windows clipboard as Unicode."""
    GMEM_MOVEABLE = 0x0002
    CF_UNICODETEXT = 13
    k32 = ctypes.windll.kernel32
    u32 = ctypes.windll.user32
    h_mem = None
    try:
        u32.OpenClipboard(0)
        u32.EmptyClipboard()
        wt = (text + "\0").encode("utf-16-le")
        h_mem = k32.GlobalAlloc(GMEM_MOVEABLE, len(wt))
        if not h_mem:
            raise ctypes.WinError()
        p = k32.GlobalLock(h_mem)
        if not p:
            raise ctypes.WinError()
        ctypes.memmove(p, wt, len(wt))
        k32.GlobalUnlock(h_mem)
        u32.SetClipboardData(CF_UNICODETEXT, h_mem)
    except Exception as e:
        _log.error(f"Clipboard error: {e}")
        raise
    finally:
        try:
            u32.CloseClipboard()
        except Exception:
            pass
