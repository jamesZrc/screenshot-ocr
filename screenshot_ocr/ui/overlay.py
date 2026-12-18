"""全屏框选遮罩。"""

from __future__ import annotations

import os
import tkinter as tk

from PIL import ImageGrab


class ScreenshotOverlay(tk.Toplevel):
    def __init__(self, master, on_captured, on_closed):
        super().__init__(master)
        self.on_captured = on_captured
        self.on_closed = on_closed
        self.dpi = int(os.getenv("MY_APP_DPI", "1"))

        self.title("Screenshot Tool")
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.08)
        self.configure(cursor="cross")

        self.canvas = tk.Canvas(self, cursor="cross", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self.start_selection)
        self.canvas.bind("<B1-Motion>", self.track_selection)
        self.canvas.bind("<ButtonRelease-1>", self.end_selection)
        self.bind("<Escape>", self.cancel)

        self.selection = None
        self.start_x = self.start_y = 0
        self.end_x = self.end_y = 0

        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.after(50, self._force_focus)

    def _force_focus(self):
        try:
            self.focus_force()
            self.grab_set()
        except Exception:
            pass

    def start_selection(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.selection is not None:
            try:
                self.canvas.delete(self.selection)
            except Exception:
                pass
        self.selection = self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y, outline="red", width=2
        )

    def track_selection(self, event):
        if self.selection is not None:
            self.canvas.coords(self.selection, self.start_x, self.start_y, event.x, event.y)

    def end_selection(self, event):
        self.end_x = event.x
        self.end_y = event.y

        x1, x2 = sorted((self.start_x, self.end_x))
        y1, y2 = sorted((self.start_y, self.end_y))

        if x2 - x1 < 2 or y2 - y1 < 2:
            self.cancel()
            return

        bbox = (
            self.dpi * x1,
            self.dpi * y1,
            self.dpi * x2,
            self.dpi * y2,
        )

        self.withdraw()
        self.update_idletasks()
        try:
            screenshot = ImageGrab.grab(bbox)
        finally:
            self._close()

        if self.on_captured:
            self.on_captured(screenshot)

    def cancel(self, event=None):
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        if self.on_closed:
            try:
                self.on_closed()
            except Exception:
                pass
