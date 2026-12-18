# screenshot-ocr

从 `pyutils` 中独立出来的 Windows 截图文字识别工具。

按 `Alt+S` 框选屏幕区域 → 本地 OCR 识别 → 写入剪贴板；程序常驻系统托盘，支持自定义快捷键、模型精度和模型运行方式切换。

## 功能

- 全局热键框选截图并识别，结果写入剪贴板；空识别结果不会清空剪贴板
- 系统托盘常驻，支持托盘菜单触发截图、设置快捷键、切换模型和退出
- `Per-Monitor V2` DPI 感知；高 DPI 和多显示器下使用物理像素坐标，遮罩默认只覆盖鼠标所在显示器
- 截图选区支持 `Esc` 或鼠标右键取消
- 三种模型精度：`Medium / Small / Tiny`
- 五种模型运行方式：`auto / onnxruntime-openvino / onnxruntime / onnxruntime-cpu / paddle`
- 托盘状态栏实时显示当前模型精度和实际生效的运行方式；切换中、回退和切换失败都会提示
- 启动界面显示模型加载状态和实际生效的运行方式
- 新实例启动时接管并关闭旧实例（Windows 命名互斥量）
- 配置加载时校验快捷键，拒绝无修饰键的单键组合，避免打字误触发

## 目录结构

```text
.
├─ screen_shot.py                 # 启动入口：无控制台保护、环境变量、DPI 感知、启动 App
├─ ocr_start.py                   # Windows 下用 pythonw 启动的辅助脚本
├─ screenshot_ocr/
│  ├─ app.py                      # 应用编排：热键/托盘/窗口/OCR/剪贴板/模型切换的调度
│  ├─ screen.py                   # Windows DPI、多显示器、坐标与抓屏辅助
│  ├─ paths.py                    # 配置、日志、PID、模型和图标路径
│  ├─ logger.py                   # 文件日志
│  ├─ config.py                   # 快捷键、模型精度、运行方式配置读写
│  ├─ hotkeys.py                  # 快捷键解析、显示、录制与安全校验
│  ├─ singleton.py                # 单实例和关闭旧实例
│  ├─ ocr.py                      # OCR 运行方式选择、模型加载与识别（只返回文本）
│  └─ ui/
│     ├─ overlay.py               # 全屏选区遮罩
│     ├─ settings_window.py       # 截图快捷键设置窗口
│     ├─ startup_window.py        # 启动进度窗口
│     └─ tray.py                  # 托盘图标与菜单
├─ tests/                         # 单元测试
├─ docs/screenshots/              # Win11 实机验证截图
├─ requirements.txt
├─ requirements-dev.txt
└─ pytest.ini
```

模块依赖方向：

- `ui/` 不直接依赖 OCR，不直接读写配置文件
- `ocr.py` 不依赖 tkinter、pystray、剪贴板
- `config.py` 不依赖 tkinter
- `screen.py` 不依赖 tkinter，便于在导入 tkinter 之前设置 DPI 感知
- 真正的组装和状态管理只发生在 `app.py`

## 环境要求

- Windows 10/11
- Python 3.10+；本项目在 Python 3.12.10 上验证
- Microsoft Visual C++ 2015-2022 Redistributable (x64)。缺少时 PaddlePaddle / PyClipper 会报 `DLL load failed`
- 首次安装依赖和加载模型需要网络访问 PyPI / Paddle 模型源
- 如需 ONNX Runtime 运行方式，另装 `onnxruntime-openvino` 或 `onnxruntime`（见下文）

## 安装

```powershell
winget install -e --id Microsoft.VCRedist.2015+.x64
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

### 可选：启用 ONNX Runtime 运行方式

基础依赖只安装 Paddle 引擎。要在托盘菜单中实际使用 ONNX Runtime 运行方式，请在同一个虚拟环境中再安装一种：

```powershell
# 推荐：同时提供 OpenVINOExecutionProvider 和 CPUExecutionProvider
.venv\Scripts\python.exe -m pip install onnxruntime-openvino

