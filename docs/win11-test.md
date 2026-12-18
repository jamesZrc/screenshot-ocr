# Win11 实机验证记录

## 测试环境

| 项目 | 值 |
|---|---|
| 系统 | Windows 11（KVM 虚拟机，RDP，1920×1080，100% 缩放） |
| Python | 3.12.10（项目 `.venv`） |
| 测试日期 | 2026-12-18 |
| PaddleOCR | 3.8.0 |
| PaddleX | 3.8.0 |
| PaddlePaddle | 3.2.2 |
| ONNX Runtime | onnxruntime-openvino 1.24.1（`OpenVINOExecutionProvider`、`CPUExecutionProvider`） |
| OpenVINO Runtime | openvino 2025.4.1（Windows 上使用 `onnxruntime-openvino` 的 OpenVINO provider 必需） |
| 打包工具 | PyInstaller 6.22.3（pyinstaller-hooks-contrib 2026.11） |
| 其他依赖 | pynput 1.8.2、pystray 0.19.5、clipboard 1.0.0、pytest 9.2.0 |
| 测试内容 | 单元测试、启动、托盘、模型运行方式切换、快捷键设置、截图 OCR、剪贴板、单实例、托盘退出、exe 构建与独立运行 |

验证中发现并记录的环境前置条件：

