"""多显示器/高 DPI 选区遮罩。"""

from __future__ import annotations

import ctypes
import os
import tkinter as tk

from ..logger import log
from ..screen import (
    flush_compositor,
    get_cursor_pos,
    get_overlay_rect,
    grab_screen_region,
)


class ScreenshotOverlay(tk.Toplevel):
    def __init__(self, master, on_captured, on_closed):
        super().__init__(master)
        self.on_captured = on_captured
        self.on_closed = on_closed

        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.08)
        self.configure(bg="black")

        self.canvas = tk.Canvas(self, cursor="cross", highlightthickness=0, bg="black")
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self.start_selection)
        self.canvas.bind("<B1-Motion>", self.track_selection)
        self.canvas.bind("<ButtonRelease-1>", self.end_selection)
        self.canvas.bind("<ButtonPress-3>", self.cancel)
        self.bind("<Escape>", self.cancel)

        self.selection = None
        self.start_root = (0, 0)
        self.end_root = (0, 0)
        self.overlay_rect = get_overlay_rect()
        self._focus_after = None
        self._show_after = self.after(10, self._show_overlay)

    def _show_overlay(self):
        self._show_after = None
        try:
            ox, oy, ow, oh = self.overlay_rect

            if os.name == "nt":
                self.geometry(f"{ow}x{oh}+0+0")
                self.deiconify()
                self.update_idletasks()

                hwnd = self.winfo_id()
                user32 = ctypes.windll.user32
                user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
                user32.GetAncestor.restype = ctypes.c_void_p
                root_hwnd = user32.GetAncestor(ctypes.c_void_p(hwnd), 2)  # GA_ROOT
                target_hwnd = root_hwnd or hwnd

                HWND_TOPMOST = -1
                SWP_SHOWWINDOW = 0x0040

                user32.SetWindowPos.argtypes = [
                    ctypes.c_void_p,
                    ctypes.c_void_p,
                    ctypes.c_int,
                    ctypes.c_int,
                    ctypes.c_int,
                    ctypes.c_int,
                    ctypes.c_uint,
                ]
                user32.SetWindowPos.restype = ctypes.c_bool
                user32.SetWindowPos(
                    ctypes.c_void_p(target_hwnd),
                    ctypes.c_void_p(HWND_TOPMOST),
                    int(ox),
                    int(oy),
                    int(ow),
                    int(oh),
                    SWP_SHOWWINDOW,
                )
            else:
                self.geometry(f"{ow}x{oh}+{ox}+{oy}")
                self.deiconify()

            self.lift()
            self.focus_force()
            self.grab_set()
            self.focus_set()
            self._focus_after = self.after(20, self._reassert_focus)
        except Exception as e:
            log(f"显示遮罩失败: {e}")
            try:
                self.deiconify()
            except Exception:
                pass

    def _reassert_focus(self):
        self._focus_after = None
        try:
            self.lift()
            self.focus_force()
            self.grab_set()
            self.focus_set()
        except Exception:
            pass

    def _clamp_root_point(self, rx, ry):
        ox, oy, ow, oh = self.overlay_rect
        rx = min(max(rx, ox), ox + ow - 1)
        ry = min(max(ry, oy), oy + oh - 1)
        return rx, ry

    def _canvas_point_from_root(self, rx, ry):
        rx, ry = self._clamp_root_point(rx, ry)
        ox, oy, _, _ = self.overlay_rect
        return rx - ox, ry - oy

    def start_selection(self, event):
        self.start_root = get_cursor_pos()
        x, y = self._canvas_point_from_root(*self.start_root)
        if self.selection is not None:
            try:
                self.canvas.delete(self.selection)
            except Exception:
                pass
        self.selection = self.canvas.create_rectangle(x, y, x, y, outline="red", width=2)

    def track_selection(self, event):
        if self.selection is None:
            return
        sx, sy = self._canvas_point_from_root(*self.start_root)
        cx, cy = self._canvas_point_from_root(*get_cursor_pos())
        self.canvas.coords(self.selection, sx, sy, cx, cy)

    def end_selection(self, event):
        self.end_root = get_cursor_pos()
        x1, x2 = sorted((self.start_root[0], self.end_root[0]))
        y1, y2 = sorted((self.start_root[1], self.end_root[1]))

        if x2 - x1 < 2 or y2 - y1 < 2:
            self.cancel()
            return

        self.withdraw()
        self.update_idletasks()
        flush_compositor()

        screenshot = None
        try:
            screenshot = grab_screen_region(x1, y1, x2, y2)
        except Exception as e:
            log(f"抓取屏幕区域失败: {e}")
        finally:
            self._close()

        if screenshot is not None and self.on_captured:
            self.on_captured(screenshot)

    def cancel(self, event=None):
        self._close()

    def _close(self):
        for attr in ("_focus_after", "_show_after"):
            after_id = getattr(self, attr, None)
            if after_id:
                try:
                    self.after_cancel(after_id)
                except Exception:
                    pass
                setattr(self, attr, None)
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
