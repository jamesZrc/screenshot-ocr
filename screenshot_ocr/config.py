"""快捷键配置读写。"""

from __future__ import annotations

import json

from . import paths
from .hotkeys import is_valid_hotkey
from .logger import log

DEFAULT_CONFIG = {
    "capture": "<alt>+s",
    "quit": "<alt>+q",
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    path = paths.config_file_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for k in ("capture", "quit"):
                    v = data.get(k)
                    if isinstance(v, str) and v.strip() and is_valid_hotkey(v):
                        cfg[k] = v
    except Exception as e:
        log(f"读取快捷键配置失败: {e}")

    if cfg["capture"] == cfg["quit"]:
        cfg = dict(DEFAULT_CONFIG)
    return cfg


def save_config(cfg: dict):
    path = paths.config_file_path()
    try:
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"快捷键配置已保存: {cfg}")
    except Exception as e:
        log(f"保存快捷键配置失败: {e}")
