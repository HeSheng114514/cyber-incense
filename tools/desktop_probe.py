"""Helper for manual acceptance of the packaged EXE on a real desktop.

Generates PowerShell/Win32 mouse scripts only; it never injects input itself.
Run inside the same session as the visible test copy (CYBER_INCENSE_DATA_DIR
points to a temporary ledger so the user's real count is not touched).
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import time
from ctypes import wintypes
from pathlib import Path

SHOTS = Path(os.environ["TEMP"]) / "incense-e2e-shots"
DATA = Path(os.environ["TEMP"]) / "incense-e2e-data"
SHOTS.mkdir(parents=True, exist_ok=True)
u = ctypes.WinDLL("user32", use_last_error=True)


def windows_for_pids():
    result = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lp):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, title, 256)
        if title.value == "赛博上香":
            r = wintypes.RECT()
            u.GetWindowRect(hwnd, ctypes.byref(r))
            result.append((pid.value, hwnd, (r.left, r.top, r.right, r.bottom), bool(u.IsWindowVisible(hwnd))))
        return True

    u.EnumWindows(cb, 0)
    return result


def state():
    path = DATA / "state.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def info():
    print(json.dumps({"windows": windows_for_pids(), "state": state()}, ensure_ascii=False))


def grab(name, padding=18):
    from PIL import ImageGrab

    wins = [w for w in windows_for_pids() if w[3]]
    if not wins:
        raise SystemExit("widget window not found")
    pid, hwnd, (l, t, r, b), _ = wins[0]
    img = ImageGrab.grab(bbox=(l - padding, t - padding, r + padding, b + padding), all_screens=True)
    out = SHOTS / name
    img.save(out)
    print(str(out), img.size)


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "info"
    if action == "info":
        info()
    elif action == "grab":
        grab(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 18)
    elif action == "mouse":
        # "x,y" in desktop coordinates, optional count
        x, y = (int(v) for v in sys.argv[2].split(","))
        count = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        interval = float(sys.argv[4]) if len(sys.argv) > 4 else 0.45
        u.SetCursorPos(x, y)
        time.sleep(0.15)
        print("foreground hwnd", u.GetForegroundWindow(), "pos", wintypes.POINT(), "win", windows_for_pids())
        for _ in range(count):
            u.mouse_event(0x0002, 0, 0, 0, 0)
            time.sleep(0.06)
            u.mouse_event(0x0004, 0, 0, 0, 0)
            time.sleep(interval)
        info()
    elif action == "drag":
        x1, y1, x2, y2 = (int(v) for v in sys.argv[2:6])
        u.SetCursorPos(x1, y1)
        time.sleep(0.15)
        u.mouse_event(0x0002, 0, 0, 0, 0)
        steps = 12
        for i in range(1, steps + 1):
            u.SetCursorPos(int(x1 + (x2 - x1) * i / steps), int(y1 + (y2 - y1) * i / steps))
            time.sleep(0.02)
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.2)
        info()
