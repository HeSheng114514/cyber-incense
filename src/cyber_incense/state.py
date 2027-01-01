"""Local, crash-safe persistence for 赛博上香."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

APP_DIR_NAME = "CyberIncense"
STATE_FILE_NAME = "state.json"
SCHEMA_VERSION = 1


def data_dir() -> Path:
    """Directory that holds the offering ledger (overridable for tests/portable)."""
    override = os.environ.get("CYBER_INCENSE_DATA_DIR")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / APP_DIR_NAME
    return Path.home() / "AppData" / "Roaming" / APP_DIR_NAME


@dataclass
class AppState:
    count: int = 0
    position: tuple[int, int] | None = None
    pinned: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": SCHEMA_VERSION,
            "count": self.count,
            "position": list(self.position) if self.position is not None else None,
            "pinned": self.pinned,
        }


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse(payload: object) -> AppState:
    if not isinstance(payload, dict):
        raise ValueError("state is not a JSON object")
    if payload.get("version", SCHEMA_VERSION) != SCHEMA_VERSION:
        raise ValueError("unsupported ledger version")
    count = payload.get("count", 0)
    if not _is_int(count) or count < 0 or count > 1_000_000_000_000:
        raise ValueError("invalid count")
    position = payload.get("position")
    if position is not None:
        if not isinstance(position, (list, tuple)) or len(position) != 2:
            raise ValueError("invalid position")
        if not all(_is_int(v) for v in position):
            raise ValueError("invalid position")
        if abs(position[0]) > 100_000 or abs(position[1]) > 100_000:
            raise ValueError("position out of range")
        position = (position[0], position[1])
    pinned = payload.get("pinned", True)
    if not isinstance(pinned, bool):
        raise ValueError("invalid pinned")
    return AppState(count=count, position=position, pinned=pinned)


class StateStore:
    """Owns state.json. A broken or missing file never stops the widget from opening."""

    def __init__(self, directory: Path | None = None, filename: str = STATE_FILE_NAME) -> None:
        self.directory = Path(directory) if directory is not None else data_dir()
        self.path = self.directory / filename

    def load(self) -> tuple[AppState, str | None]:
        """Return (state, notice). A damaged ledger is preserved, never silently destroyed."""
        if not self.path.exists():
            return AppState(), None
        try:
            raw = self.path.read_text(encoding="utf-8")
            return _parse(json.loads(raw)), None
        except (OSError, ValueError, TypeError, UnicodeDecodeError):
            backup = self._preserve_damaged_file()
            if backup is not None:
                return AppState(), "香火簿受损，已备份旧记录，从 0 次重新开始"
            # Never claim a backup that failed, and never silently discard the
            # damaged original: keep whatever could be read and record the failure.
            recovered = AppState()
            raw = ""
            try:
                raw = self.path.read_text(encoding="utf-8")
                decoded = json.loads(raw)
                count = decoded.get("count", 0) if isinstance(decoded, dict) else 0
                if _is_int(count) and 0 <= count <= 1_000_000_000_000:
                    recovered.count = count
            except (OSError, ValueError, TypeError, UnicodeDecodeError):
                pass
            return recovered, "香火簿受损且原文件未能备份，请检查磁盘权限"

    def _preserve_damaged_file(self) -> Path | None:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = self.path.stem  # "state" or a custom test filename
        target = self.directory / f"{base}.corrupt-{stamp}.json"
        suffix = 1
        while target.exists():
            target = self.directory / f"{base}.corrupt-{stamp}-{suffix}.json"
            suffix += 1
        try:
            os.replace(self.path, target)
            return target
        except OSError:
            return None

    def save(self, state: AppState) -> None:
        """Atomic write: readers see either the old or the complete new ledger."""
        self.directory.mkdir(parents=True, exist_ok=True)
        tmp = self.directory / (STATE_FILE_NAME + ".tmp")
        payload = json.dumps(state.to_dict(), ensure_ascii=False, indent=2) + "\n"
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
        except OSError:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
            raise
