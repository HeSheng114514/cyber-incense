"""Visual language for 赛博上香: lacquer ink, antique gold, cinnabar and ember."""
from __future__ import annotations

import sys
from pathlib import Path

from PyQt5.QtGui import QColor, QFont, QFontDatabase

# --- palette (kept in one place so canvas, SVG and HTML stay in lockstep) ---
INK = "#0e1319"
INK_DEEP = "#090d12"
PANEL_TOP = "#1d242b"
PANEL_BOTTOM = "#10151b"
GOLD = "#dfba7b"
GOLD_BRIGHT = "#f7dda8"
GOLD_MUTED = "#aa8b5e"
GOLD_DIM = "#6d5c45"
BRONZE = "#b77940"
BRONZE_LIGHT = "#edbd7b"
BRONZE_DARK = "#4a2c18"
CINNABAR = "#a8342c"
CINNABAR_BRIGHT = "#d14d3a"
CINNABAR_DARK = "#5e1918"
EMBER = "#ffb64d"
JADE = "#8bd8c0"
TEXT = "#f3e9d6"
TEXT_MUTED = "#a9a294"
TEXT_FAINT = "#716d66"

FONT_CACHE: dict[str, str] = {}


def resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets"
    return Path(__file__).resolve().parents[2] / "assets"


def load_fonts() -> None:
    """Register the bundled static fonts once per process."""
    if FONT_CACHE:
        return
    folder = resource_root() / "fonts"
    for key, name in (
        ("serif", "XuanjiSerif.ttf"),
        ("sans", "XuanjiSans.ttf"),
        ("sans_medium", "XuanjiSansMedium.ttf"),
    ):
        path = folder / name
        if path.exists():
            fid = QFontDatabase.addApplicationFont(str(path))
            families = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            if families:
                FONT_CACHE[key] = families[0]


def font(kind: str, px: float, weight: int | None = None) -> QFont:
    fallback = {
        "serif": "Noto Serif SC",
        "sans": "Microsoft YaHei UI",
        "sans_medium": "Microsoft YaHei UI",
        "mono": "Cascadia Mono",
        "num": "Bahnschrift",
    }.get(kind, "Microsoft YaHei UI")
    family = FONT_CACHE.get(kind, fallback)
    f = QFont(family)
    f.setPixelSize(max(1, int(round(px))))
    f.setStyleStrategy(QFont.PreferAntialias)
    if weight is not None:
        f.setWeight(weight)
    return f


def qcolor(hex_color: str, alpha: int = 255) -> QColor:
    c = QColor(hex_color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(v: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = clamp(t)
    return t * t * (3 - 2 * t)
