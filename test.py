import os
import sys
import onnxruntime as ort

# 必须在导入 openvino 之前设置 OPENVINO_LIB_PATHS
if getattr(sys, 'frozen', False):
    # 在 PyInstaller onedir 模式下，sys._MEIPASS 通常指向 _internal 目录
    base_dir = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    openvino_libs = os.path.join(base_dir, 'openvino', 'libs')
    if os.path.isdir(openvino_libs):
        os.environ['OPENVINO_LIB_PATHS'] = openvino_libs
        print(f"已设置 OPENVINO_LIB_PATHS = {openvino_libs}")
    else:
        print(f"警告: 未找到 OpenVINO libs 目录: {openvino_libs}")

# 之后再进行你的 DLL 路径注册和 onnxruntime 导入
# ... (你原有的 _register_dll_dirs() 等代码)


_dll_handles = []


def _print_runtime_info():
    print("=" * 60)
    print("sys.executable =", sys.executable)
    print("_MEIPASS =", getattr(sys, "_MEIPASS", None))
    print("cwd =", os.getcwd())

    try:
        import openvino
        print("openvino.__file__ =", openvino.__file__)
        print("openvino version =", getattr(openvino, "__version__", "unknown"))
    except Exception as e:
        print("import openvino failed:", e)

    try:
        print("onnxruntime.__file__ =", ort.__file__)
        print("onnxruntime version =", getattr(ort, "__version__", "unknown"))
    except Exception as e:
        print("onnxruntime info failed:", e)


def _add_dll_dir(path):
    if path and os.path.isdir(path):
        try:
            _dll_handles.append(os.add_dll_directory(path))
            print("added dll dir:", path)
        except Exception as e:
            print("add dll dir failed:", path, e)
    else:
        print("dll dir missing:", path)


def _register_dll_dirs():
    # 源码运行时的 openvino/libs
    try:
        import openvino
        base = os.path.dirname(openvino.__file__)
        _add_dll_dir(os.path.join(base, "libs"))
        _add_dll_dir(base)
    except Exception:
        pass

    # onedir 打包后的候选目录
    exe_dir = os.path.dirname(sys.executable)
    meipass = getattr(sys, "_MEIPASS", None)
    internal = os.path.join(exe_dir, "_internal")

    candidates = [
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
    ]
    if meipass:
        candidates.extend([
            meipass,
            os.path.join(meipass, "openvino"),
            os.path.join(meipass, "openvino", "libs"),
            os.path.join(meipass, "onnxruntime"),
            os.path.join(meipass, "onnxruntime", "capi"),
        ])

    for p in candidates:
        _add_dll_dir(p)

    # 官方辅助函数兜底
    try:
        from onnxruntime.tools.add_openvino_win_libs import add_openvino_libs_to_path
        handle = add_openvino_libs_to_path()
        if handle is not None:
            _dll_handles.append(handle)
        print("add_openvino_libs_to_path called")
    except Exception as e:
        print("add_openvino_libs_to_path failed:", e)


_print_runtime_info()
_register_dll_dirs()

print("Available Providers:", ort.get_available_providers())

model_path = r"C:\Users\Administrator\AppData\Local\ScreenshotOCR\paddlex_cache\official_models\PP-OCRv6_medium_det_onnx\inference.onnx"
print("model exists:", os.path.exists(model_path), model_path)

if not os.path.exists(model_path):
    print("测试模型不存在，跳过 InferenceSession")
else:
    try:
        session = ort.InferenceSession(
            model_path,
            providers=["OpenVINOExecutionProvider", "CPUExecutionProvider"],
        )
        print("实际 providers:", session.get_providers())
    except Exception as e:
        print("创建 Session 失败 (关键信息):", repr(e))