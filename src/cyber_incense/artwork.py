"""Hand-drawn vector scenes for 赛博上香.

Everything here paints in a fixed 408x724 "design space".  The window scales
that space to fit small screens; keeping one coordinate system makes the
ornaments, censer, smoke and counter stay aligned at any DPI.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
    QTransform,
)

from .theme import (
    BRONZE,
    CINNABAR,
    EMBER,
    GOLD,
    GOLD_BRIGHT,
    GOLD_MUTED,
    INK,
    JADE,
    TEXT,
    TEXT_MUTED,
    clamp,
    ease_in_out,
    ease_out_cubic,
    font,
    lerp,
    qcolor,
)

# --------------------------------------------------------------------------
# Geometry in design pixels
# --------------------------------------------------------------------------
MAX_COUNT = 1_000_000_000_000
W = 408
H = 724
CARD_X, CARD_Y, CARD_W, CARD_H = 16.0, 14.0, 376.0, 694.0
CARD = QRectF(CARD_X, CARD_Y, CARD_W, CARD_H)
CARD_RADIUS = 26.0
MARGIN = 16.0

CX = 204.0
TITLE_CENTER_Y = 92.0
SUBTITLE_CENTER_Y = 136.0

# censer: local origin is the centre of the rim, in a group scaled by CENSER_SCALE
CENSER_SCALE = 0.95
RIM_Y = 408.0
CENSER_FEET_LOCAL_Y = 129.0
CENSER_FEET_Y = RIM_Y + CENSER_FEET_LOCAL_Y * CENSER_SCALE

# incense sticks: (tip, base). Bases sit on the ash inside the rim.
STICKS = (
    (QPointF(CX - 26.0, 277.0), QPointF(CX - 11.4, RIM_Y + 1.2)),
    (QPointF(CX, 256.0), QPointF(CX, RIM_Y + 3.2)),
    (QPointF(CX + 26.0, 277.0), QPointF(CX + 11.4, RIM_Y + 1.2)),
)
STICK_DELAYS = (0.0, 0.09, 0.2)
IGNITE_DURATION = 0.55

# title / button placement
MAIN_BUTTON_RECT = QRectF(CX - 119.0, 634.0, 238.0, 54.0)


def mix_rgb(c1: str, c2: str, t: float) -> QColor:
    a, b = QColor(c1), QColor(c2)
    t = clamp(t)
    return QColor(
        int(round(lerp(a.red(), b.red(), t))),
        int(round(lerp(a.green(), b.green(), t))),
        int(round(lerp(a.blue(), b.blue(), t))),
    )


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0
    t = clamp((x - edge0) / (edge1 - edge0))
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------
# Soft shadow & icon cache
# --------------------------------------------------------------------------
@lru_cache(maxsize=4)
def make_shadow_pixmap(width: int, height: int, radius: float, blur: int = 22) -> QPixmap:
    """A cheap blurred rounded-rectangle shadow built from concentric rings."""
    pad = blur * 2
    pm = QPixmap(width + pad * 2, height + pad * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    layers = blur * 2
    for i in range(layers, 0, -1):
        spread = i * 0.6
        alpha = int(210 * (1 - i / layers) ** 2.4 / layers * 8)
        p.setBrush(QColor(0, 0, 0, max(1, alpha)))
        p.drawRoundedRect(
            QRectF(pad - spread + 1.5, pad - spread + 6, width + spread * 2, height + spread * 2),
            radius + spread,
            radius + spread,
        )
    p.end()
    return pm


@lru_cache(maxsize=2)
def make_glow_pixmap(size: int = 128, color_hex: str = "#ffe2b0") -> QPixmap:
    """Soft round sprite used for drifting sparks and dust motes."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    g = QRadialGradient(size / 2, size / 2, size / 2)
    g.setColorAt(0.0, qcolor("#fff9ea", 255))
    g.setColorAt(0.2, qcolor(color_hex, 220))
    g.setColorAt(0.55, qcolor(color_hex, 65))
    g.setColorAt(1.0, qcolor(color_hex, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QRectF(0, 0, size, size))
    p.end()
    return pm


# --------------------------------------------------------------------------
# Card backdrop
# --------------------------------------------------------------------------
def _card_path(rect: QRectF | None = None, radius: float = CARD_RADIUS) -> QPainterPath:
    path = QPainterPath()
    r = rect if rect is not None else CARD
    path.addRoundedRect(r, radius, radius)
    return path


def draw_card_background(p: QPainter) -> None:
    # outer soft shadow
    blur = 20
    shadow = make_shadow_pixmap(int(CARD.width()), int(CARD.height()), CARD_RADIUS, blur)
    p.drawPixmap(QPointF(CARD_X - blur * 2, CARD_Y - blur * 2), shadow)

    path = _card_path()
    p.save()
    p.setPen(Qt.NoPen)
    bg = QLinearGradient(0, CARD_Y, 0, CARD_Y + CARD_H)
    bg.setColorAt(0.0, qcolor("#1d2630", 248))
    bg.setColorAt(0.34, qcolor("#141b23", 249))
    bg.setColorAt(0.72, qcolor("#0f151c", 250))
    bg.setColorAt(1.0, qcolor("#0b1016", 250))
    p.setBrush(QBrush(bg))
    p.drawPath(path)

    p.setClipPath(path)
    # warm top glow, as if an oil lamp sits above the card
    warm = QRadialGradient(CX - 20, 66, 300)
    warm.setColorAt(0.0, qcolor("#e8b16d", 34))
    warm.setColorAt(0.5, qcolor("#d79b57", 12))
    warm.setColorAt(1.0, qcolor("#d79b57", 0))
    p.setBrush(warm)
    p.drawRect(0, 0, W, 380)

    # faint cool counter-light gives the "cyber" edge without neon noise
    cool = QRadialGradient(CX + 130, 370, 250)
    cool.setColorAt(0.0, qcolor("#62c8bd", 18))
    cool.setColorAt(1.0, qcolor("#62c8bd", 0))
    p.setBrush(cool)
    p.drawRect(0, 130, W, 500)

    # bottom vignette
    bottom = QLinearGradient(0, 540, 0, CARD_Y + CARD_H)
    bottom.setColorAt(0.0, qcolor("#05090d", 0))
    bottom.setColorAt(1.0, qcolor("#05090d", 105))
    p.setBrush(bottom)
    p.drawRect(0, 540, W, 180)

    # paper-fine horizontal hairlines at the very top for a lacquer feel
    sheen = QLinearGradient(CARD_X, 0, CARD_X + CARD_W, 0)
    sheen.setColorAt(0.0, qcolor("#fff1d6", 0))
    sheen.setColorAt(0.5, qcolor("#fff1d6", 26))
    sheen.setColorAt(1.0, qcolor("#fff1d6", 0))
    p.setPen(QPen(QBrush(sheen), 1.0))
    p.drawLine(QPointF(CARD_X + 30, CARD_Y + 1.0), QPointF(CARD_X + CARD_W - 30, CARD_Y + 1.0))
    p.restore()

    # gilded border
    border = QLinearGradient(0, CARD_Y, 0, CARD_Y + CARD_H)
    border.setColorAt(0.0, qcolor("#f4d39d", 150))
    border.setColorAt(0.3, qcolor("#b99764", 86))
    border.setColorAt(0.7, qcolor("#7e6848", 74))
    border.setColorAt(1.0, qcolor("#d6b47a", 104))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QBrush(border), 1.25))
    p.drawPath(path)

    inner = _card_path(CARD.adjusted(1.5, 1.5, -1.5, -1.5), CARD_RADIUS - 1.5)
    p.setPen(QPen(qcolor("#ffe5b6", 14), 0.8))
    p.drawPath(inner)

    # corner brackets: tiny engraved right-angles
    p.setPen(QPen(qcolor("#ecc98e", 118), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    inset = 11.0
    length = 11.0
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        cx = CARD_X + inset if sx > 0 else CARD_X + CARD_W - inset
        cy = CARD_Y + inset if sy > 0 else CARD_Y + CARD_H - inset
        path = QPainterPath()
        path.moveTo(cx + sx * length, cy)
        path.lineTo(cx, cy)
        path.lineTo(cx, cy + sy * length)
        p.drawPath(path)

    # small diamond notches the top and bottom borders
    for cy in (CARD_Y, CARD_Y + CARD_H):
        p.save()
        p.translate(CX, cy)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor("#19222b"))
        p.drawEllipse(QPointF(0, 0), 6.5, 6.5)
        p.setBrush(qcolor("#e4c185", 208))
        diamond = QPainterPath()
        for k, (dx, dy) in enumerate(((0, -3.5), (3.5, 0), (0, 3.5), (-3.5, 0))):
            (diamond.moveTo if k == 0 else diamond.lineTo)(dx, dy)
        diamond.closeSubpath()
        p.drawPath(diamond)
        p.restore()


def draw_brand_line(p: QPainter, now: float = 0.0) -> None:
    """Top-left terminal-style status mark, kept small and quiet."""
    x, y = 42.0, 43.0
    pulse = 0.82 + 0.18 * math.sin(now * 2.1)
    p.setPen(Qt.NoPen)
    p.setBrush(qcolor(JADE, int(42 * pulse)))
    p.drawEllipse(QPointF(x, y), 6.4, 6.4)
    p.setBrush(qcolor(JADE, int(225 * pulse)))
    p.drawEllipse(QPointF(x, y), 2.5, 2.5)
    draw_spaced_text(
        p,
        "香火终端",
        x + 12,
        y,
        font("sans", 11.5),
        qcolor("#d4c5a7", 226),
        spacing=1.6,
        anchor="left",
        center=True,
    )
    draw_spaced_text(
        p,
        " /  CYBER-01",
        x + 68,
        y + 0.5,
        font("mono", 8.8, QFont.Medium),
        qcolor(JADE, 132),
        spacing=1.0,
        anchor="left",
        center=True,
    )


# --------------------------------------------------------------------------
# Typography helpers
# --------------------------------------------------------------------------
def draw_spaced_text(
    p: QPainter,
    text: str,
    x: float,
    y: float,
    f: QFont,
    color: QColor,
    spacing: float = 0.0,
    anchor: str = "center",
    center: bool = False,
) -> float:
    """Draw text with explicit tracking. Returns the visual width."""
    p.save()
    p.setFont(f)
    fm = QFontMetricsF(f)
    widths = [fm.horizontalAdvance(ch) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    if anchor == "center":
        start = x - total / 2
    elif anchor == "right":
        start = x - total
    else:
        start = x
    baseline = y + fm.capHeight() / 2 if center else y
    p.setPen(QPen(color))
    cursor = start
    for ch, w in zip(text, widths):
        p.drawText(QPointF(cursor, baseline), ch)
        cursor += w + spacing
    p.restore()
    return total


def _spaced_width(text: str, f: QFont, spacing: float) -> float:
    fm = QFontMetricsF(f)
    return sum(fm.horizontalAdvance(ch) for ch in text) + spacing * max(0, len(text) - 1)


def draw_title(p: QPainter, now: float) -> None:
    text = "赛博上香"
    f = font("serif", 43.0)
    spacing = 5.0
    fm = QFontMetricsF(f)
    widths = [fm.horizontalAdvance(ch) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    start = CX - total / 2
    baseline = TITLE_CENTER_Y + fm.capHeight() / 2

    # soft shelf of light behind the gold title
    halo = QRadialGradient(CX, TITLE_CENTER_Y, total * 0.62)
    halo.setColorAt(0.0, qcolor("#f4c978", 22))
    halo.setColorAt(1.0, qcolor("#f4c978", 0))
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(CX, TITLE_CENTER_Y), total * 0.62, 34)

    title_path = QPainterPath()
    cursor = start
    for ch, w in zip(text, widths):
        title_path.addText(cursor, baseline, f, ch)
        cursor += w + spacing

    # engraved shadow then gilded fill
    p.translate(0, 2.0)
    p.fillPath(title_path, qcolor("#03070b", 165))
    p.translate(0, -2.0)
    grad = QLinearGradient(0, baseline - fm.capHeight() - 4, 0, baseline + 3)
    grad.setColorAt(0.0, qcolor("#fff4d6"))
    grad.setColorAt(0.42, qcolor("#f1d294"))
    grad.setColorAt(0.78, qcolor("#d5a764"))
    grad.setColorAt(1.0, qcolor("#b78a50"))
    p.fillPath(title_path, QBrush(grad))

    # hairline gold rays ending in diamonds on both sides of the title
    y = TITLE_CENTER_Y
    for direction in (-1, 1):
        inner = start - 20.0 if direction < 0 else start + total + 20.0
        outer = inner + direction * 56.0
        lg = QLinearGradient(inner, y, outer, y)
        lg.setColorAt(0.0, qcolor(GOLD, 172))
        lg.setColorAt(1.0, qcolor(GOLD, 0))
        p.setPen(QPen(QBrush(lg), 1.0))
        p.drawLine(QPointF(inner + direction * 2.5, y), QPointF(outer, y))
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(GOLD_BRIGHT, 220))
        d = QPainterPath()
        dx = inner
        for k, (ox, oy) in enumerate(((0, -2.8), (2.8, 0), (0, 2.8), (-2.8, 0))):
            (d.moveTo if k == 0 else d.lineTo)(dx + ox, y + oy)
        d.closeSubpath()
        p.drawPath(d)
    p.restore()


def draw_subtitle(p: QPainter) -> None:
    text = "愿机魂安 · 永不蓝屏 · 永不卡顿"
    f = font("sans", 12.6)
    draw_spaced_text(
        p, text, CX, SUBTITLE_CENTER_Y, f, qcolor("#bcb09b", 225), spacing=1.7, anchor="center", center=True
    )


# --------------------------------------------------------------------------
# Cyber dial halo behind the burner
# --------------------------------------------------------------------------
RING_CENTER = QPointF(CX, RIM_Y - 16.0)


def draw_dial(p: QPainter, now: float, lit: float, boost: float) -> None:
    p.save()
    p.translate(RING_CENTER)
    strength = 0.54 + 0.46 * lit + 0.5 * boost
    # outer hairline
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(qcolor(JADE, int(20 * strength)), 0.9))
    p.drawEllipse(QPointF(0, 0), 137.5, 137.5)

    # three rotating arcs
    for k in range(3):
        start = k * 120.0 + 14.0 + now * 3.2
        arc_path = QPainterPath()
        rect = QRectF(-127.0, -127.0, 254.0, 254.0)
        arc_path.arcMoveTo(rect, start)
        arc_path.arcTo(rect, start, 78.0)
        alpha = (44 if k != 1 else 64) * strength
        p.setPen(QPen(qcolor("#93ded4", int(alpha)), 1.35 if k == 1 else 1.0, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(arc_path)

    # radial tick marks, like the scale of an antique instrument
    p.save()
    p.rotate(now * 0.9)
    for i in range(60):
        ang = math.radians(i * 6.0)
        major = i % 5 == 0
        r1 = 130.5
        r2 = 135.5 if major else 133.4
        alpha = (46 if major else 24) * strength
        p.setPen(QPen(qcolor(JADE, int(alpha)), 1.0 if major else 0.75, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(
            QPointF(math.cos(ang) * r1, math.sin(ang) * r1),
            QPointF(math.cos(ang) * r2, math.sin(ang) * r2),
        )
    p.restore()

    # three little nodes sitting on the dial
    for k in range(3):
        ang = math.radians(k * 120.0 - 24.0 + now * 2.2)
        x, y = math.cos(ang) * 127.0, math.sin(ang) * 127.0
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(JADE, int(38 * strength)))
        p.drawEllipse(QPointF(x, y), 4.6, 4.6)
        p.setBrush(qcolor("#bff0e6", int(min(230, (115 + 120 * lit) * strength))))
        p.drawEllipse(QPointF(x, y), 1.6, 1.6)
    p.restore()


# --------------------------------------------------------------------------
# The bronze tripod censer
# --------------------------------------------------------------------------
def _leg_path() -> QPainterPath:
    p = QPainterPath()
    p.moveTo(-13.5, 0)
    p.cubicTo(-14.5, 8, -9.5, 14, -8, 21)
    p.cubicTo(-7.5, 26, -12, 29, -14, 34)
    p.cubicTo(-15.5, 37, -14, 39.5, -10, 39.5)
    p.lineTo(10, 39.5)
    p.cubicTo(14, 39.5, 15.5, 37, 14, 34)
    p.cubicTo(12, 29, 7.5, 26, 8, 21)
    p.cubicTo(9.5, 14, 14.5, 8, 13.5, 0)
    p.closeSubpath()
    return p


def _draw_leg(p: QPainter, x: float, y: float, scale: float, dim: float) -> None:
    p.save()
    p.translate(x, y)
    p.scale(scale, scale)
    path = _leg_path()
    g = QLinearGradient(-15, 0, 15, 0)
    g.setColorAt(0.0, qcolor("#24140b", 255))
    g.setColorAt(0.18, qcolor("#5d3a20", 255))
    g.setColorAt(0.4, qcolor("#c89155", 255))
    g.setColorAt(0.56, qcolor("#a57142", 255))
    g.setColorAt(0.8, qcolor("#5a371f", 255))
    g.setColorAt(1.0, qcolor("#21120a", 255))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(path)
    if dim > 0:
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor("#090b0f", dim))
        p.drawPath(path)
    # gilded ankle band
    p.save()
    p.setClipPath(path)
    band = QLinearGradient(-15, 0, 15, 0)
    band.setColorAt(0.0, qcolor("#7d5b32", 150))
    band.setColorAt(0.4, qcolor("#ffe1a3", 215))
    band.setColorAt(0.65, qcolor("#c49656", 180))
    band.setColorAt(1.0, qcolor("#6a4827", 110))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QBrush(band), 1.3))
    p.drawLine(QPointF(-12, 32.6), QPointF(12, 32.6))
    # soft top light on the foot
    toe = QRadialGradient(3, 38.3, 14)
    toe.setColorAt(0.0, qcolor("#ffe0a8", 80))
    toe.setColorAt(1.0, qcolor("#ffe0a8", 0))
    p.setPen(Qt.NoPen)
    p.setBrush(toe)
    p.drawRect(-18, 33, 36, 10)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(qcolor("#120a05", 150), 0.9))
    p.drawPath(path)
    p.restore()


