# Win11 实机验证记录

## 测试环境

| 项目 | 值 |
|---|---|
| 系统 | Windows 11（KVM 虚拟机，RDP，1920×1080） |
| Python | 3.12.10（项目 `.venv`） |
| 测试日期 | 2026-12-18 |
| PaddleOCR | 3.8.0 |
| PaddleX | 3.8.0 |
| PaddlePaddle | 3.2.2 |
| 其他依赖 | pynput 1.8.2、pystray 0.19.5、clipboard 1.0.0、pytest 9.2.0 |
| 测试内容 | 单元测试、启动、托盘、快捷键设置、截图 OCR、剪贴板、单实例、退出 |

验证中发现并记录的环境前置条件：

- 需要 Microsoft Visual C++ 2015-2022 Redistributable (x64)，否则 PaddlePaddle / PyClipper 会报 `DLL load failed`。
- 需要将 PaddlePaddle 固定在 3.2.2。3.3.0/3.3.1 在 Windows CPU 开启 oneDNN 时，PP-OCRv6 推理会报 `ConvertPirAttribute2RuntimeAttribute not support`（上游 [PaddlePaddle issue #79749](https://github.com/PaddlePaddle/Paddle/issues/79749)）。对应版本已写入 `requirements.txt` 和 README。

## 测试结果

### 1. 单元测试

```text
24 passed in 3.21s
```

覆盖范围见 `tests/`：配置、快捷键、路径、OCR 结果解析与模型路径、PID 文件、模块职责边界。

![pytest 通过](screenshots/win11-tests.png)

### 2. 启动

通过 `pythonw screen_shot.py` 启动：

- 启动窗口正常显示模型加载状态；
- 模型加载完成后自动转入托盘；
- 托盘图标和全局热键启动成功。

辅助入口 `ocr_start.py` 也验证通过：运行后会调用 `.venv` 的 `pythonw.exe` 启动 `screen_shot.py`，并进入同样的启动流程。

![启动加载](screenshots/win11-startup.png)

### 3. 托盘菜单

托盘菜单包含：

- `截图识别 (Alt + S)`
- `设置快捷键...`
- `退出 (Alt + Q)`

![托盘菜单](screenshots/win11-tray-menu.png)

### 4. 快捷键设置

从托盘打开设置窗口，点击录制后按下 `F9`，界面显示 `已录制：F9`；取消窗口后全局热键恢复。

另一次测试中直接点击“保存”：`%LOCALAPPDATA%\ScreenshotOCR\config.json` 写入默认配置，日志显示 `快捷键设置已更新并生效`，全局热键重启成功。测试后配置保持默认值。

![快捷键设置](screenshots/win11-settings.png)

### 5. 截图 OCR

测试文本：

```text
截图文字识别测试
Screenshot OCR 2026
Alt+S 截图 Alt+Q 退出
```

按下 `Alt+S` 后框选测试文本（红色选区框）：

![截图选区](screenshots/win11-select.png)

松开鼠标后，应用识别并写入剪贴板。应用日志记录：

```text
[OCR] 已识别 3 行文本并复制到剪贴板
```

从剪贴板读回的内容与测试文本完全一致：

![识别结果](screenshots/win11-ocr-result.png)

### 6. 单实例

应用运行中再次启动，日志显示找到旧实例、关闭旧进程并启动新实例，最终只保留一个运行实例。日志片段：

```text
发现旧实例 PID=19408，正在关闭旧进程...
旧实例已关闭，正在切换新实例...
单例检查通过，当前实例接管运行。
```

### 7. 退出

使用 `Alt+Q` 退出，日志出现：

```text
收到退出信号，退出程序。
```

## 说明

- 截图中的测试文本由一个单独的 Tk 测试窗口显示，仅用于提供 OCR 输入，不属于应用界面。
- 剪贴板监听/落盘验证脚本仅用于本次测试，不属于应用功能。
- `screenshots/win11-ocr-result.png` 裁剪掉了测试机原有的其他 Notepad 标签页，只保留识别结果文本。
- OCR 识别结果截图中的测试文本来自剪贴板内容经测试辅助脚本保存后打开的文本文件。
