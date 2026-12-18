"""应用编排：热键、托盘、窗口、OCR 与剪贴板的组装。"""

from __future__ import annotations

import ctypes
import os
import queue
import sys
import threading
import time
import tkinter as tk

import clipboard as clip
from pynput import keyboard

from .config import DEFAULT_CONFIG, load_config, save_config
from .hotkeys import format_hotkey_display
from .logger import log
from .ocr import get_ocr, recognize_text
from .singleton import ensure_single_instance
from .ui.overlay import ScreenshotOverlay
from .ui.settings_window import SettingsWindow
from .ui.startup_window import StartupWindow
from .ui.tray import start_tray_icon


def _copy_to_clipboard(text: str):
    last_err = None
    for _ in range(3):
        try:
            clip.copy(text)
            return
        except Exception as e:
            last_err = e
            time.sleep(0.1)
    raise RuntimeError(f"写入剪贴板失败: {last_err}")


class ScreenshotApp:
    def __init__(self):
        self.capture_trigger = threading.Event()
        self.quit_trigger = threading.Event()
        self.settings_trigger = threading.Event()

        self.overlay = None
        self.settings_window = None
        self.listener = None
        self.tray_icon = None
        self.splash = None

        self.config = load_config()

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("ScreenshotOCR Background")

        self._ocr_busy = threading.Lock()
        self._status_queue: queue.Queue = queue.Queue()
        self._closing = False
        self._started = False
        self._ready_at = None

    # ---------------- 启动/退出 ----------------
    def run(self):
        self.splash = StartupWindow(self.root, on_close=self.request_quit)
        threading.Thread(target=self._init_worker, daemon=True).start()
        self.root.after(80, self._poll_startup)

        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            pass

    def _init_worker(self):
        try:
            def cb(msg):
                self._status_queue.put(("status", msg))

            if not ensure_single_instance(status_cb=cb):
                self._status_queue.put(
                    ("error", "无法接管单例：旧实例可能无法关闭，或存在同名进程冲突。")
                )
                return

            get_ocr(status_cb=cb)
            cfg = self.config
            self._status_queue.put(
                (
                    "ready",
                    "模型加载完成，即将转入后台常驻\n"
                    f"按 {format_hotkey_display(cfg['capture'])} 开始截图识别，"
                    f"Esc 取消选区，{format_hotkey_display(cfg['quit'])} 退出",
                )
            )
        except Exception as e:
            log(f"启动异常: {e}")
            self._status_queue.put(("error", f"启动失败：{e}"))

    def _poll_startup(self):
        if self._closing:
            return

        try:
            while True:
                kind, msg = self._status_queue.get_nowait()
                log(f"[UI] {msg}")

                if kind == "status":
                    self.splash.set_status(msg)

                elif kind == "ready":
                    self.splash.set_ready(msg)
                    self._ready_at = time.time()

                elif kind == "error":
                    self.splash.show_error(msg)
                    self.splash.close()
                    self.request_quit()
                    return

        except queue.Empty:
            pass

        if self._ready_at is not None and not self._started:
            if time.time() - self._ready_at >= 1.5:
                self._finish_startup()
                return

        self.root.after(80, self._poll_startup)

    def _finish_startup(self):
        self._started = True
        self.splash.close()

        self.root.withdraw()

        # 启动托盘图标 + 全局热键
        self.tray_icon = start_tray_icon(
            on_capture=self.capture_trigger.set,
            on_settings=self.settings_trigger.set,
            on_quit=self.quit_trigger.set,
            get_config=lambda: self.config,
        )
        self._start_hotkey_listener()

        self.root.after(50, self._poll_runtime)
        log("启动完成，进入后台常驻并显示托盘图标。")

    def request_quit(self):
        if self._closing:
            return
        self._closing = True

        try:
            if self.tray_icon is not None:
                self.tray_icon.stop()
        except Exception:
            pass

        self._stop_hotkey_listener()

        try:
            swin = self.settings_window
            if swin is not None and swin.winfo_exists():
                swin.force_close()
            self.settings_window = None
        except Exception:
            pass

        try:
            overlay = self.overlay
            if overlay is not None and overlay.winfo_exists():
                overlay.destroy()
        except Exception:
            pass

        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    # ---------------- 热键 ----------------
    def _stop_hotkey_listener(self):
        lis = self.listener
        self.listener = None
        if lis is not None:
            try:
                lis.stop()
            except Exception:
                pass

    def _start_hotkey_listener(self):
        self._stop_hotkey_listener()
        cfg = self.config
        if cfg["capture"] == cfg["quit"]:
            log("截图快捷键与退出快捷键不能相同，已恢复默认。")
            cfg = dict(DEFAULT_CONFIG)
            self.config = cfg
            save_config(cfg)

        def on_capture():
            try:
                self.capture_trigger.set()
            except Exception:
                pass

        def on_quit():
            try:
                self.quit_trigger.set()
            except Exception:
                pass

        try:
            lis = keyboard.GlobalHotKeys(
                {
                    cfg["capture"]: on_capture,
                    cfg["quit"]: on_quit,
                }
            )
            lis.daemon = True
            lis.start()
            self.listener = lis
            log(
                f"全局快捷键已启动：截图={format_hotkey_display(cfg['capture'])}, "
                f"退出={format_hotkey_display(cfg['quit'])}"
            )
        except Exception as e:
            log(f"启动全局快捷键失败: {e}")

    # ---------------- 设置窗口 ----------------
    def _open_settings_window(self):
        existing = self.settings_window
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return
            except Exception:
                self.settings_window = None

        # 打开设置时暂停全局热键，避免录制过程中触发
        self._stop_hotkey_listener()

        self.settings_window = SettingsWindow(
            self.root,
            config=self.config,
            on_save=self._save_settings,
            on_closed=self._settings_window_closed,
        )

    def _save_settings(self, cfg: dict):
        self.config = dict(cfg)
        save_config(self.config)

        try:
            if self.tray_icon is not None:
                self.tray_icon.update_menu()
        except Exception:
            pass

        log("快捷键设置已更新并生效。")

    def _settings_window_closed(self):
        self.settings_window = None
        self._start_hotkey_listener()

    # ---------------- 截图/OCR ----------------
    def _open_screenshot_overlay(self):
        if self.overlay is not None:
            try:
                if self.overlay.winfo_exists():
                    return
            except Exception:
                self.overlay = None

        self.overlay = ScreenshotOverlay(
            self.root,
            on_captured=self._on_image_captured,
            on_closed=self._on_overlay_closed,
        )

    def _on_overlay_closed(self):
        self.overlay = None

    def _on_image_captured(self, image):
        threading.Thread(
            target=self._recognize_and_copy,
            args=(image,),
            daemon=True,
        ).start()

    def _recognize_and_copy(self, image):
        if not self._ocr_busy.acquire(blocking=False):
            msg = "上一次识别还没结束，已忽略本次截图。"
            log(msg)
            print(msg)
            return

        try:
            content = recognize_text(image)
            text = "\n".join(content)
            _copy_to_clipboard(text)

            msg = f"[OCR] 已识别 {len(content)} 行文本并复制到剪贴板"
            log(msg)
            print(msg)

        except Exception as err:
            msg = f"[OCR] 识别失败: {err}"
            log(msg)
            print(msg)

            if os.name == "nt":
                try:
                    ctypes.windll.user32.MessageBoxW(0, str(err), "OCR 识别失败", 0x10)
                except Exception:
                    pass
        finally:
            self._ocr_busy.release()

    # ---------------- 事件循环 ----------------
    def _poll_runtime(self):
        if self._closing:
            return

        if self.quit_trigger.is_set():
            self.quit_trigger.clear()
            log("收到退出信号，退出程序。")
            self.request_quit()
            return

        if self.settings_trigger.is_set():
            self.settings_trigger.clear()
            self._open_settings_window()

        if self.capture_trigger.is_set():
            self.capture_trigger.clear()
            self._open_screenshot_overlay()

        self.root.after(50, self._poll_runtime)


def main():
    try:
        ScreenshotApp().run()
    except Exception as e:
        log(f"未捕获异常: {e}")
        if os.name == "nt":
            try:
                ctypes.windll.user32.MessageBoxW(0, str(e), "程序异常", 0x10)
            except Exception:
                pass
        sys.exit(1)
