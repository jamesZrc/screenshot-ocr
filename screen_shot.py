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

# 保持 os.add_dll_directory 返回对象引用，避免被垃圾回收后 DLL 路径失效
_dll_handles = []


def _init_runtime_environment():
    # 1. 持久化缓存目录，避免 onedir exe 每次冷加载模型/缓存
    try:
        cache_root = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.dirname(sys.executable)),
            "ScreenshotOCR",
        )
        os.makedirs(cache_root, exist_ok=True)
        os.environ.setdefault(
            "PADDLE_PDX_CACHE_HOME",
            os.path.join(cache_root, "paddlex_cache"),
        )
        os.environ.setdefault(
            "PADDLE_HOME",
            os.path.join(cache_root, "paddle"),
        )
    except OSError:
        pass

    # 2. 注册 OpenVINO / ONNX Runtime DLL 搜索路径
    exe_dir = os.path.dirname(sys.executable)
    meipass = getattr(sys, "_MEIPASS", None)
    internal_dir = os.path.join(exe_dir, "_internal")

    candidates = []

    if meipass:
        candidates.extend([
            meipass,
            os.path.join(meipass, "openvino", "libs"),
            os.path.join(meipass, "onnxruntime", "capi"),
        ])

    candidates.extend([
        exe_dir,
        internal_dir,
        os.path.join(internal_dir, "openvino", "libs"),
        os.path.join(internal_dir, "onnxruntime", "capi"),
        os.path.join(exe_dir, "openvino", "libs"),
        os.path.join(exe_dir, "onnxruntime", "capi"),
    ])

    seen = set()
    for path in candidates:
        if not path or path in seen:
            continue
        seen.add(path)
        if os.path.isdir(path):
            try:
                _dll_handles.append(os.add_dll_directory(path))
            except (AttributeError, OSError):
                pass

    # 3. 调用 ONNX Runtime 官方辅助函数作为补充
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