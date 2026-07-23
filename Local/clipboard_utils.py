"""
DeskNotes — Win32 clipboard helper
DeskNotes — Win32 剪贴板工具
"""
import ctypes

from backend.logger import get_logger

_log = get_logger()


def copy_to_clipboard(text: str):
    """Copy text to the Windows clipboard as Unicode."""
    """将文本以 Unicode 格式复制到 Windows 剪贴板。"""
    GMEM_MOVEABLE = 0x0002
    CF_UNICODETEXT = 13  # 剪贴板 Unicode 文本格式标识
    k32 = ctypes.windll.kernel32
    u32 = ctypes.windll.user32
    h_mem = None
    try:
        u32.OpenClipboard(0)      # 打开剪贴板
        u32.EmptyClipboard()       # 清空剪贴板
        wt = (text + "\0").encode("utf-16-le")  # 编码为 UTF-16 LE 以匹配 Windows Unicode 格式
        h_mem = k32.GlobalAlloc(GMEM_MOVEABLE, len(wt))  # 分配全局内存
        if not h_mem:
            raise ctypes.WinError()
        p = k32.GlobalLock(h_mem)  # 锁定内存获取指针
        if not p:
            raise ctypes.WinError()
        ctypes.memmove(p, wt, len(wt))  # 复制文本到内存
        k32.GlobalUnlock(h_mem)    # 解锁内存
        u32.SetClipboardData(CF_UNICODETEXT, h_mem)  # 设置剪贴板数据
    except Exception as e:
        _log.error(f"Clipboard error: {e}")
        raise
    finally:
        try:
            u32.CloseClipboard()   # 关闭剪贴板
        except Exception:
            pass
