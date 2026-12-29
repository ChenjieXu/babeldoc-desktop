"""Local, single-page preview. Never forward a document to a remote viewer."""

from PySide6.QtCore import QFile, QIODevice, QPointF, Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from src.ui.styles import apply_theme


class PdfPreview(QDialog):
    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("PDF 预览")
        self.resize(760, 660)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(12)
        self.document = QPdfDocument(self)
        # QPdfDocument.load(path) may retain its internal file after close().
        # Own the device so Windows can release the PDF immediately on dismissal.
        self.source = QFile(path, self.document)
        if self.source.open(QIODevice.OpenModeFlag.ReadOnly):
            self.document.load(self.source)
        self.finished.connect(self._release_document)
        count = self.document.pageCount()
        self.view = QPdfView(self)
        self.view.setDocument(self.document)
        self.view.setZoomMode(QPdfView.ZoomMode.FitInView)
        self.view.setVisible(bool(count))
        self.message = QLabel("无法预览。请检查文件是否存在、已加密或已损坏。")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setVisible(not count)
        layout.addWidget(self.message, 1)
        layout.addWidget(self.view, 1)
        controls = QHBoxLayout()
        self.previous = QPushButton("上一页")
        self.next_page = QPushButton("下一页")
        self.page = QSpinBox()
        self.page.setAccessibleName("预览页码")
        self.page.setRange(1, max(1, count))
        self.page.setKeyboardTracking(False)
        self.page.setSuffix(f" / {count}")
        self.previous.clicked.connect(self.page.stepDown)
        self.next_page.clicked.connect(self.page.stepUp)
        self.page.valueChanged.connect(self._navigate)
        fit = QPushButton("适合宽度")
        fit.setCheckable(True)
        fit.toggled.connect(self._fit)
        self.use_page = QPushButton("用当前页设置翻译范围")
        self.use_page.setToolTip("将此页码应用到队列里的所有文件")
        self.use_page.setObjectName("primary_button")
        self.use_page.clicked.connect(self.accept)
        for widget in (self.previous, self.page, self.next_page, fit, self.use_page):
            widget.setEnabled(bool(count))
            controls.addWidget(widget)
        controls.addStretch()
        close = QPushButton("关闭")
        close.clicked.connect(self.reject)
        controls.addWidget(close)
        layout.addLayout(controls)
        self._navigate(1)
        apply_theme(self)

    def _release_document(self) -> None:
        self.document.close()
        self.source.close()

    def _fit(self, wide: bool) -> None:
        self.view.setZoomMode(
            QPdfView.ZoomMode.FitToWidth if wide else QPdfView.ZoomMode.FitInView
        )

    def _navigate(self, page: int) -> None:
        self.previous.setEnabled(page > 1)
        self.next_page.setEnabled(page < self.document.pageCount())
        if self.document.pageCount():
            self.view.pageNavigator().jump(page - 1, QPointF())