def _right_ear_path() -> QPainterPath:
    path = QPainterPath()
    path.moveTo(74.0, 3.0)
    path.cubicTo(92.0, 10.0, 106.0, 6.0, 114.0, -9.0)
    path.cubicTo(121.0, -22.0, 119.0, -36.0, 109.0, -42.0)
    path.cubicTo(100.0, -47.0, 91.0, -39.0, 94.0, -30.0)
    path.cubicTo(95.5, -23.0, 102.0, -21.0, 107.0, -25.0)
    return path


def _draw_ears(p: QPainter) -> None:
    ear = _right_ear_path()
    for direction in (1, -1):
        p.save()
        p.scale(direction, 1.0)
        g = QLinearGradient(80, 10, 118, -46)
        g.setColorAt(0.0, qcolor("#4f2e18"))
        g.setColorAt(0.38, qcolor("#a76d3c"))
        g.setColorAt(0.72, qcolor("#e0b176"))
        g.setColorAt(1.0, qcolor("#b17a46"))
        pen = QPen(QBrush(g), 8.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)
        p.drawPath(ear)
        ridge = QLinearGradient(88, 4, 116, -44)
        ridge.setColorAt(0.0, qcolor("#ffdfae", 0))
        ridge.setColorAt(0.45, qcolor("#ffe8bc", 115))
        ridge.setColorAt(1.0, qcolor("#fff0d0", 150))
        p.setPen(QPen(QBrush(ridge), 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(ear)
        p.restore()


def _body_path() -> QPainterPath:
    path = QPainterPath()
    path.moveTo(-94, 13)
    path.cubicTo(-108, 34, -112, 60, -94, 80)
    path.cubicTo(-72, 106, -32, 112, 0, 112)
    path.cubicTo(32, 112, 72, 106, 94, 80)
    path.cubicTo(112, 60, 108, 34, 94, 13)
    path.cubicTo(60, 5, -60, 5, -94, 13)
    path.closeSubpath()
    return path


def _key_pattern_path() -> QPainterPath:
    """Meander / 回纹 band, bent to follow the belly of the censer."""
    combined = QPainterPath()
    motif = QPainterPath()
    motif.moveTo(0, 10.5)
    motif.lineTo(0, 0)
    motif.lineTo(11, 0)
    motif.lineTo(11, 10.5)
    motif.lineTo(3.2, 10.5)
    motif.lineTo(3.2, 3.1)
    motif.lineTo(8.0, 3.1)
    motif.lineTo(8.0, 7.6)
    motif.lineTo(5.6, 7.6)
    motif.lineTo(5.6, 5.4)
    for i in range(14):
        dx = -91.0 + i * 14.0
        sag = 6.0 * (1.0 - (dx / 99.0) ** 2)
        transform = QTransform()
        transform.translate(dx - 5.5, 32.0 + sag)
        combined.addPath(transform.map(motif))
    return combined


_ASH_SPECKLES = []
_rng = random.Random(20270101)
for _ in range(58):
    _ash_speckles_angle = _rng.uniform(0, math.tau)
    _ash_speckles_radius = math.sqrt(_rng.random())
    _ASH_SPECKLES.append(
        (
            math.cos(_ash_speckles_angle) * _ash_speckles_radius * 75.0,
            math.sin(_ash_speckles_angle) * _ash_speckles_radius * 9.6,
            _rng.uniform(0.35, 0.85),
            _rng.uniform(25, 95),
        )
    )


def draw_censer_base(p: QPainter) -> None:
    """Legs, handles, bowl, rim, inner cavity and the ash bed."""
    p.save()
    p.translate(CX, RIM_Y)
    p.scale(CENSER_SCALE, CENSER_SCALE)

    # grounding shadow
    g = QRadialGradient(0, 131.0, 112)
    g.setColorAt(0.0, qcolor("#000000", 160))
    g.setColorAt(0.62, qcolor("#000000", 76))
    g.setColorAt(1.0, qcolor("#000000", 0))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.save()
    p.translate(0, 131.0)
    p.scale(1.0, 0.17)
    p.drawEllipse(QPointF(0, 0), 122, 122)
    p.restore()

    # back handles sit behind the rim
    _draw_ears(p)

    # three bronze legs: two side feet and a slightly longer centre foot
    _draw_leg(p, -51.0, 81.0, 0.98, 26)
    _draw_leg(p, 51.0, 81.0, 0.98, 26)
    _draw_leg(p, 0.0, 87.0, 1.06, 0)

    # belly
    body = _body_path()
    fill = QLinearGradient(-110, 0, 110, 0)
    fill.setColorAt(0.0, qcolor("#1d1008"))
    fill.setColorAt(0.09, qcolor("#4a2b17"))
    fill.setColorAt(0.22, qcolor("#9a6135"))
    fill.setColorAt(0.345, qcolor("#dba66a"))
    fill.setColorAt(0.43, qcolor("#edc086"))
    fill.setColorAt(0.52, qcolor("#c98e55"))
    fill.setColorAt(0.66, qcolor("#94603a"))
    fill.setColorAt(0.82, qcolor("#623d22"))
    fill.setColorAt(0.93, qcolor("#382215"))
    fill.setColorAt(1.0, qcolor("#170d08"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(fill))
    p.drawPath(body)

    p.save()
    p.setClipPath(body)
    # vertical modelling: top light, bottom depth
    vg = QLinearGradient(0, 5, 0, 113)
    vg.setColorAt(0.0, qcolor("#ffe7bd", 26))
    vg.setColorAt(0.4, qcolor("#ffe7bd", 0))
    vg.setColorAt(0.72, qcolor("#120907", 36))
    vg.setColorAt(1.0, qcolor("#070403", 170))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(vg))
    p.drawRect(-114, 0, 228, 118)

    # warm specular bloom
    warm = QRadialGradient(-52, 31, 46)
    warm.setColorAt(0.0, qcolor("#fff3d8", 84))
    warm.setColorAt(0.48, qcolor("#ffe6bf", 30))
    warm.setColorAt(1.0, qcolor("#ffe6bf", 0))
    p.setBrush(warm)
    p.drawEllipse(QPointF(-52, 31), 49, 49)

    # cool rim light on the far shoulder
    cool = QRadialGradient(79, 48, 40)
    cool.setColorAt(0.0, qcolor("#b9f5ea", 54))
    cool.setColorAt(0.6, qcolor("#9ae8dc", 17))
    cool.setColorAt(1.0, qcolor("#9ae8dc", 0))
    p.setBrush(cool)
    p.drawEllipse(QPointF(79, 48), 40, 40)

    # patina mottling, deterministic
    rng = random.Random(41)
    for _ in range(90):
        sx = rng.uniform(-110, 110)
        sy = rng.uniform(12, 112)
        rr = rng.uniform(0.5, 2.1)
        dark = rng.random() < 0.5
        p.setBrush(qcolor("#1c0f09" if dark else "#ffe3b5", int(rng.uniform(8, 25))))
        p.drawEllipse(QPointF(sx, sy), rr, rr * 0.75)

    # engraved meander band: shadow first then a light lower-right edge
    band = _key_pattern_path()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(qcolor("#29150a", 158), 1.35, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin))
    p.drawPath(band)
    p.save()
    p.translate(0.0, 0.95)
    p.setPen(QPen(qcolor("#ffe0a6", 84), 0.82, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin))
    p.drawPath(band)
    p.restore()

    # line above key band and hand-polished band below
    p.setPen(QPen(qcolor("#2a160b", 105), 1.0))
    top_arc = QPainterPath()
    top_arc.moveTo(-96, 27.0)
    top_arc.cubicTo(-55, 34.5, 55, 34.5, 96, 27.0)
    p.drawPath(top_arc)
    p.setPen(QPen(qcolor("#ffe2ad", 56), 0.9))
    low_arc = QPainterPath()
    low_arc.moveTo(-98, 51.5)
    low_arc.cubicTo(-56, 62.5, 56, 62.5, 98, 51.5)
    p.drawPath(low_arc)

    # central medallion with an engraved 香 character
    p.save()
    p.translate(0, 77.5)
    mg = QRadialGradient(-6, -7, 30)
    mg.setColorAt(0.0, qcolor("#e4b378"))
    mg.setColorAt(0.5, qcolor("#a66d3d"))
    mg.setColorAt(1.0, qcolor("#684020"))
    p.setBrush(mg)
    p.setPen(QPen(qcolor("#2a150b", 190), 2.0))
    p.drawEllipse(QPointF(0, 0), 20.8, 20.8)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(qcolor("#ffe3ad", 176), 1.15))
    p.drawEllipse(QPointF(0, -0.35), 19.6, 19.6)
    p.setPen(QPen(qcolor("#392010", 170), 1.0))
    p.drawEllipse(QPointF(0, 0), 16.7, 16.7)
    p.setPen(QPen(qcolor("#ffdfaa", 68), 0.8))
    p.drawEllipse(QPointF(0, 0.5), 16.2, 16.2)
    cf = font("serif", 23.5)
    fm = QFontMetricsF(cf)
    glyph = QPainterPath()
    gg = fm.boundingRect("香")
    gx = -fm.horizontalAdvance("香") / 2
    baseline = fm.capHeight() / 2 - 0.2
    glyph.addText(gx, baseline, cf, "香")
    p.translate(0.7, 1.1)
    p.fillPath(glyph, qcolor("#2b160b", 190))
    p.translate(-0.7, -1.1)
    cgrad = QLinearGradient(0, -12, 0, 12)
    cgrad.setColorAt(0.0, qcolor("#fff1cf"))
    cgrad.setColorAt(1.0, qcolor("#d9a25c"))
    p.fillPath(glyph, QBrush(cgrad))
    p.restore()

    # crisp silhouette shadow on the bowl
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(qcolor("#130a05", 140), 1.0))
    p.drawPath(body)

    # ---------- rim ----------
    rx, ry = 94.0, 16.5
    side = QLinearGradient(-rx, 0, rx, 0)
    side.setColorAt(0.0, qcolor("#2a170d"))
    side.setColorAt(0.16, qcolor("#7a4b29"))
    side.setColorAt(0.36, qcolor("#dca96f"))
    side.setColorAt(0.5, qcolor("#efc58d"))
    side.setColorAt(0.66, qcolor("#b57c48"))
    side.setColorAt(0.86, qcolor("#57351d"))
    side.setColorAt(1.0, qcolor("#23130b"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(side))
    p.drawEllipse(QPointF(0, 5.0), rx, ry)
    p.drawRect(QRectF(-rx, 0, rx * 2, 5.0))

    top = QLinearGradient(-70, -16, 66, 16)
    top.setColorAt(0.0, qcolor("#f6d7a3"))
    top.setColorAt(0.24, qcolor("#dab179"))
    top.setColorAt(0.52, qcolor("#b17c48"))
    top.setColorAt(0.8, qcolor("#8d5c34"))
    top.setColorAt(1.0, qcolor("#6b4426"))
    p.setBrush(QBrush(top))
    p.drawEllipse(QPointF(0, 0), rx, ry)

    # hairline grooves along the lip
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(qcolor("#2d190d", 110), 0.9))
    p.drawEllipse(QPointF(0, 0), 86.2, 14.05)
    p.setPen(QPen(qcolor("#ffe9c2", 86), 0.75))
    p.drawEllipse(QPointF(0, 0.35), 85.2, 13.85)
    p.setPen(QPen(qcolor("#1b0f08", 180), 1.0))
    p.drawEllipse(QPointF(0, 0), rx, ry)

    # small cast tick marks around the rim
    for i in range(44):
        ang = math.radians(i * (360.0 / 44.0) + 3.0)
        ca, sa = math.cos(ang), math.sin(ang)
        if sa < -0.35:  # back part of the lip is quieter
            continue
        p.setPen(QPen(qcolor("#2a170c", 54), 0.75, Qt.SolidLine, Qt.RoundCap))
        x1, y1 = ca * 88.0, sa * 15.45
        x2, y2 = ca * 91.6, sa * 16.1
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    # inner cavity
    inner_rx, inner_ry = 81.2, 12.2
    cavity = QLinearGradient(0, -inner_ry, 0, inner_ry)
    cavity.setColorAt(0.0, qcolor("#0f0805"))
    cavity.setColorAt(0.55, qcolor("#24120a"))
    cavity.setColorAt(1.0, qcolor("#4b2916"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(cavity))
    p.drawEllipse(QPointF(0, 0), inner_rx, inner_ry)
    # shadow cast by the inner back wall
    wall = QLinearGradient(0, -12, 0, 6)
    wall.setColorAt(0.0, qcolor("#050302", 200))
    wall.setColorAt(1.0, qcolor("#050302", 0))
    p.setBrush(QBrush(wall))
    p.setClipPath(_ellipse_path(0, 0, inner_rx, inner_ry))
    p.drawRect(QRectF(-inner_rx, -inner_ry, inner_rx * 2, 19.0))

    # ash bed
    ash = QLinearGradient(0, -10, 0, 11)
    ash.setColorAt(0.0, qcolor("#1b1613"))
    ash.setColorAt(0.45, qcolor("#40362f"))
    ash.setColorAt(1.0, qcolor("#2d2621"))
    p.setPen(QPen(qcolor("#100b08", 150), 0.9))
    p.setBrush(QBrush(ash))
    p.drawEllipse(QPointF(0, 2.0), 76.5, 10.1)
    for sx, sy, rr, aa in _ASH_SPECKLES:
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor("#f6dcc0" if aa > 60 else "#0b0908", int(aa)))
        p.drawEllipse(QPointF(sx, 2.0 + sy), rr, rr * 0.7)
    p.restore()
    p.restore()


