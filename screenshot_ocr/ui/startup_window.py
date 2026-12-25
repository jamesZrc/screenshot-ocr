"""启动进度窗口。"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk

_UI_FONT = "PingFang SC" if sys.platform == "darwin" else "Microsoft YaHei UI"


class StartupWindow:
    def __init__(self, master, on_close, scale: float = 1.0):
        self.win = tk.Toplevel(master)
        self.win.title("截图文字识别 - 启动中")
        self.win.resizable(False, False)
        self.win.attributes("-topmost", True)

        w, h = int(470 * scale), int(195 * scale)
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")

        frame = ttk.Frame(self.win, padding=16)
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text="截图文字识别 (PaddleOCR PP-OCRv6)",
            font=(_UI_FONT, 11, "bold"),
        ).pack(anchor="w")

        self.status_var = tk.StringVar(value="正在初始化...")
        ttk.Label(
            frame,
            textvariable=self.status_var,
            wraplength=int(420 * scale),
            justify="left",
        ).pack(anchor="w", pady=(10, 8))

        self.progress = ttk.Progressbar(
            frame,
            mode="indeterminate",
            length=int(420 * scale),
        )
        self.progress.pack(anchor="w", pady=(0, 10))
        self.progress.start(12)

        note = (
            "macOS 使用系统原生截图选区，支持多显示器"
            if sys.platform == "darwin"
            else "支持多显示器：鼠标在哪块屏，遮罩就出现在哪块屏"
        )
        ttk.Label(
            frame,
            text=note,
            foreground="#777777",
        ).pack(anchor="w")

        self.win.protocol("WM_DELETE_WINDOW", on_close)

    def set_status(self, text: str):
        self.status_var.set(text)

    def set_ready(self, text: str):
        self.status_var.set(text)
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress["value"] = 100
        self.win.title("截图文字识别 - 已就绪")

    def show_error(self, text: str):
        self.status_var.set(text)
        self.progress.stop()
        messagebox.showerror("启动失败", text, parent=self.win)

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
