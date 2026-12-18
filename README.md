# screenshot-ocr

从 `pyutils` 中独立出来的 Windows 截图文字识别工具。

按 `Alt+S` 框选屏幕区域 → 本地 PaddleOCR 识别 → 写入剪贴板；程序常驻系统托盘，支持自定义快捷键。

## 功能

- 全局热键框选截图并识别，结果写入剪贴板
- 系统托盘常驻，支持托盘菜单触发截图、设置快捷键、退出
- 支持录制并校验截图/退出快捷键
- 优先使用项目根目录下的 `official_models`，未找到时回退到 PaddleOCR 默认缓存目录
- 启动界面显示模型加载状态
- 新实例启动时接管并关闭旧实例（Windows 命名互斥量）

## 目录结构

```text
.
├─ screen_shot.py                 # 启动入口：无控制台保护、环境变量、启动 App
├─ ocr_start.py                   # Windows 下用 pythonw 启动的辅助脚本
├─ screenshot_ocr/
│  ├─ app.py                      # 应用编排：热键/托盘/窗口/OCR/剪贴板的调度
│  ├─ paths.py                    # 配置、日志、PID、模型和图标路径
│  ├─ logger.py                   # 文件日志
│  ├─ config.py                   # 快捷键配置读写
│  ├─ hotkeys.py                  # 快捷键解析、显示、录制辅助
│  ├─ singleton.py                # 单实例和关闭旧实例
│  ├─ ocr.py                      # PaddleOCR 模型加载与识别（只返回文本）
│  └─ ui/
│     ├─ overlay.py               # 全屏选区遮罩
│     ├─ settings_window.py       # 快捷键设置窗口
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
- 真正的组装和状态管理只发生在 `app.py`

## 环境要求

- Windows 10/11
- Python 3.10+，推荐 Python 3.12（本项目在 Python 3.12.10 上验证）
- Microsoft Visual C++ 2015-2022 Redistributable (x64)。缺少时 PaddlePaddle / PyClipper 会报 `DLL load failed`
- 首次安装依赖和加载模型需要网络访问 PyPI / Paddle 模型源

## 安装

```powershell
winget install -e --id Microsoft.VCRedist.2015+.x64
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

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

启动后会先显示模型加载窗口，加载完成后转入后台托盘。

默认快捷键：

- `Alt+S`：框选截图识别
- `Esc`：取消选区
- `Alt+Q`：退出程序

右键托盘图标可以打开“设置快捷键...”窗口修改快捷键。

## 模型目录

程序按以下顺序查找本地模型：

1. 项目根目录下的 `official_models/`（打包运行时也支持 `_MEIPASS` 和 exe 同级目录）
2. 未找到时使用 PaddleOCR 的默认缓存模型目录

本地离线部署时，将模型目录放到：

```text
official_models/
├─ PP-OCRv6_small_det/
└─ PP-OCRv6_small_rec/
```

`official_models/` 已加入 `.gitignore`，模型文件不提交到仓库。

## 数据文件

运行时文件保存在 `%LOCALAPPDATA%\ScreenshotOCR\`：

- `config.json`：快捷键配置
- `app.log`：运行日志
- `instance.pid`：单实例 PID 信息

## 测试

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

测试覆盖：

- 配置默认值、读写、非法值和冲突检查
- 快捷键解析、显示和合法性
- 路径解析（源码运行与 PyInstaller frozen 模式）
- OCR 结果解析和模型目录解析
- PID 文件读写
- UI/OCR/配置模块边界（防止职责重新混在一起）

## Win11 实机验证

验证环境：Windows 11（KVM 虚拟机）、Python 3.12.10、PaddleOCR 3.8.0、PaddlePaddle 3.2.2。

测试结果：`24 passed in 3.21s`；测试记录见 [docs/win11-test.md](docs/win11-test.md)。

![启动加载](docs/screenshots/win11-startup.png)

![托盘菜单](docs/screenshots/win11-tray-menu.png)

![截图选区](docs/screenshots/win11-select.png)

![快捷键设置](docs/screenshots/win11-settings.png)

![识别结果校验](docs/screenshots/win11-ocr-result.png)

![pytest 通过](docs/screenshots/win11-tests.png)
