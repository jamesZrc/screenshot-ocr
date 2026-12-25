import os
import sys
from datetime import datetime

# ================= 无控制台模式保护 =================
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

if sys.platform == "darwin":
    try:
        import certifi

        _ca_bundle = certifi.where()
        os.environ.setdefault("SSL_CERT_FILE", _ca_bundle)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", _ca_bundle)
    except Exception:
        pass

os.environ.setdefault("GLOG_minloglevel", "3")
os.environ.setdefault("GLOG_logtostderr", "0")
os.environ.setdefault("FLAGS_logtostderr", "0")
os.environ.setdefault("PADDLE_PDX_MODEL_SOURCE", "bos")
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

# 不再强制 OMP_NUM_THREADS=1：强制单线程会显著拖慢 Paddle 引擎的回退路径。
# 如确实需要限制 Paddle 线程，可在启动前自行设置 OMP_NUM_THREADS。

_dll_handles = []
_added_dll_dirs = set()


def _diag(msg: str) -> None:
    try:
        print(msg)
    except Exception:
        pass
    try:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        log_dir = os.path.join(base, "ScreenshotOCR")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, "openvino_diag.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat(timespec='seconds')}] {msg}\n")
    except Exception:
        pass


def _add_dll_dir(path: str) -> None:
    if os.name != "nt" or not path or not os.path.isdir(path):
        return
    try:
        norm = os.path.normcase(os.path.abspath(path))
        if norm in _added_dll_dirs:
            return
        _added_dll_dirs.add(norm)
        _dll_handles.append(os.add_dll_directory(path))
        _diag(f"[DLL] added: {path}")
    except (AttributeError, OSError) as exc:
        _diag(f"[DLL] add failed: {path} -> {exc!r}")


def _runtime_dll_dirs() -> list[str]:
    dirs: list[str] = []

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        internal = os.path.join(exe_dir, "_internal")
        dirs.extend([
            exe_dir,
            internal,
            os.path.join(internal, "openvino"),
            os.path.join(internal, "openvino", "libs"),
            os.path.join(internal, "onnxruntime"),
            os.path.join(internal, "onnxruntime", "capi"),
            os.path.join(exe_dir, "openvino"),
            os.path.join(exe_dir, "openvino", "libs"),
            os.path.join(exe_dir, "onnxruntime"),
            os.path.join(exe_dir, "onnxruntime", "capi"),
        ])

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        dirs.extend([
            meipass,
            os.path.join(meipass, "openvino"),
            os.path.join(meipass, "openvino", "libs"),
            os.path.join(meipass, "onnxruntime"),
            os.path.join(meipass, "onnxruntime", "capi"),
        ])

    search_paths = list(sys.path)
    try:
        import site
        search_paths.extend(site.getsitepackages())
    except Exception:
        pass

    for p in search_paths:
        if not p or not os.path.isdir(p):
            continue
        ov_libs = os.path.join(p, "openvino", "libs")
        if os.path.isdir(ov_libs):
            dirs.append(ov_libs)
        ort_capi = os.path.join(p, "onnxruntime", "capi")
        if os.path.isdir(ort_capi):
            dirs.append(ort_capi)

    return dirs


