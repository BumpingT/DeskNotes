"""
DeskNotes — Config / paths
Uses %APPDATA%/DeskNotes for data storage (works with PyInstaller EXE and dev).
DeskNotes — 配置 / 路径模块
数据存储在 %APPDATA%/DeskNotes 目录下（兼容 PyInstaller 打包和开发模式）。
"""
import os


def get_data_dir() -> str:
    """Get the data directory: %APPDATA%/DeskNotes/data
    This is the standard Windows approach — works regardless of EXE location.
    """
    """获取数据目录：%APPDATA%/DeskNotes/data
    这是标准的 Windows 方案——无论 EXE 在何处都能正常工作。
    """
    appdata = os.environ.get('APPDATA') or os.path.expanduser('~')
    base = os.path.join(appdata, "DeskNotes")
    data = os.path.join(base, "data")
    os.makedirs(data, exist_ok=True)
    return data


def get_db_path() -> str:
    """获取数据库文件路径。"""
    return os.path.join(get_data_dir(), "desknotes.db")


def get_log_path() -> str:
    """获取日志文件路径。"""
    return os.path.join(get_data_dir(), "desknotes.log")


def get_key_file() -> str:
    """获取加密密钥文件路径。"""
    return os.path.join(get_data_dir(), ".enc_key")


def get_bg_color_file() -> str:
    """获取背景颜色配置文件路径。"""
    return os.path.join(get_data_dir(), ".bg_color")
