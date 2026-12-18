# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the standalone ScreenshotOCR executable."""

import os
from importlib.metadata import distributions
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, copy_metadata

import sys
sys.setrecursionlimit(20000)

project_root = Path(SPECPATH).parent
icon_path = project_root / "packaging" / "icon.ico"

datas = []
binaries = []
hiddenimports = []

# PaddleX loads inference modules and configuration files dynamically, so they
# must be collected explicitly. The PyInstaller hook for onnxruntime only
# collects its native libraries; collecting the whole package also includes
# the Python modules used by PaddleX's ONNX Runtime engine.
for package in ("paddle", "paddleocr", "paddlex", "onnxruntime", "openvino"):
    pkg_datas, pkg_binaries, pkg_hiddenimports = collect_all(
        package,
        include_py_files=True,
        on_error="warn once",
    )
    datas.extend(pkg_datas)
    binaries.extend(pkg_binaries)
    hiddenimports.extend(pkg_hiddenimports)

# PaddleX checks optional dependency versions through importlib.metadata at
# runtime. Freeze the metadata too, otherwise decorators such as
# @class_requires_deps("opencv-contrib-python") fail in a frozen build.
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

a = Analysis(
    [str(project_root / "screen_shot.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ScreenshotOCR",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=os.environ.get("SCREENSHOT_OCR_BUILD_CONSOLE", "0") == "1",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if icon_path.exists() else None,
)
