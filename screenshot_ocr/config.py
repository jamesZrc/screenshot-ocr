"""快捷键、模型精度与模型运行方式配置读写。"""

from __future__ import annotations

import json

from . import paths
from .hotkeys import is_safe_hotkey
from .logger import log

VALID_TIERS = ("medium", "small", "tiny")
VALID_RUNTIMES = (
    "auto",
    "onnxruntime-openvino",
    "onnxruntime",
    "onnxruntime-cpu",
    "paddle",
)

DEFAULT_CONFIG = {
    "capture": "<alt>+s",
    "model_tier": "small",
    "model_runtime": "auto",
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    path = paths.config_file_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                capture = data.get("capture")
                if isinstance(capture, str) and capture.strip() and is_safe_hotkey(capture):
                    cfg["capture"] = capture

                tier = data.get("model_tier")
                if isinstance(tier, str) and tier.lower() in VALID_TIERS:
                    cfg["model_tier"] = tier.lower()

                runtime = data.get("model_runtime")
                if isinstance(runtime, str) and runtime.lower() in VALID_RUNTIMES:
                    cfg["model_runtime"] = runtime.lower()
    except Exception as e:
        log(f"读取配置失败: {e}")

    return cfg


def save_config(cfg: dict):
    path = paths.config_file_path()
    try:
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"配置已保存: {cfg}")
    except Exception as e:
        log(f"保存配置失败: {e}")
