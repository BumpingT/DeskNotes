"""
DeskNotes — Win32 window management helpers (position, size, top-most, lock)
DeskNotes — Win32 窗口管理工具（位置、大小、置顶、锁定）
"""
import json
import ctypes
import ctypes.wintypes

from backend.logger import get_logger

_log = get_logger()


def find_hwnd():
    """Find the DeskNotes window handle by title."""
    """通过窗口标题查找 DeskNotes 窗口句柄。"""
    return ctypes.windll.user32.FindWindowW(None, "DeskNotes")


def get_screen_size():
    """Return (width, height) of the primary monitor."""
    """返回主显示器的（宽度，高度）。"""
    sw = ctypes.windll.user32.GetSystemMetrics(0)  # SM_CXSCREEN
    sh = ctypes.windll.user32.GetSystemMetrics(1)  # SM_CYSCREEN
    return sw, sh


def get_window_rect(hwnd):
    """Return (left, top, right, bottom) of a window."""
    """返回窗口的（左，上，右，下）坐标。"""
    rect = ctypes.wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def apply_on_top(hwnd, on_top: bool) -> bool:
    """Set or unset always-on-top via SetWindowPos.
    通过 SetWindowPos 设置或取消窗口置顶。"""
    try:
        if hwnd:
            ctypes.windll.user32.SetWindowPos(
                hwnd, -1 if on_top else -2,  # HWND_TOPMOST or HWND_NOTOPMOST
                0, 0, 0, 0,
                0x0002 | 0x0001  # SWP_NOMOVE | SWP_NOSIZE
            )
            return True
    except Exception as e:
        _log.error(f"SetWindowPos (on_top) failed: {e}")
    return False


def resize_window(hwnd, w: int, h: int) -> bool:
    """Resize window via SetWindowPos.
    通过 SetWindowPos 调整窗口大小。"""
    try:
        if hwnd:
            ctypes.windll.user32.SetWindowPos(
                hwnd, 0, 0, 0, w, h,
                0x0002 | 0x0004  # SWP_NOMOVE | SWP_NOZORDER
            )
            return True
    except Exception as e:
        _log.error(f"Resize failed: {e}")
    return False


def move_window(hwnd, x: int, y: int) -> bool:
    """Move window via SetWindowPos.
    通过 SetWindowPos 移动窗口。"""
    try:
        if hwnd:
            ctypes.windll.user32.SetWindowPos(
                hwnd, 0, x, y, 0, 0,
                0x0001 | 0x0004  # SWP_NOSIZE | SWP_NOZORDER
            )
            return True
    except Exception as e:
        _log.error(f"Move failed: {e}")
    return False


def center_window(hwnd) -> bool:
    """Center the window on the primary monitor.
    将窗口在主显示器上居中。"""
    try:
        if not hwnd:
            return False
        left, top, right, bottom = get_window_rect(hwnd)
        w = right - left
        h = bottom - top
        sw, sh = get_screen_size()
        x = (sw - w) // 2
        y = (sh - h) // 2
        ctypes.windll.user32.SetWindowPos(
            hwnd, 0, x, y, 0, 0,
            0x0001 | 0x0004  # SWP_NOSIZE | SWP_NOZORDER
        )
        return True
    except Exception as e:
        _log.error(f"Center failed: {e}")
    return False


def move_and_resize_window(hwnd, x: int, y: int, w: int, h: int) -> bool:
    """Move and resize window simultaneously via single SetWindowPos call.
    通过单次 SetWindowPos 调用同时移动和调整窗口大小。"""
    try:
        if hwnd:
            ctypes.windll.user32.SetWindowPos(
                hwnd, 0, x, y, w, h,
                0x0004  # SWP_NOZORDER only
            )
            return True
    except Exception as e:
        _log.error(f"Move+Resize failed: {e}")
    return False


def show_window(hwnd, cmd: int = 9):
    """Show/restore a window. SW_RESTORE = 9.
    显示/恢复窗口。SW_RESTORE = 9。"""
    try:
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, cmd)
            ctypes.windll.user32.SetForegroundWindow(hwnd)  # 置前
    except Exception:
        pass
