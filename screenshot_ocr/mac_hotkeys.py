"""macOS 原生快捷键监听。

pynput 的 Quartz event tap 在本项目的 Tk 主循环里运行会触发段错误，
因此 macOS 改用 AppKit 的 NSEvent 全局/本地监听。全局监听需要“辅助功能”
权限，但监听本身在 Tk 主事件循环内运行，不会另起事件 taps。
"""

from __future__ import annotations

from typing import Callable

try:
    from AppKit import (
        NSEvent,
        NSEventMaskKeyDown,
        NSEventModifierFlagCommand,
        NSEventModifierFlagControl,
        NSEventModifierFlagOption,
        NSEventModifierFlagShift,
    )
    from ApplicationServices import AXIsProcessTrusted
except Exception:  # pragma: no cover - 仅保证模块可在非 macOS 上导入
    NSEvent = None
    NSEventMaskKeyDown = 0
    NSEventModifierFlagCommand = 0
    NSEventModifierFlagControl = 0
    NSEventModifierFlagOption = 0
    NSEventModifierFlagShift = 0

    def AXIsProcessTrusted() -> bool:
        return False


_MOD_TOKENS = frozenset({"<ctrl>", "<alt>", "<shift>", "<cmd>"})

# macOS 虚拟键码到项目快捷键 token 的映射（US/ABC 键盘布局）。
_KEYCODE_TO_MAIN = {
    0: "a",
    1: "s",
    2: "d",
    3: "f",
    4: "h",
    5: "g",
    6: "z",
    7: "x",
    8: "c",
    9: "v",
    11: "b",
    12: "q",
    13: "w",
    14: "e",
    15: "r",
    16: "y",
    17: "t",
    18: "1",
    19: "2",
    20: "3",
    21: "4",
    22: "6",
    23: "5",
    24: "=",
    25: "9",
    26: "7",
    27: "-",
    28: "8",
    29: "0",
    30: "]",
    31: "o",
    32: "u",
    33: "[",
    34: "i",
    35: "p",
    36: "<enter>",
    37: "l",
    38: "j",
    39: "'",
    40: "k",
    41: ";",
    42: "\\",
    43: ",",
    44: "/",
    45: "n",
    46: "m",
    47: ".",
    48: "<tab>",
    49: "<space>",
    50: "`",
    76: "<enter>",
    96: "<f5>",
    97: "<f6>",
    98: "<f7>",
    99: "<f3>",
    100: "<f8>",
    101: "<f9>",
    103: "<f11>",
    109: "<f10>",
    111: "<f12>",
    118: "<f4>",
    120: "<f2>",
    122: "<f1>",
}

_recording_active = False


def set_recording_active(active: bool) -> None:
    global _recording_active
    _recording_active = bool(active)


def _normalize_main(token: str) -> str:
    token = token.strip().lower()
    if len(token) == 1:
        return token.lower()
    return token


def spec_to_components(spec: str) -> tuple[frozenset[str], str]:
    """将 ``<alt>+s`` 这样的配置拆成修饰键集合与主键。"""
    if not spec:
        raise ValueError("快捷键为空")
    mods: set[str] = set()
    main = None
    for raw in spec.split("+"):
        token = raw.strip().lower()
        if not token:
            continue
        if token in _MOD_TOKENS:
            mods.add(token)
        elif main is None:
            main = _normalize_main(token)
        else:
            raise ValueError(f"快捷键包含多个主键: {spec!r}")
    if main is None:
        raise ValueError(f"快捷键缺少主键: {spec!r}")
    return frozenset(mods), main


def event_components(event) -> tuple[frozenset[str], str | None, int]:
    """从 NSEvent 中读取当前修饰键、主键 token 和键码。"""
    flags = event.modifierFlags()
    mods: set[str] = set()
    if flags & NSEventModifierFlagControl:
        mods.add("<ctrl>")
    if flags & NSEventModifierFlagOption:
        mods.add("<alt>")
    if flags & NSEventModifierFlagShift:
        mods.add("<shift>")
    if flags & NSEventModifierFlagCommand:
        mods.add("<cmd>")
    keycode = int(event.keyCode())
    return frozenset(mods), _KEYCODE_TO_MAIN.get(keycode), keycode


def _is_repeat(event) -> bool:
    try:
        return bool(event.isARepeat())
    except Exception:
        return False


class MacGlobalHotKey:
    """在 Tk 主循环中监听一个全局快捷键。"""

    def __init__(self, spec: str, callback: Callable[[], None]):
        self.spec = spec
        self.callback = callback
        self._mods, self._main = spec_to_components(spec)
        self._global_monitor = None
        self._local_monitor = None

    def start(self) -> None:
        if NSEvent is None:
            raise RuntimeError("AppKit (pyobjc) 不可用")
        if not AXIsProcessTrusted():
            raise RuntimeError("需要辅助功能权限才能监听全局快捷键")

        try:
            self._global_monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                NSEventMaskKeyDown,
                self._handle_global,
            )
            if self._global_monitor is None:
                raise RuntimeError("系统未允许注册全局快捷键监听")
            self._local_monitor = NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
                NSEventMaskKeyDown,
                self._handle_local,
            )
        except Exception:
            self.stop()
            raise

    def stop(self) -> None:
        if self._global_monitor is not None:
            try:
                NSEvent.removeMonitor_(self._global_monitor)
            except Exception:
                pass
            self._global_monitor = None
        if self._local_monitor is not None:
            try:
                NSEvent.removeMonitor_(self._local_monitor)
            except Exception:
                pass
            self._local_monitor = None

    def _matches(self, event) -> bool:
        if _recording_active or _is_repeat(event):
            return False
        mods, main, _ = event_components(event)
        return main == self._main and mods == self._mods

    def _handle_global(self, event):
        if self._matches(event):
            try:
                self.callback()
            except Exception:
                pass

    def _handle_local(self, event):
        if self._matches(event):
            try:
                self.callback()
            except Exception:
                pass
            return None
        return event


class MacKeyRecorder:
    """录制快捷键时临时监听 NSEvent；由设置窗口调用。"""

    def __init__(self, callback: Callable[[frozenset[str], str | None, bool], None]):
        self.callback = callback
        self._global_monitor = None
        self._local_monitor = None

    def start(self) -> None:
        if NSEvent is None:
            raise RuntimeError("AppKit (pyobjc) 不可用")
        set_recording_active(True)
        try:
            self._global_monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                NSEventMaskKeyDown,
                self._handle_global,
            )
            self._local_monitor = NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
                NSEventMaskKeyDown,
                self._handle_local,
            )
        except Exception:
            self.stop()
            raise

    def stop(self) -> None:
        if self._global_monitor is not None:
            try:
                NSEvent.removeMonitor_(self._global_monitor)
            except Exception:
                pass
            self._global_monitor = None
        if self._local_monitor is not None:
            try:
                NSEvent.removeMonitor_(self._local_monitor)
            except Exception:
                pass
            self._local_monitor = None
        set_recording_active(False)

    def _handle(self, event) -> None:
        if _is_repeat(event):
            return
        mods, main, keycode = event_components(event)
        self.callback(mods, main, keycode == 53)

    def _handle_global(self, event):
        self._handle(event)

    def _handle_local(self, event):
        self._handle(event)
        return None