# 或者：只提供默认/CPU 执行方式
.venv\Scripts\python.exe -m pip install onnxruntime
```

说明：

- 两个包都提供名为 `onnxruntime` 的 Python 模块，通常只需选一个安装。本项目在 Win11 上使用 `onnxruntime-openvino==1.24.1` 验证了全部三种 ONNX 运行方式。
- `onnxruntime-cpu` 是一种运行方式，不是 PyPI 上另一个名为 `onnxruntime-cpu` 的安装包；安装任意提供 `CPUExecutionProvider` 的 ONNX Runtime 包即可。
- 不安装 ONNX Runtime 时，托盘仍会列出全部运行方式；不可用项会显示“未安装 onnxruntime”并禁用，`auto` 会自动回退到 `paddle`。
- 安装或卸载 ONNX Runtime 后需要重启应用，菜单中的可用性状态在启动时生成。

版本说明：

- 依赖锁定 `paddlepaddle==3.2.2`。PaddlePaddle 3.3.0/3.3.1 在 Windows CPU 开启 oneDNN 时，PP-OCRv6 模型推理会报 `ConvertPirAttribute2RuntimeAttribute not support`（上游 [Paddle issue #79749](https://github.com/PaddlePaddle/Paddle/issues/79749)），暂不要升级到 3.3.x。
- PaddlePaddle / PyClipper 依赖 Microsoft Visual C++ 2015-2022 Redistributable (x64)，缺失时会报 `DLL load failed`。

## 运行

```powershell
.venv\Scripts\pythonw.exe screen_shot.py
```

也可以使用辅助启动脚本：

```powershell
.venv\Scripts\python.exe ocr_start.py
```

启动后会先显示模型加载窗口，加载完成后转入后台托盘。启动窗口和托盘状态栏都会显示当前模型精度与实际生效的运行方式。

默认快捷键：

- `Alt+S`：框选截图识别
- `Esc`：取消选区

退出程序请使用托盘菜单的“退出”。新版已移除 `Alt+Q` 退出热键；旧配置中的 `quit` 字段会被自动忽略。右键托盘图标可以打开“设置快捷键...”窗口，且该窗口只录制截图识别快捷键。

## 模型精度

托盘菜单“识别模型设置”可切换：

| 精度 | 模型名 | 说明 |
|---|---|---|
| `medium` | `PP-OCRv6_medium_det/rec` | 高精度，速度较慢 |
| `small` | `PP-OCRv6_small_det/rec` | 均衡，默认 |
| `tiny` | `PP-OCRv6_tiny_det/rec` | 最快，精度较低 |

## 模型运行方式

托盘菜单“模型运行方式”提供以下选项；当前生效项会显示在菜单状态栏“当前：small / ...”，切换过程中显示“正在切换：...”。

| 运行方式 | 实际引擎 / Provider | 说明 |
|---|---|---|
| `auto` | 按顺序尝试 ONNX Runtime，再回退 Paddle | 顺序：`onnxruntime-openvino` → `onnxruntime` → `onnxruntime-cpu` → `paddle` |
| `onnxruntime-openvino` | `onnxruntime` + `OpenVINOExecutionProvider`，再以 `CPUExecutionProvider` 兜底 | 需要带 OpenVINO provider 的 ONNX Runtime 包 |
| `onnxruntime` | `onnxruntime`，不强制 provider，使用 PaddleX 的默认 provider 策略 | 需要任意 ONNX Runtime 包 |
| `onnxruntime-cpu` | `onnxruntime` + 仅 `CPUExecutionProvider` | 需要带 `CPUExecutionProvider` 的 ONNX Runtime 包 |
| `paddle` | PaddleOCR / Paddle 引擎 | 基础依赖即可使用 |

行为说明：

- 默认运行方式为 `auto`；默认模型精度为 `small`。
- 显式选择的 ONNX 运行方式不可用或初始化失败时，会回退到 `paddle`。此时配置仍保留用户的选择，托盘状态会显示类似“当前：small / paddle（onnxruntime 回退）”的提示，下次启动会重新尝试所选方式。
- 所有候选方式都加载失败时，应用保留旧模型并给出失败提示，不会把正在使用的模型置空。
- 切换模型时先构建新实例，加载成功后才替换旧实例；加载失败不会影响当前截图识别。
- 本地模型目录会按运行方式匹配格式：Paddle 格式目录只交给 `paddle`，ONNX 格式目录只交给 ONNX Runtime，避免把 Paddle 格式目录传给 `onnxruntime` 引擎。
- 兼容历史环境变量：`OCR_USE_ONNX_OPENVINO=0` 时 `auto` 直接使用 `paddle`；`OCR_OV_DEVICE` 可设置 OpenVINO 的 `device_type`，默认 `AUTO`。

## 模型目录

程序按以下顺序查找本地模型；找不到时交给 PaddleX 使用缓存/官方模型：

1. 项目根目录下的 `official_models/`（打包运行时也支持 `_MEIPASS` 和 exe 同级目录）
2. PaddleX 默认缓存模型目录 / 官方模型源

本地离线部署示例：

```text
official_models/
├─ PP-OCRv6_small_det/        # Paddle 格式：inference.json(或 inference.pdmodel) + inference.pdiparams
├─ PP-OCRv6_small_rec/
├─ PP-OCRv6_small_det_onnx/   # ONNX 格式：inference.onnx
└─ PP-OCRv6_small_rec_onnx/
```

- `medium` / `tiny` 同理替换模型名前缀。
- ONNX 运行方式也接受不带 `_onnx` 后缀、但目录内存在 `inference.onnx` 的本地模型目录。
- `official_models/` 已加入 `.gitignore`，模型文件不提交到仓库。

## 数据文件

运行时文件保存在 `%LOCALAPPDATA%\ScreenshotOCR\`：

- `config.json`：截图快捷键、模型精度、模型运行方式，例如：

```json
{
  "capture": "<alt>+s",
  "model_tier": "small",
  "model_runtime": "auto"
}
```

- `app.log`：运行日志
- `instance.pid`：单实例 PID 信息

## 测试

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

测试覆盖：

- 配置默认值、读写、非法值、旧配置字段兼容和单键快捷键拒绝
- 快捷键解析、显示、安全校验
- 路径解析（源码运行与 PyInstaller frozen 模式）
- 模型名称、按运行方式匹配本地模型格式、运行方式可用性
- 运行方式到引擎/Provider 的映射、自动回退链和历史环境变量
- OCR 结果解析、模型切换失败时保留旧模型
- PID 文件读写
- UI/OCR/配置/屏幕模块边界（防止职责重新混在一起）

## Win11 实机验证

验证环境：Windows 11（KVM 虚拟机）、Python 3.12.10、PaddleOCR 3.8.0、PaddlePaddle 3.2.2、可选 `onnxruntime-openvino==1.24.1`。

测试结果：`47 passed in 3.32s`；测试记录见 [docs/win11-test.md](docs/win11-test.md)。

![启动就绪：显示实际运行方式](docs/screenshots/win11-startup.png)

![托盘菜单：模型运行方式切换](docs/screenshots/win11-tray-menu.png)

![截图选区](docs/screenshots/win11-select.png)

![快捷键设置](docs/screenshots/win11-settings.png)

![识别结果校验](docs/screenshots/win11-ocr-result.png)

![pytest 通过](docs/screenshots/win11-tests.png)
