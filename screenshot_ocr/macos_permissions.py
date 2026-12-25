"""macOS 辅助功能 / 屏幕录制权限引导。"""

from __future__ import annotations

import sys

from .logger import log


def request_macos_permissions() -> None:
    if sys.platform != "darwin":
        return

    try:
        from ApplicationServices import (
            AXIsProcessTrusted,
            AXIsProcessTrustedWithOptions,
            kAXTrustedCheckOptionPrompt,
        )

        trusted = AXIsProcessTrusted()
        if not trusted:
            # 调用后系统会弹出“辅助功能”授权提示；用户同意后仍需重启本程序。
            AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
        log(f"macOS 辅助功能权限：{'已授权' if trusted else '未授权'}")
    except Exception as e:
        log(f"macOS 辅助功能权限检查失败: {e}")

    try:
        from Quartz import CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess

        accessible = CGPreflightScreenCaptureAccess()
        if not accessible:
            CGRequestScreenCaptureAccess()
        log(f"macOS 屏幕录制权限：{'已授权' if accessible else '未授权'}")
    except Exception as e:
        log(f"macOS 屏幕录制权限检查失败: {e}")
