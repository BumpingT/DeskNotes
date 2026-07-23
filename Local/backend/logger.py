"""
DeskNotes — Simple logging module (1MB rotating, keep 3)
DeskNotes — 简单日志模块（1MB 轮转，保留最近 3 个文件）
"""
import os
import logging
from logging.handlers import RotatingFileHandler


def _log_path():
    """获取日志文件路径（位于 %APPDATA%/DeskNotes/data/）。"""
    appdata = os.environ.get('APPDATA') or os.path.expanduser('~')
    d = os.path.join(appdata, "DeskNotes", "data")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "desknotes.log")


_logger = None


def get_logger() -> logging.Logger:
    """获取 DeskNotes 日志记录器（单例模式）。最大 1MB，保留 3 份备份。"""
    global _logger
    if _logger is not None:
        return _logger
    _logger = logging.getLogger("DeskNotes")
    _logger.setLevel(logging.DEBUG)
    fh = RotatingFileHandler(_log_path(), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    fh.setFormatter(fmt)
    _logger.addHandler(fh)
    return _logger