def _ellipse_path(cx: float, cy: float, rx: float, ry: float) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def draw_censer_front(p: QPainter) -> None:
    """Front lip highlight drawn after the sticks so they emerge from within."""
    p.save()
    p.translate(CX, RIM_Y)
    p.scale(CENSER_SCALE, CENSER_SCALE)
    rect = QRectF(-94.0, -16.5, 188.0, 33.0)
    arc = QPainterPath()
    arc.arcMoveTo(rect, 180.0)
    arc.arcTo(rect, 180.0, 180.0)
    grad = QLinearGradient(-94, 0, 94, 0)
    grad.setColorAt(0.0, qcolor("#ffe4b0", 70))
    grad.setColorAt(0.25, qcolor("#ffe3ad", 150))
    grad.setColorAt(0.5, qcolor("#fff3d8", 228))
    grad.setColorAt(0.75, qcolor("#f5d39b", 150))
    grad.setColorAt(1.0, qcolor("#ffe4b0", 60))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QBrush(grad), 1.8, Qt.SolidLine, Qt.FlatCap))
    p.drawPath(arc)
    p.restore()


# --------------------------------------------------------------------------
# Incense sticks and their embers
# --------------------------------------------------------------------------
def _stick_polygon(base: QPointF, tip: QPointF, w_base: float, w_tip: float) -> QPolygonF:
    dx, dy = tip.x() - base.x(), tip.y() - base.y()
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length
    return QPolygonF(
        [
            QPointF(base.x() + nx * w_base / 2, base.y() + ny * w_base / 2),
            QPointF(tip.x() + nx * w_tip / 2, tip.y() + ny * w_tip / 2),
            QPointF(tip.x() - nx * w_tip / 2, tip.y() - ny * w_tip / 2),
            QPointF(base.x() - nx * w_base / 2, base.y() - ny * w_base / 2),
        ]
    )


