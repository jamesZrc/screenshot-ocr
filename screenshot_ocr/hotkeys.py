"""全局快捷键的解析、显示和录制辅助。"""

from __future__ import annotations

import re
import sys

from pynput import keyboard

_DISPLAY_MAP = {
    "<ctrl>": "Ctrl",
    "<alt>": "Alt",
    "<shift>": "Shift",
    "<cmd>": "Win",
    "<space>": "Space",
    "<enter>": "Enter",
    "<tab>": "Tab",
}
_MAC_DISPLAY_MAP = {**_DISPLAY_MAP, "<alt>": "Option", "<cmd>": "Cmd"}

_MOD_TOKENS = frozenset({"<ctrl>", "<alt>", "<shift>", "<cmd>"})
_FKEY_RE = re.compile(r"^<f(?:[1-9]|1[0-2])>$")


def format_hotkey_display(spec: str) -> str:
    if not spec:
        return ""
    parts = [p for p in spec.split("+") if p]
    display_map = _MAC_DISPLAY_MAP if sys.platform == "darwin" else _DISPLAY_MAP
    out = []
    for p in parts:
        if p in display_map:
            out.append(display_map[p])
        elif p.startswith("<") and p.endswith(">"):
            out.append(p[1:-1].upper())
        else:
            out.append(p.upper())
    return " + ".join(out)


def modifier_hint() -> str:
    """用于录制界面提示的修饰键名称。"""
    if sys.platform == "darwin":
        return "Ctrl/Option/Shift/Cmd"
    return "Ctrl/Alt/Shift/Win"


def mod_token(key) -> str | None:
    mapping = {
        keyboard.Key.ctrl: "<ctrl>",
        keyboard.Key.ctrl_l: "<ctrl>",
        keyboard.Key.ctrl_r: "<ctrl>",
        keyboard.Key.alt: "<alt>",
        keyboard.Key.alt_l: "<alt>",
        keyboard.Key.alt_r: "<alt>",
        keyboard.Key.alt_gr: "<alt>",
        keyboard.Key.shift: "<shift>",
        keyboard.Key.shift_l: "<shift>",
        keyboard.Key.shift_r: "<shift>",
        keyboard.Key.cmd: "<cmd>",
        keyboard.Key.cmd_l: "<cmd>",
        keyboard.Key.cmd_r: "<cmd>",
    }
    return mapping.get(key)


def main_key_token(key) -> str | None:
    if isinstance(key, keyboard.Key):
        if mod_token(key):
            return None
        name = getattr(key, "name", "")
        if name.startswith("f") and name[1:].isdigit():
            try:
                n = int(name[1:])
                if 1 <= n <= 12:
                    return f"<f{n}>"
            except Exception:
                pass
        special = {
            keyboard.Key.space: "<space>",
            keyboard.Key.enter: "<enter>",
            keyboard.Key.tab: "<tab>",
        }
        return special.get(key)

    if isinstance(key, keyboard.KeyCode):
        ch = getattr(key, "char", None)
        if ch and len(ch) == 1 and ch.isalnum():
            return ch.lower()
    return None


def build_hotkey_spec(mods: set[str], main_token: str) -> str:
    order = ["<ctrl>", "<alt>", "<shift>", "<cmd>"]
    parts = [m for m in order if m in mods]
    parts.append(main_token)
    return "+".join(parts)


def is_valid_hotkey(spec: str) -> bool:
    """只检查 pynput 能否解析，不限制修饰键。"""
    try:
        keyboard.HotKey.parse(spec)
        return True
    except Exception:
        return False


def is_safe_hotkey(spec: str) -> bool:
    """检查是否是安全的全局快捷键。

    录制界面要求普通按键必须带修饰键，或单独使用 F1~F12。
    配置加载使用同一规则，避免手工写入单键后导致打字误触发。
    """
    if not spec or not is_valid_hotkey(spec):
        return False

    tokens = [p for p in spec.split("+") if p]
    modifiers = [t for t in tokens if t in _MOD_TOKENS]
    mains = [t for t in tokens if t not in _MOD_TOKENS]
    if len(mains) != 1:
        return False
    if modifiers:
        return True
    return bool(_FKEY_RE.match(mains[0].lower()))
