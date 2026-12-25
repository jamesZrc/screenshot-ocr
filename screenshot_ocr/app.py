"""应用编排：热键、托盘、窗口、OCR 与剪贴板的组装。"""

from __future__ import annotations

import ctypes
import os
import queue
import signal
import sys
import threading
import time
import tkinter as tk
import traceback

import clipboard as clip
from pynput import keyboard

from .config import VALID_RUNTIMES, VALID_TIERS, load_config, save_config
from .hotkeys import format_hotkey_display
from .logger import log
from .ocr import OcrService, runtime_options
from .screen import (
    capture_screen_macos,
    enable_dpi_awareness,
    get_system_scale,
)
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

        enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("ScreenshotOCR Background")
        self.root.report_callback_exception = self._report_tk_exception

        self._ui_scale = 1.0
        try:
            self._ui_scale = get_system_scale()
            self.root.tk.call("tk", "scaling", (96.0 * self._ui_scale) / 72.0)
        except Exception:
            self._ui_scale = 1.0

        self.ocr = OcrService()
        self._ocr_busy = threading.Lock()
        self._status_queue: queue.Queue = queue.Queue()
        self._closing = False
        self._started = False
        self._ready_at = None

        self._config_lock = threading.Lock()

        self._model_lock = threading.Lock()
        self._model_request: tuple[str, str] | None = None
        self._model_worker_running = False

        self._macos_capture_busy = threading.Event()
        self._tray_refresh_pending = False

    def _report_tk_exception(self, exc, val, tb):
        text = "".join(traceback.format_exception(exc, val, tb))
        log(f"Tk 回调异常:\n{text}")
        if self._closing or os.name != "nt":
            return
        try:
            ctypes.windll.user32.MessageBoxW(0, str(val), "界面异常", 0x10)
        except Exception:
            pass

    # ---------------- 启动/退出 ----------------
    def _on_termination_signal(self, signum, frame):
        # 只设置事件，由 Tk 主循环执行真正的退出流程；不要在信号处理器里
        # 直接操作 Tk/AppKit。macOS 单例接管旧实例使用 SIGKILL，不走这里。
        self.quit_trigger.set()

    def run(self):
        self.splash = StartupWindow(
            self.root,
            on_close=self.request_quit,
            scale=self._ui_scale,
        )
        if os.name != "nt":
            try:
                signal.signal(signal.SIGTERM, self._on_termination_signal)
                signal.signal(signal.SIGINT, self._on_termination_signal)
            except Exception:
                pass
        threading.Thread(target=self._init_worker, daemon=True).start()
        self.root.after(80, self._poll_startup)
        if sys.platform == "darwin":
            from .macos_permissions import request_macos_permissions

            self.root.after(300, request_macos_permissions)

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

            result = self.ocr.load(
                tier=self.config["model_tier"],
                runtime=self.config["model_runtime"],
                status_cb=cb,
            )
            hotkey = format_hotkey_display(self.config["capture"])
            ready_msg = (
                "模型加载完成，即将转入后台常驻\n"
                f"按 {hotkey} 开始截图识别，"
                f"当前模型：{result.tier}，运行方式：{result.effective_runtime}"
            )
            self._status_queue.put(("ready", ready_msg))
        except Exception as e:
            log(f"启动异常: {e}")
            self._status_queue.put(("error", f"启动失败：{e}"))

    def _poll_startup(self):
        if self._closing:
            return

        if self.quit_trigger.is_set():
            self.quit_trigger.clear()
            log("收到退出信号，退出程序。")
            self.request_quit()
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

        self.tray_icon = start_tray_icon(
            on_capture=self.capture_trigger.set,
            on_settings=self.settings_trigger.set,
            on_quit=self.quit_trigger.set,
            on_select_tier=self._select_tier,
            on_select_runtime=self._select_runtime,
            get_config=lambda: self.config,
            get_model_state=self._model_state,
            get_runtime_options=runtime_options,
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

        def on_capture():
            try:
                self.capture_trigger.set()
            except Exception:
                pass

        try:
            if sys.platform == "darwin":
                # pynput 的 Quartz event tap 与 Tk 主循环一起运行会段错误；
                # macOS 改用 AppKit NSEvent 监听（仍由 Tk 主循环驱动）。
                from .mac_hotkeys import MacGlobalHotKey

                lis = MacGlobalHotKey(cfg["capture"], on_capture)
                lis.start()
            else:
                lis = keyboard.GlobalHotKeys({cfg["capture"]: on_capture})
                lis.daemon = True
                lis.start()
            self.listener = lis
            log(f"全局快捷键已启动：截图={format_hotkey_display(cfg['capture'])}")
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
            capture=self.config["capture"],
            on_save=self._save_settings,
            on_closed=self._settings_window_closed,
            scale=self._ui_scale,
        )

    def _save_settings(self, capture: str):
        self._update_config(capture=capture)
        self._refresh_tray_menu()
        log("快捷键设置已更新并生效。")

    def _update_config(self, **changes):
        with self._config_lock:
            cfg = dict(self.config)
            cfg.update(changes)
            self.config = cfg
            save_config(cfg)
            return cfg

    def _settings_window_closed(self):
        self.settings_window = None
        self._start_hotkey_listener()

    # ---------------- 模型切换 ----------------
    def _model_state(self) -> dict:
        status = self.ocr.status()
        with self._model_lock:
            request = self._model_request
        if request is not None:
            requested_tier, requested_runtime = request
            switching = True
        else:
            requested_tier = self.config["model_tier"]
            requested_runtime = self.config["model_runtime"]
            switching = False

        return {
            "tier": status.tier if status else requested_tier,
            "requested_tier": requested_tier,
            "requested_runtime": requested_runtime,
            "effective_runtime": status.effective_runtime if status else None,
            "fallback": status.fallback if status else False,
            "switching": switching,
        }

    def _select_tier(self, tier: str):
        if tier not in VALID_TIERS:
            return
        with self._model_lock:
            request = self._model_request
        runtime = request[1] if request else self.config["model_runtime"]
        self._request_model_change(tier, runtime)

    def _select_runtime(self, runtime: str):
        if runtime not in VALID_RUNTIMES:
            return
        with self._model_lock:
            request = self._model_request
        tier = request[0] if request else self.config["model_tier"]
        self._request_model_change(tier, runtime)

    def _request_model_change(self, tier: str, runtime: str):
        if tier not in VALID_TIERS or runtime not in VALID_RUNTIMES:
            return

        start_worker = False
        with self._model_lock:
            if self._model_request is not None and self._model_request == (tier, runtime):
                return
            if self._model_request is None:
                status = self.ocr.status()
                same_selection = (
                    self.config["model_tier"],
                    self.config["model_runtime"],
                ) == (tier, runtime)
                already_loaded = bool(
                    status
                    and status.tier == tier
                    and status.requested_runtime == runtime
                    and not status.fallback
                )
                if same_selection and already_loaded:
                    return
            self._model_request = (tier, runtime)
            if not self._model_worker_running:
                self._model_worker_running = True
                start_worker = True

        self._refresh_tray_menu()
        if start_worker:
            threading.Thread(target=self._model_worker, daemon=True).start()

    def _model_worker(self):
        while True:
            with self._model_lock:
                request = self._model_request
                if request is None:
                    self._model_worker_running = False
                    return

            tier, runtime = request
            result = None
            error = None
            try:
                result = self.ocr.load(tier=tier, runtime=runtime)
            except Exception as e:
                error = e
                log(f"模型切换失败（{tier} / {runtime}）: {e}")

            if error is None:
                self._update_config(model_tier=tier, model_runtime=runtime)

                if result.fallback:
                    msg = (
                        f"模型已加载：{tier}，所选运行方式 {runtime} 不可用，"
                        f"当前使用 {result.effective_runtime}"
                    )
                else:
                    msg = f"模型已切换：{tier} / {result.effective_runtime}"
                log(msg)
                self._notify(msg)
            else:
                self._notify(f"模型切换失败：{tier} / {runtime}，继续使用当前模型")

            with self._model_lock:
                if self._model_request == request:
                    self._model_request = None

            self._refresh_tray_menu()

    def _refresh_tray_menu(self):
        if self.tray_icon is None:
            return
        if threading.current_thread() is threading.main_thread():
            self._apply_tray_menu_refresh()
        else:
            # macOS 的 NSMenu 必须在主线程更新；交给 _poll_runtime 处理。
            self._tray_refresh_pending = True

    def _apply_tray_menu_refresh(self):
        try:
            if self.tray_icon is not None:
                self.tray_icon.update_menu()
        except Exception:
            pass

    def _notify(self, message: str, title: str = "截图文字识别"):
        try:
            if self.tray_icon is not None:
                self.tray_icon.notify(message, title)
        except Exception as e:
            log(f"托盘通知失败: {e}")

    # ---------------- 截图/OCR ----------------
    def _open_screenshot_overlay(self):
        if sys.platform == "darwin":
            self._open_macos_capture()
            return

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

    def _open_macos_capture(self):
        if self._macos_capture_busy.is_set():
            return
        self._macos_capture_busy.set()
        threading.Thread(
            target=self._macos_capture_worker,
            daemon=True,
        ).start()

    def _macos_capture_worker(self):
        try:
            image = capture_screen_macos()
            if image is not None and not self._closing:
                self._on_image_captured(image)
        except Exception as err:
            log(f"macOS 截图失败: {err}")
            self._notify(f"截图失败：{err}")
        finally:
            self._macos_capture_busy.clear()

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
            return

        try:
            start = time.perf_counter()
            content = self.ocr.recognize(image)
            ocr_end = time.perf_counter()
            status = self.ocr.status()
            tier = status.tier if status else "?"
            runtime = status.effective_runtime if status else "?"

            if not content:
                msg = f"[OCR] 未识别到文字（模型={tier}，运行方式={runtime}），剪贴板保持不变"
                log(msg)
                self._notify("未识别到文字，剪贴板保持不变")
                return

            text = "\n".join(content)
            _copy_to_clipboard(text)
            end = time.perf_counter()
            msg = (
                f"[OCR] 已识别 {len(content)} 行文本并复制到剪贴板"
                f"（模型={tier}，运行方式={runtime}）"
                f"OCR耗时: {ocr_end - start:.6f} 秒，"
                f"总耗时: {end - start:.6f} 秒"
            )
            log(msg)

        except Exception as err:
            msg = f"[OCR] 识别失败: {err}"
            log(msg)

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

        if self._tray_refresh_pending:
            self._tray_refresh_pending = False
            self._apply_tray_menu_refresh()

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
