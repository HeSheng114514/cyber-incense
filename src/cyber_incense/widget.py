"""赛博上香悬浮窗：原生无边框置顶窗口、点击上香、动效、托盘与右键菜单。"""
from __future__ import annotations

import ctypes
import math
import random
import sys
import time
from ctypes import wintypes

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFontMetricsF,
    QGuiApplication,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt5.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from . import artwork as A
from . import theme as T
from .state import StateStore

# ----------------------------------------------------------------------------
# Win32 helpers (kept tiny; failures never break the widget)
# ----------------------------------------------------------------------------
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_NOOWNERZORDER = 0x0200
SWP_FRAMECHANGED = 0x0020
WM_WAKEUP_NAME = "CyberIncenseWakeUp-v1"


def _user32():
    if sys.platform != "win32":
        return None
    try:
        return ctypes.WinDLL("user32", use_last_error=True)
    except OSError:
        return None


def _set_window_style(hwnd: int, topmost: bool) -> None:
    u = _user32()
    if u is None or not hwnd:
        return
    try:
        get_long = u.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else u.GetWindowLongW
        set_long = u.SetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else u.SetWindowLongW
        get_long.restype = ctypes.c_ssize_t
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        set_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        style = get_long(hwnd, GWL_EXSTYLE)
        style = (style & ~WS_EX_APPWINDOW) | WS_EX_TOOLWINDOW
        set_long(hwnd, GWL_EXSTYLE, style)
        u.SetWindowPos.argtypes = [
            wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
        ]
        u.SetWindowPos.restype = wintypes.BOOL
        insert_after = HWND_TOPMOST if topmost else HWND_NOTOPMOST
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        u.SetWindowPos(hwnd, insert_after, 0, 0, 0, 0, flags)
    except Exception:
        pass


def _is_window_topmost(hwnd: int) -> bool | None:
    u = _user32()
    if u is None or not hwnd:
        return None
    try:
        get_long = u.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else u.GetWindowLongW
        get_long.restype = ctypes.c_ssize_t
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        return bool(get_long(hwnd, GWL_EXSTYLE) & 0x00000008)  # WS_EX_TOPMOST
    except Exception:
        return None


def _clamp_to_area(x: int, y: int, width: int, height: int, area: QRect) -> QPoint:
    max_x = area.x() + area.width() - width
    max_y = area.y() + area.height() - height
    return QPoint(max(area.x(), min(x, max_x)), max(area.y(), min(y, max_y)))


