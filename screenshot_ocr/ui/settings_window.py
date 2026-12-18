"""快捷键设置窗口。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from pynput import keyboard

from ..config import DEFAULT_CONFIG
from ..hotkeys import (
    build_hotkey_spec,
    format_hotkey_display,
    is_valid_hotkey,
    main_key_token,
    mod_token,
)


class SettingsWindow(tk.Toplevel):
    """录制并校验截图/退出快捷键；保存与关闭后的动作由外部回调处理。"""

    def __init__(self, master, config: dict, on_save, on_closed):
        super().__init__(master)
        self._on_save = on_save
        self._on_closed = on_closed
        self._closed = False

        self._cap_listener = None
        self._cap_target = None
        self._cap_mods: set[str] = set()
        self._cap_done = False

        self._edit_cfg = {
            "capture": config["capture"],
            "quit": config["quit"],
        }

        self.title("设置快捷键")
        self.resizable(False, False)
        self.attributes("-topmost", True)

        w, h = 430, 240
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text="快捷键设置",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        self._cap_var = tk.StringVar(value=format_hotkey_display(self._edit_cfg["capture"]))
        self._quit_var = tk.StringVar(value=format_hotkey_display(self._edit_cfg["quit"]))
        self._hint_var = tk.StringVar(
            value="点击“录制”后按下新快捷键组合，例如 Alt + S / Ctrl + Alt + O / F9。"
        )

        ttk.Label(frame, text="截图识别快捷键：").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Label(frame, textvariable=self._cap_var, width=20).grid(
            row=1, column=1, sticky="w", padx=8
        )
        ttk.Button(
            frame,
            text="录制",
            command=lambda: self._start_capture("capture"),
        ).grid(row=1, column=2, sticky="e")

        ttk.Label(frame, text="退出程序快捷键：").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Label(frame, textvariable=self._quit_var, width=20).grid(
            row=2, column=1, sticky="w", padx=8
        )
        ttk.Button(
            frame,
            text="录制",
            command=lambda: self._start_capture("quit"),
        ).grid(row=2, column=2, sticky="e")

        ttk.Label(
            frame,
            textvariable=self._hint_var,
            wraplength=390,
            foreground="#666666",
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(12, 12))

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=4, column=0, columnspan=3, sticky="e")

        ttk.Button(btn_row, text="恢复默认", command=self._reset_default).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(btn_row, text="保存", command=self._save).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="取消", command=self._cancel).pack(side="left")

        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.after(50, self._grab_and_focus)

    # ---------------- 窗口焦点 ----------------
    def _grab_and_focus(self):
        try:
            self.focus_force()
            self.grab_set()
        except Exception:
            pass

    # ---------------- 录制 ----------------
    def _stop_capture_listener(self):
        self._cap_done = True
        lis = self._cap_listener
        self._cap_listener = None
        self._cap_target = None
        self._cap_mods = set()
        if lis is not None:
            try:
                lis.stop()
            except Exception:
                pass

    def _finish_capture_ui(self, target, spec):
        self._stop_capture_listener()
        if target == "capture":
            self._edit_cfg["capture"] = spec
            self._cap_var.set(format_hotkey_display(spec))
        elif target == "quit":
            self._edit_cfg["quit"] = spec
            self._quit_var.set(format_hotkey_display(spec))
        self._hint_var.set(f"已录制：{format_hotkey_display(spec)}，点击“保存”生效。")

    def _cancel_recording_ui(self):
        self._stop_capture_listener()
        self._hint_var.set("已取消录制。")

    def _warn_need_modifier(self):
        self._hint_var.set("普通按键需搭配至少一个修饰键（Ctrl/Alt/Shift/Win），或使用 F1~F12。")

    def _warn_unsupported_combo(self):
        self._hint_var.set("不支持的快捷键组合，请重试。")

    def _start_capture(self, target):
        self._stop_capture_listener()
        self._cap_target = target
        self._cap_mods = set()
        self._cap_done = False
        self._hint_var.set("正在录制，请按下快捷键组合（按 Esc 取消录制）...")

        def on_press(key):
            if self._cap_done:
                return

            mt = mod_token(key)
            if mt:
                self._cap_mods.add(mt)
                return

            if key == keyboard.Key.esc and not self._cap_mods:
                self._cap_done = True
                self.after(0, self._cancel_recording_ui)
                return

            main_tok = main_key_token(key)
            if not main_tok:
                return

            mods = set(self._cap_mods)
            if not mods and not main_tok.startswith("<f"):
                self.after(0, self._warn_need_modifier)
                return

            spec = build_hotkey_spec(mods, main_tok)
            if not is_valid_hotkey(spec):
                self.after(0, self._warn_unsupported_combo)
                return

            self._cap_done = True
            t = self._cap_target
            self.after(0, lambda: self._finish_capture_ui(t, spec))

        def on_release(key):
            mt = mod_token(key)
            if mt:
                self._cap_mods.discard(mt)

        lis = keyboard.Listener(on_press=on_press, on_release=on_release)
        lis.daemon = True
        lis.start()
        self._cap_listener = lis

    # ---------------- 操作 ----------------
    def _reset_default(self):
        self._stop_capture_listener()
        self._edit_cfg["capture"] = DEFAULT_CONFIG["capture"]
        self._edit_cfg["quit"] = DEFAULT_CONFIG["quit"]
        self._cap_var.set(format_hotkey_display(self._edit_cfg["capture"]))
        self._quit_var.set(format_hotkey_display(self._edit_cfg["quit"]))
        self._hint_var.set("已恢复默认快捷键，点击“保存”生效。")

    def _save(self):
        if self._edit_cfg["capture"] == self._edit_cfg["quit"]:
            messagebox.showwarning(
                "快捷键冲突",
                "截图快捷键和退出快捷键不能相同，请重新设置。",
                parent=self,
            )
            return

        if not (
            is_valid_hotkey(self._edit_cfg["capture"])
            and is_valid_hotkey(self._edit_cfg["quit"])
        ):
            messagebox.showwarning(
                "快捷键无效",
                "存在无效的快捷键组合，请重新录制。",
                parent=self,
            )
            return

        self._on_save(dict(self._edit_cfg))
        self._close()

    def _cancel(self):
        self._close()

    def _close(self, notify: bool = True):
        if self._closed:
            return
        self._closed = True
        self._stop_capture_listener()
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        if notify and self._on_closed:
            try:
                self._on_closed()
            except Exception:
                pass

    def force_close(self):
        """程序退出时使用：销毁窗口，但不通知外部重启热键。"""
        self._close(notify=False)
