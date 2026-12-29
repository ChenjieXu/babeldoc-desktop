"""Render the exact task output choices without changing the saved defaults."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from src.models.translation import RuntimeOverrides
from src.ui.styles import icon
from src.utils.file_utils import select_directory


class OutputSummary(QFrame):
    folder_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("workspace_card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(12)
        self.details = QLabel()
        self.details.setObjectName("preview_details")
        self.details.setWordWrap(True)
        self.destination = QLabel()
        self.destination.setTextFormat(Qt.TextFormat.PlainText)
        self.destination.setObjectName("destination")
        self.destination.setMinimumWidth(0)
        self.change_folder = QPushButton("更改")
        self.change_folder.setObjectName("link_button")
        self.change_folder.clicked.connect(self._change_folder)
        self.source_folder = QPushButton("同源目录")
        self.source_folder.setObjectName("link_button")
        self.source_folder.clicked.connect(lambda: self.folder_changed.emit(""))
        for glyph, caption, label in (
            ("files", "输出内容", self.details),
            ("folder", "保存位置", self.destination),
        ):
            row = QHBoxLayout()
            row.setSpacing(10)
            mark = QLabel()
            mark.setPixmap(icon(glyph).pixmap(18, 18))
            row.addWidget(mark)
            title = QLabel(caption)
            title.setObjectName("field_label")
            row.addWidget(title)
            row.addSpacing(6)
            row.addWidget(label, 1)
            if label is self.destination:
                row.addWidget(self.source_folder)
                row.addWidget(self.change_folder)
            layout.addLayout(row)

    def _change_folder(self) -> None:
        path = select_directory(self, "选择本次翻译的输出目录")
        if path:
            self.folder_changed.emit(path)

    def refresh(
        self, config: RuntimeOverrides | str, path: str, watermark: str
    ) -> None:
        self.details.setToolTip("")
        if isinstance(config, str):
            self.details.setText(config)
        else:
            formats = []
            if config.output_dual:
                formats.append("双语 PDF")
            if config.output_mono:
                formats.append("单语 PDF")
            pages = "全部页面"
            if config.pages:
                self.details.setToolTip(config.pages)
                pages = "页码 " + self.details.fontMetrics().elidedText(
                    config.pages, Qt.TextElideMode.ElideRight, 150
                )
            else:
                self.details.setToolTip("")
            pieces = ["  +  ".join(formats), pages]
            if watermark == "both":
                pieces.append("带水印和无水印")
            elif watermark == "no_watermark":
                pieces.append("无水印")
            self.details.setText("   ·   ".join(pieces))
        self.source_folder.setVisible(bool(path))
        self.destination.setToolTip(path)
        folder = self.destination.fontMetrics().elidedText(
            path, Qt.TextElideMode.ElideMiddle, 218
        )
        self.destination.setText(folder or "与源文件相同")
