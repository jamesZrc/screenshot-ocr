import os
import sys
import onnxruntime as ort

_dll_handles = []

# 1. 手动定位并注册 OpenVINO 的 libs 目录
try:
    import openvino
    openvino_libs = os.path.join(os.path.dirname(openvino.__file__), "libs")
    if os.path.isdir(openvino_libs):
        _dll_handles.append(os.add_dll_directory(openvino_libs))
        print(f"已添加 OpenVINO DLL 目录: {openvino_libs}")
except Exception as e:
    print(f"OpenVINO 路径定位失败: {e}")

# 2. 仍然调用官方辅助函数作为补充
try:
    from onnxruntime.tools.add_openvino_win_libs import add_openvino_libs_to_path
    _dll_handles.append(add_openvino_libs_to_path())
except Exception:
    pass

print("Available Providers:", ort.get_available_providers())

# 3. 最关键的一步：实际创建一次 session，触发 Provider 初始化
# 替换为你实际存在的 ONNX 模型路径，或者用下面这个最小的测试模型
model_path = r"C:\Users\Administrator\AppData\Local\ScreenshotOCR\paddlex_cache\official_models\PP-OCRv6_medium_det_onnx\inference.onnx"

try:
    session = ort.InferenceSession(
        model_path,
        providers=["OpenVINOExecutionProvider", "CPUExecutionProvider"],
    )
    print("实际 providers:", session.get_providers())
except Exception as e:
    print("创建 Session 失败 (关键信息):", e)