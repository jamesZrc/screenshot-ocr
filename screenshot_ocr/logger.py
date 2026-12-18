"""文件日志。"""

from __future__ import annotations

import time

from . import paths


def log(msg: str) -> None:
    try:
        with open(paths.log_file_path(), "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass
