"""
DeskNotes — Application paths, directories, and tray icon generation
DeskNotes — 应用程序路径、目录和托盘图标生成
"""
import os
import shutil
import tempfile

from backend.logger import get_logger

_log = get_logger()


# ==================== ATTACHMENT TEMP DIR（附件临时目录） ====================
TEMP_DIR = os.path.join(tempfile.gettempdir(), "DeskNotes")


def cleanup_temp_dir():
    """Delete and recreate the temp directory for attachments."""
    """删除并重建附件临时目录。"""
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    os.makedirs(TEMP_DIR, exist_ok=True)
    _log.debug(f"Temp dir cleaned: {TEMP_DIR}")


# ==================== DATA DIR (%APPDATA% 数据目录) ====================
def get_appdata_dir() -> str:
    """获取 %APPDATA%/DeskNotes/data 数据目录（无论 EXE 在何处都能正常工作）。"""
    appdata = os.environ.get('APPDATA') or os.path.expanduser('~')
    d = os.path.join(appdata, "DeskNotes", "data")
    os.makedirs(d, exist_ok=True)
    return d


def get_key_file_path() -> str:
    """获取加密密钥文件路径。"""
    return os.path.join(get_appdata_dir(), ".enc_key")


def get_bg_color_file_path() -> str:
    """获取背景颜色配置文件路径。"""
    return os.path.join(get_appdata_dir(), ".bg_color")


def get_icon_file_path() -> str:
    """获取图标文件路径：优先使用打包的 app.ico，否则使用生成的图标。"""
    # Use bundled app.ico next to the exe, fallback to generated one
    # 优先使用 EXE 同目录下的 app.ico，回退到自动生成的图标
    bundled = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    if os.path.exists(bundled):
        return bundled
    return os.path.join(get_appdata_dir(), "..", "desknotes.ico")


def get_log_file_path() -> str:
    """获取日志文件路径。"""
    return os.path.join(get_appdata_dir(), "desknotes.log")


# ==================== TRAY ICON ====================
def generate_tray_icon() -> str:
    """Create a minimal 16x16 32bpp .ico file (DeskNotes blue)."""
    path = get_icon_file_path()
    if os.path.exists(path):
        return path
    # BGRA pixel data: blue (#3B82F6 -> B=0xF6, G=0x82, R=0x3B, A=0xFF)
    px = b"\xf6\x82\x3b\xff" * (16 * 16)
    # BITMAPINFOHEADER (40 bytes)
    bih = b""
    bih += (40).to_bytes(4, "little")          # biSize
    bih += (16).to_bytes(4, "little")          # biWidth
    bih += (32).to_bytes(4, "little")          # biHeight (double for ICO)
    bih += (1).to_bytes(2, "little")           # biPlanes
    bih += (32).to_bytes(2, "little")          # biBitCount
    bih += b"\x00" * 24                        # compression, size, resolution, colors
    # XOR mask
    xor_mask = px
    # AND mask (1 = transparent, 0 = opaque) — all opaque
    and_mask = b"\x00" * (16 * 4 // 8) * 16    # 16 rows * 2 bytes = 32 bytes
    data = bih + xor_mask + and_mask
    # ICO directory entry (16 bytes)
    entry = b""
    entry += (16).to_bytes(1, "little")        # width
    entry += (16).to_bytes(1, "little")        # height
    entry += (0).to_bytes(1, "little")         # color count
    entry += b"\x00"                           # reserved
    entry += (1).to_bytes(2, "little")         # planes
    entry += (32).to_bytes(2, "little")        # bpp
    entry += len(data).to_bytes(4, "little")   # size of data
    entry += (22).to_bytes(4, "little")        # offset (6 + 16 = 22)
    # ICO header (6 bytes)
    header = b"\x00\x00" + (1).to_bytes(2, "little") + (1).to_bytes(2, "little")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(header + entry + data)
    _log.info(f"Tray icon created: {path}")
    return path
