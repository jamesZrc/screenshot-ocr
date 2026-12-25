# screenshot-ocr

从 `pyutils` 中独立出来的 Windows / macOS 截图文字识别工具。

Windows 按 `Alt+S`、macOS 按 `Option+S` 框选屏幕区域 → 本地 OCR 识别 → 写入剪贴板；程序常驻系统托盘，支持自定义快捷键、模型精度和模型运行方式切换。

## 下载

Windows 10/11 x64（v0.2.0，onedir 压缩包）：

**[ScreenshotOCR-v0.2.0-win64.zip](https://github.com/jamesZrc/screenshot-ocr/releases/download/v0.2.0/ScreenshotOCR-v0.2.0-win64.zip)**

下载后解压，运行 `ScreenshotOCR\ScreenshotOCR.exe`。请保留整个 `ScreenshotOCR` 文件夹，不能只复制 exe。

- 已内置 Python 3.12、PaddleOCR / PaddlePaddle、ONNX Runtime（含 OpenVINO 与 CPU provider）及 OpenVINO Runtime，不需要单独安装 Python。
- 模型权重不打包在 exe 中；首次使用会按需从 PaddleX 模型源下载。离线部署时，把 `official_models/` 放到解压后的 `ScreenshotOCR` 目录。
- 仍需要 Microsoft Visual C++ 2015-2022 Redistributable (x64)，详见“环境要求”。
- v0.2.0 为 onedir 目录版，启动时不需要像单文件版那样先解压运行环境；首次启动或首次下载模型仍可能较慢。
- 未做代码签名，Windows SmartScreen 可能提示“未知发布者”；必要时选择“更多信息 → 仍要运行”。
- 对应版本的 SHA-256 校验值发布在 GitHub Release 说明中。
- v0.2.0 已用 `medium` 模型复测：源码与窗口版 exe 热态识别约 0.54～0.58 秒/次；详见 [Win11 验证记录](docs/win11-test.md)。
- 历史 `v0.1.0` 单文件版仍保留在 [Releases](https://github.com/jamesZrc/screenshot-ocr/releases) 页面。
- macOS 目前从源码构建原生 `.app`（见“macOS（Intel）”章节），暂无公开的 Mac 发布包。

## 功能

- 全局热键框选截图并识别，结果写入剪贴板；空识别结果不会清空剪贴板
- 系统托盘常驻，支持托盘菜单触发截图、设置快捷键、切换模型和退出
- `Per-Monitor V2` DPI 感知；高 DPI 和多显示器下使用物理像素坐标，遮罩默认只覆盖鼠标所在显示器
- macOS 使用系统原生截图选区（`screencapture -i`），不再使用 Tk 遮罩，Retina 与多显示器坐标由系统处理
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
│  ├─ screen.py                   # DPI/抓屏辅助；Windows 遮罩，macOS 原生选区
│  ├─ mac_hotkeys.py              # macOS NSEvent 全局快捷键与录制
│  ├─ macos_permissions.py        # macOS 辅助功能/屏幕录制权限引导
│  ├─ paths.py                    # 配置、日志、PID、模型和图标路径
│  ├─ logger.py                   # 文件日志
│  ├─ config.py                   # 快捷键、模型精度、运行方式配置读写
│  ├─ hotkeys.py                  # 快捷键解析、显示、录制与安全校验
│  ├─ singleton.py                # 单实例和关闭旧实例
│  ├─ ocr.py                      # OCR 运行方式选择、模型加载与识别（只返回文本）
│  └─ ui/
│     ├─ overlay.py               # Windows 全屏选区遮罩
│     ├─ settings_window.py       # 截图快捷键设置窗口
│     ├─ startup_window.py        # 启动进度窗口
│     └─ tray.py                  # 托盘图标与菜单
├─ tests/                         # 单元测试
├─ docs/screenshots/              # Win11 实机验证截图
├─ packaging/
│  ├─ ScreenshotOCR.spec          # Windows PyInstaller 打包配置
│  ├─ macos/                      # macOS 原生启动器与 Info.plist
│  └─ icon.ico                    # 应用图标
├─ build.ps1                      # Windows exe 构建脚本
├─ build_macos.sh                 # macOS .app 构建脚本
├─ requirements.txt
├─ requirements-dev.txt
├─ requirements-build.txt         # PyInstaller 与可选 ONNX 运行库
├─ requirements-macos.txt         # macOS Intel 依赖
└─ pytest.ini
```

模块依赖方向：

- `ui/` 不直接依赖 OCR，不直接读写配置文件
- `ocr.py` 不依赖 tkinter、pystray、剪贴板
- `config.py` 不依赖 tkinter
- `screen.py` 不依赖 tkinter，便于在导入 tkinter 之前设置 DPI 感知
- 真正的组装和状态管理只发生在 `app.py`

## 环境要求

macOS 的依赖与安装见下方“macOS（Intel）”章节。以下为 Windows 要求：

- Windows 10/11
- Python 3.10+；本项目在 Python 3.12.10 上验证
- Microsoft Visual C++ 2015-2022 Redistributable (x64)。缺少时 PaddlePaddle / PyClipper 会报 `DLL load failed`
- 首次安装依赖和加载模型需要网络访问 PyPI / Paddle 模型源
- 如需 ONNX Runtime 运行方式，另装 `onnxruntime-openvino` / `onnxruntime`；使用 `onnxruntime-openvino` 时 Windows 还需要安装 `openvino` 运行时（见下文）

## 安装

Windows 安装如下；macOS 安装见“macOS（Intel）”章节。

```powershell
winget install -e --id Microsoft.VCRedist.2015+.x64
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

### 可选：启用 ONNX Runtime 运行方式

基础依赖只安装 Paddle 引擎。要在托盘菜单中实际使用 ONNX Runtime 运行方式，请在同一个虚拟环境中再安装一种：

```powershell
# 启用 onnxruntime-openvino：Windows 上还需要单独的 OpenVINO Runtime
.venv\Scripts\python.exe -m pip install onnxruntime-openvino openvino==2025.4.1

# 或者：只提供默认/CPU 执行方式
.venv\Scripts\python.exe -m pip install onnxruntime
```

说明：

- Windows 上 `onnxruntime-openvino` 包本身只提供 `onnxruntime_providers_openvino.dll`，还需要 `openvino` 包提供 `openvino.dll`。缺少 OpenVINO Runtime 时 provider 会静默退回 CPU，因此应用会在导入 `openvino` 失败时把 `onnxruntime-openvino` 标为不可用（例如“缺少 openvino 运行时”）。
- 本项目在 Win11 上用 `onnxruntime-openvino==1.24.1` + `openvino==2025.4.1` 验证了 OpenVINO provider 实际激活；只用 `onnxruntime-openvino` 不安装 `openvino` 时，该运行方式会被标记为不可用。
- 两个 ONNX Runtime 包都提供名为 `onnxruntime` 的 Python 模块，通常只需选一个安装。
- `onnxruntime-cpu` 是一种运行方式，不是 PyPI 上另一个名为 `onnxruntime-cpu` 的安装包；安装任意提供 `CPUExecutionProvider` 的 ONNX Runtime 包即可。
- 不安装 ONNX Runtime 时，托盘仍会列出全部运行方式；不可用项会显示原因并禁用，`auto` 会自动回退到 `paddle`。
- 安装或卸载 ONNX Runtime / OpenVINO 后需要重启应用，菜单中的可用性状态在启动时生成。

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

macOS 上使用 `.venv/bin/python screen_shot.py`，或打开构建出的 `ScreenshotOCR.app`；构建和权限设置见“macOS（Intel）”章节。

启动后会先显示模型加载窗口，加载完成后转入后台托盘。启动窗口和托盘状态栏都会显示当前模型精度与实际生效的运行方式。

默认快捷键：

- `Alt+S`：框选截图识别
- `Esc`：取消选区

退出程序请使用托盘菜单的“退出”。新版已移除 `Alt+Q` 退出热键；旧配置中的 `quit` 字段会被自动忽略。托盘菜单中的“设置快捷键...”可以打开快捷键设置窗口，且该窗口只录制截图识别快捷键（Windows 右键托盘图标；macOS 左键单击菜单栏图标）。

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
| `onnxruntime-openvino` | `onnxruntime` + `OpenVINOExecutionProvider`，再以 `CPUExecutionProvider` 兜底 | 需要带 OpenVINO provider 的 ONNX Runtime 包，以及单独的 `openvino` 运行时 |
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
- macOS Intel 上 `paddle` 和 `onnxruntime-openvino` 不可用（原因见“macOS（Intel）”章节）；`auto` 实际使用 `onnxruntime`。
- 线程：不强制 `OMP_NUM_THREADS=1`；可用 `OMP_NUM_THREADS` 控制 Paddle 线程数，用 `OCR_OV_THREADS` 控制 OpenVINO 线程数。未设置时由对应引擎自行决定。
- 日志：ONNX Runtime 默认使用 `ERROR` 级别（`SCREENSHOT_OCR_ORT_LOG_SEVERITY=3`）。排障时可把该变量设为 `1`，但会显著增加日志量，并明显拖慢模型加载与首次识别，日常使用不要开启。

## 模型目录

程序按以下顺序查找本地模型；找不到时交给 PaddleX 使用缓存/官方模型：

1. 项目根目录下的 `official_models/`（打包运行时也支持 `_MEIPASS` 和 exe 同级目录）
2. `%LOCALAPPDATA%\ScreenshotOCR\paddlex_cache\official_models\`（Windows）或 `~/ScreenshotOCR/paddlex_cache/official_models/`（macOS）下的 PaddleX 下载缓存，以及 PaddleX 官方模型源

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

Windows 运行时文件保存在 `%LOCALAPPDATA%\ScreenshotOCR\`，macOS 对应路径为 `~/ScreenshotOCR/`：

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
- `paddlex_cache/`：PaddleX 模型缓存（下载的 `official_models`）
- `paddle/`：Paddle 缓存
- `openvino_cache/`：OpenVINO 缓存目录
- `openvino_diag.log`：打包/运行时 DLL 与 provider 诊断日志

## 构建 Windows exe

PyInstaller 需要在 Windows 上构建，不支持从 Linux 交叉编译 Windows exe。

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Python .\.venv\Scripts\python.exe
```

- `build.ps1` 通过 `-Python` 指定构建用的解释器；不传时默认使用 `D:\program\python311\python.exe`，请按自己的环境传入。
- 产物是 onedir 目录：`dist\ScreenshotOCR\ScreenshotOCR.exe`。**分发时必须复制整个 `dist\ScreenshotOCR` 文件夹**，不能只复制 exe。
- 构建结束会打印启动程序路径、exe 大小、目录总大小和 SHA-256。
- `requirements-build.txt` 额外安装 `onnxruntime-openvino`、`openvino` 和 `pyinstaller`，因此发布版内置全部运行方式。
- 调试时可加 `-Console` 生成带控制台的版本：

  ```powershell
  powershell -ExecutionPolicy Bypass -File .\build.ps1 -Console -Python .\.venv\Scripts\python.exe
  ```

  注意：`-Console` 也会写入同一个 `dist\ScreenshotOCR` 目录，会覆盖无控制台版；需要保留两个版本时请先备份。

- 构建配置在 `packaging/ScreenshotOCR.spec`：收集 PaddleX 动态加载的模块/配置及 PaddleX 运行时检查所需的包元数据，并收集 OpenVINO 运行时 DLL。
- 打包不包含模型权重；首次运行会按需下载，离线运行请把模型放到 exe 目录下的 `official_models/`。
- onedir 版启动时不需要把整套运行库解压到临时目录，启动速度比旧的 PyInstaller onefile 单文件版快；旧的 v0.1.0 Release 资产是单文件版。

## macOS（Intel）

已在 **macOS 12.7.6、Intel x86_64、Python 3.11.4** 上验证；Apple Silicon 尚未验证。

与 Windows 版相比，macOS 版有以下关键差异：

- 截图使用系统原生 `screencapture -i` 交互选区，不再使用 Tk 全屏遮罩；Retina 与多显示器坐标由系统处理。
- 托盘通过 `pystray` 的 `run_detached()` 集成到 Tk 主循环。
- 全局快捷键使用 AppKit `NSEvent` 全局/本地监听，避开 `pynput` event tap 在 Tk 进程中触发的段错误。
- Intel Mac 上 `paddle` 运行方式不可用：PaddlePaddle 3.2.2 无 macOS x86_64 wheel，而可安装的 3.0.0 加载 PP-OCRv6 会报 PIR 属性类型错误。`auto` 会使用 `onnxruntime`。

依赖和说明：

- Python 3.11（需要带 Tk，例如 python.org 安装包）
- Xcode Command Line Tools（提供 `clang`、`codesign`、`sips`）
- 依赖见 [requirements-macos.txt](requirements-macos.txt)；Intel Mac 固定 `paddlepaddle==3.0.0`、`onnxruntime==1.19.2`
- `onnxruntime==1.19.2` 是兼容 macOS 12 Intel 的版本；macOS 13+ 才有的较新 ONNX Runtime 不适合该验证环境
- macOS 没有 ONNX Runtime 的 OpenVINO provider，因此 `onnxruntime-openvino` 不可用
- 模型缓存和配置在 `~/ScreenshotOCR/`；medium ONNX 模型可使用 `~/ScreenshotOCR/paddlex_cache/official_models/PP-OCRv6_medium_det_onnx` 与 `PP-OCRv6_medium_rec_onnx`

构建和安装：

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-macos.txt
bash build_macos.sh
cp -R dist/ScreenshotOCR.app /Applications/
open /Applications/ScreenshotOCR.app
```

- `build_macos.sh` 会编译 `packaging/macos/launcher.m`，生成 `dist/ScreenshotOCR.app`；启动器使用当前仓库的 `.venv/bin/python`，因此这个 app 不是自包含独立安装包。仓库路径会写入启动器，移动仓库后需要重新构建。
- app 使用 ad-hoc 签名，未做 Developer ID 签名和公证。
- 首次运行后，在“系统偏好设置 → 安全性与隐私 → 隐私”中给 **ScreenshotOCR.app** 开启“辅助功能”和“屏幕录制”，然后退出并重新打开应用。启动器是原生可执行文件，因此授权提示显示为 `ScreenshotOCR.app`，不会要求给 `bash` 授权。
- 开启后：`Option+S` 触发系统原生截图选区，左键单击菜单栏图标可打开托盘菜单；菜单里的“设置快捷键...”支持录制，例如 `Option+F9`。
- 如果每次修改代码后只更新仓库源码，无需重新构建 app；若重新构建/替换 `.app` 后系统重新询问权限，按上述位置重新勾选即可。
- 如果原来安装过使用 shell 脚本启动的旧 app，系统设置里可能出现 `bash` 的“辅助功能”授权项，它不再被需要，可以关闭。

## 性能排查

- 对比源码与 exe 时，先确认两边启动日志中的“运行方式”一致；识别日志里的 `OCR耗时` 只包含识别，`总耗时` 还包含写入剪贴板。
- 当前 `main` 和 `v0.2.0` Release 均为 onedir；`v0.1.0` Release 是最初的 onefile 单文件版，启动时需要先解压，不要用它和源码/onedir 的启动速度直接比较。
- ONNX Runtime 日志默认 `ERROR` 级别。若手动把 `SCREENSHOT_OCR_ORT_LOG_SEVERITY` 设为 `1`，会产生大量日志并拖慢启动和首次识别。
- OpenVINO 线程数可通过 `OCR_OV_THREADS` 指定，Paddle 线程数可通过 `OMP_NUM_THREADS` 指定；两者默认都不再被程序强制限制。
- 2026-12-25 按实际使用配置用 `medium` 模型复测（`auto` → `onnxruntime-openvino`，热态）：源码约 0.58 秒/次，窗口版 onedir exe 约 0.54～0.57 秒/次。首次加载新模型后的第一次识别可能有 1 秒级冷启动波动，重启后恢复。

## 测试

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

macOS 上已使用 `requirements-macos.txt` 安装运行依赖，再单独安装 `pytest`：

```bash
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
```

测试覆盖：

- 配置默认值、读写、非法值、旧配置字段兼容和单键快捷键拒绝
- 快捷键解析、显示、安全校验
- 路径解析（源码运行与 PyInstaller frozen 模式）
- 模型名称、按运行方式匹配本地模型格式、运行方式可用性（含 OpenVINO Runtime 检查）
- 运行方式到引擎/Provider 的映射、自动回退链和历史环境变量
- OCR 结果解析、模型切换失败时保留旧模型
- PID 文件读写
- UI/OCR/配置/屏幕模块边界（防止职责重新混在一起）

## Win11 实机验证

验证环境：Windows 11（KVM 虚拟机）、Python 3.12.10、PaddleOCR 3.8.0、PaddlePaddle 3.2.2、可选 `onnxruntime-openvino==1.24.1` + `openvino==2025.4.1`。

测试结果：`49 passed`；测试记录见 [docs/win11-test.md](docs/win11-test.md)。

![启动就绪：显示实际运行方式](docs/screenshots/win11-startup.png)

![托盘菜单：模型运行方式切换](docs/screenshots/win11-tray-menu.png)

![截图选区](docs/screenshots/win11-select.png)

![快捷键设置](docs/screenshots/win11-settings.png)

![识别结果校验](docs/screenshots/win11-ocr-result.png)

![pytest 通过](docs/screenshots/win11-tests.png)

## macOS 实机验证

验证环境：macOS 12.7.6（Intel MacBook Pro 11,5）、Python 3.11.4、PaddlePaddle 3.0.0、PaddleOCR 3.8.0、ONNX Runtime 1.19.2。

测试结果：`49 passed`（macOS 本机）。已实机验证：`medium`/自动运行方式加载、选项截图、系统原生选区、OCR、剪贴板、`Option+S` 全局快捷键、菜单栏托盘、设置快捷键录制（`Option+F9`）和托盘退出。测试记录见 [docs/macos-test.md](docs/macos-test.md)。