def draw_sticks(p: QPainter, progresses: tuple[float, float, float]) -> None:
    for idx, ((tip, base), prog) in enumerate(zip(STICKS, progresses)):
        lit = ease_in_out(clamp(prog))
        dx, dy = tip.x() - base.x(), tip.y() - base.y()
        length = math.hypot(dx, dy)
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        shaft = _stick_polygon(base, tip, 4.7, 3.4)

        # unlit = pale sandalwood; lit = lacquered cinnabar
        c_left = mix_rgb("#6f6558", "#7e2721", lit)
        c_mid = mix_rgb("#b9aa93", "#b84a36", lit)
        c_right = mix_rgb("#4d463d", "#6a1d19", lit)
        grad = QLinearGradient(base.x() + nx * 2.4, base.y() + ny * 2.4, base.x() - nx * 2.4, base.y() - ny * 2.4)
        grad.setColorAt(0.0, c_left)
        grad.setColorAt(0.42, c_mid)
        grad.setColorAt(1.0, c_right)
        p.save()
        p.setPen(Qt.NoPen)
        # subtle shadow to keep the thin sticks from feeling pasted on
        p.setBrush(qcolor("#000000", 55))
        shadow = QPainterPath()
        shadow.addPolygon(QPolygonF([pt + QPointF(1.6, 1.2) for pt in shaft]))
        p.drawPath(shadow)
        p.setBrush(QBrush(grad))
        p.drawPath(_polygon_path(shaft))

        # gilded ring near the foot (peeks out above the ash)
        if lit > 0.02:
            for frac, hw in ((0.16, 2.45), (0.19, 2.38)):
                cx = base.x() + dx * frac
                cy = base.y() + dy * frac
                a = QPointF(cx + nx * hw, cy + ny * hw)
                b = QPointF(cx - nx * hw, cy - ny * hw)
                p.setPen(QPen(qcolor("#ffd995", int(200 * lit)), 1.05, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(a, b)

        # tiny charred collar just below the ember when lit
        if lit > 0.02:
            cap_center = tip - QPointF(ux * 1.2, uy * 1.2)
            p.setBrush(qcolor("#40130f", int(200 * lit)))
            p.setPen(Qt.NoPen)
            p.drawEllipse(cap_center, 2.0, 2.0)
        p.restore()


def _polygon_path(poly: QPolygonF) -> QPainterPath:
    path = QPainterPath()
    path.addPolygon(poly)
    path.closeSubpath()
    return path


def draw_embers(p: QPainter, now: float, progresses: tuple[float, float, float], boost: float) -> None:
    for idx, ((tip, _base), prog) in enumerate(zip(STICKS, progresses)):
        lit = clamp(prog)
        if lit <= 0.01:
            # unlit tip: a small grainy bead of raw incense
            p.save()
            p.setPen(Qt.NoPen)
            p.setBrush(qcolor("#9a8c78", 235))
            p.drawEllipse(QPointF(tip.x() - 0.25, tip.y() + 0.3), 1.85, 1.45)
            p.setBrush(qcolor("#3d342b", 200))
            p.drawEllipse(QPointF(tip.x() + 0.45, tip.y() + 0.5), 1.05, 0.85)
            p.restore()
            continue
        flicker = 0.88 + 0.09 * math.sin(now * 11.3 + idx * 2.17) + 0.05 * math.sin(now * 21.7 + idx * 0.7)
        heat = clamp(lit * flicker + boost * 0.45)
        p.save()
        # warm bloom
        glow = QRadialGradient(tip.x(), tip.y() - 0.8, 25.0 * (0.6 + 0.4 * lit))
        glow.setColorAt(0.0, qcolor("#ffb95c", int(122 * heat)))
        glow.setColorAt(0.3, qcolor("#ff9440", int(58 * heat)))
        glow.setColorAt(0.68, qcolor("#ff7e3a", int(17 * heat)))
        glow.setColorAt(1.0, qcolor("#ff7e3a", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(tip.x(), tip.y() - 0.8), 25.0 * (0.6 + 0.4 * lit), 25.0 * (0.6 + 0.4 * lit))

        # incandescent core
        core = QRadialGradient(QPointF(tip.x() - 0.45, tip.y() - 0.65), 3.7)
        core.setColorAt(0.0, qcolor("#fffbea", int(255 * lit)))
        core.setColorAt(0.3, qcolor("#ffe6a6", int(250 * lit)))
        core.setColorAt(0.62, qcolor("#ffab4f", int(240 * lit)))
        core.setColorAt(0.9, qcolor("#e45d2d", int(215 * lit)))
        core.setColorAt(1.0, qcolor("#b73a22", 0))
        p.setBrush(core)
        p.drawEllipse(QPointF(tip.x() - 0.25, tip.y() - 0.3), 3.55, 3.75)

        # glowing embers at the boundary between shaft and burning tip
        p.setBrush(qcolor("#ffd489", int(160 * heat)))
        p.drawEllipse(QPointF(tip.x() + 0.35, tip.y() + 2.5), 1.05, 1.05)
        p.restore()


# --------------------------------------------------------------------------
# Smoke: layered ribbons animated from deterministic curl fields
# --------------------------------------------------------------------------
_SMOKE_STRANDS = 13
_SMOKE_PARAMS = []
_rng = random.Random(20260618)
for _s in range(3):
    _strands = []
    for _i in range(_SMOKE_STRANDS):
        _strands.append(
            {
                "bias": _rng.uniform(-1.0, 1.0),
                "phase": _rng.uniform(0, math.tau),
                "phase2": _rng.uniform(0, math.tau),
                "amp": _rng.uniform(0.62, 1.0),
                "rise": _rng.uniform(0.84, 1.0),
                    "growth": _rng.uniform(0.72, 1.0),
                    "alpha": _rng.uniform(0.62, 1.0),
                    "wave": _rng.uniform(4.2, 6.4),
                    "broad": _i % 4 == 0,
                    "cycle": 4.8 + (_i % 3) * 0.35,
                    "offset": _i / _SMOKE_STRANDS + _s * 0.137,
                    "breathe": _s * 1.7 + _i * 0.5,
            }
        )
    _SMOKE_PARAMS.append(_strands)

# ribbons drift a little towards the right, like a faint breeze
_SMOKE_DRIFT = (-2.0, 3.0, 8.0)
_SMOKE_HEIGHT = (124.0, 134.0, 124.0)
_SMOKE_SPREAD = 13.5
_RISE_NORM = 1.0 / (1.0 - math.exp(-2.15))


# rise slows as smoke diffuses; sampled once into a table so per-frame geometry
# stays cheap (this routine runs for ~30 ribbons every frame).
_RISE_TABLE = tuple((1.0 - math.exp(-2.15 * (i / 64.0))) * _RISE_NORM for i in range(65))
# Precomputed per-strand curl data in flat tuples keeps the hot loop allocation-light.
_SMOKE_PRE = tuple(
    tuple(
        (
            p["bias"], p["phase"], p["phase2"], p["amp"], p["rise"], p["growth"],
            p["alpha"], p["wave"], p["broad"], p["cycle"], p["offset"], p["breathe"],
        )
        for p in strands
    )
    for strands in _SMOKE_PARAMS
)
_SMOKE_COLORS = (
    (0.06, (245, 228, 203)),
    (0.24, (227, 218, 203)),
    (0.50, (205, 216, 212)),
    (0.78, (184, 214, 210)),
)


def smoke_ribbon(
    tip: QPointF,
    now: float,
    stick_index: int,
    strand_index: int,
    energy: float,
    samples: int = 14,
) -> tuple[QPolygonF, QLinearGradient, QBrush] | None:
    """Return one tapered, curling smoke ribbon rooted at a burning tip.

    The ribbon is indexed by a *front* u ∈ [0, 1] travelling up from the ember.
    Every strand is phase-shifted so the bundle reads as a continuous plume.
    """
    if energy <= 0.01:
        return None
    (bias, p_phase, p_phase2, amp_k, rise_k, growth_k,
     alpha_k, wave, is_broad, cycle, offset, breathe_k) = _SMOKE_PRE[stick_index][strand_index]
    # front advances from ember to the top, then the tail follows it out
    phase = (now / cycle + offset) % 1.0
    env = smoothstep(0.0, 0.12, phase) * (1.0 - smoothstep(0.68, 1.0, phase))
    if env <= 0.004:
        return None
    rise_h = _SMOKE_HEIGHT[stick_index] * rise_k
    amp = _SMOKE_SPREAD * amp_k
    drift = _SMOKE_DRIFT[stick_index]
    base_w = 1.5 if is_broad else 0.9
    grow = (11.5 if is_broad else 6.2) * growth_k
    alpha_peak = (26 if is_broad else 76) * alpha_k * env * energy
    if alpha_peak > 255.0:
        alpha_peak = 255.0

    sin = math.sin
    sqrt = math.sqrt
    breathe = 2.4 * sin(now * 0.63 + breathe_k)
    inv_n = 1.0 / samples
    rise_tab = _RISE_TABLE

    tx = tip.x()
    ty = tip.y()
    centers: list[tuple[float, float]] = []
    widths: list[float] = []
    bias_k = bias * 10.0
    for i in range(samples + 1):
        tau = i * inv_n * phase
        idx = tau * 64.0
        lo = int(idx)
        if lo > 63:
            lo = 63
        rise = rise_h * (rise_tab[lo] + (rise_tab[lo + 1] - rise_tab[lo]) * (idx - lo))
        w = tau * wave
        sway = sin(p_phase + w * 3.2 + 1.2 * sin(p_phase2 + 2.4 * tau))
        sway2 = sin(p_phase2 * 1.7 - 6.8 * tau + w)
        s = sqrt(tau)
        t15 = tau * s  # tau ** 1.5
        lateral = (bias_k + amp * (0.72 * sway + 0.28 * sway2)) * t15
        lateral += drift * t15 * tau * 0.4 + breathe * t15 * sqrt(s)
        centers.append((tx + lateral, ty - 2.0 - rise))
        widths.append(base_w + grow * t15 * sqrt(s))

    left_pts: list[QPointF] = []
    right_pts: list[QPointF] = []
    last = samples
    for i in range(samples + 1):
        c_x, c_y = centers[i]
        if i == 0:
            n_x, n_y = centers[1][0] - c_x, centers[1][1] - c_y
            dx = n_x * 0.15
            dy = -abs(n_y) - 1e-6
        elif i == last:
            dx, dy = c_x - centers[i - 1][0], c_y - centers[i - 1][1]
        else:
            dx = centers[i + 1][0] - centers[i - 1][0]
            dy = centers[i + 1][1] - centers[i - 1][1]
        inv = 1.0 / math.hypot(dx, dy)
        nx = -dy * inv
        ny = dx * inv
        half = widths[i] * 0.5
        left_pts.append(QPointF(c_x + nx * half, c_y + ny * half))
        right_pts.append(QPointF(c_x - nx * half, c_y - ny * half))

    polygon = QPolygonF(left_pts + right_pts[::-1])
    grad = QLinearGradient(tx, ty, tx + drift, ty - rise_h)
    grad.setColorAt(0.0, QColor(255, 240, 214, 0))
    for stop, (r, g, b) in _SMOKE_COLORS:
        grad.setColorAt(stop, QColor(r, g, b, int(alpha_peak * (0.82 if stop == 0.24 else 0.5 if stop == 0.5 else 0.21 if stop == 0.78 else 1.0))))
    grad.setColorAt(1.0, QColor(184, 214, 210, 0))
    return polygon, grad, QBrush(grad)


def draw_smoke(p: QPainter, now: float, progresses: tuple[float, float, float], boost: float) -> None:
    p.save()
    p.setPen(Qt.NoPen)
    p.setRenderHint(QPainter.Antialiasing, True)
    for si, (tip, _base) in enumerate(STICKS):
        energy = smoothstep(0.3, 1.0, progresses[si]) * (1.0 + 0.22 * boost)
        if energy <= 0.01:
            continue
        # soft haze close to the tip so smoke feels connected to the ember
        haze = QRadialGradient(tip.x(), tip.y() - 7.0, 11.0)
        haze.setColorAt(0.0, qcolor("#f4e2c8", int(26 * energy)))
        haze.setColorAt(1.0, qcolor("#f4e2c8", 0))
        p.setBrush(haze)
        p.drawEllipse(QPointF(tip.x(), tip.y() - 7.0), 11.0, 16.0)
        for k in range(_SMOKE_STRANDS):
            ribbon = smoke_ribbon(tip, now, si, k, energy)
            if ribbon is None:
                continue
            polygon, _grad, brush = ribbon
            p.setBrush(brush)
            p.drawPath(_polygon_path(polygon))
    p.restore()


def draw_ribbon_into(p: QPainter, polygon: QPolygonF, grad: QLinearGradient) -> None:
    """Fast fill for ribbons used by the smoke layer."""
    p.setBrush(QBrush(grad))
    p.drawPath(_polygon_path(polygon))


# --------------------------------------------------------------------------
# Counter and feedback effects
# --------------------------------------------------------------------------
def draw_counter(p: QPainter, count: int, now: float, pop: float, flash: float) -> None:
    label = "上香次数"
    f = font("sans", 12.0)
    label_y = 558.0
    label_color = mix_rgb("#c7b292", "#ffe8bc", flash * 0.7)
    label_color.setAlpha(228)
    width = _spaced_width(label, f, 3.0)
    draw_spaced_text(p, label, CX, label_y, f, label_color, spacing=3.0, anchor="center", center=True)

    # tapering rules on both sides of the caption
    y = label_y
    for direction in (-1, 1):
        inner = CX + direction * (width / 2 + 15)
        outer = CX + direction * (width / 2 + 68)
        g = QLinearGradient(inner, y, outer, y)
        g.setColorAt(0.0, qcolor(GOLD, 142))
        g.setColorAt(1.0, qcolor(GOLD, 0))
        p.setPen(QPen(QBrush(g), 0.95))
        p.drawLine(QPointF(inner, y), QPointF(outer, y))
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(GOLD, 184))
        p.drawEllipse(QPointF(inner - direction * 4.5, y), 1.35, 1.35)

    # the count itself (auto-fits very large numbers so they never leave the card)
    number_text = f"{max(0, count):,}"
    number_px = 61.0
    while True:
        nf = font("num", number_px, QFont.DemiBold)
        nf.setLetterSpacing(QFont.AbsoluteSpacing, 1.6)
        fm = QFontMetricsF(nf)
        number_w = fm.horizontalAdvance(number_text)
        if number_w <= 242.0 or number_px <= 24:
            break
        number_px -= 1.0
    suffix = "次"
    sf = font("sans", 15.0)
    fm_s = QFontMetricsF(sf)
    suffix_w = fm_s.horizontalAdvance(suffix)
    gap = 8.0
    total = number_w + gap + suffix_w
    start_x = CX - total / 2
    center_y = 598.0
    baseline = center_y + fm.capHeight() / 2 + 1.0

    p.save()
    p.translate(CX, center_y)
    p.scale(pop, pop)
    p.translate(-CX, -center_y)

    # soft gilded bloom; brightest right after an offering
    if count > 0 or flash > 0:
        bloom = QRadialGradient(CX, center_y, 105)
        bloom.setColorAt(0.0, qcolor("#ffc978", int(20 + 44 * flash)))
        bloom.setColorAt(1.0, qcolor("#ffc978", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(bloom)
        p.drawEllipse(QPointF(CX, center_y), 105, 47)

    text_path = QPainterPath()
    text_path.addText(start_x, baseline, nf, number_text)
    # dark engraved under-edge
    p.save()
    p.translate(0, 2.0)
    p.fillPath(text_path, qcolor("#02060a", 190))
    p.restore()
    grad = QLinearGradient(0, center_y - 25, 0, center_y + 23)
    if count == 0:
        grad.setColorAt(0.0, qcolor("#ead9bc"))
        grad.setColorAt(0.55, qcolor("#c9ad83"))
        grad.setColorAt(1.0, qcolor("#a0835c"))
    else:
        grad.setColorAt(0.0, mix_rgb("#fff3d4", "#ffffff", flash * 0.6))
        grad.setColorAt(0.45, mix_rgb("#f5d393", "#ffeebd", flash * 0.5))
        grad.setColorAt(1.0, mix_rgb("#d2a25d", "#f1c886", flash * 0.45))
    p.fillPath(text_path, QBrush(grad))

    # suffix 次 sits on the same baseline as the digits
    p.setFont(sf)
    sc = qcolor("#d5bd92", 232)
    sc = mix_rgb(sc.name(), "#ffe7ba", flash * 0.6)
    sc.setAlpha(232)
    p.setPen(QPen(sc))
    p.drawText(QPointF(start_x + number_w + gap, baseline - 0.5), suffix)
    p.restore()


def draw_floating_text(p: QPainter, now: float, floats: list[dict]) -> None:
    for item in floats:
        age = now - item["t"]
        life = item.get("life", 0.95)
        if age < 0 or age > life:
            continue
        k = age / life
        rise = 38.0 * ease_out_cubic(k)
        fade = 1.0 - smoothstep(0.55, 1.0, k)
        scale = 0.72 + 0.34 * ease_out_cubic(min(1.0, age / 0.16))
        x = item["x"] + item.get("vx", 0.0) * age
        y = item["y"] - rise
        text = item.get("text", "+1")
        f = font("num", item.get("size", 22.0), QFont.DemiBold)
        p.save()
        p.translate(x, y)
        p.scale(scale, scale)
        p.setFont(f)
        fm = QFontMetricsF(f)
        w = fm.horizontalAdvance(text)
        p.setPen(QPen(qcolor("#8a391d", int(160 * fade))))
        p.drawText(QPointF(-w / 2 + 0.8, 2.8), text)
        p.setPen(QPen(qcolor("#ffcf7e", int(240 * fade))))
        p.drawText(QPointF(-w / 2, 0.0), text)
        p.setPen(QPen(qcolor("#fff7dc", int(210 * fade))))
        p.drawText(QPointF(-w / 2, 0.0), text)
        p.restore()


def draw_rings(p: QPainter, now: float, rings: list[dict]) -> None:
    p.save()
    for ring in rings:
        age = now - ring["t"]
        life = ring.get("life", 0.72)
        if age < 0 or age > life:
            continue
        k = age / life
        eased = ease_out_cubic(k)
        rx = lerp(82.0, 178.0, eased)
        ry = rx * 0.30
        alpha = (1 - k) ** 1.5 * ring.get("alpha", 130)
        color = QColor(ring.get("color", "#ffcf87"))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(qcolor(color.name(), int(alpha)), lerp(2.0, 0.9, k), Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QPointF(CX, RIM_Y + 1.0), rx, ry)
        if k < 0.55:
            p.setPen(QPen(qcolor("#ffeed0", int(alpha * 0.35)), 0.8))
            p.drawEllipse(QPointF(CX, RIM_Y + 1.0), rx * 0.82, ry * 0.82)
    p.restore()


def draw_sparks(p: QPainter, sparks: list[dict], now: float) -> None:
    sprite = make_glow_pixmap(64, "#ffd08a")
    p.save()
    for s in sparks:
        age = now - s["t"]
        life = s["life"]
        if age < 0 or age > life:
            continue
        k = age / life
        x = s["x"] + s["vx"] * age + 6.0 * math.sin(age * 4.1 + s["seed"]) * k
        y = s["y"] + s["vy"] * age + 16.0 * age * age
        fade = (1.0 - k) ** 1.25
        size = s["size"] * (0.55 + 0.45 * (1.0 - k))
        p.setOpacity(clamp(fade))
        p.drawPixmap(QRectF(x - size / 2, y - size / 2, size, size), sprite, QRectF(0, 0, 64, 64))
    p.restore()


def draw_atmosphere(p: QPainter, now: float, lit: float, boost: float) -> None:
    """Warm light gathering around the censer; cool when nothing is burning."""
    warm = QRadialGradient(CX, RIM_Y - 12.0, 182.0)
    wa = (0.0 if lit < 0.02 else 30 + 38 * boost)
    warm.setColorAt(0.0, qcolor("#ffb566", int(wa * (0.55 + 0.45 * lit))))
    warm.setColorAt(0.52, qcolor("#ff9c50", int(wa * 0.32)))
    warm.setColorAt(1.0, qcolor("#ff9c50", 0))
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(warm)
    p.drawEllipse(QPointF(CX, RIM_Y - 12.0), 184.0, 150.0)

    cool_strength = 1.0 - clamp(lit)
    if cool_strength > 0.01:
        cool = QRadialGradient(CX, RIM_Y - 10.0, 160.0)
        cool.setColorAt(0.0, qcolor("#79d9cd", int(18 * cool_strength)))
        cool.setColorAt(1.0, qcolor("#79d9cd", 0))
        p.setBrush(cool)
        p.drawEllipse(QPointF(CX, RIM_Y - 10.0), 164.0, 138.0)

    # light pooling under the feet
    pool = QRadialGradient(CX, CENSER_FEET_Y + 3.0, 108.0)
    pool.setColorAt(0.0, qcolor("#ffb469", int(16 + 36 * lit + 32 * boost)))
    pool.setColorAt(0.55, qcolor("#ff9648", int(6 + 12 * lit + 12 * boost)))
    pool.setColorAt(1.0, qcolor("#ff9648", 0))
    p.save()
    p.translate(CX, CENSER_FEET_Y + 3.0)
    p.scale(1.0, 0.2)
    p.setBrush(pool)
    p.drawEllipse(QPointF(0, 0), 126.0, 126.0)
    p.restore()
    p.restore()


# --------------------------------------------------------------------------
# Small app icon (censer glyph) for the taskbar / tray / exe
# --------------------------------------------------------------------------
def make_app_icon_pixmap(size: int = 256) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    s = size / 64.0
    p.scale(s, s)
    bg = QLinearGradient(0, 0, 0, 64)
    bg.setColorAt(0, qcolor("#2a211b"))
    bg.setColorAt(1, qcolor("#120f0f"))
    p.setPen(QPen(qcolor("#e2b979", 210), 1.6))
    p.setBrush(QBrush(bg))
    p.drawRoundedRect(QRectF(2.5, 2.5, 59, 59), 15, 15)
    # three sticks
    p.setPen(QPen(qcolor("#e77d59"), 2.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(32, 28), QPointF(32, 11))
    p.setPen(QPen(qcolor("#d96650"), 1.8, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(28, 30), QPointF(24, 15))
    p.drawLine(QPointF(36, 30), QPointF(40, 15))
    for x, y in ((32, 10.5), (24, 14.5), (40, 14.5)):
        glow = QRadialGradient(x, y, 5.5)
        glow.setColorAt(0, qcolor("#fff6cf", 245))
        glow.setColorAt(0.45, qcolor("#ffb148", 170))
        glow.setColorAt(1, qcolor("#ffb148", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(x, y), 5.5, 5.5)
    # bowl
    bowl = QPainterPath()
    bowl.moveTo(13, 33)
    bowl.lineTo(51, 33)
    bowl.cubicTo(51, 44, 46, 50, 39, 52)
    bowl.lineTo(25, 52)
    bowl.cubicTo(18, 50, 13, 44, 13, 33)
    bowl.closeSubpath()
    g = QLinearGradient(13, 33, 51, 52)
    g.setColorAt(0, qcolor("#f2cc8b"))
    g.setColorAt(0.5, qcolor("#b77a3d"))
    g.setColorAt(1, qcolor("#6e4423"))
    p.setBrush(QBrush(g))
    p.setPen(Qt.NoPen)
    p.drawPath(bowl)
    p.setBrush(qcolor("#b77a3d"))
    for cx in (21, 32, 43):
        p.drawRoundedRect(QRectF(cx - 3.2, 51, 6.4, 6.2), 2.2, 2.2)
    p.setPen(QPen(qcolor("#ffe1a5", 220), 2.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(15, 34), QPointF(49, 34))
    p.end()
    return pm
