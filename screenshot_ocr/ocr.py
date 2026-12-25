"""OCR 模型加载、运行方式选择与图片识别。"""

from __future__ import annotations

import os
import platform
import sys
import threading
from dataclasses import dataclass
from typing import Callable

import numpy as np

from . import paths
from .config import VALID_RUNTIMES, VALID_TIERS
from .logger import log

StatusCallback = Callable[[str], None] | None

try:
    from paddleocr import PaddleOCR
except Exception as _exc:  # ImportError 或 Paddle 运行库加载失败
    PaddleOCR = None
    _PADDLE_IMPORT_ERROR: Exception | None = _exc
else:
    _PADDLE_IMPORT_ERROR = None

_MODEL_PREFIX = "PP-OCRv6"
_ONNX_RUNTIMES = frozenset({"onnxruntime-openvino", "onnxruntime", "onnxruntime-cpu"})
_AUTO_ORDER = ("onnxruntime-openvino", "onnxruntime", "onnxruntime-cpu", "paddle")


@dataclass(frozen=True)
class LoadResult:
    tier: str
    requested_runtime: str
    effective_runtime: str
    fallback: bool


def model_names_by_tier(tier: str) -> tuple[str, str]:
    if tier not in VALID_TIERS:
        tier = "small"
    return f"{_MODEL_PREFIX}_{tier}_det", f"{_MODEL_PREFIX}_{tier}_rec"


def _has_paddle_model(path) -> bool:
    has_graph = (path / "inference.json").exists() or (path / "inference.pdmodel").exists()
    return has_graph and (path / "inference.pdiparams").exists()


def _has_onnx_model(path) -> bool:
    return (path / "inference.onnx").exists()


def resolve_model_dirs(tier: str, runtime: str):
    """按运行方式返回本地模型目录；找不到就返回 (None, None) 交给 PaddleX 缓存解析。"""
    det_name, rec_name = model_names_by_tier(tier)
    use_onnx = runtime in _ONNX_RUNTIMES

    for root in paths.model_root_candidates():
        if use_onnx:
            candidates = (
                (root / f"{det_name}_onnx", root / f"{rec_name}_onnx"),
                (root / det_name, root / rec_name),
            )
            checker = _has_onnx_model
        else:
            candidates = ((root / det_name, root / rec_name),)
            checker = _has_paddle_model

        for det_dir, rec_dir in candidates:
            if checker(det_dir) and checker(rec_dir):
                log(f"使用本地模型目录: {root} / {det_name}, {rec_name}")
                return str(det_dir), str(rec_dir)

    log("未发现与当前运行方式匹配的本地模型，使用 PaddleX 缓存/官方模型。")
    return None, None


def available_onnx_providers() -> list[str]:
    try:
        import onnxruntime as ort
    except Exception:
        return []
    try:
        return list(ort.get_available_providers())
    except Exception:
        return []


def _paddle_available() -> bool:
    return PaddleOCR is not None


def _paddle_platform_reason() -> str:
    """返回当前平台不能使用 Paddle 运行时的原因。"""
    if sys.platform == "darwin" and platform.machine().lower() in {"x86_64", "i386"}:
        # PaddlePaddle 3.2.2 没有 macOS Intel wheel；可安装的 3.0.0 加载
        # PP-OCRv6 模型会报 PIR 属性类型错误。ONNX Runtime 路径已验证可用。
        return "macOS Intel 上 PaddlePaddle 3.0 与 PP-OCRv6 不兼容，请使用 onnxruntime"
    return ""


def _openvino_runtime_available() -> bool:
    """检查并导入 OpenVINO Runtime。

    Windows 上 onnxruntime-openvino 只提供 ONNX Runtime provider DLL，
    还需要单独的 openvino 包提供 openvino.dll。导入 openvino 也会让
    OpenVINO 运行时目录进入 DLL 搜索路径；不导入时 provider 会静默
    回退到 CPUExecutionProvider。
    """
    try:
        import openvino  # noqa: F401
    except Exception:
        return False
    return True


def _openvino_cache_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    cache_dir = os.path.join(base, "ScreenshotOCR", "openvino_cache")
    try:
        os.makedirs(cache_dir, exist_ok=True)
    except OSError:
        pass
    return cache_dir


