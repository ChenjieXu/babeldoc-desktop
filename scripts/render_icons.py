"""Rebuild the app icons from resources/artwork/app-icon.svg.

Run with the project's Python. Qt rasterizes the paths without requiring a
display server. Pillow downsamples in RGBA and writes the native containers.
"""

from pathlib import Path

from PIL import Image
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]


def render(source: Path) -> Image.Image:
    renderer = QSvgRenderer(str(source))
    if not renderer.isValid():
        raise ValueError(f"Invalid SVG: {source}")
    canvas = QImage(2048, 2048, QImage.Format.Format_RGBA8888)
    canvas.fill(0)
    with QPainter(canvas) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter)
    return Image.frombytes(
        "RGBA", (canvas.width(), canvas.height()), bytes(canvas.constBits())
    )


def main() -> None:
    image = render(ROOT / "resources/artwork/app-icon.svg")
    icons = ROOT / "resources/icons"
    docs = ROOT / "docs/assets"
    for directory in (icons, docs):
        directory.mkdir(parents=True, exist_ok=True)

    app = image.resize((1024, 1024), Image.Resampling.LANCZOS)
    app.save(icons / "icon.png")
    app.save(icons / "icon.icns")
    app.save(
        icons / "icon.ico",
        sizes=[(size, size) for size in (16, 24, 32, 48, 64, 128, 256)],
    )
    image.resize((192, 192), Image.Resampling.LANCZOS).save(docs / "logo.png")


if __name__ == "__main__":
    main()
