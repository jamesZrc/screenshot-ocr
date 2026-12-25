import sys

from pynput import keyboard

from screenshot_ocr import hotkeys


def test_format_hotkey_display():
    alt = "Option" if sys.platform == "darwin" else "Alt"
    cmd = "Cmd" if sys.platform == "darwin" else "Win"
    assert hotkeys.format_hotkey_display("") == ""
    assert hotkeys.format_hotkey_display("<alt>+s") == f"{alt} + S"
    assert hotkeys.format_hotkey_display("<ctrl>+<alt>+<f9>") == f"Ctrl + {alt} + F9"
    assert hotkeys.format_hotkey_display("<cmd>+<space>") == f"{cmd} + Space"


def test_build_hotkey_spec_orders_modifiers():
    assert hotkeys.build_hotkey_spec({"<shift>", "<ctrl>"}, "a") == "<ctrl>+<shift>+a"
    assert hotkeys.build_hotkey_spec(set(), "<f12>") == "<f12>"
    assert (
        hotkeys.build_hotkey_spec({"<cmd>", "<alt>", "<ctrl>", "<shift>"}, "s")
        == "<ctrl>+<alt>+<shift>+<cmd>+s"
    )


def test_modifier_tokens():
    assert hotkeys.mod_token(keyboard.Key.ctrl) == "<ctrl>"
    assert hotkeys.mod_token(keyboard.Key.ctrl_l) == "<ctrl>"
    assert hotkeys.mod_token(keyboard.Key.alt_r) == "<alt>"
    assert hotkeys.mod_token(keyboard.Key.shift) == "<shift>"
    assert hotkeys.mod_token(keyboard.Key.cmd) == "<cmd>"
    assert hotkeys.mod_token(keyboard.KeyCode.from_char("a")) is None


def test_main_key_tokens():
    assert hotkeys.main_key_token(keyboard.Key.f9) == "<f9>"
    assert hotkeys.main_key_token(keyboard.Key.space) == "<space>"
    assert hotkeys.main_key_token(keyboard.Key.ctrl) is None
    assert hotkeys.main_key_token(keyboard.Key.esc) is None
    assert hotkeys.main_key_token(keyboard.KeyCode.from_char("a")) == "a"
    assert hotkeys.main_key_token(keyboard.KeyCode.from_char("1")) == "1"


def test_valid_hotkeys():
    assert hotkeys.is_valid_hotkey("<ctrl>+<alt>+s")
    assert hotkeys.is_valid_hotkey("<alt>+<f9>")
    assert not hotkeys.is_valid_hotkey("<not-a-real-key>")


def test_safe_hotkeys_require_modifier_or_function_key():
    assert hotkeys.is_safe_hotkey("<alt>+s")
    assert hotkeys.is_safe_hotkey("<ctrl>+<alt>+o")
    assert hotkeys.is_safe_hotkey("<f9>")
    assert hotkeys.is_safe_hotkey("<alt>+<f9>")

    assert not hotkeys.is_safe_hotkey("s")
    assert not hotkeys.is_safe_hotkey("<ctrl>")
    assert not hotkeys.is_safe_hotkey("<not-a-real-key>")
    assert not hotkeys.is_safe_hotkey("<ctrl>+a+b")
