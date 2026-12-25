# macOS 实机验证记录

验证时间：2026-12-25 / 2026-12-26

## 环境

- 机器：MacBook Pro 11,5（Intel x86_64，2.5GHz i7，16GB）
- 系统：macOS 12.7.6
- Python：3.11.4（python.org 框架版，带 Tk）
- 依赖：PaddlePaddle 3.0.0、PaddleOCR 3.8.0、PaddleX 3.8.0、ONNX Runtime 1.19.2、Pillow 13、pystray 0.19.5、pyobjc 13.1
- 模型：`PP-OCRv6_medium_det_onnx` / `PP-OCRv6_medium_rec_onnx`，缓存在 `~/ScreenshotOCR/paddlex_cache/official_models/`
- 安装包：`/Applications/ScreenshotOCR.app`，使用 `packaging/macos/launcher.m` 编译的原生启动器

## 验证结果

### 单元测试与构建

- 在 macOS 上执行 `.venv/bin/python -m pytest -q`：`49 passed`。
- 执行 `build_macos.sh` 可以生成可用的 x86_64 原生 `.app` 与 icon，且 `codesign --verify` 无报错。

### OCR 引擎

- `OcrService.load("medium", "auto")` 实际选择 `onnxruntime`；模型加载约 4.25 秒。
- 生成 760×220 中英文测试图，识别耗时约 0.65～0.73 秒，识别文本正确。
- 运行方式可用性：`onnxruntime` / `onnxruntime-cpu` / `auto` 可用；`onnxruntime-openvino` 因缺少 OpenVINO provider 不可用；`paddle` 在 Intel Mac 上因 PaddlePaddle 3.0 与 PP-OCRv6 不兼容而标记不可用。

### 安装与权限

- 原生启动器使权限提示显示为 `ScreenshotOCR.app`，而不是 `bash`。
- macOS“辅助功能”和“屏幕录制”授权后，应用启动日志显示：
  - `macOS 辅助功能权限：已授权`
  - `macOS 屏幕录制权限：已授权`
  - `全局快捷键已启动：截图=Option + S`

### 全局快捷键与截图识别

- 应用自身在前台时，注入 `Option+S` 可以启动系统原生 `screencapture -i`。
- 应用在后台、其他应用在前台时，用户实际按下 `Option+S` 并框选系统偏好设置窗口中的文字：
  - 识别 9 行文本；
  - OCR 耗时约 1.20 秒；
  - 剪贴板中包含 `sshd-keygen-wrapper`、`ScreenshotOCR.app`、`搜狗输入法-图片转文字.app`、`Splashtop Streamer.app` 等选中文本。
- 托盘菜单可以打开，菜单中显示：
  - 截图识别（Option + S）
  - 设置快捷键...
  - 当前：medium / onnxruntime
  - 识别模型设置
  - 模型运行方式
  - 退出
- “设置快捷键...”窗口可以打开；点击“录制”后按下 `Option+F9`，窗口显示“已录制：Option + F9”；点击“取消”未修改配置。
- 通过托盘菜单“退出”退出时，日志记录“收到退出信号，退出程序。”，进程正常退出，未产生新的崩溃报告。

## 已知限制

- Paddle 运行方式在 Intel Mac 上禁用；使用 ONNX Runtime CPU 推理。
- 没有 ONNX Runtime 的 OpenVINO provider；macOS Intel 使用 ONNX Runtime 1.19.2。
- Apple Silicon 未验证。
- app 不是自包含安装包，启动器依赖仓库中的 `.venv`；仓库移动后需要重新运行 `build_macos.sh`。
- 应用未做 Developer ID 签名和公证。
- 重替换旧实例时，macOS 的 Python/ORT 进程对 SIGTERM 的退出清理可能触发崩溃报告，因此 macOS 单例接管使用 SIGKILL。
- 首次授权后如果重新构建并替换 `.app`，macOS 可能重新询问权限。