def _init_runtime_environment() -> None:
    try:
        cache_root = os.path.join(
            os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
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
        os.environ["OV_CACHE_DIR"] = openvino_cache

        _diag(f"[INIT] PADDLE_PDX_CACHE_HOME={paddlex_cache}")
        _diag(f"[INIT] OPENVINO_CACHE_DIR={openvino_cache}")
    except OSError as exc:
        _diag(f"[INIT] cache dir setup failed: {exc!r}")

    if os.name != "nt":
        return

    dll_dirs = _runtime_dll_dirs()
    openvino_libs = None
    for p in dll_dirs:
        if (
            os.path.isdir(p)
            and p.replace("\\", "/").lower().endswith("/openvino/libs")
        ):
            openvino_libs = p
            break

    if openvino_libs:
        os.environ["OPENVINO_LIB_PATHS"] = openvino_libs
        _diag(f"[INIT] OPENVINO_LIB_PATHS={openvino_libs}")
    else:
        _diag("[INIT] 未找到 openvino/libs")

    for p in dll_dirs:
        _add_dll_dir(p)

    try:
        from onnxruntime.tools.add_openvino_win_libs import add_openvino_libs_to_path

        handle = add_openvino_libs_to_path()
        if handle is not None:
            _dll_handles.append(handle)
        _diag("[INIT] add_openvino_libs_to_path called")
    except Exception as exc:
        _diag(f"[INIT] add_openvino_libs_to_path failed: {exc!r}")


def _build_openvino_options() -> dict:
    cache_dir = os.environ.get("OPENVINO_CACHE_DIR")
    device_type = os.environ.get("OCR_OV_DEVICE", "CPU")

    opts: dict = {"device_type": device_type}

    # 仅在显式配置时限制 OpenVINO 线程数；默认交回 OpenVINO 自己选择，
    # 避免在核数较多的机器上被固定为 4 线程。
    threads_env = os.environ.get("OCR_OV_THREADS", "").strip()
    if threads_env:
        try:
            num_threads = int(threads_env)
            if num_threads > 0:
                opts["num_of_threads"] = num_threads
        except ValueError:
            pass

    if cache_dir:
        opts["cache_dir"] = cache_dir
    return opts


def _augment_openvino_providers(providers, provider_options):
    """
    关键修复：
    PaddleX 会显式传 providers=['CPUExecutionProvider']，
    这里在选择了 onnxruntime-openvino 时，强制改成 OpenVINO + CPU fallback。
    """
    force_ov = os.environ.get("SCREENSHOT_OCR_ACTIVE_RUNTIME") == "onnxruntime-openvino"
    ov_opts = _build_openvino_options()

    # 统一归一化为 [[name, opts], ...]
    normalized: list[list] = []

    if providers is None:
        providers = ["CPUExecutionProvider"]

    if isinstance(providers, (list, tuple)):
        opts_list = list(provider_options) if provider_options is not None else []
        for i, item in enumerate(providers):
            opts: dict = {}
            if i < len(opts_list) and isinstance(opts_list[i], dict):
                opts.update(opts_list[i])

            if isinstance(item, str):
                normalized.append([item, opts])
            elif isinstance(item, (list, tuple)) and len(item) >= 1:
                name = item[0]
                if len(item) > 1 and isinstance(item[1], dict):
                    opts.update(item[1])
                normalized.append([name, opts])
    elif isinstance(providers, str):
        normalized = [[providers, {}]]

    if not normalized:
        normalized = [["CPUExecutionProvider", {}]]

    has_ov = any(name == "OpenVINOExecutionProvider" for name, _ in normalized)

    if force_ov:
        if not has_ov:
            # 移除已有的 CPU 项，把 OpenVINO 放最前，CPU 作为 fallback
            normalized = [
                [name, opts]
                for name, opts in normalized
                if name not in ("OpenVINOExecutionProvider", "CPUExecutionProvider")
            ]
            normalized.insert(0, ["OpenVINOExecutionProvider", dict(ov_opts)])
            normalized.append(["CPUExecutionProvider", {}])
        else:
            for entry in normalized:
                if entry[0] == "OpenVINOExecutionProvider":
                    for k, v in ov_opts.items():
                        entry[1].setdefault(k, v)
            if not any(name == "CPUExecutionProvider" for name, _ in normalized):
                normalized.append(["CPUExecutionProvider", {}])

    new_providers = [name for name, _ in normalized]
    new_options = [opts for _, opts in normalized]
    return new_providers, new_options


def _install_ort_diagnostics() -> None:
    try:
        import onnxruntime as ort
    except Exception as exc:
        _diag(f"[ORT-DIAG] import onnxruntime failed: {exc!r}")
        return

    _diag(f"[ORT-DIAG] onnxruntime version={getattr(ort, '__version__', 'unknown')}")
    _diag(f"[ORT-DIAG] available providers={ort.get_available_providers()}")

    try:
        try:
            severity = int(os.environ.get("SCREENSHOT_OCR_ORT_LOG_SEVERITY", "3"))
        except ValueError:
            severity = 3
        ort.set_default_logger_severity(max(0, min(4, severity)))
    except Exception:
        pass

    if getattr(ort.InferenceSession, "_screenshot_ocr_patched", False):
        return

    orig_init = ort.InferenceSession.__init__

    def patched_init(
        self,
        path_or_bytes,
        sess_options=None,
        providers=None,
        provider_options=None,
        **kwargs,
    ):
        new_providers, new_options = _augment_openvino_providers(
            providers, provider_options
        )
        _diag(
            f"[ORT-DIAG] create session model={path_or_bytes!r} "
            f"orig_providers={providers!r} "
            f"new_providers={new_providers!r} "
            f"provider_options={new_options!r}"
        )
        orig_init(
            self,
            path_or_bytes,
            sess_options=sess_options,
            providers=new_providers,
            provider_options=new_options,
            **kwargs,
        )
        try:
            actual = self.get_providers()
        except Exception as exc:
            actual = f"<failed: {exc!r}>"
        _diag(f"[ORT-DIAG] actual providers={actual!r}")

    patched_init._screenshot_ocr_patched = True
    ort.InferenceSession.__init__ = patched_init
    ort.InferenceSession._screenshot_ocr_patched = True
    _diag("[ORT-DIAG] InferenceSession diagnostics installed")


_init_runtime_environment()
_install_ort_diagnostics()

# DPI 感知必须在创建 Tk / 任何窗口之前设置
from screenshot_ocr.screen import enable_dpi_awareness

enable_dpi_awareness()

from screenshot_ocr.app import main

if __name__ == "__main__":
    main()