- 需要 Microsoft Visual C++ 2015-2022 Redistributable (x64)，否则 PaddlePaddle / PyClipper 会报 `DLL load failed`。本次测试机已安装。
- 需要将 PaddlePaddle 固定在 3.2.2。3.3.0/3.3.1 在 Windows CPU 开启 oneDNN 时，PP-OCRv6 推理会报 `ConvertPirAttribute2RuntimeAttribute not support`（上游 [PaddlePaddle issue #79749](https://github.com/PaddlePaddle/Paddle/issues/79749)）。对应版本已写入 `requirements.txt` 和 README。
- ONNX Runtime 是可选依赖。本次测试安装的是 `onnxruntime-openvino 1.24.1`；没有单独安装 PyPI 的 `onnxruntime` 包。
- **Windows 上 `onnxruntime-openvino` 只带 provider DLL，还需要单独安装 `openvino` 运行时。** 只装 `onnxruntime-openvino` 时，直接创建 ONNX Runtime session 的实际 provider 只有 `CPUExecutionProvider`（请求 OpenVINO 也会静默退回 CPU）；安装 `openvino 2025.4.1` 并先导入 `openvino` 后，实际 provider 为 `['OpenVINOExecutionProvider', 'CPUExecutionProvider']`。应用现在会检查/导入 OpenVINO 运行时，缺失时把 `onnxruntime-openvino` 判定为不可用。

## 测试结果

### 1. 单元测试

```text
49 passed in 3.27s
```

覆盖范围见 `tests/`：配置、快捷键、路径、OCR 结果解析与模型路径、OpenVINO 运行时检查、运行方式可用性和引擎映射、自动回退、模型切换失败保留旧实例、PID 文件、模块职责边界。

![pytest 通过](screenshots/win11-tests.png)

### 2. 启动

通过 `pythonw screen_shot.py` 启动：

- 启动窗口正常显示模型加载状态；
- 模型加载完成后自动转入托盘；
- 启动窗口和日志显示当前模型精度与实际生效的运行方式；
- 托盘图标和全局热键启动成功。

启动窗口日志：

```text
模型加载完成，即将转入后台常驻
按 Alt + S 开始截图识别，当前模型：small，运行方式：paddle
```

![启动就绪：显示实际运行方式](screenshots/win11-startup.png)

### 3. 模型运行方式菜单与切换

测试开始时没有安装 ONNX Runtime。托盘菜单的“模型运行方式”子菜单**仍然完整显示**全部选项，不可用的 ONNX 项被禁用并注明原因：

- `自动选择（优先 ONNX Runtime）`
- `onnxruntime-openvino（未安装 onnxruntime）`
- `onnxruntime（未安装 onnxruntime）`
- `onnxruntime-cpu（未安装 onnxruntime）`
- `paddle`

此时 `auto` 启动后会跳过不可用的 ONNX 运行方式并回退到 Paddle。截图：

![未安装 ONNX Runtime 时的运行方式菜单](screenshots/win11-runtime-menu-missing.png)

随后安装 `onnxruntime-openvino 1.24.1`，并补充安装 `openvino 2025.4.1`；重启应用后所有 ONNX 选项变为可用：

![安装运行库后的运行方式菜单（最终 exe）](screenshots/win11-tray-menu.png)

OpenVINO 运行时验证：

- 只安装 `onnxruntime-openvino` 时，直接调用 `onnxruntime.InferenceSession(..., providers=['OpenVINOExecutionProvider', 'CPUExecutionProvider'])`，`session.get_providers()` 返回 `['CPUExecutionProvider']`；stderr 出现 `onnxruntime_providers_openvino.dll ... depends on "openvino.dll" which is missing`。
- 安装 `openvino 2025.4.1` 后，同样调用得到 `['OpenVINOExecutionProvider', 'CPUExecutionProvider']`；应用加载的检测/识别两个 ONNX Runtime session 均使用该 provider 列表，日志中不再出现 provider 创建失败。
- 现在缺少 `openvino` 时，菜单会把 `onnxruntime-openvino` 标记为“缺少 openvino 运行时”；不会静默显示为已生效。

切换验证：

- 启动时 `auto` 自动选择 `onnxruntime-openvino` 并加载成功；
- 验证了切换到 `onnxruntime-openvino`、`onnxruntime-cpu`、`onnxruntime`、`paddle` 均成功，每次模型加载完成后日志记录实际运行方式并保存配置，例如：

```text
正在加载 OCR 模型（small / onnxruntime-cpu）...
OCR 模型加载完成（small / onnxruntime-cpu）。
配置已保存: {'capture': '<alt>+s', 'model_tier': 'small', 'model_runtime': 'onnxruntime-cpu'}
模型已切换：small / onnxruntime-cpu
```

- 菜单状态栏显示当前模型和实际运行方式（例如 `当前：small / onnxruntime-openvino`、`当前：small / onnxruntime-cpu`、`当前：small / paddle`）。
- 四种实际运行方式都执行过 OCR：`onnxruntime-openvino`、`onnxruntime`、`onnxruntime-cpu`、`paddle`。
- `onnxruntime-cpu` 模式识别日志示例：

```text
[OCR] 已识别 3 行文本并复制到剪贴板（模型=small，运行方式=onnxruntime-cpu）
```

- 切换后配置值分别保存为对应的 `model_runtime`，`capture` 和 `model_tier` 保持不变。
- 模型切换失败/显式运行方式回退、自动回退链以及失败时保留旧模型的逻辑由单元测试覆盖；`auto` 在未安装运行库时回退 Paddle 的行为在实机上观察到。

### 4. 快捷键设置

从托盘打开设置窗口，窗口只包含“截图识别快捷键”（不再包含退出快捷键）：

- 点击“录制”后按下 `F9`，界面显示 `F9` 和“已录制：F9，点击‘保存’生效。”；
- 点击保存后，配置写入 `{"capture": "<f9>", ...}`，日志显示全局快捷键重启为 `F9`；
- 重新打开设置，点击“恢复默认”后保存，配置恢复为 `<alt>+s`，全局快捷键重启为 `Alt + S`。

![快捷键设置](screenshots/win11-settings.png)

### 5. 截图 OCR

测试文本：

```text
截图文字识别测试
Screenshot OCR 2026
Alt+S 截图 / Esc 取消选区
```

按下 `Alt+S` 后框选测试文本：

![截图选区](screenshots/win11-select.png)

松开鼠标后，应用识别并写入剪贴板。使用 `onnxruntime` 运行方式时的示例日志：

```text
[OCR] 已识别 3 行文本并复制到剪贴板（模型=small，运行方式=onnxruntime）
```

从剪贴板读回的内容与测试文本一致：

```text
截图文字识别测试
Screenshot OCR 2026
Alt+S 截图 / Esc 取消选区
```

![识别结果](screenshots/win11-ocr-result.png)

### 6. 单实例

应用运行中再次启动，日志显示找到旧实例、关闭旧进程并启动新实例，最终只保留一个运行实例。日志片段：

```text
发现旧实例 PID=...，正在关闭旧进程...
旧实例已关闭，正在切换新实例...
单例检查通过，当前实例接管运行。
```

### 7. 托盘退出

点击托盘菜单“退出”后，应用日志记录：

```text
收到退出信号，退出程序。
```

随后进程列表中没有 `pythonw` 进程。

### 8. exe 构建与独立运行

构建命令（Win11）：

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

构建结果：

- 产物：`dist\ScreenshotOCR.exe`（PyInstaller onefile，windowed）
- 大小：`309126199` 字节（约 294.8 MB）
- SHA256：`E42084A2613D65DAFD9C9DD60149CDE459B33418707CBAE3BE7415529D55E1E1`

独立运行验证：

- 将 exe 复制到 `C:\work\exe-test\ScreenshotOCR.exe`，工作目录设为该目录后启动；不依赖仓库的 `.venv` 或源码。
- 删除 `%LOCALAPPDATA%\ScreenshotOCR\config.json` 后启动，配置回落到默认值；`auto` 自动加载 `onnxruntime-openvino`，日志显示模型加载并进入托盘。
- 最终 exe 的托盘“模型运行方式”菜单列出全部运行方式（见上方“最终 exe”截图）。
- 使用最终 exe 按 `Alt+S` 框选测试文本，识别 3 行并写入剪贴板；识别结果与测试文本一致。
- 在最终 exe 中切换到 `paddle`，模型加载成功（`OCR 模型加载完成（small / paddle）`）。
- 通过托盘“退出”菜单关闭最终 exe，日志出现 `收到退出信号，退出程序。`。
- `Get-Process` 显示最终 exe 的临时目录中加载了 `openvino.dll`、`onnxruntime_providers_openvino.dll`、`libpaddle.pyd` 等运行库；使用同一份 PyInstaller 配置构建的控制台调试版 stderr 中没有出现 OpenVINO provider 创建失败。
- 首次缓存验证：把 `PADDLE_PDX_CACHE_HOME` 指向空的 `C:\work\pdx-cache-fresh`，启动最终 exe。应用在 `pdx-cache-fresh\official_models\PP-OCRv6_small_det_onnx` 和 `..._rec_onnx` 下载了检测/识别 ONNX 模型并成功加载，证明发布版 exe 不依赖旧的 PaddleX 缓存。

## 说明

- 截图中的测试文本由一个单独的 Tk 测试窗口显示，仅用于提供 OCR 输入，不属于应用界面。
- 剪贴板监听/落盘验证脚本仅用于本次测试，不属于应用功能。
- 本次测试机为单显示器、100% 缩放。DPI 感知/物理坐标下的选区在单显示器上验证通过；跨显示器和混合 DPI 的路径沿用新版实现，但未在本次实机中单独验证。
- 发布版 exe 未做代码签名；Windows SmartScreen 可能提示“未知发布者”。最终单文件版每次启动都需要先解压运行环境，首次启动或首次下载模型会较慢。
- `screenshots/win11-ocr-result.png` 裁剪掉了测试机 Notepad 的其他标签页，只保留识别结果文本。
- OCR 识别结果截图中的测试文本来自剪贴板内容经测试辅助脚本保存后打开的文本文件。
