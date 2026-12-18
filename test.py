import openvino as ov
core = ov.Core()
compiled = core.compile_model("rec.onnx", device_name="GPU")

# 再验证一次执行设备
print(compiled.get_property("EXECUTION_DEVICES"))   # 应输出 ['GPU.0']