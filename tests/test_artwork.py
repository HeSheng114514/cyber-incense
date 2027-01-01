"""Headless-art & pure helper tests (no window is shown)."""
from __future__ import annotations

import math
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


class ArtworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Use the real Windows platform when available so text/fonts are tested
        # faithfully; fall back to offscreen in CI.
        os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")
        from PyQt5.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])
        from cyber_incense import theme

        theme.load_fonts()
        cls.theme = theme

    def test_geometry_fits_card(self) -> None:
        from cyber_incense import artwork as A

        self.assertTrue(A.CARD.contains(A.MAIN_BUTTON_RECT))
        self.assertTrue(A.CARD.contains(self._censored_bounds()))
        self.assertEqual((A.W, A.H), (408, 724))
        for tip, base in A.STICKS:
            self.assertLess(tip.y(), base.y(), "stick tips must be above their bases")
            self.assertLess(A.CARD.top() + 170, tip.y())

    def _censored_bounds(self):
        from PyQt5.QtCore import QRectF

        from cyber_incense import artwork as A

        left = A.CX - 122 * A.CENSER_SCALE
        right = A.CX + 122 * A.CENSER_SCALE
        top = A.RIM_Y - 48 * A.CENSER_SCALE
        bottom = A.RIM_Y + A.CENSER_FEET_LOCAL_Y * A.CENSER_SCALE + 5
        return QRectF(left, top, right - left, bottom - top)

    def test_fonts_are_embedded_not_system_dependent(self) -> None:
        from cyber_incense import theme

        self.assertEqual(set(theme.FONT_CACHE), {"serif", "sans", "sans_medium"})
        self.assertTrue(all(v.startswith("Xuanji") for v in theme.FONT_CACHE.values()))
        for fam in theme.FONT_CACHE.values():
            self.assertTrue(fam.startswith("Xuanji"))

    def test_embedded_fonts_cover_ui_and_error_notices(self) -> None:
        from fontTools.ttLib import TTFont

        from cyber_incense.state import StateStore

        folder = ROOT / "assets" / "fonts"
        texts = {
            "XuanjiSerif.ttf": "赛博上香点上香再上香次0123456789,.+-",
            "XuanjiSans.ttf": "上香次数愿机魂安永不蓝屏卡顿香火终端受损已备份旧记录从重新开始且原文件未能请检查磁盘权限暂时无法写入本次窗口仅保留在",
        }
        for name, sample in texts.items():
            cmap = TTFont(str(folder / name)).getBestCmap()
            missing = [ch for ch in sample if ord(ch) not in cmap]
            self.assertEqual(missing, [], f"{name} lacks {missing}")
        # The digit face falls back to Bahnschrift/Cascadia on Windows; the
        # bundled serif must at least carry all display digits for the title.
        serif_cmap = TTFont(str(folder / "XuanjiSerif.ttf")).getBestCmap()
        self.assertTrue(all(ord(c) in serif_cmap for c in "0123456789"))

    def test_smoke_ribbons_breathe_and_move(self) -> None:
        from PyQt5.QtCore import QPointF

        from cyber_incense import artwork as A

        tip = A.STICKS[1][0]
        seen = set()
        for t in (0.0, 0.7, 1.6, 2.9, 4.1):
            for k in range(A._SMOKE_STRANDS):
                ribbon = A.smoke_ribbon(tip, t, 1, k, 1.0)
                if ribbon is None:
                    continue
                poly, grad, brush = ribbon
                self.assertGreaterEqual(poly.count(), 30)
                xs = [q.x() for q in poly]
                self.assertTrue(min(xs) < tip.x() + 120)
                # sample a point in the middle of the ribbon, not the pinned root
                mid = poly.at(poly.count() // 2)
                seen.add((round(mid.x(), 1), round(mid.y(), 1)))
        self.assertGreater(len(seen), 8, "smoke should animate over time")

    def test_unlit_energy_means_no_smoke(self) -> None:
        from cyber_incense import artwork as A

        self.assertIsNone(A.smoke_ribbon(A.STICKS[0][0], 1.0, 0, 0, 0.0))

    def test_spark_glow_sprite_is_round_and_transparent_at_edges(self) -> None:
        from cyber_incense import artwork as A

        pm = A.make_glow_pixmap(64)
        img = pm.toImage()
        self.assertEqual(img.pixelColor(0, 0).alpha(), 0)
        self.assertGreater(img.pixelColor(32, 32).alpha(), 200)

    def test_icon_draws_nonempty(self) -> None:
        from cyber_incense import artwork as A

        pm = A.make_app_icon_pixmap(128)
        img = pm.toImage()
        self.assertGreater(img.pixelColor(64, 70).alpha(), 0)
        self.assertEqual(img.pixelColor(2, 2).alpha(), 0)


if __name__ == "__main__":
    unittest.main()
