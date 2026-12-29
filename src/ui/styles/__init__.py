"""Shared QSS palette and local, resolution-independent controls."""

from string import Template

from PySide6.QtCore import QDir, Qt
from PySide6.QtGui import QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

from src.utils.file_utils import get_resource_path

# Keys are semantic. The two columns are used across dialogs and the workspace.
COLORS = {
    "canvas": ("#f4f6fb", "#12151d"),
    "surface": ("#ffffff", "#1c212d"),
    "inset": ("#f7f9fc", "#242a38"),
    "ink": ("#182236", "#f0f4fd"),
    "text": ("#39465c", "#d3dbea"),
    "muted": ("#64718a", "#a4afc6"),
    "edge": ("#dee4ef", "#343e51"),
    "outline": ("#d2dae8", "#48536a"),
    "accent": ("#215bd4", "#93b6ff"),
    "tint": ("#edf3ff", "#253a5c"),
    "line": ("#b5cbff", "#536f9f"),
    "solid": ("#2361eb", "#346bed"),
    "hover": ("#174bc2", "#2459c7"),
    "good": ("#117659", "#6ed7b4"),
    "goodbg": ("#e5f7f0", "#1e3b36"),
    "danger": ("#b82d40", "#ff9aaa"),
    "dangerbg": ("#fff0f1", "#472732"),
    "warning": ("#90550b", "#f7c574"),
    "warningbg": ("#fff7e5", "#413522"),
}


def apply_theme(widget: QWidget, dark: bool | None = None) -> None:
    if dark is None:
        parent = widget.parentWidget()
        dark = (
            bool(parent.window().property("dark"))
            if parent
            else (widget.palette().color(QPalette.ColorRole.Window).lightness() < 128)
        )
    widget.setProperty("dark", dark)
    QDir.setSearchPaths("babelicons", [str(get_resource_path("resources/icons"))])
    colors = {key: pair[int(dark)] for key, pair in COLORS.items()}
    qss = get_resource_path("src/ui/styles/modern.qss").read_text(encoding="utf-8")
    widget.setStyleSheet(Template(qss).substitute(colors))


# Small single-stroke symbols share the same geometry on all platforms.
_PATHS = {
    "files": "M6 3h8l5 5v13H6z M14 3v6h5 M9 13h7 M9 17h5",
    "history": "M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v6l4 2",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5 19 19 M5 19l1.5-1.5 M17.5 6.5 19 5",
    "moon": "M20.5 14A9 9 0 0 1 10 3a9 9 0 1 0 10.5 11Z",
    "settings": "M9 3l.5-1h5l.7 2.5 2.1 1.2 2.6-.5 2.2 4-1.9 2v2l1.7 1.9-2.3 4-2.5-.6-2.1 1.1-.7 2.4H9.7L9 19.6 7 18.5l-2.6.6-2.3-4 1.7-1.9v-2.4L2 9l2.3-4 2.6.6L9 4.5Z M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "swap": "M3 8h17l-4-4 M21 16H4l4 4",
    "reset": "M3 4v6h6 M4 9a8.5 8.5 0 1 1 .8 8",
    "folder": "M3 7V5a1 1 0 0 1 1-1h5l2 3h9a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1Z M3 10h18",
    "plus": "M12 4v16 M4 12h16",
    "play": "M6 4l13 8-13 8Z",
    "sliders": "M3 7h3 M11 7h10 M3 17h10 M18 17h3 M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
    "book": "M12 6Q8 3 3 5v14q5-2 9 1 4-3 9-1V5q-5-2-9 1v14",
    "eye": "M2 12Q12 -3 22 12Q12 27 2 12Z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
}


def icon(name: str, color: str = "#6684b6") -> QIcon:
    path = _PATHS[name]
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" stroke="{color}" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:
        QSvgRenderer(data.encode()).render(painter)
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)