# ----------------------------------------------------------------------------
# Widget
# ----------------------------------------------------------------------------
class IncenseWidget(QWidget):
    DESIGN_W = A.W
    DESIGN_H = A.H

    def __init__(self, store: StateStore | None = None, now: float | None = None, enable_tray: bool = True) -> None:
        super().__init__(None)
        self.store = store if store is not None else StateStore()
        self.state, self.notice = self.store.load()
        self.persist_ok = True

        # clock --------------------------------------------------------------
        self._sim_now = now
        self._clock_origin = time.monotonic()
        self._last_frame = self._now()

        # animation state ----------------------------------------------------
        # A restored count > 0 means the incense was already lit before restart.
        self.lit = self.state.count > 0
        self._lit_since = -1000.0
        self._last_offer = -1000.0
        self._pop_start = -1000.0
        self._pop_until = -1000.0
        self._flash_until = -1000.0
        self._boost = 0.0
        self._floats: list[dict] = []
        self._sparks: list[dict] = []
        self._rings: list[dict] = []
        self._rng = random.Random(88)

        # pointer state ------------------------------------------------------
        self.hover = False
        self.hover_button = False
        self.hover_censer = False
        self._pressed = False
        self._pressing_at: QPointF | None = None
        self._drag_armed = False
        self._dragging = False
        self._press_global = QPoint()
        self._drag_offset = QPoint()

        # caches / chrome ----------------------------------------------------
        self._scale = 1.0
        self._backdrop: QImage | None = None
        self._censer: QImage | None = None
        self._cache_key: tuple | None = None
        self._buffer: QImage | None = None
        self._steady: QImage | None = None
        self._steady_key: tuple | None = None
        self._tray: QSystemTrayIcon | None = None
        self._tray_menu: QMenu | None = None
        self._menu: QMenu | None = None
        self._quitting = False
        self._icon = QIcon(A.make_app_icon_pixmap(256))

        self._apply_screen_scale()
        self.setWindowTitle("赛博上香")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWindowIcon(self._icon)
        self.setAccessibleName("赛博上香")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self._restore_position()

        # timers -------------------------------------------------------------
        self._frame_timer = QTimer(self)
        self._frame_timer.setTimerType(Qt.PreciseTimer)
        self._frame_timer.timeout.connect(self._tick)

        self._wake_message = 0
        if sys.platform == "win32":
            try:
                self._wake_message = ctypes.windll.user32.RegisterWindowMessageW(WM_WAKEUP_NAME)
            except Exception:
                self._wake_message = 0

        if enable_tray:
            self._setup_tray()
        self._set_tooltip()

    # ------------------------------------------------------------------ clock
    def _now(self) -> float:
        if self._sim_now is not None:
            return self._sim_now
        return time.monotonic() - self._clock_origin

    def advance_for_test(self, seconds: float) -> None:
        base = self._now()
        self._sim_now = base + seconds
        self._tick()

    def _ensure_animation(self) -> None:
        if self._sim_now is not None:
            return
        if not self._frame_timer.isActive():
            self._last_frame = self._now()
            self._frame_timer.start(16)

    # ------------------------------------------------------------- geometry
    def _apply_screen_scale(self) -> None:
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        scale = min(1.0, (avail.height() - 8) / self.DESIGN_H, (avail.width() - 8) / self.DESIGN_W)
        # Floor (never round up) so the card always fits the available area.
        self._scale = max(0.55, math.floor(scale * 1000.0) / 1000.0)
        self.resize(int(round(self.DESIGN_W * self._scale)), int(round(self.DESIGN_H * self._scale)))

    def _screen_area(self, widget: QWidget | None = None) -> QRect:
        target = widget or self
        screen = QGuiApplication.screenAt(target.frameGeometry().center()) or QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

    def _default_position(self) -> QPoint:
        area = self._screen_area()
        return _clamp_to_area(area.right() - self.width() - 18, area.top() + 58, self.width(), self.height(), area)

    def _validated_position(self, x: int, y: int) -> QPoint | None:
        rect = QRect(x, y, self.width(), self.height())
        for screen in QGuiApplication.screens():
            avail = screen.availableGeometry()
            visible = rect.intersected(avail)
            if visible.width() >= min(120, self.width()) and visible.height() >= 80:
                return _clamp_to_area(x, y, self.width(), self.height(), avail)
        return None

    def _restore_position(self) -> None:
        pos = None
        if self.state.position is not None:
            pos = self._validated_position(*self.state.position)
        self.move(pos or self._default_position())

    # ---------------------------------------------------------------- state
    def _save_state(self) -> bool:
        try:
            self.store.save(self.state)
            self.persist_ok = True
            return True
        except OSError:
            self.persist_ok = False
            return False

    def _set_tooltip(self) -> None:
        if self._tray is not None:
            self._tray.setToolTip(f"赛博上香 · 已上香 {self.state.count} 次")

    # ---------------------------------------------------------------- actions
    def offer(self) -> bool:
        """一次点击 = 上香一次。达到计数上限时返回 False。"""
        if self.state.count >= A.MAX_COUNT:
            return False
        was_simulated = self._sim_now is not None
        simulated_now = self._sim_now
        self._ensure_live_clock()
        now = self._now()
        first_time = not self.lit
        self.state.count += 1
        if first_time:
            self.lit = True
            # In deterministic tests anchor ignition to the exact synthetic time.
            self._lit_since = simulated_now if was_simulated and simulated_now is not None else now
        self._last_offer = now
        self._pop_start = now
        self._pop_until = now + 0.36
        self._flash_until = now + 0.44
        self._boost = min(1.75, self._boost + 0.82)
        self._spawn_fx(first_time, now)
        self._save_state()
        self._set_tooltip()
        self._ensure_animation()
        self.update()
        return True

    def _ensure_live_clock(self) -> None:
        if self._sim_now is not None:
            base = self._sim_now
            self._sim_now = None
            self._clock_origin = time.monotonic() - base
        self._last_frame = self._now()

    def set_pinned(self, pinned: bool) -> None:
        self.state.pinned = bool(pinned)
        if self.isVisible() and sys.platform == "win32":
            _set_window_style(int(self.winId()), self.state.pinned)
        self._save_state()
        self.update()

    def toggle_pinned(self) -> None:
        self.set_pinned(not self.state.pinned)

    def reset_position(self) -> None:
        self.move(self._default_position())
        self.state.position = (self.x(), self.y())
        self._save_state()

    def quit_app(self) -> None:
        self._quitting = True
        self._frame_timer.stop()
        self.state.position = (self.x(), self.y())
        self._save_state()
        self.hide()
        QApplication.instance().quit()

    def _wake(self) -> None:
        """Called when the user launches the app a second time."""
        self._sim_now = None
        self.show()
        self.raise_()
        self.activateWindow()
        now = self._now()
        self._flash_until = now + 0.44
        self._pop_start = now
        self._pop_until = now + 0.36
        self._ensure_animation()
        self.update()

    def nativeEvent(self, event_type, message):  # noqa: N802
        if sys.platform == "win32" and self._wake_message:
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == self._wake_message:
                    self._wake()
                    return True, 0
            except Exception:
                pass
        return super().nativeEvent(event_type, message)

    def _spawn_fx(self, first_time: bool, now: float) -> None:
        n = 16 if first_time else 10
        for _ in range(n):
            side = self._rng.choice((-1, 1))
            self._sparks.append(
                {
                    "t": now + self._rng.uniform(0.0, 0.09),
                    "x": A.CX + self._rng.uniform(-46, 46),
                    "y": A.RIM_Y - self._rng.uniform(0, 15),
                    "vx": side * self._rng.uniform(8, 46),
                    "vy": -self._rng.uniform(46, 128),
                    "life": self._rng.uniform(0.5, 1.05),
                    "size": self._rng.uniform(5.0, 13.5),
                    "seed": self._rng.uniform(0, math.tau),
                }
            )
        self._rings.append({"t": now, "life": 0.74, "alpha": 144, "color": "#ffd08d"})
        if first_time:
            self._rings.append({"t": now + 0.14, "life": 0.9, "alpha": 104, "color": "#a6e6da"})
        else:
            self._rings.append({"t": now + 0.1, "life": 0.64, "alpha": 86, "color": "#ffc477"})
        self._floats.append(
            {
                "t": now,
                "x": A.CX + self._rng.uniform(-14, 14),
                "y": A.RIM_Y - 54.0,
                "vx": self._rng.uniform(-9, 9),
                "life": 0.94,
                "size": 22.0,
            }
        )

    # --------------------------------------------------------------- tray/menu
    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self._icon, self)
        tray.activated.connect(self._on_tray_activated)
        # Note: Build a separate menu for the context-menu-triggered popup so
        # the tray's persistent menu is never reparented or invalidated.
        self._tray_menu = self.build_menu()
        tray.setContextMenu(self._tray_menu)
        tray.show()
        self._tray = tray

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self._sim_now = None
            self.offer()

    def build_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setStyleSheet(
            """
            QMenu { background-color: #1b232c; color: #f1e5cf; border: 1px solid #8c704a;
                    padding: 7px 6px; font-size: 13px; }
            QMenu::item { padding: 7px 26px 7px 14px; border-radius: 6px; min-width: 152px; }
            QMenu::item:selected { background-color: #382a20; color: #ffe2aa; }
            QMenu::separator { height: 1px; background: #4d4033; margin: 6px 10px; }
            """
        )
        offer = menu.addAction("上香一次")
        offer.triggered.connect(self._menu_offer)
        pin = menu.addAction("窗口置顶")
        pin.setCheckable(True)
        pin.setChecked(bool(self.state.pinned))
        pin.triggered.connect(self.set_pinned)
        pin.setEnabled(sys.platform == "win32")
        pin.setToolTip("" if sys.platform == "win32" else "仅 Windows 版支持切换置顶")
        menu.addSeparator()
        home = menu.addAction("回到默认位置")
        home.triggered.connect(self.reset_position)
        quit_action = menu.addAction("退出上香")
        quit_action.triggered.connect(self.quit_app)
        self._menu = menu
        return menu

    def _menu_offer(self) -> None:
        if self._sim_now is None:
            self.offer()

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = self.build_menu()
        menu.ensurePolished()
        screen = QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            size = menu.sizeHint()
            global_pos = QPoint(
                max(avail.left(), min(global_pos.x(), avail.right() - size.width())),
                max(avail.top(), min(global_pos.y(), avail.bottom() - size.height())),
            )
        menu.exec_(global_pos)
        menu.deleteLater()

    # --------------------------------------------------------------- animation
    def _lit_progress(self, now: float, index: int) -> float:
        if not self.lit:
            return 0.0
        elapsed = now - self._lit_since - A.STICK_DELAYS[index]
        return max(0.0, min(1.0, elapsed / A.IGNITE_DURATION))

    def _boost_value(self, now: float) -> float:
        since = now - self._last_offer
        if since < 0:
            return self._boost
        return self._boost * math.exp(-since * 2.8)

    def _validate_steady(self, now: float) -> None:
        """Testing hook: whether the calm composite can be blitted unchanged."""
        if not self._calm_now(now):
            return False
        return self._steady is not None and self._steady_key == self._steady_key_for(now)

    def _dynamic(self, now: float) -> bool:
        if self.lit:
            return True
        if self.hover or self._pressed or self._dragging:
            return True
        return False

    def _tick(self) -> None:
        now = self._now()
        self._boost = self._boost_value(now)
        self._sparks = [s for s in self._sparks if now - s["t"] <= s["life"] + 0.12]
        self._floats = [f for f in self._floats if now - f["t"] <= f["life"] + 0.06]
        self._rings = [r for r in self._rings if now - r["t"] <= r["life"] + 0.06]
        self.update()
        if self._frame_timer.isActive():
            # Smooth 60 fps only while something is happening; settle to 25 fps
            # for the calm, steady state so a burning widget stays light.
            busy = (
                self._boost > 0.03
                or now < self._flash_until
                or now < self._lit_since + 1.08
                or self._dragging
                or self.hover_button
                or self.hover_censer
                or self._pressed
            )
            # Full 60 fps while offering / hovering; 20 fps for the calm steady
            # state (soft smoke needs no more) to keep a burning widget light.
            interval = 16 if busy else 50
            if self._frame_timer.interval() != interval:
                self._frame_timer.setInterval(interval)
            if not self._dynamic(now):
                self._frame_timer.stop()

    # --------------------------------------------------------------- rendering
    def _ensure_caches(self) -> float:
        """Build the static layers at physical resolution. Returns pixel scale.

        Caches are plain physical-pixel images (no logical DPR attached), so a
        painter scaled by pixel_scale maps design coordinates straight onto the
        device grid. This avoids any double scaling on 125/150/200% displays.
        """
        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        key = (self.width(), self.height(), self._scale, dpr)
        if key == self._cache_key and self._backdrop is not None and self._censer is not None:
            return self._pixel_scale
        pw, ph = max(1, int(round(self.width() * dpr))), max(1, int(round(self.height() * dpr)))
        pixel_scale = self._scale * dpr
        self._cache_key = key
        self._pixel_scale = pixel_scale
        self._phys_size = (pw, ph)

        # 1) static chrome: card, header, title, subtitle
        backdrop = QImage(pw, ph, QImage.Format_ARGB32_Premultiplied)
        backdrop.fill(Qt.transparent)
        p = QPainter(backdrop)
        try:
            p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform, True)
            p.scale(pixel_scale, pixel_scale)
            A.draw_card_background(p)
            A.draw_brand_line(p, 0.0)
            A.draw_title(p, 0.0)
            A.draw_subtitle(p)
        finally:
            p.end()
        self._backdrop = backdrop

        # 2) the censer, cached on its own transparent layer
        censer = QImage(pw, ph, QImage.Format_ARGB32_Premultiplied)
        censer.fill(Qt.transparent)
        cp = QPainter(censer)
        try:
            cp.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing, True)
            cp.scale(pixel_scale, pixel_scale)
            A.draw_censer_base(cp)
        finally:
            cp.end()
        self._censer = censer
        self._steady = None
        self._steady_key = None
        return pixel_scale

    def _calm_now(self, now: float) -> bool:
        """True when nothing is happening except the gentle steady burning."""
        return (
            self.lit
            and self._boost_value(now) <= 0.03
            and now >= self._flash_until
            and now >= self._lit_since + 1.08
            and not self._dragging
            and not self._pressed
            and not self.hover
            and not self.hover_button
            and not self.hover_censer
            and not self._floats
            and not self._sparks
            and not self._rings
        )

    def _steady_key_for(self, now: float) -> tuple:
        # The ring of the calm scene's light is quantised; a stamp that changes
        # every 0.9 s recomputes the packed base layer, everything else is blit.
        return (self._cache_key, self.state.count, bool(self.persist_ok), self.notice, int((now + 1e6) / 0.9))

    def _paint_calm(self, buf: QImage, now: float) -> None:
        """Steady burning: blit a cached full scene and redraw only embers + smoke."""
        ps = self._pixel_scale
        key = self._steady_key_for(now)
        if self._steady is None or self._steady_key != key:
            steady = QImage(buf.width(), buf.height(), QImage.Format_ARGB32_Premultiplied)
            steady.fill(Qt.transparent)
            sp = QPainter(steady)
            try:
                sp.setCompositionMode(QPainter.CompositionMode_Source)
                sp.drawImage(0, 0, self._backdrop)
                sp.setCompositionMode(QPainter.CompositionMode_SourceOver)
                sp.scale(ps, ps)
                A.draw_dial(sp, now * 0.62 + 37.0, 1.0, 0.16)
                A.draw_atmosphere(sp, now, 1.0, 0.13)
                sp.save()
                sp.resetTransform()
                sp.drawImage(0, 0, self._censer)
                sp.restore()
                A.draw_sticks(sp, (1.0, 1.0, 1.0))
                A.draw_censer_front(sp)
                A.draw_counter(sp, self.state.count, now, 1.0, 0.0)
                self._paint_button(sp, now)
                if not self.persist_ok or self.notice:
                    self._paint_notice(sp, now)
            finally:
                sp.end()
            self._steady = steady
            self._steady_key = key

        p = QPainter(buf)
        try:
            # One packed blit for the whole calm base; caches stay 32-bit so
            # alpha is preserved around the rounded card.
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.drawImage(0, 0, self._steady)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing, True)
            p.scale(ps, ps)
            A.draw_embers(p, now, (1.0, 1.0, 1.0), 0.0)
            A.draw_smoke(p, now, (1.0, 1.0, 1.0), 0.0)
        finally:
            p.end()

    def _render_frame(self, now: float) -> QImage:
        ps = self._ensure_caches()
        pw, ph = self._phys_size
        if self._buffer is None or self._buffer.width() != pw or self._buffer.height() != ph:
            self._buffer = QImage(pw, ph, QImage.Format_ARGB32_Premultiplied)
        buf = self._buffer
        if self._calm_now(now):
            self._paint_calm(buf, now)
            return buf
        p = QPainter(buf)
        try:
            p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform, True)
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.drawImage(0, 0, self._backdrop)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.scale(ps, ps)
            lit_strength = 0.0
            if self.lit:
                lit_strength = T.ease_in_out(max(0.0, min(1.0, (now - self._lit_since) / 0.9)))
            boost = self._boost_value(now)
            breath = 0.5 + 0.5 * math.sin(now * 1.35)
            ambient = boost + (0.085 * breath if self.lit else 0.0) + (0.10 if self.hover and not self._dragging else 0.0)
            progresses = tuple(self._lit_progress(now, i) for i in range(3))
            A.draw_dial(p, now, lit_strength, min(1.6, ambient))
            A.draw_atmosphere(p, now, lit_strength, ambient)
            A.draw_rings(p, now, self._rings)
            p.save()
            p.resetTransform()
            p.drawImage(0, 0, self._censer)
            p.restore()
            A.draw_sticks(p, progresses)
            p.save()
            try:
                self._paint_dynamic(p, now)
            finally:
                p.restore()
        finally:
            p.end()
        return buf

    def _paint_dynamic(self, p: QPainter, now: float) -> None:
        # Warm light swelling above the burning censer. The steady ambient glow
        # is baked into the calm base layer; this only draws transients.
        boost = self._boost_value(now)
        lit_strength = 0.0
        if self.lit:
            lit_strength = T.ease_in_out(max(0.0, min(1.0, (now - self._lit_since) / 0.9)))
        if boost > 0.12 or (self.lit and now < self._lit_since + 1.25 and boost > 0.02):
            ga = (18 + 40 * boost) * lit_strength
            if ga > 0.6:
                glow = QRadialGradient(A.CX, A.RIM_Y - 18.0, 160.0)
                glow.setColorAt(0.0, T.qcolor("#ffad5e", int(min(255, ga))))
                glow.setColorAt(0.55, T.qcolor("#ff9b50", int(min(255, ga * 0.28))))
                glow.setColorAt(1.0, T.qcolor("#ff9b50", 0))
                p.save()
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(A.CX, A.RIM_Y - 18.0), 164.0, 126.0)
                p.restore()

        progresses = (self._lit_progress(now, 0), self._lit_progress(now, 1), self._lit_progress(now, 2))
        fully_lit = self.lit and now >= self._lit_since + 0.75
        if not fully_lit:
            A.draw_sticks(p, progresses)
            A.draw_censer_front(p)
        A.draw_embers(p, now, progresses, boost)
        A.draw_smoke(p, now, progresses, boost)
        if self._sparks:
            A.draw_sparks(p, self._sparks, now)
        if self.hover or self.hover_button or self.hover_censer:
            self._paint_hit_glow(p, now, 1.0 if self.lit else 0.0)

        pop = 1.0
        if now < self._pop_until:
            k = max(0.0, (now - self._pop_start) / (self._pop_until - self._pop_start))
            pop = 1.0 + 0.20 * math.sin(math.pi * k) * (1.0 - 0.35 * k)
        flash = 0.0
        if now < self._flash_until:
            flash = max(0.0, 1.0 - (now - self._last_offer) / 0.44) ** 1.5
        A.draw_counter(p, self.state.count, now, pop, flash)
        if self._floats:
            A.draw_floating_text(p, now, self._floats)
        self._paint_button(p, now)
        if not self.persist_ok or self.notice:
            self._paint_notice(p, now)

    def paintEvent(self, event) -> None:  # noqa: N802
        buf = self._render_frame(self._now())
        paint = QPainter(self)
        try:
            # The buffer holds physical device pixels; map it 1:1 onto the
            # widget's logical rectangle so high-DPI displays never clip it.
            paint.setRenderHint(QPainter.SmoothPixmapTransform, False)
            paint.drawImage(QRectF(0.0, 0.0, float(self.width()), float(self.height())), buf)
        finally:
            paint.end()

    def _paint_hit_glow(self, p: QPainter, now: float, lit_strength: float) -> None:
        if not (self.hover_censer or self.hover_button) or self._dragging:
            return
        k = 0.5 + 0.5 * math.sin(now * 3.4)
        alpha = int((0.55 + 0.25 * k) * 62)
        p.save()
        p.setPen(QPen(T.qcolor("#ffe1a8", alpha), 1.15))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(A.CX, A.RIM_Y - 24.0), 149.0 + k * 2.0, 151.0 + k * 2.0)
        p.restore()

    def _paint_button(self, p: QPainter, now: float) -> None:
        rect = A.MAIN_BUTTON_RECT
        hovered = self.hover_button and not self._dragging
        pressed = self._pressed and self._pressing_at is not None and self._hit_button(self._pressing_at) and hovered
        p.save()
        p.translate(0.0, 1.5 if pressed else 0.0)

        # warm halo beneath the button, softer when idle
        mult = 1.32 if hovered else 0.82
        for grow, alpha in ((7.0, 18), (4.0, 26), (1.8, 38)):
            p.setPen(Qt.NoPen)
            p.setBrush(T.qcolor("#ff8558", int(alpha * mult)))
            r = rect.adjusted(-grow, -grow * 0.55, grow, grow * 1.05)
            p.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)

        if self.lit:
            top = "#e35c42" if hovered else "#cd4c38"
            bottom = "#a33028"
            if pressed:
                top, bottom = "#b03a2e", "#84221d"
        else:
            top = "#e4684d" if hovered else "#c24736"
            bottom = "#942a23"
            if pressed:
                top, bottom = "#a03329", "#7c1e1a"
        if hovered and not pressed:
            top = QColor(top).lighter(105).name()

        path = QPainterPath()
        path.addRoundedRect(rect, rect.height() / 2.0, rect.height() / 2.0)
        grad = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        grad.setColorAt(0.0, QColor(top))
        grad.setColorAt(0.52, QColor(top).darker(111))
        grad.setColorAt(1.0, QColor(bottom))
        p.setBrush(grad)
        p.setPen(Qt.NoPen)
        p.drawPath(path)

        # lacquer sheen and a darker lower lip
        p.save()
        p.setClipPath(path)
        sheen = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        sheen.setColorAt(0.0, T.qcolor("#fff3dd", 66 if not pressed else 26))
        sheen.setColorAt(0.42, T.qcolor("#fff3dd", 16))
        sheen.setColorAt(1.0, T.qcolor("#fff3dd", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(sheen)
        p.drawEllipse(QRectF(rect.left() - 26, rect.top() - rect.height() * 0.95, rect.width() + 52, rect.height() * 1.95))
        lip = QLinearGradient(0, rect.bottom() - 12, 0, rect.bottom())
        lip.setColorAt(0.0, T.qcolor("#2a0c0b", 0))
        lip.setColorAt(1.0, T.qcolor("#2a0c0b", 74))
        p.setBrush(lip)
        p.drawRect(QRectF(rect.left(), rect.bottom() - 12, rect.width(), 12))
        p.restore()

        rim = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
        rim.setColorAt(0.0, T.qcolor("#ffe3ad", 232))
        rim.setColorAt(0.4, T.qcolor("#f5b984", 148))
        rim.setColorAt(1.0, T.qcolor("#76201a", 226))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rim, 1.25))
        p.drawRoundedRect(rect.adjusted(0.6, 0.6, -0.6, -0.6), rect.height() / 2.0, rect.height() / 2.0)

        # label + four-point star glyph, optically centred
        label = "再上香" if self.lit else "点上香"
        f = T.font("serif", 20.0)
        fm = QFontMetricsF(f)
        spacing = 2.4
        widths = [fm.horizontalAdvance(ch) for ch in label]
        text_w = sum(widths) + spacing * (len(label) - 1)
        icon_w = 14.0
        gap = 10.0
        total = icon_w + gap + text_w
        x = A.CX - total / 2.0
        cy = rect.center().y() - (0.4 if pressed else 0.0)
        baseline = cy + fm.capHeight() / 2.0

        ix = x + icon_w / 2.0
        spark = QPainterPath()
        for k in range(8):
            ang = -math.pi / 2 + k * math.pi / 4
            rr = 7.2 if k % 2 == 0 else 2.15
            pt = QPointF(ix + math.cos(ang) * rr, cy - 0.6 + math.sin(ang) * rr)
            (spark.moveTo if k == 0 else spark.lineTo)(pt)
        spark.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(T.qcolor("#fff6dc", 68))
        p.drawEllipse(QPointF(ix, cy - 0.6), 8.0, 8.0)
        p.setBrush(T.qcolor("#ffeec6", 248))
        p.drawPath(spark)
        p.setBrush(T.qcolor("#fff8e6", 235))
        p.drawEllipse(QPointF(ix, cy - 0.6), 1.7, 1.7)

        p.setFont(f)
        cursor = x + icon_w + gap
        p.setPen(QPen(T.qcolor("#4a140f", 170)))
        for ch, w in zip(label, widths):
            p.drawText(QPointF(cursor + 0.6, baseline + 1.3), ch)
            cursor += w + spacing
        cursor = x + icon_w + gap
        p.setPen(QPen(T.qcolor("#fff4df", 250)))
        for ch, w in zip(label, widths):
            p.drawText(QPointF(cursor, baseline), ch)
            cursor += w + spacing

        if hovered and not pressed:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(T.qcolor("#ffe8bd", 92), 1.0))
            p.drawRoundedRect(rect.adjusted(-3.6, -3.6, 3.6, 3.6), rect.height() / 2.0 + 3.6, rect.height() / 2.0 + 3.6)
        p.restore()

    def _paint_notice(self, p: QPainter, now: float) -> None:
        # Two kinds of notice: a recovered corrupt ledger (persisted notice on
        # the state) is shown while persist_ok; a write failure replaces it.
        if self.persist_ok and not self.notice:
            return
        text = self.notice if self.persist_ok else "香火簿暂时无法写入，次数仅保留在本次窗口"
        p.save()
        f = T.font("sans", 10.5)
        fm = QFontMetricsF(f)
        w = fm.horizontalAdvance(text) + 24.0
        r = QRectF(A.CX - w / 2, 150.0, w, 23.0)
        p.setPen(Qt.NoPen)
        p.setBrush(T.qcolor("#4a2320", 242))
        p.drawRoundedRect(r, 11.5, 11.5)
        p.setPen(QPen(T.qcolor("#f4b295", 120), 0.8))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 11.5, 11.5)
        p.setFont(f)
        p.setPen(T.qcolor("#ffe3c7", 248))
        p.drawText(r, Qt.AlignCenter, text)
        p.restore()

    # ---------------------------------------------------------------- pointer
    def _design_pos(self, pos: QPoint) -> QPointF:
        return QPointF(pos) / self._scale

    def _hit_button(self, pos: QPointF) -> bool:
        return A.MAIN_BUTTON_RECT.contains(pos)

    def _hit_censer(self, pos: QPointF) -> bool:
        dx = (pos.x() - A.CX) / 148.0
        dy = (pos.y() - (A.RIM_Y - 22.0)) / 162.0
        return dx * dx + dy * dy <= 1.0

    def _hit_surface(self, pos: QPointF) -> bool:
        return A.CARD.contains(pos)

    def _update_hover(self, pos: QPointF) -> None:
        self.hover_button = self._hit_button(pos)
        self.hover_censer = self._hit_censer(pos) and not self.hover_button
        self.hover = self._hit_surface(pos)
        self._update_cursor()

    def _update_cursor(self) -> None:
        if self._dragging:
            self.setCursor(Qt.ClosedHandCursor)
        elif self.hover_button:
            self.setCursor(Qt.PointingHandCursor)
        elif self.hover:
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.setCursor(Qt.ArrowCursor)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPos())
            event.accept()
            return
        if event.button() != Qt.LeftButton:
            event.ignore()
            return
        pos = self._design_pos(event.pos())
        self._pressed = True
        self._pressing_at = pos
        self._dragging = False
        self._press_global = event.globalPos()
        self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
        self._drag_armed = self._hit_surface(pos) and not self._hit_button(pos)
        self._update_hover(pos)
        self._ensure_animation()
        self.update()
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._pressed and (event.buttons() & Qt.LeftButton):
            if self._drag_armed:
                travel = event.globalPos() - self._press_global
                if not self._dragging and (abs(travel.x()) > 4 or abs(travel.y()) > 4):
                    self._dragging = True
                if self._dragging:
                    point = event.globalPos() - self._drag_offset
                    screen = QGuiApplication.screenAt(event.globalPos()) or QGuiApplication.screenAt(self.frameGeometry().center())
                    if screen is not None:
                        area = screen.availableGeometry()
                        point = _clamp_to_area(point.x(), point.y(), self.width(), self.height(), area)
                    self.move(point)
                self._update_cursor()
                self._ensure_animation()
            else:
                # pressed on the CTA then slid off → cancels; slid back → re-arms
                self._update_hover(self._design_pos(event.pos()))
            event.accept()
            return
        pos = self._design_pos(event.pos())
        before = (self.hover, self.hover_button, self.hover_censer)
        self._update_hover(pos)
        if before != (self.hover, self.hover_button, self.hover_censer):
            self._ensure_animation()
            self.update()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.LeftButton:
            event.ignore()
            return
        was_pressed = self._pressed
        was_dragging = self._dragging
        pressed_pos = self._pressing_at
        self._pressed = False
        self._dragging = False
        self._drag_armed = False
        self._pressing_at = None
        pos = self._design_pos(event.pos())
        inside = QRect(QPoint(0, 0), self.size()).contains(event.pos())
        self._update_hover(pos)
        if not was_pressed:
            event.accept()
            return
        if was_dragging:
            self.state.position = (self.x(), self.y())
            self._save_state()
            self._ensure_animation()
            self.update()
            event.accept()
            return
        if pressed_pos is not None and inside:
            if self._hit_button(pressed_pos):
                if self._hit_button(pos):
                    self.offer()
            elif self._hit_censer(pressed_pos) and self._hit_censer(pos):
                self.offer()
        self._ensure_animation()
        self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        # Qt sends press → release → dblclick → release; treat the dblclick as
        # the second press so a fast double-click yields two offerings.
        if event.button() == Qt.LeftButton:
            self.mousePressEvent(event)
            return
        event.ignore()

    def leaveEvent(self, event) -> None:  # noqa: N802
        if not self._pressed and not self._dragging:
            self.hover = False
            self.hover_button = False
            self.hover_censer = False
            self._update_cursor()
            self.update()
        super().leaveEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._ensure_animation()
        super().enterEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        self._show_context_menu(event.globalPos())
        event.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._tray is not None:
            self._tray.hide()
        self._frame_timer.stop()
        self.state.position = (self.x(), self.y())
        self._save_state()
        super().closeEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if sys.platform == "win32":
            _set_window_style(int(self.winId()), bool(self.state.pinned))
        self._ensure_animation()
        self.update()


def enable_high_dpi() -> None:
    """Must run before QApplication is constructed."""
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def create_application(argv: list[str] | None = None) -> QApplication:
    existing = QApplication.instance()
    if existing is not None:
        return existing
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("赛博上香")
    app.setApplicationDisplayName("赛博上香")
    # Closing the only window (Alt+F4 / 右键退出) must end the process rather
    # than leave an invisible orphan running.
    app.setQuitOnLastWindowClosed(True)
    T.load_fonts()
    return app
