"""系统托盘图标与菜单。"""

from __future__ import annotations

import threading

from PIL import Image, ImageDraw

from .. import paths
from ..hotkeys import format_hotkey_display
from ..logger import log

try:
    import pystray
    from pystray import MenuItem as TrayMenuItem
except ImportError:
    pystray = None
    TrayMenuItem = None


def _load_tray_icon_image():
    for p in paths.tray_icon_candidates():
        try:
            if p.exists():
                return Image.open(p)
        except Exception:
            pass

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(32, 119, 255, 255))
    draw.rectangle((16, 18, 48, 44), outline=(255, 255, 255, 255), width=3)
    draw.line((22, 28, 42, 28), fill=(255, 255, 255, 255), width=3)
    draw.line((22, 36, 36, 36), fill=(255, 255, 255, 255), width=3)
    return img


def start_tray_icon(on_capture, on_settings, on_quit, get_config):
    if pystray is None:
        log("未安装 pystray，跳过系统托盘图标。")
        return None

    image = _load_tray_icon_image()

    def capture_text(item):
        return f"截图识别 ({format_hotkey_display(get_config()['capture'])})"

    def quit_text(item):
        return f"退出 ({format_hotkey_display(get_config()['quit'])})"

    menu = pystray.Menu(
        TrayMenuItem(capture_text, lambda icon, item: on_capture(), default=True),
        TrayMenuItem("设置快捷键...", lambda icon, item: on_settings()),
        pystray.Menu.SEPARATOR,
        TrayMenuItem(quit_text, lambda icon, item: on_quit()),
    )

    icon = pystray.Icon(
        "ScreenshotOCR",
        image,
        "截图文字识别",
        menu,
    )

    def run_icon():
        try:
            icon.run()
        except Exception as e:
            log(f"托盘图标运行异常: {e}")

    threading.Thread(target=run_icon, daemon=True).start()
    log("系统托盘图标已启动。")
    return icon
