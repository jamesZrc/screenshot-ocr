import os
import onnxruntime as ort

# 关键：调用官方辅助函数，它会自动定位并注册 OpenVINO 的 DLL 路径
try:
    from onnxruntime.tools.add_openvino_win_libs import add_openvino_libs_to_path
    _dll_handle = add_openvino_libs_to_path()  # 保存返回值，防止路径失效
except (ImportError, FileNotFoundError, SystemExit):
    pass  # 如果 OpenVINO 未安装或注册失败，优雅跳过

print("Available Providers:")
for p in ort.get_available_providers():
    print(f" - {p}")

if 'OpenVINOExecutionProvider' in ort.get_available_providers():
    print("\n✅ OpenVINO Execution Provider 加载成功！")
else:
    print("\n❌ OpenVINO Execution Provider 未加载，已回退到 CPU。")