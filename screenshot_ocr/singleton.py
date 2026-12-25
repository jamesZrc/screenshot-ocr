"""单实例控制：启动新实例时关闭旧实例。"""

from __future__ import annotations

import atexit
import ctypes
import os
import signal
import socket
import subprocess
import sys
import time

from . import paths
from .logger import log

_singleton_handle = None
_singleton_sock = None
_MUTEX_NAME = "Local\\ScreenshotOCR_PPOCR_SingleInstance"


def _process_image_path(pid: int):
    if os.name != "nt" or pid <= 0:
        return None

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_bool, ctypes.c_uint32]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_wchar_p,
        ctypes.POINTER(ctypes.c_uint32),
    ]
    kernel32.QueryFullProcessImageNameW.restype = ctypes.c_bool
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_bool

    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buf_len = 1024
        buf = ctypes.create_unicode_buffer(buf_len)
        size = ctypes.c_uint32(buf_len)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return None
    finally:
        kernel32.CloseHandle(handle)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        return _process_image_path(pid) is not None
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _kill_pid(pid: int):
    if pid <= 0:
        return
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            ["taskkill", "/F", "/PID", str(pid)],
            capture_output=True,
            text=True,
            creationflags=creationflags,
        )
    else:
        try:
            # macOS 的 Python/ORT 在收到 SIGTERM 时可能在退出阶段崩溃并弹出
            # “Python 意外退出”崩溃报告；接管旧实例直接用 SIGKILL 结束它。
            if sys.platform == "darwin":
                os.kill(pid, signal.SIGKILL)
            else:
                os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


def _wait_pid_exit(pid: int, timeout: float = 5.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.1)
    return False


def _read_pid_file(pid_file):
    try:
        if not pid_file.exists():
            return None, None
        lines = pid_file.read_text(encoding="utf-8").splitlines()
        pid = int(lines[0].strip()) if lines else None
        exe = lines[1].strip() if len(lines) > 1 else None
        return pid, exe
    except Exception:
        return None, None


def _write_pid_file(pid_file):
    try:
        pid_file.write_text(f"{os.getpid()}\n{sys.executable}\n", encoding="utf-8")
    except Exception as e:
        log(f"写入 PID 文件失败: {e}")


def _cleanup_singleton():
    global _singleton_handle, _singleton_sock
    if os.name == "nt" and _singleton_handle:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_bool
        kernel32.CloseHandle(_singleton_handle)
        _singleton_handle = None

    if _singleton_sock:
        try:
            _singleton_sock.close()
        except Exception:
            pass
        _singleton_sock = None

    try:
        pid_file = paths.pid_file_path()
        if pid_file.exists():
            first = pid_file.read_text(encoding="utf-8").splitlines()[0].strip()
            if first == str(os.getpid()):
                pid_file.unlink(missing_ok=True)
    except Exception:
        pass


def ensure_single_instance(status_cb=None) -> bool:
    global _singleton_handle, _singleton_sock
    pid_file = paths.pid_file_path()

    def report(msg):
        log(msg)
        if status_cb:
            status_cb(msg)

    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_bool
        ERROR_ALREADY_EXISTS = 183

        report("正在检查运行实例...")

        for _ in range(4):
            handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
            if ctypes.get_last_error() != ERROR_ALREADY_EXISTS:
                _singleton_handle = handle
                _write_pid_file(pid_file)
                atexit.register(_cleanup_singleton)
                report("单例检查通过，当前实例接管运行。")
                return True

            if handle:
                kernel32.CloseHandle(handle)

            old_pid, old_exe = _read_pid_file(pid_file)

            if not old_pid:
                time.sleep(0.3)
                continue

            if old_pid == os.getpid():
                _write_pid_file(pid_file)
                time.sleep(0.1)
                continue

            old_path = _process_image_path(old_pid)
            current_exe = sys.executable

            same_exe = False
            if old_path and current_exe:
                same_exe = os.path.normcase(os.path.abspath(old_path)) == os.path.normcase(
                    os.path.abspath(current_exe)
                )
            if not same_exe and old_exe and current_exe:
                same_exe = os.path.normcase(os.path.abspath(old_exe)) == os.path.normcase(
                    os.path.abspath(current_exe)
                )

            if not same_exe:
                report("检测到互斥量占用，但无法确认旧进程身份，启动中止。")
                return False

            report(f"发现旧实例 PID={old_pid}，正在关闭旧进程...")
            _kill_pid(old_pid)
            if not _wait_pid_exit(old_pid, timeout=5.0):
                report(f"旧实例 PID={old_pid} 未能及时退出，启动中止。")
                return False

            report("旧实例已关闭，正在切换新实例...")
            time.sleep(0.2)

        report("多次尝试接管单例失败，请手动结束旧进程后重试。")
        return False

    def _try_bind():
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", 47653))
            sock.listen(1)
            return sock
        except OSError:
            sock.close()
            return None

    report("正在检查运行实例...")
    for _ in range(4):
        sock = _try_bind()
        if sock:
            _singleton_sock = sock
            _write_pid_file(pid_file)
            atexit.register(_cleanup_singleton)
            report("单例检查通过，当前实例接管运行。")
            return True

        old_pid, _ = _read_pid_file(pid_file)
        if not old_pid:
            time.sleep(0.3)
            continue
        if old_pid == os.getpid():
            time.sleep(0.1)
            continue

        report(f"发现旧实例 PID={old_pid}，正在关闭旧进程...")
        _kill_pid(old_pid)
        _wait_pid_exit(old_pid, timeout=5.0)
        time.sleep(0.2)

    report("多次尝试接管单例失败。")
    return False
