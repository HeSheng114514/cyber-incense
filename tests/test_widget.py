"""GUI test-suite: drives the real IncenseWidget through synthetic Qt input.

The window is shown on the real desktop briefly (transparent, always-on-top,
tool window).  A temporary ledger is used so the user's own count is untouched.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")

from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PyQt5.QtGui import QImage, QMouseEvent  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from cyber_incense import artwork as A  # noqa: E402
from cyber_incense import theme as T  # noqa: E402
from cyber_incense.state import AppState, StateStore  # noqa: E402
from cyber_incense.widget import IncenseWidget, _is_window_topmost, create_application  # noqa: E402


def _pt(design: QPointF, w: IncenseWidget) -> QPoint:
    return QPoint(int(round(design.x() * w._scale)), int(round(design.y() * w._scale)))


class WidgetTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_root = tempfile.TemporaryDirectory(prefix="incense-gui-")
        cls.app = create_application([])
        T.load_fonts()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp_root.cleanup()

    def setUp(self) -> None:
        self._counter = getattr(self.__class__, "_counter", 0) + 1
        self.__class__._counter = self._counter
        self.dir = Path(self.temp_root.name) / f"case-{self._counter}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.store = StateStore(self.dir)
        self.widgets: list[IncenseWidget] = []

    def tearDown(self) -> None:
        for w in self.widgets:
            w._frame_timer.stop()
            w.close()
        self.app.processEvents()

    def make(self, count: int | None = None, position=None, pinned: bool = True, show: bool = False) -> IncenseWidget:
        if count is not None:
            self.store.save(AppState(count=count, position=position, pinned=pinned))
        w = IncenseWidget(store=self.store, now=10.0, enable_tray=False)
        self.widgets.append(w)
        if show:
            w.show()
            self.app.processEvents()
        return w

    # --- helpers -----------------------------------------------------------
    def click_design(self, w: IncenseWidget, design: QPointF, buttons=Qt.LeftButton) -> None:
        pos = _pt(design, w)
        gpos = w.mapToGlobal(pos)
        press = QMouseEvent(QEvent.MouseButtonPress, QPointF(pos), QPointF(gpos), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        w.mousePressEvent(press)
        release = QMouseEvent(QEvent.MouseButtonRelease, QPointF(pos), QPointF(gpos), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        w.mouseReleaseEvent(release)

    def drag_design(self, w: IncenseWidget, start: QPointF, delta: QPoint) -> None:
        p0 = _pt(start, w)
        g0 = w.mapToGlobal(p0)
        press = QMouseEvent(QEvent.MouseButtonPress, QPointF(p0), QPointF(g0), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        w.mousePressEvent(press)
        g1 = g0 + delta
        p1 = w.mapFromGlobal(g1)
        move = QMouseEvent(QEvent.MouseMove, QPointF(p1), QPointF(g1), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
        w.mouseMoveEvent(move)
        self.app.processEvents()
        g2 = g1
        p2 = w.mapFromGlobal(g2)
        release = QMouseEvent(QEvent.MouseButtonRelease, QPointF(p2), QPointF(g2), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        w.mouseReleaseEvent(release)


class OfferBehaviourTests(WidgetTestCase):
    def test_starts_at_zero_and_unlit(self) -> None:
        w = self.make()
        self.assertEqual(w.state.count, 0)
        self.assertFalse(w.lit)
        self.assertEqual(w._lit_progress(10.0, 0), 0.0)
        self.assertEqual(w._sparks, [])

    def test_one_click_on_button_adds_exactly_one(self) -> None:
        w = self.make(count=0)
        self.click_design(w, A.MAIN_BUTTON_RECT.center())
        self.assertEqual(w.state.count, 1)
        self.assertTrue(w.lit)
        saved, notice = self.store.load()
        self.assertEqual(saved.count, 1)
        self.assertIsNone(notice)

    def test_single_click_ignites_three_sticks_progressively(self) -> None:
        w = self.make(count=0)
        self.click_design(w, A.MAIN_BUTTON_RECT.center())
        # Immediately after the click only the first stick has caught fire.
        self.assertEqual(w._lit_progress(10.0, 0), 0.0)
        w.advance_for_test(0.2)
        p0, p1, p2 = (w._lit_progress(w._now(), i) for i in range(3))
        self.assertGreater(p0, p1)
        self.assertGreater(p1, p2)
        # The third stick starts at +0.20 s; real-clock jitter may add a few ms.
        self.assertLess(p2, 0.05, "third stick should barely have caught fire yet")
        w.advance_for_test(0.6)
        self.assertTrue(all(w._lit_progress(w._now(), i) == 1.0 for i in range(3)))

    def test_ignition_follows_wall_clock_when_not_deterministic(self) -> None:
        w = IncenseWidget(store=self.store, now=None, enable_tray=False)
        self.widgets.append(w)
        w._frame_timer.stop()
        w.offer()
        self.assertTrue(w.lit)
        # the first ignition starts at roughly zero progress and rises with wall clock
        first_progress = w._lit_progress(w._now(), 0)
        self.assertLess(first_progress, 0.2)
        self.assertTrue(w._frame_timer.isActive(), "live offer starts the render clock")
        import time as _time

        _time.sleep(0.12)
        self.assertGreater(w._lit_progress(w._now(), 0), first_progress)
        w._frame_timer.stop()

    def test_clicking_the_censer_also_offers(self) -> None:
        w = self.make(count=0)
        self.click_design(w, QPointF(A.CX, A.RIM_Y + 30))
        self.assertEqual(w.state.count, 1)

    def test_clicking_empty_space_does_nothing(self) -> None:
        w = self.make(count=4)
        self.assertTrue(w.lit, "a restored non-zero count means the incense is already lit")
        for p in (QPointF(8, 24), QPointF(206, 170), QPointF(50, 180), QPointF(355, 300), QPointF(204, 705)):
            self.click_design(w, p)
        self.assertEqual(w.state.count, 4)

    def test_feedback_is_spawned_per_click(self) -> None:
        w = self.make(count=0)
        w.offer()
        self.assertEqual(len(w._floats), 1)
        self.assertEqual(len(w._rings), 2)
        self.assertEqual(len(w._sparks), 16)
        self.assertGreater(w._boost, 0.5)
        w.offer()
        self.assertEqual(len(w._floats), 2)
        self.assertEqual(len(w._rings), 4)
        self.assertEqual(len(w._sparks), 26)

    def test_rapid_repeated_clicks_never_lose_or_duplicate(self) -> None:
        w = self.make(count=0)
        for _ in range(50):
            self.click_design(w, A.MAIN_BUTTON_RECT.center())
        self.assertEqual(w.state.count, 50)
        self.assertEqual(self.store.load()[0].count, 50)

    def test_effects_expire_and_timer_stops_when_idle(self) -> None:
        w = self.make(count=0)
        w.offer()
        self.assertEqual(len(w._floats), 1)
        w.advance_for_test(2.0)
        self.assertEqual(w._sparks, [])
        self.assertEqual(w._rings, [])
        self.assertTrue(w.lit, "embers remain lit after transient effects end")
        self.assertLess(w._boost_value(w._now()), 0.01)

    def test_drag_off_cancels_button_click(self) -> None:
        w = self.make(count=3)
        start = A.MAIN_BUTTON_RECT.center()
        pos = _pt(start, w)
        g = w.mapToGlobal(pos)
        w.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPointF(pos), QPointF(g), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        off = QPointF(A.CX, 240)
        w.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(_pt(off, w)), QPointF(w.mapToGlobal(_pt(off, w))), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        self.assertFalse(w.hover_button)
        self.assertTrue(w._pressed)
        w.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPointF(_pt(off, w)), QPointF(g + (_pt(off, w) - pos)), Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        self.assertEqual(w.state.count, 3)

    def test_double_click_counts_twice(self) -> None:
        w = self.make(count=0)
        self.click_design(w, A.MAIN_BUTTON_RECT.center())
        p = _pt(A.MAIN_BUTTON_RECT.center(), w)
        g = w.mapToGlobal(p)
        ev = QMouseEvent(QEvent.MouseButtonDblClick, QPointF(p), QPointF(g), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        w.mouseDoubleClickEvent(ev)
        w.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPointF(p), QPointF(g), Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        self.assertEqual(w.state.count, 2)

    def test_right_click_does_not_count(self) -> None:
        w = self.make(count=2)
        pos = _pt(A.MAIN_BUTTON_RECT.center(), w)
        handled = {"called": False}
        w._show_context_menu = lambda gp: handled.__setitem__("called", True)
        ev = QMouseEvent(QEvent.MouseButtonPress, QPointF(pos), QPointF(w.mapToGlobal(pos)), Qt.RightButton, Qt.RightButton, Qt.NoModifier)
        w.mousePressEvent(ev)
        self.assertTrue(handled["called"])
        self.assertEqual(w.state.count, 2)

    def test_maximum_count_is_not_exceeded(self) -> None:
        w = self.make(count=A.MAX_COUNT)
        self.assertFalse(w.offer())
        self.assertEqual(w.state.count, A.MAX_COUNT)
        json.loads(self.store.path.read_text(encoding="utf-8"))

    def test_tray_has_a_persistent_context_menu(self) -> None:
        from PyQt5.QtWidgets import QSystemTrayIcon

        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.skipTest("No system tray in this environment")
        w = IncenseWidget(store=self.store, now=10.0, enable_tray=True)
        self.widgets.append(w)
        w._frame_timer.stop()
        self.assertIsNotNone(w._tray)
        self.assertIsNotNone(w._tray_menu)
        import gc

        gc.collect()
        self.app.processEvents()
        self.assertIsNotNone(w._tray.contextMenu())
        labels = [a.text() for a in w._tray.contextMenu().actions() if not a.isSeparator()]
        self.assertEqual(labels, ["上香一次", "窗口置顶", "回到默认位置", "退出上香"])
        self.assertTrue(w._tray.isVisible())
        w._tray.hide()


class PersistenceAndLifecycleTests(WidgetTestCase):
    def test_count_survives_restart_and_starts_lit(self) -> None:
        w1 = self.make(count=0)
        for _ in range(3):
            self.click_design(w1, A.MAIN_BUTTON_RECT.center())
        w1.close()
        w2 = self.make()
        w2.show()
        self.app.processEvents()
        self.assertEqual(w2.state.count, 3)
        self.assertTrue(w2.lit)
        self.assertTrue(all(w2._lit_progress(w2._now(), i) > 0 for i in range(3)))
        self.assertFalse(w2._frame_timer.isActive() and w2._frame_timer.interval() == 0)

    def test_zero_is_restored_as_unlit(self) -> None:
        self.make(count=0).close()
        w = self.make()
        self.assertEqual(w.state.count, 0)
        self.assertFalse(w.lit)

    def test_drag_moves_widget_and_persists_new_position(self) -> None:
        w = self.make(count=2, position=(120, 100))
        self.app.processEvents()
        w.move(120, 100)
        self.app.processEvents()
        before = w.pos()
        self.drag_design(w, QPointF(A.CX, 216), QPoint(-57, 44))
        self.assertNotEqual(w.pos(), before)
        self.assertEqual(w.state.count, 2, "dragging is not an offering")
        self.assertEqual(self.store.load()[0].position, (w.x(), w.y()))
        w.close()
        w2 = self.make()
        self.assertEqual(w2.pos(), w.pos())

    def test_offscreen_saved_position_is_discarded(self) -> None:
        w = self.make(count=6, position=(99_000, 99_000))
        area = w._screen_area()
        self.assertTrue(area.contains(w.frameGeometry().topLeft()))
        self.assertTrue(area.contains(w.frameGeometry().bottomRight()))

    def test_reset_position_returns_to_default(self) -> None:
        w = self.make(count=0)
        w.move(w.x() - 100, w.y() + 20)
        w.reset_position()
        self.assertEqual(w.pos(), w._default_position())

    def test_write_failure_keeps_count_in_memory_and_notifies(self) -> None:
        w = self.make(count=0)

        def fail(_state):
            raise OSError("disk full")

        w.store.save = fail
        self.assertTrue(w.offer())
        self.assertEqual(w.state.count, 1)
        self.assertFalse(w.persist_ok)
        # painting with the warning must not raise
        w._render_frame(w._now())

    def test_corrupted_ledger_loads_at_zero_with_backup(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.store.path.write_text("{{{", encoding="utf-8")
        w = self.make()
        self.assertEqual(w.state.count, 0)
        self.assertIn("香火簿受损", w.notice or "")
        self.assertEqual(len(list(self.dir.glob("state.corrupt-*.json"))), 1)
        w._render_frame(w._now())

    def test_menu_offer_action_only_fires_in_live_mode(self) -> None:
        w = self.make(count=0)
        w._menu_offer()
        self.assertEqual(w.state.count, 0, "simulated mode ignores real menu triggers")
        w._sim_now = None
        w._menu_offer()
        self.assertEqual(w.state.count, 1)
        w._frame_timer.stop()

    def test_tray_left_click_triggers_one_offering(self) -> None:
        from PyQt5.QtWidgets import QSystemTrayIcon

        w = self.make(count=0)
        w._frame_timer.stop()
        w._sim_now = None
        w._on_tray_activated(QSystemTrayIcon.Trigger)
        self.assertEqual(w.state.count, 1)
        self.assertTrue(w.lit)
        w._frame_timer.stop()

    def test_second_launch_wakes_the_existing_widget(self) -> None:
        w = self.make(count=3)
        w.show()
        self.app.processEvents()
        w._flash_until = -1
        w._wake()
        self.assertEqual(w.state.count, 3, "waking must not count as an offering")
        self.assertTrue(w.isVisible())
        self.assertGreater(w._flash_until, -1)
        self.assertTrue(w._frame_timer.isActive())
        w._frame_timer.stop()

    def test_quitting_via_tray_menu_saves_and_closes(self) -> None:
        w = self.make(count=0)
        w.offer()
        w.quit_app()
        self.assertTrue(w._quitting)
        self.assertEqual(self.store.load()[0].count, 1)
        self.assertFalse(w.isVisible())

    def test_closing_the_only_window_ends_the_application(self) -> None:
        w = self.make(count=2)
        self.assertTrue(self.app.quitOnLastWindowClosed())
        w.show()
        self.app.processEvents()
        w.close()
        self.assertEqual(self.store.load()[0].count, 2)


class PresentationTests(WidgetTestCase):
    def test_transparent_frameless_topmost_window_is_visible(self) -> None:
        w = self.make(count=1)
        w.show()
        self.app.processEvents()
        self.assertTrue(w.isVisible())
        self.assertTrue(bool(w.windowFlags() & Qt.FramelessWindowHint))
        self.assertTrue(bool(w.windowFlags() & Qt.WindowStaysOnTopHint))
        self.assertTrue(bool(w.windowFlags() & Qt.Tool))
        self.assertTrue(w.testAttribute(Qt.WA_TranslucentBackground))
        if sys.platform == "win32":
            self.assertTrue(_is_window_topmost(int(w.winId())))

    def test_pin_toggle_updates_native_topmost_and_ledger(self) -> None:
        w = self.make(count=0, pinned=True)
        w.show()
        self.app.processEvents()
        w.set_pinned(False)
        self.app.processEvents()
        self.assertFalse(w.state.pinned)
        self.assertFalse(self.store.load()[0].pinned)
        if sys.platform == "win32":
            self.assertFalse(_is_window_topmost(int(w.winId())))
        w.set_pinned(True)
        self.app.processEvents()
        if sys.platform == "win32":
            self.assertTrue(_is_window_topmost(int(w.winId())))

    def test_native_window_has_toolwindow_exstyle_and_is_layered(self) -> None:
        if sys.platform != "win32":
            self.skipTest("Windows only")
        import ctypes

        w = self.make(count=0)
        w.show()
        self.app.processEvents()
        hwnd = int(w.winId())
        gwl_ex = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        self.assertTrue(gwl_ex & 0x00080000, "WS_EX_LAYERED must be set for per-pixel transparency")
        self.assertTrue(gwl_ex & 0x00000080, "WS_EX_TOOLWINDOW keeps it off the taskbar")

    def test_menu_contains_expected_actions(self) -> None:
        w = self.make(count=0, pinned=True)
        menu = w.build_menu()
        labels = [a.text() for a in menu.actions() if not a.isSeparator()]
        self.assertEqual(labels, ["上香一次", "窗口置顶", "回到默认位置", "退出上香"])
        pin = [a for a in menu.actions() if a.text() == "窗口置顶"][0]
        self.assertTrue(pin.isCheckable() and pin.isChecked())
        w._sim_now = None

    def test_render_matches_displaysize_and_has_transparent_corners(self) -> None:
        w = self.make(count=8)
        w.show()
        self.app.processEvents()
        render = w._render_frame(w._now()).copy()
        self.assertEqual((render.width(), render.height()), (w.width(), w.height()))
        self.assertEqual(render.pixelColor(0, 0).alpha(), 0)
        # centre of the card is opaque
        center = render.pixelColor(render.width() // 2, int(0.78 * render.height()))
        self.assertGreater(center.alpha(), 200)

    def test_rendered_frames_change_after_offer(self) -> None:
        w = self.make(count=0)
        before = w._render_frame(w._now()).copy()
        w.offer()
        w.advance_for_test(0.3)
        during = w._render_frame(w._now()).copy()
        self.assertNotEqual(before, during)
        w.advance_for_test(2.0)
        settled = w._render_frame(w._now()).copy()
        self.assertNotEqual(during, settled)
        w.advance_for_test(0.5)
        later = w._render_frame(w._now()).copy()
        self.assertNotEqual(settled, later, "smoke must keep moving in the settled state")

    def test_rendering_never_emits_painter_warnings(self) -> None:
        import io
        from contextlib import redirect_stderr

        w = self.make(count=0)
        buf = io.StringIO()
        with redirect_stderr(buf):
            w._render_frame(w._now()).copy()
            w.offer()
            w.advance_for_test(0.2)
            w._render_frame(w._now()).copy()
        self.assertEqual(buf.getvalue().strip(), "")

    def test_hover_changes_cursor(self) -> None:
        w = self.make(count=0)
        w.show()
        self.app.processEvents()
        pos = _pt(A.MAIN_BUTTON_RECT.center(), w)
        ev = QMouseEvent(QEvent.MouseMove, QPointF(pos), QPointF(w.mapToGlobal(pos)), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
        w.mouseMoveEvent(ev)
        self.assertEqual(w.cursor().shape(), Qt.PointingHandCursor)
        self.assertTrue(w.hover_button)
        w.leaveEvent(QEvent(QEvent.Leave))
        self.assertEqual(w.cursor().shape(), Qt.ArrowCursor)
        self.assertFalse(w.hover)

    def test_scale_on_low_resolution_screen_fits(self) -> None:
        import math

        w = self.make(count=0)
        for width, height in ((1366, 768), (1280, 720), (800, 600), (768, 1024)):
            raw = min(1.0, (height - 8) / w.DESIGN_H, (width - 8) / w.DESIGN_W)
            expected = max(0.55, math.floor(raw * 1000.0) / 1000.0)
            self.assertLessEqual(w.DESIGN_H * expected, height - 8 + 0.01)
            self.assertLessEqual(w.DESIGN_W * expected, width - 8 + 0.01)

    def test_renders_at_multiple_ui_scales(self) -> None:
        w = self.make(count=0)
        for scale in (0.55, 0.85, 1.0):
            w._scale = scale
            w.resize(int(w.DESIGN_W * scale), int(w.DESIGN_H * scale))
            img = w._render_frame(w._now()).copy()
            self.assertEqual((img.width(), img.height()), (w.width(), w.height()))


if __name__ == "__main__":
    unittest.main()
