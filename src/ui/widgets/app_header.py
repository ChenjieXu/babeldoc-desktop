"""Workspace navigation, appearance and application settings."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from src.ui.styles import icon
from src.utils.file_utils import get_resource_path
from src.version import __version__


class AppHeader(QWidget):
    settings_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("app_header")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(64)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 22, 0)
        layout.setSpacing(10)
        logo = QLabel()
        logo.setObjectName("brand_logo")
        pixmap = QPixmap(str(get_resource_path("resources/icons/icon.png")))
        pixmap = pixmap.scaled(
            68,
            68,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        pixmap.setDevicePixelRatio(2)
        logo.setPixmap(pixmap)
        layout.addWidget(logo)

        title = QLabel("BabelDOC")
        title.setObjectName("header_title")
        title.setToolTip(f"BabelDOC Desktop  v{__version__}")
        layout.addWidget(title)
        layout.addSpacing(26)
        self.work_button = QPushButton(icon("files"), " 文档翻译")
        self.results_button = QPushButton(icon("history"), " 翻译结果")
        for button in (self.work_button, self.results_button):
            button.setObjectName("nav_button")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFixedHeight(64)
            layout.addWidget(button)
        self.work_button.setChecked(True)
        layout.addStretch()
        self.status = QLabel()
        self.status.setObjectName("hint")
        layout.addWidget(self.status)
        layout.addSpacing(6)
        self.theme_button = QPushButton()
        self.theme_button.setObjectName("icon_button")
        self.theme_button.setFixedSize(34, 34)
        self.theme_button.setIconSize(QSize(19, 19))
        layout.addWidget(self.theme_button)
        self.settings_button = QPushButton(icon("settings"), " 设置")
        self.settings_button.setObjectName("ghost_button")
        self.settings_button.setFixedHeight(34)
        self.settings_button.setToolTip("打开设置（⌘/Ctrl + ,）")
        self.settings_button.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.settings_button)
