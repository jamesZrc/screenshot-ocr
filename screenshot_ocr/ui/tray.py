"""系统托盘图标与菜单。"""

from __future__ import annotations

import sys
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

_TIER_LABELS = {
    "medium": "Medium（高精度）",
    "small": "Small（均衡，默认）",
    "tiny": "Tiny（最快）",
}

_RUNTIME_LABELS = {
    "auto": "自动选择（优先 ONNX Runtime）",
    "onnxruntime-openvino": "onnxruntime-openvino",
    "onnxruntime": "onnxruntime",
    "onnxruntime-cpu": "onnxruntime-cpu",
    "paddle": "paddle",
}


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


def start_tray_icon(
    on_capture,
    on_settings,
    on_quit,
    on_select_tier,
    on_select_runtime,
    get_config,
    get_model_state,
    get_runtime_options,
):
    if pystray is None:
        log("未安装 pystray，跳过系统托盘图标。")
        return None

    image = _load_tray_icon_image()

    def capture_text(item):
        return f"截图识别 ({format_hotkey_display(get_config()['capture'])})"

    def model_status_text(item):
        state = get_model_state()
        if state.get("switching"):
            return (
                f"正在切换：{state.get('requested_tier')} / "
                f"{state.get('requested_runtime')}"
            )
        tier = state.get("tier") or "?"
        effective = state.get("effective_runtime")
        requested = state.get("requested_runtime") or "?"
        if not effective:
            return f"当前：{tier} / {requested}"
        if state.get("fallback"):
            return f"当前：{tier} / {effective}（{requested} 回退）"
        return f"当前：{tier} / {effective}"

    def tier_action(tier):
        def action(icon, item):
            on_select_tier(tier)

        return action

    def tier_checked(tier):
        def checked(item):
            return get_model_state().get("requested_tier") == tier

        return checked

    def tier_item(tier, label):
        return TrayMenuItem(
            label,
            tier_action(tier),
            checked=tier_checked(tier),
            radio=True,
        )

    tier_menu = pystray.Menu(*(tier_item(tier, label) for tier, label in _TIER_LABELS.items()))

    def runtime_action(runtime):
        def action(icon, item):
            on_select_runtime(runtime)

        return action

    def runtime_checked(runtime):
        def checked(item):
            return get_model_state().get("requested_runtime") == runtime

        return checked

    runtime_items = []
    for opt in get_runtime_options():
        runtime = opt["id"]
        label = _RUNTIME_LABELS.get(runtime, runtime)
        if not opt.get("available"):
            reason = opt.get("reason") or "不可用"
            label = f"{label}（{reason}）"
        runtime_items.append(
            TrayMenuItem(
                label,
                runtime_action(runtime),
                checked=runtime_checked(runtime),
                radio=True,
                enabled=bool(opt.get("available")),
            )
        )
    runtime_menu = pystray.Menu(*runtime_items)

    menu = pystray.Menu(
        TrayMenuItem(capture_text, lambda icon, item: on_capture(), default=True),
        TrayMenuItem("设置快捷键...", lambda icon, item: on_settings()),
        pystray.Menu.SEPARATOR,
        TrayMenuItem(model_status_text, None, enabled=False),
        pystray.Menu.SEPARATOR,
        TrayMenuItem("识别模型设置", tier_menu),
        TrayMenuItem("模型运行方式", runtime_menu),
        pystray.Menu.SEPARATOR,
        TrayMenuItem("退出", lambda icon, item: on_quit()),
    )

    icon = pystray.Icon(
        "ScreenshotOCR",
        image,
        "截图文字识别",
        menu,
    )

    if sys.platform == "darwin":
        try:
            # macOS 的 NSStatusItem 必须由主线程持有；Tk 的 mainloop
            # 负责处理 AppKit 事件，因此这里不能像 Windows 一样丢到后台线程。
            icon.run_detached()
            log("系统托盘图标已启动。")
        except Exception as e:
            log(f"托盘图标启动异常: {e}")
        return icon

    def run_icon():
        try:
            icon.run()
        except Exception as e:
            log(f"托盘图标运行异常: {e}")

    threading.Thread(target=run_icon, daemon=True).start()
    log("系统托盘图标已启动。")
    return icon
