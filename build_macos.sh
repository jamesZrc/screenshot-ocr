#!/usr/bin/env bash
# macOS 原生 .app 构建脚本（仅 Intel macOS 12+ 验证）。
# 产物不是自包含应用：它通过原生启动器运行仓库内 .venv 的 Python。
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="${APP_DIR:-$ROOT_DIR/dist/ScreenshotOCR.app}"
MACOS_DIR="$ROOT_DIR/packaging/macos"
PYTHON_BIN="$ROOT_DIR/.venv/bin/python"

if [ ! -x "$PYTHON_BIN" ]; then
  echo "找不到 $PYTHON_BIN；请先在仓库根目录创建 .venv 并安装 requirements-macos.txt。" >&2
  exit 1
fi
if [ ! -x /usr/bin/clang ] || [ ! -x /usr/bin/sips ]; then
  echo "需要 Xcode Command Line Tools（clang）和 sips。" >&2
  exit 1
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "编译原生启动器..."
/usr/bin/clang -fobjc-arc -framework Foundation \
  -DSCREENSHOT_OCR_ROOT="\"$ROOT_DIR\"" \
  -o "$TMP_DIR/ScreenshotOCR" "$MACOS_DIR/launcher.m"

echo "组装 app bundle: $APP_DIR"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"
cp "$MACOS_DIR/Info.plist" "$APP_DIR/Contents/Info.plist"
cp "$TMP_DIR/ScreenshotOCR" "$APP_DIR/Contents/MacOS/ScreenshotOCR"
chmod +x "$APP_DIR/Contents/MacOS/ScreenshotOCR"
printf 'APPL????' > "$APP_DIR/Contents/PkgInfo"
/usr/bin/sips -s format icns "$ROOT_DIR/packaging/icon.ico" \
  --out "$APP_DIR/Contents/Resources/icon.icns" >/dev/null

/usr/bin/plutil -lint "$APP_DIR/Contents/Info.plist" >/dev/null
/usr/bin/codesign --force --deep --sign - "$APP_DIR" >/dev/null 2>&1 || true
/usr/bin/codesign --verify --deep --strict "$APP_DIR" >/dev/null 2>&1 || true

echo "构建完成：$APP_DIR"
echo "安装：复制整个 ScreenshotOCR.app 到 /Applications，首次运行后在系统设置中"
echo "授予“辅助功能”和“屏幕录制”权限，然后重新打开应用。"