def _log_runtime_diagnostics(providers: list[str], engine_config: dict | None) -> None:
    try:
        import onnxruntime as ort
        ort_version = getattr(ort, "__version__", "unknown")
    except Exception:
        ort_version = "N/A"

    try:
        import openvino
        ov_version = getattr(openvino, "__version__", "unknown")
    except Exception:
        ov_version = "N/A"

    log(f"ONNX Runtime 版本: {ort_version}, OpenVINO 版本: {ov_version}")
    log(f"可用 providers: {providers}")
    log(f"PADDLE_PDX_CACHE_HOME={os.environ.get('PADDLE_PDX_CACHE_HOME')}")
    log(
        "OMP_NUM_THREADS="
        f"{os.environ.get('OMP_NUM_THREADS')!r}, "
        f"OCR_OV_THREADS={os.environ.get('OCR_OV_THREADS')!r}"
    )
    log(f"engine_config={engine_config}")

    try:
        import openvino
        core = openvino.Core()
        log(f"OpenVINO 可用设备: {core.available_devices}")
    except Exception as exc:
        log(f"OpenVINO 设备检测失败: {exc}")


def _runtime_availability(runtime: str, providers: list[str], paddle_ok: bool) -> tuple[bool, str]:
    if runtime == "auto":
        if providers or (paddle_ok and not _paddle_platform_reason()):
            return True, ""
        return False, "没有可用的 OCR 引擎"

    if runtime == "onnxruntime-openvino":
        if "OpenVINOExecutionProvider" not in providers:
            if not providers:
                return False, "未安装 onnxruntime"
            return False, "缺少 OpenVINOExecutionProvider"
        if not _openvino_runtime_available():
            return False, "缺少 openvino 运行时"
        return True, ""

    if runtime == "onnxruntime":
        if providers:
            return True, ""
        return False, "未安装 onnxruntime"

    if runtime == "onnxruntime-cpu":
        if "CPUExecutionProvider" in providers:
            return True, ""
        if not providers:
            return False, "未安装 onnxruntime"
        return False, "缺少 CPUExecutionProvider"

    if runtime == "paddle":
        platform_reason = _paddle_platform_reason()
        if platform_reason:
            return False, platform_reason
        if paddle_ok:
            return True, ""
        return False, "PaddleOCR 不可用"

    return False, "未知运行方式"


def runtime_options() -> list[dict]:
    """返回模型运行方式的列表与可用性，供托盘菜单显示。"""
    providers = available_onnx_providers()
    paddle_ok = _paddle_available()
    options = []
    for runtime in VALID_RUNTIMES:
        available, reason = _runtime_availability(runtime, providers, paddle_ok)
        options.append({"id": runtime, "available": available, "reason": reason})
    return options


def _engine_config_for(runtime: str) -> dict | None:
    if runtime == "onnxruntime-openvino":
        device_type = os.getenv("OCR_OV_DEVICE", "AUTO")
        cache_dir = _openvino_cache_dir()
        openvino_options: dict = {
            "device_type": device_type,
            "cache_dir": cache_dir,
        }

        threads = os.getenv("OCR_OV_THREADS", "").strip()
        if threads:
            try:
                thread_count = int(threads)
                if thread_count > 0:
                    openvino_options["num_of_threads"] = thread_count
            except ValueError:
                pass

        return {
            "providers": ["OpenVINOExecutionProvider", "CPUExecutionProvider"],
            "provider_options": [openvino_options, {}],
        }

    if runtime == "onnxruntime-cpu":
        return {
            "providers": ["CPUExecutionProvider"],
            "provider_options": [{}],
        }

    return None


def _report(status_cb: StatusCallback, msg: str) -> None:
    log(msg)
    if status_cb:
        try:
            status_cb(msg)
        except Exception:
            pass


