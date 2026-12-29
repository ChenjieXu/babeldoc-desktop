"""Shared, width-aware file labels for input and output rows."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy

from src.models.translation import ResultFile, UploadedFile


class FileNameLabel(QLabel):
    def __init__(self, file: UploadedFile | ResultFile):
        super().__init__()
        self.full_name = file.name
        self.setObjectName(
            "file_name" if isinstance(file, UploadedFile) else "result_name"
        )
        self.setToolTip(file.path)
        self.setAccessibleName(file.name)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.setText(
            self.fontMetrics().elidedText(
                self.full_name,
                Qt.TextElideMode.ElideMiddle,
                self.contentsRect().width(),
            )
        )
