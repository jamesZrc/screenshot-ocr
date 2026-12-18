"""运行期路径解析：配置、日志、PID、模型和托盘图标。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "ScreenshotOCR"


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """返回程序根目录。

    源码运行时为仓库根目录（screen_shot.py 所在目录）；
    PyInstaller 运行时为 _MEIPASS 或 exe 所在目录。
    """
    if _is_frozen():
        if hasattr(sys, "_MEIPASS"):
            return Path(sys._MEIPASS)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def app_data_dir() -> Path:
    base = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    return Path(base) / APP_NAME


def ensure_app_data_dir() -> Path:
    path = app_data_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_file_path() -> Path:
    return ensure_app_data_dir() / "config.json"


def pid_file_path() -> Path:
    return ensure_app_data_dir() / "instance.pid"


def log_file_path() -> Path:
    return ensure_app_data_dir() / "app.log"


def model_root_candidates() -> list[Path]:
    """按优先级返回存放 official_models 的目录。"""
    if _is_frozen():
        candidates: list[Path] = []
        if hasattr(sys, "_MEIPASS"):
            candidates.append(Path(sys._MEIPASS) / "official_models")
        candidates.append(Path(sys.executable).resolve().parent / "official_models")
        return candidates
    return [app_root() / "official_models"]


def tray_icon_candidates() -> list[Path]:
    """按优先级返回 icon.ico 的候选路径。"""
    candidates: list[Path] = []
    if _is_frozen():
        if hasattr(sys, "_MEIPASS"):
            candidates.append(Path(sys._MEIPASS) / "icon.ico")
        candidates.append(Path(sys.executable).resolve().parent / "icon.ico")
        return candidates
    return [app_root() / "icon.ico"]
