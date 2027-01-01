"""Generate the application icon (.ico) from the vector artwork."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def main() -> None:
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QImage, QPainter
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    from cyber_incense import artwork as A

    out = ROOT / "assets" / "app.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    big = A.make_app_icon_pixmap(256)
    # Rendered hands look slightly different from icon libraries, so produce
    # each size separately rather than letting the .ico encoder resample.
    from PyQt5.QtWidgets import QFileDialog  # noqa: F401  (keep QtGui loaded)

    images = []
    for size in (16, 24, 32, 48, 64, 128, 256):
        pm = A.make_app_icon_pixmap(size)
        images.append(pm.toImage().convertToFormat(QImage.Format_ARGB32))
    # Qt cannot write multi-resolution ICO directly; use Pillow to pack layers.
    from PIL import Image

    pil_layers = []
    for size, img in zip((16, 24, 32, 48, 64, 128, 256), images):
        raw = bytes(img.constBits().asstring(img.byteCount()))
        pil_layers.append(Image.frombuffer("RGBA", (size, size), raw, "raw", "BGRA", 0, 1))
    pil_layers[-1].save(out, format="ICO", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    # Also export a PNG for docs / shortcuts
    big.save(str(ROOT / "assets" / "app.png"))
    print("icon written:", out, out.stat().st_size)


if __name__ == "__main__":
    main()
