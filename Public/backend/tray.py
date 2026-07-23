"""
DeskNotes — System tray icon using Win32 API directly.
Requires no external dependencies beyond ctypes (stdlib).
"""
import ctypes
import ctypes.wintypes
import threading
import os

_log = None  # set by caller


def _get_logger():
    global _log
    if _log is None:
        from backend.logger import get_logger
        _log = get_logger()
    return _log


# ─── Win32 constants ───
NIM_ADD = 0
NIM_MODIFY = 1
NIM_DELETE = 2
NIM_SETVERSION = 4

NIF_MESSAGE = 1
NIF_ICON = 2
NIF_TIP = 4
NIF_INFO = 16
NIF_SHOWTIP = 128

WM_DESTROY = 2
WM_COMMAND = 273
WM_USER = 1024

NIN_BALLOONSHOW = WM_USER + 2
NIN_BALLOONHIDE = WM_USER + 3
NIN_BALLOONTIMEOUT = WM_USER + 4
NIN_BALLOONUSERCLICK = WM_USER + 5

# Icon callback messages
WM_TRAYICON = WM_USER + 1
WM_TRAY_QUIT = WM_USER + 2

# TaskbarCreated — registered at runtime
WM_TASKBARCREATED = None

ID_TRAY_SHOW = 1001
ID_TRAY_EXIT = 1002

# ─── Structures ───
class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("hWnd", ctypes.wintypes.HWND),
        ("uID", ctypes.c_uint),
        ("uFlags", ctypes.c_uint),
        ("uCallbackMessage", ctypes.c_uint),
        ("hIcon", ctypes.wintypes.HICON),
        ("szTip", ctypes.c_wchar * 128),
        ("dwState", ctypes.c_ulong),
        ("dwStateMask", ctypes.c_ulong),
        ("szInfo", ctypes.c_wchar * 256),
        ("uVersion", ctypes.c_uint),
        ("szInfoTitle", ctypes.c_wchar * 64),
        ("dwInfoFlags", ctypes.c_ulong),
        ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", ctypes.wintypes.HICON),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.wintypes.HWND),
        ("message", ctypes.c_uint),
        ("wParam", ctypes.wintypes.WPARAM),
        ("lParam", ctypes.wintypes.LPARAM),
        ("time", ctypes.c_ulong),
        ("pt", POINT),
    ]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("style", ctypes.c_uint),
        ("lpfnWndProc", ctypes.c_void_p),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", ctypes.wintypes.HINSTANCE),
        ("hIcon", ctypes.wintypes.HICON),
        ("hCursor", ctypes.c_void_p),
        ("hbrBackground", ctypes.wintypes.HBRUSH),
        ("lpszMenuName", ctypes.c_wchar_p),
        ("lpszClassName", ctypes.c_wchar_p),
        ("hIconSm", ctypes.wintypes.HICON),
    ]


class MENUITEMINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("fMask", ctypes.c_uint),
        ("fType", ctypes.c_uint),
        ("fState", ctypes.c_uint),
        ("wID", ctypes.c_uint),
        ("hSubMenu", ctypes.c_void_p),
        ("hbmpChecked", ctypes.c_void_p),
        ("hbmpUnchecked", ctypes.c_void_p),
        ("dwItemData", ctypes.c_ulong),
        ("dwTypeData", ctypes.c_wchar_p),
        ("cch", ctypes.c_uint),
        ("hbmpItem", ctypes.c_void_p),
    ]


# ─── DLLs ───
shell32 = ctypes.windll.shell32
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def _make_tray_notify(hwnd, icon_handle, tip="DeskNotes"):
    """Build a NOTIFYICONDATAW struct."""
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = hwnd
    nid.uID = 1
    nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP
    nid.uCallbackMessage = WM_TRAYICON
    nid.hIcon = icon_handle
    nid.szTip = tip[:127]
    return nid


# ─── Window procedure callback ───
WNDPROC_TYPE = ctypes.WINFUNCTYPE(
    ctypes.c_long,
    ctypes.wintypes.HWND,
    ctypes.c_uint,
    ctypes.wintypes.WPARAM,
    ctypes.wintypes.LPARAM,
)


