"""أيقونة البرنامج: هلال ونجمة على أخضر البرنامج.

    python tools/make_icon.py        →  assets/icon.png + assets/icon.ico
"""
import math
import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPolygonF

ROOT = Path(__file__).resolve().parent.parent


def draw(size=256) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 256
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1E5F5B"))
    p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 52 * s, 52 * s)
    moon = QPainterPath()
    moon.addEllipse(QPointF(118 * s, 128 * s), 78 * s, 78 * s)
    bite = QPainterPath()
    bite.addEllipse(QPointF(150 * s, 112 * s), 66 * s, 66 * s)
    p.setBrush(QColor("#F2D98C"))
    p.drawPath(moon.subtracted(bite))
    cx, cy, r1, r2 = 176 * s, 120 * s, 26 * s, 11 * s
    star = QPolygonF([QPointF(cx + (r1 if i % 2 == 0 else r2) * math.sin(i * math.pi / 5),
                              cy - (r1 if i % 2 == 0 else r2) * math.cos(i * math.pi / 5)) for i in range(10)])
    p.drawPolygon(star)
    p.end()
    return img


def main() -> int:
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    draw(256).save(str(out / "icon.png"))
    Image.open(out / "icon.png").save(out / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                              (128, 128), (256, 256)])
    print(f"✓ {out / 'icon.png'}\n✓ {out / 'icon.ico'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
