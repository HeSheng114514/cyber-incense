"""赛博上香 · 启动入口。

用法：
    python main.py            # 以开发模式启动
    CyberIncense.exe          # 打包后的独立程序

数据目录：%APPDATA%\\CyberIncense\\state.json（可用环境变量 CYBER_INCENSE_DATA_DIR 覆盖）
"""
from __future__ import annotations

import ctypes
import os
import sys
from ctypes import wintypes
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cyber_incense import __version__  # noqa: E402
from cyber_incense.theme import load_fonts  # noqa: E402
from cyber_incense.widget import (  # noqa: E402
    IncenseWidget,
    create_application,
    enable_high_dpi,
)
from cyber_incense.state import StateStore  # noqa: E402

WAKEUP_NAME = "CyberIncenseWakeUp-v1"
MUTEX_NAME = "Local\\CyberIncenseSingleInstance-v1"
ERROR_ALREADY_EXISTS = 183


def _acquire_single_instance() -> tuple[object | None, bool]:
    """Returns (mutex handle, already_running). Non-Windows always allows running."""
    if sys.platform != "win32":
        return None, False
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        already = ctypes.get_last_error() == ERROR_ALREADY_EXISTS
        return handle, already
    except Exception:
        return None, False


def _wake_existing() -> None:
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        message = user32.RegisterWindowMessageW(WAKEUP_NAME)
        HWND_BROADCAST = 0xFFFF
        SMTO_ABORTIFHUNG = 0x0002
        user32.SendMessageTimeoutW(
            HWND_BROADCAST, message, 0, 0, SMTO_ABORTIFHUNG, 500, None
        )
    except Exception:
        pass


def _set_app_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CyberIncense.Desktop.1")
        except Exception:
            pass


def main() -> int:
    mutex_handle, already_running = _acquire_single_instance()
    if already_running:
        # Another copy is already burning incense: bring it forward instead of
        # opening a second floating window with a separate-looking count.
        _wake_existing()
        return 0

    _set_app_id()
    enable_high_dpi()
    app = create_application()
    load_fonts()

    store = StateStore()
    widget = IncenseWidget(store=store, enable_tray=True)

    widget.show()
    # Make sure it really sits on top after the first show.
    if sys.platform == "win32":
        from cyber_incense.widget import _set_window_style

        _set_window_style(int(widget.winId()), bool(widget.state.pinned))

    try:
        return app.exec_()
    finally:
        # Keep the handle alive for the lifetime of the process.
        del mutex_handle


if __name__ == "__main__":
    sys.exit(main())