class TrayIcon:
    """System tray icon with Show/Exit context menu, pure ctypes."""

    def __init__(self, icon_path: str, on_show=None, on_exit=None):
        self._icon_path = icon_path
        self._on_show = on_show
        self._on_exit = on_exit
        self._hwnd = None
        self._thread = None
        self._running = False
        self._icon_handle = None
        self._wndproc = None  # keep reference to prevent GC

    def _load_icon(self):
        """Load .ico file as a Windows icon handle."""
        # LoadIconW with a file path - use LoadImageW instead
        handle = user32.LoadImageW(
            0, self._icon_path, 1, 16, 16, 0x00000010  # IMAGE_ICON=1, LR_LOADFROMFILE=0x10
        )
        if not handle:
            _log = _get_logger()
            _log.warning(f"Failed to load tray icon from {self._icon_path}")
            # Fallback: try a system icon
            handle = user32.LoadIconW(0, 32512)  # IDI_APPLICATION
        return handle

    def _create_menu(self):
        """Create a popup menu with Show and Exit items. Returns menu handle."""
        hmenu = user32.CreatePopupMenu()
        if not hmenu:
            return None

        user32.InsertMenuW(hmenu, 0, 0x00000400 | 0x00000000, ID_TRAY_SHOW, "显示")  # MF_BYPOSITION
        user32.InsertMenuW(hmenu, 1, 0x00000400 | 0x00000000, ID_TRAY_EXIT, "退出")
        return hmenu

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        # TaskbarCreated → re-add tray icon after explorer restart
        if WM_TASKBARCREATED is not None and msg == WM_TASKBARCREATED:
            nid = _make_tray_notify(self._hwnd, self._icon_handle)
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
            _get_logger().info("Tray icon re-created after TaskbarCreated")
            return 0
        if msg == WM_TRAYICON:
            if lparam == 0x0203:  # WM_LBUTTONDBLCLK
                if self._on_show:
                    self._on_show()
            elif lparam == 0x0205:  # WM_RBUTTONUP (right click)
                pt = POINT()
                user32.GetCursorPos(ctypes.byref(pt))
                hmenu = self._create_menu()
                if hmenu:
                    user32.SetForegroundWindow(hwnd)
                    user32.TrackPopupMenu(hmenu, 0x00000000, pt.x, pt.y, 0, hwnd, 0)
                    user32.PostMessageW(hwnd, WM_USER + 99, 0, 0)
            return 0
        elif msg == WM_COMMAND:
            cmd_id = wparam & 0xFFFF
            if cmd_id == ID_TRAY_SHOW:
                if self._on_show:
                    self._on_show()
            elif cmd_id == ID_TRAY_EXIT:
                if self._on_exit:
                    self._on_exit()
            return 0
        elif msg == WM_USER + 99:
            # Menu closed - cleanup
            user32.ExitMenu()
            return 0
        elif msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _run(self):
        """Message loop thread."""
        _log = _get_logger()
        hinst = kernel32.GetModuleHandleW(None)
        class_name = "DeskNotesTrayClass"

        wndproc_cb = WNDPROC_TYPE(self._wnd_proc)
        self._wndproc = wndproc_cb  # keep ref!

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = ctypes.cast(wndproc_cb, ctypes.c_void_p)
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        wc.hbrBackground = 5  # COLOR_WINDOW + 1

        if not user32.RegisterClassExW(ctypes.byref(wc)):
            _log.error("Tray: RegisterClassExW failed")
            return

        self._hwnd = user32.CreateWindowExW(
            0, class_name, "DeskNotesTray", 0,
            0, 0, 0, 0, 0, 0, hinst, 0
        )
        if not self._hwnd:
            _log.error("Tray: CreateWindowExW failed")
            return

        self._icon_handle = self._load_icon()
        nid = _make_tray_notify(self._hwnd, self._icon_handle)

        # Register for TaskbarCreated (explorer restart notification)
        global WM_TASKBARCREATED
        if WM_TASKBARCREATED is None:
            WM_TASKBARCREATED = user32.RegisterWindowMessageW("TaskbarCreated")

        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            _log.warning("Tray: Shell_NotifyIconW NIM_ADD failed")
            return

        _log.info("Tray icon created")
        self._running = True

        # Message loop
        msg = MSG()
        while self._running:
            ret = user32.GetMessageW(ctypes.byref(msg), 0, 0, 0)
            if ret <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        # Cleanup: remove tray icon
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        if self._icon_handle:
            user32.DestroyIcon(self._icon_handle)
        if self._hwnd:
            user32.DestroyWindow(self._hwnd)
        _log.info("Tray icon removed")

    def start(self):
        """Start the tray icon in a daemon thread."""
        if self._running:
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        """Signal the message loop to quit."""
        self._running = False
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)
