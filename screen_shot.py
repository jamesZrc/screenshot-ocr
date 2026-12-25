import os
import sys

# ================= 无控制台模式保护 =================
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

os.environ.setdefault("GLOG_minloglevel", "3")
os.environ.setdefault("GLOG_logtostderr", "0")
os.environ.setdefault("FLAGS_logtostderr", "0")
os.environ.setdefault("PADDLE_PDX_MODEL_SOURCE", "bos")
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

# 必须保留句柄，防止 os.add_dll_directory 注册的目录被垃圾回收后失效
_dll_handles = []


def _add_dll_dir(path: str) -> None:
    if not path or not os.path.isdir(path):
        return
    try:
        _dll_handles.append(os.add_dll_directory(path))
    except (AttributeError, OSError):
        pass


def _init_runtime_environment() -> None:
    # 1. 持久化缓存目录
    try:
        cache_root = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.dirname(sys.executable)),
            "ScreenshotOCR",
        )
        paddlex_cache = os.path.join(cache_root, "paddlex_cache")
        paddle_home = os.path.join(cache_root, "paddle")
        openvino_cache = os.path.join(cache_root, "openvino_cache")

        os.makedirs(paddlex_cache, exist_ok=True)
        os.makedirs(paddle_home, exist_ok=True)
        os.makedirs(openvino_cache, exist_ok=True)

        os.environ["PADDLE_PDX_CACHE_HOME"] = paddlex_cache
        os.environ["PADDLE_HOME"] = paddle_home
        os.environ["OPENVINO_CACHE_DIR"] = openvino_cache

        os.environ.setdefault("OMP_NUM_THREADS", "4")
        os.environ.setdefault("OPENVINO_NUM_THREADS", "4")
    except OSError:
        pass

    # 2. 源码运行：直接定位 site-packages 里的 openvino/libs 和 onnxruntime/capi
    try:
        import openvino

        _add_dll_dir(os.path.join(os.path.dirname(openvino.__file__), "libs"))
    except Exception:
        pass

    try:
        import onnxruntime

        _add_dll_dir(os.path.join(os.path.dirname(onnxruntime.__file__), "capi"))
    except Exception:
        pass

    # 3. onedir 打包运行：定位 _internal 下的 DLL 目录
    exe_dir = os.path.dirname(sys.executable)
    meipass = getattr(sys, "_MEIPASS", None)
    internal_dir = os.path.join(exe_dir, "_internal")

    candidates = [
        exe_dir,
        internal_dir,
        os.path.join(exe_dir, "openvino", "libs"),
        os.path.join(exe_dir, "onnxruntime", "capi"),
        os.path.join(internal_dir, "openvino", "libs"),
        os.path.join(internal_dir, "onnxruntime", "capi"),
        # collect_all 有时会把 libs 放到包目录旁，保险再多加一层
        os.path.join(internal_dir, "openvino"),
        os.path.join(internal_dir, "onnxruntime"),
    ]

    if meipass:
        candidates.extend([
            meipass,
            os.path.join(meipass, "openvino", "libs"),
            os.path.join(meipass, "onnxruntime", "capi"),
        ])

    for path in candidates:
        _add_dll_dir(path)

    # 4. 官方辅助函数兜底（源码运行已验证有效）
    try:
        from onnxruntime.tools.add_openvino_win_libs import add_openvino_libs_to_path

        handle = add_openvino_libs_to_path()
        if handle is not None:
            _dll_handles.append(handle)
    except (ImportError, FileNotFoundError, SystemExit, OSError):
        pass


_init_runtime_environment()

# DPI 感知必须在创建 Tk / 任何窗口之前设置
from screenshot_ocr.screen import enable_dpi_awareness

enable_dpi_awareness()

from screenshot_ocr.app import main

if __name__ == "__main__":
    main()