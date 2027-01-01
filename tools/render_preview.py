"""Render real widget frames without showing a window (used for visual QA)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtGui import QColor, QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100])
    args = parser.parse_args()
    app = QApplication.instance() or QApplication(sys.argv)
    from cyber_incense.state import StateStore
    from cyber_incense.theme import load_fonts
    from cyber_incense.widget import IncenseWidget

    load_fonts()
    args.out.mkdir(parents=True, exist_ok=True)
    frames = []
    for pct in args.sizes:
        store = StateStore(Path(args.out) / f"tmpdata-{pct}", filename=f"state-{pct}.json")
        w = IncenseWidget(store=store, now=0.0, enable_tray=False)
        w._scale = pct / 100.0
        w.resize(int(w.DESIGN_W * w._scale), int(w.DESIGN_H * w._scale))
        if pct == 100:
            # idle -> first click -> mid ignition -> settled -> rapid clicks
            shots = []
            shots.append((0.0, w._render_frame(0.0).copy()))
            w.offer()
            w.advance_for_test(0.22)
            shots.append((0.22, w._render_frame(0.22).copy()))
            w.advance_for_test(2.1)
            shots.append((2.32, w._render_frame(2.32).copy()))
            for _ in range(6):
                w._sim_now = w._now() + 0.42
                w.offer()
            w.advance_for_test(0.16)
            shots.append((7.6, w._render_frame(7.6).copy()))
            for label, img in shots:
                out_path = args.out / f"frame_{label:.2f}.png"
                img.save(str(out_path))
                print("saved", out_path)
            w.advance_for_test(1.4)
            counter = w._render_frame(w._now()).copy()
            counter.save(str(args.out / "frame_settled.png"))
            print("count", w.state.count, "persisted", store.load()[0].count)
        else:
            w.offer()
            w.advance_for_test(2.4)
            img = w._render_frame(2.4).copy()
            img.save(str(args.out / f"frame_{pct}.png"))
            print("saved", args.out / f"frame_{pct}.png")
        w._frame_timer.stop()
        w.close()


if __name__ == "__main__":
    main()
