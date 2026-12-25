# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for ScreenshotOCR (onedir build)."""

import os
import sys
from importlib.metadata import distributions
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, copy_metadata

# 提高递归限制，避免 Paddle/PaddleOCR 复杂依赖触发 RecursionError
sys.setrecursionlimit(20000)

project_root = Path(SPECPATH).parent
icon_path = project_root / "packaging" / "icon.ico"

datas = []
binaries = []
hiddenimports = []

# 完整收集 Paddle / PaddleOCR / PaddleX / ONNX Runtime / OpenVINO
for package in ("paddle", "paddleocr", "paddlex", "onnxruntime", "openvino"):
    pkg_datas, pkg_binaries, pkg_hiddenimports = collect_all(
        package,
        include_py_files=True,
        on_error="warn once",
    )
    datas.extend(pkg_datas)
    binaries.extend(pkg_binaries)
    hiddenimports.extend(pkg_hiddenimports)

# 显式补充运行时需要的模块
hiddenimports.extend([
    "onnxruntime.tools.add_openvino_win_libs",
    "tkinter",
    "tkinter.ttk",
    "tkinter.constants",
    "tkinter.messagebox",
    "tkinter.filedialog",
])

# PaddleX 运行时通过 importlib.metadata 检查可选依赖版本
seen_distributions = set()
for dist in distributions():
    dist_name = dist.metadata.get("Name")
    if not dist_name or dist_name.lower() in seen_distributions:
        continue
    seen_distributions.add(dist_name.lower())
    try:
        datas.extend(copy_metadata(dist_name))
    except Exception:
        pass

# 排除未使用且导入失败的子模块，避免无效递归和警告
excludes = [
    "onnxruntime.transformers",
    "openvino.torch",
    "paddle.tensorrt",
    "paddleocr._doc2md.math",
    "paddlex.inference.serving",
]

a = Analysis(
    [str(project_root / "screen_shot.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # onedir 关键：exe 不内嵌 binaries/datas
    name="ScreenshotOCR",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=os.environ.get("SCREENSHOT_OCR_BUILD_CONSOLE", "0") == "1",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if icon_path.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ScreenshotOCR",
)