def _create_ocr_instance(tier: str, runtime: str, status_cb: StatusCallback = None):
    if runtime not in _ONNX_RUNTIMES and runtime != "paddle":
        raise ValueError(f"未知 OCR 运行方式: {runtime}")

    if runtime == "paddle" and PaddleOCR is None:
        detail = f"（{_PADDLE_IMPORT_ERROR}）" if _PADDLE_IMPORT_ERROR else ""
        raise RuntimeError(
            "PaddleOCR 不可用，请先执行: pip install paddlepaddle paddleocr" + detail
        )

    if runtime == "onnxruntime-openvino" and not _openvino_runtime_available():
        raise RuntimeError(
            "缺少 OpenVINO 运行时，请先安装 openvino（Windows 需与 onnxruntime-openvino 配合）。"
        )

    # 关键：只加这一行，让 screen_shot.py 的补丁知道当前选中的运行方式
    os.environ["SCREENSHOT_OCR_ACTIVE_RUNTIME"] = runtime

    det_name, rec_name = model_names_by_tier(tier)
    det_dir, rec_dir = resolve_model_dirs(tier, runtime)

    _report(status_cb, f"正在加载 OCR 模型（{tier} / {runtime}）...")

    kwargs = dict(
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        text_detection_model_name=det_name,
        text_recognition_model_name=rec_name,
    )
    if det_dir and rec_dir:
        kwargs["text_detection_model_dir"] = det_dir
        kwargs["text_recognition_model_dir"] = rec_dir

    engine_config = None
    if runtime in _ONNX_RUNTIMES:
        kwargs["engine"] = "onnxruntime"
        engine_config = _engine_config_for(runtime)
        if engine_config is not None:
            kwargs["engine_config"] = engine_config

    providers = available_onnx_providers()
    _log_runtime_diagnostics(providers, engine_config)
    if not det_dir or not rec_dir:
        log("当前将使用 PaddleX 缓存/官方模型加载，请确认 exe 与源码环境模型路径一致。")

    instance = PaddleOCR(**kwargs)
    _report(status_cb, f"OCR 模型加载完成（{tier} / {runtime}）。")
    return instance


def _candidate_runtimes(requested: str) -> list[str]:
    if requested == "auto":
        if os.getenv("OCR_USE_ONNX_OPENVINO", "1") == "0":
            return ["paddle"]
        return list(_AUTO_ORDER)
    if requested in _ONNX_RUNTIMES:
        return [requested, "paddle"]
    if requested == "paddle":
        return ["paddle"]
    return list(_AUTO_ORDER)


def _load_engine(tier: str, runtime: str, status_cb: StatusCallback = None):
    tier = tier if tier in VALID_TIERS else "small"
    requested = runtime if runtime in VALID_RUNTIMES else "auto"

    providers = available_onnx_providers()
    paddle_ok = _paddle_available()
    errors: list[str] = []

    for candidate in _candidate_runtimes(requested):
        available, reason = _runtime_availability(candidate, providers, paddle_ok)
        if not available:
            msg = f"运行方式 {candidate} 不可用（{reason}），跳过。"
            _report(status_cb, msg)
            errors.append(msg)
            continue

        try:
            instance = _create_ocr_instance(tier, candidate, status_cb=status_cb)
        except Exception as e:
            msg = f"运行方式 {candidate} 加载失败: {e}"
            _report(status_cb, msg)
            errors.append(msg)
            continue

        effective = candidate
        fallback = requested not in ("auto", "paddle") and effective != requested
        result = LoadResult(
            tier=tier,
            requested_runtime=requested,
            effective_runtime=effective,
            fallback=fallback,
        )
        if fallback:
            msg = f"所选运行方式 {requested} 不可用，已回退到 {effective}。"
            _report(status_cb, msg)
        return instance, result

    if PaddleOCR is None and _PADDLE_IMPORT_ERROR is not None:
        errors.append(f"PaddleOCR 导入错误: {_PADDLE_IMPORT_ERROR}")

    raise RuntimeError(
        "没有可用的 OCR 运行方式：\n" + "\n".join(errors or ["未知错误"])
    )


class OcrService:
    """持有当前 OCR 实例；模型切换成功后才替换旧实例。"""

    def __init__(self):
        self._instance = None
        self._result: LoadResult | None = None
        self._lock = threading.Lock()
        self._load_lock = threading.Lock()

    def load(self, tier: str, runtime: str, status_cb: StatusCallback = None) -> LoadResult:
        tier = tier if tier in VALID_TIERS else "small"
        runtime = runtime if runtime in VALID_RUNTIMES else "auto"
        with self._load_lock:
            instance, result = _load_engine(tier, runtime, status_cb=status_cb)
            with self._lock:
                self._instance = instance
                self._result = result
            return result

    def recognize(self, image) -> list[str]:
        with self._lock:
            instance = self._instance
        if instance is None:
            raise RuntimeError("OCR 模型尚未加载")

        img_arr = np.asarray(image.convert("RGB"))
        result = instance.predict(img_arr)

        content: list[str] = []
        for res in result:
            texts = res.get("rec_texts") if isinstance(res, dict) else getattr(res, "rec_texts", None)
            if texts:
                content.extend(texts)
        return content

    def status(self) -> LoadResult | None:
        with self._lock:
            return self._result