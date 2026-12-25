"""屏幕、DPI、多显示器与抓屏辅助（Windows 遮罩；macOS 原生选区）。"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import tempfile
import time

from .logger import log


def enable_dpi_awareness():
    """必须在创建 Tk 窗口前调用。"""
    if os.name != "nt":
        return
    try:
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("rcMonitor", _RECT),
        ("rcWork", _RECT),
        ("dwFlags", ctypes.c_ulong),
    ]


def get_cursor_pos():
    """获取物理像素鼠标坐标（多显示器、负坐标、混合 DPI 下都准确）。"""
    if os.name == "nt":
        pt = _POINT()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return int(pt.x), int(pt.y)
    return 0, 0


def get_virtual_screen_rect():
    """返回整个虚拟桌面的 (x, y, width, height)，支持多显示器与负坐标。"""
    if os.name == "nt":
        try:
            user32 = ctypes.windll.user32
            vx = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
            vy = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
            vw = user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
            vh = user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
            if vw > 0 and vh > 0:
                return int(vx), int(vy), int(vw), int(vh)
        except Exception:
            pass
    return 0, 0, 1920, 1080


def get_monitor_rect_from_point(x: int, y: int):
    """返回鼠标所在显示器的物理像素矩形 (mx, my, mw, mh)。"""
    if os.name != "nt":
        return get_virtual_screen_rect()

    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromRect.argtypes = [ctypes.POINTER(_RECT), ctypes.c_uint32]
        user32.MonitorFromRect.restype = ctypes.c_void_p
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MONITORINFO)]
        user32.GetMonitorInfoW.restype = ctypes.c_bool

        MONITOR_DEFAULTTONEAREST = 2
        rc = _RECT(int(x), int(y), int(x) + 1, int(y) + 1)
        hmon = user32.MonitorFromRect(ctypes.byref(rc), MONITOR_DEFAULTTONEAREST)
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcMonitor
                return (
                    int(r.left),
                    int(r.top),
                    int(r.right - r.left),
                    int(r.bottom - r.top),
                )
    except Exception as e:
        log(f"获取显示器矩形失败: {e}")

    return get_virtual_screen_rect()


def get_overlay_rect():
    """遮罩显示范围。

    默认只覆盖鼠标当前所在显示器（混合 DPI 下最稳）。
    设置环境变量 OCR_OVERLAY_ALL_MONITORS=1 可覆盖整个虚拟桌面。
    """
    if os.getenv("OCR_OVERLAY_ALL_MONITORS", "0") == "1":
        return get_virtual_screen_rect()
    cx, cy = get_cursor_pos()
    return get_monitor_rect_from_point(cx, cy)


def get_system_scale() -> float:
    if os.name != "nt":
        return 1.0
    try:
        dpi = ctypes.windll.user32.GetDpiForSystem()
        if dpi > 0:
            return dpi / 96.0
    except Exception:
        pass
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        ctypes.windll.user32.ReleaseDC(0, hdc)
        if dpi > 0:
            return dpi / 96.0
    except Exception:
        pass
    return 1.0


def flush_compositor():
    if os.name == "nt":
        try:
            ctypes.windll.dwmapi.DwmFlush()
        except Exception:
            pass
    time.sleep(0.04)


def grab_screen_region(x1, y1, x2, y2):
    """抓取虚拟桌面上的物理像素区域，支持跨显示器、负坐标、混合 DPI。"""
    from PIL import ImageGrab

    x1, x2 = sorted((int(x1), int(x2)))
    y1, y2 = sorted((int(y1), int(y2)))

    vx, vy, vw, vh = get_virtual_screen_rect()
    x1 = max(vx, min(x1, vx + vw))
    x2 = max(vx, min(x2, vx + vw))
    y1 = max(vy, min(y1, vy + vh))
    y2 = max(vy, min(y2, vy + vh))

    if x2 - x1 < 1 or y2 - y1 < 1:
        raise ValueError("选区太小")

    try:
        full = ImageGrab.grab(all_screens=True)
        rel_box = (x1 - vx, y1 - vy, x2 - vx, y2 - vy)
        return full.crop(rel_box)
    except TypeError:
        return ImageGrab.grab(bbox=(x1, y1, x2, y2))


def capture_screen_macos():
    """调用 macOS 原生交互式截图，返回 PIL Image；用户取消时返回 None。"""
    if sys.platform != "darwin":
        raise RuntimeError("capture_screen_macos 仅支持 macOS")

    from PIL import Image

    fd, path = tempfile.mkstemp(prefix="screenshotocr-", suffix=".png")
    os.close(fd)
    try:
        os.unlink(path)
    except OSError:
        pass

    try:
        proc = subprocess.run(
            ["/usr/sbin/screencapture", "-i", "-x", "-t", "png", path],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            if proc.returncode != 0 or proc.stderr.strip():
                log(f"macOS 截图未完成（退出码 {proc.returncode}）: {proc.stderr.strip()}")
            return None

        image = Image.open(path)
        image.load()
        return image.copy()
    except subprocess.TimeoutExpired:
        log("macOS 截图超时")
        return None
    except OSError as exc:
        log(f"macOS 截图执行失败: {exc}")
        return None
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
