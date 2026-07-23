"""
DeskNotes — Config / paths
Uses %APPDATA%/DeskNotes for data storage (works with PyInstaller EXE and dev).
"""
import os


def get_data_dir() -> str:
    """Get the data directory: %APPDATA%/DeskNotes/data
    This is the standard Windows approach — works regardless of EXE location.
    """
    appdata = os.environ.get('APPDATA') or os.path.expanduser('~')
    base = os.path.join(appdata, "DeskNotes")
    data = os.path.join(base, "data")
    os.makedirs(data, exist_ok=True)
    return data


def get_db_path() -> str:
    return os.path.join(get_data_dir(), "desknotes.db")


def get_log_path() -> str:
    return os.path.join(get_data_dir(), "desknotes.log")


def get_key_file() -> str:
    return os.path.join(get_data_dir(), ".enc_key")


def get_bg_color_file() -> str:
    return os.path.join(get_data_dir(), ".bg_color")
