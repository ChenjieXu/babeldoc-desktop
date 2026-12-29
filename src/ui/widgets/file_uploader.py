"""PDF upload and queue widget."""

from typing import List

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QIcon,
    QMouseEvent,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models.translation import UploadedFile
from src.services.document_queue import collect_pdfs
from src.stores.translation_store import get_translation_store
from src.ui.styles import icon
from src.ui.widgets.file_name import FileNameLabel
from src.utils.file_utils import (
    format_file_size,
    get_resource_path,
    select_files,
)

MAX_FILE_SIZE = 500 * 1024 * 1024


class UploadDropArea(QFrame):
    """Clickable drop surface that emits paths without owning validation."""

    clicked = Signal()
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("upload_area")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            self._highlight(True)
            event.acceptProposedAction()

    def _highlight(self, active: bool) -> None:
        self.setProperty("dragging", active)
        self.style().polish(self)
        self.update()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._highlight(False)
        event.accept()

    def dropEvent(self, event: QDropEvent) -> None:
        self._highlight(False)
        paths = [url.toLocalFile() for url in event.mimeData().urls()]
        self.files_dropped.emit([path for path in paths if path])
        event.acceptProposedAction()


class FileUploader(QWidget):
    """Add, validate, display and remove PDFs from the translation queue."""

    files_changed = Signal()
    page_chosen = Signal(int)

    def __init__(self):
        super().__init__()
        self.translation_store = get_translation_store()
        self.setup_ui()
        self.setup_connections()
        self.update_file_list()

    def setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.upload_area = self._create_upload_area()
        layout.addWidget(self.upload_area, 1)

        self.notice = QLabel()
        self.notice.setObjectName("queue_notice")
        self.notice.setWordWrap(True)
        self.notice.hide()
        layout.addWidget(self.notice)

        self.file_list = QListWidget()
        self.file_list.setObjectName("file_queue")
        self.file_list.setSpacing(6)
        self.file_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.file_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        layout.addWidget(self.file_list)
        layout.addStretch(0)
        self.content = layout

    def _create_upload_area(self) -> UploadDropArea:
        area = UploadDropArea()
        self.drop_layout = QVBoxLayout(area)
        self.drop_layout.setSpacing(8)

        self.icon = QLabel()
        art = QIcon(str(get_resource_path("resources/icons/papers.svg")))
        self.icon.setPixmap(art.pixmap(QSize(260, 128), 2.0))
        self.drop_layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignCenter)

        self.title = QLabel()
        self.title.setObjectName("upload_title")
        self.drop_layout.addWidget(self.title, 1)

        self.hint = QLabel("支持批量添加，每份文件最大 500 MB")
        self.hint.setObjectName("upload_hint")
        self.drop_layout.addWidget(self.hint, 0, Qt.AlignmentFlag.AlignCenter)

        self.browse_button = QPushButton()
        self.browse_button.setIcon(icon("plus", "#ffffff"))
        self.browse_button.setObjectName("primary_button")
        self.browse_button.clicked.connect(self._choose_files)
        self.drop_layout.addWidget(self.browse_button, 0, Qt.AlignmentFlag.AlignCenter)

        self.clear_button = QPushButton("清空队列")
        self.clear_button.setObjectName("file_remove_button")
        self.clear_button.setToolTip("仅移除队列中的文档，保留原文件")
        self.clear_button.clicked.connect(self._clear_queue)
        self.drop_layout.addWidget(self.clear_button, 0, Qt.AlignmentFlag.AlignCenter)

        area.clicked.connect(self._choose_files)
        area.files_dropped.connect(self._add_files)
        return area

    def setup_connections(self) -> None:
        self.translation_store.uploaded_files_changed.connect(self.update_file_list)

        self.translation_store.result_files_changed.connect(self._update_drop_area)
        self.translation_store.is_running_changed.connect(self._set_running)
        self._set_running(self.translation_store.is_running)

    def _set_running(self, running: bool) -> None:
        self.upload_area.setDisabled(running)
        for button in self.file_list.findChildren(QPushButton):
            button.setDisabled(running)
        self.browse_button.setVisible(not running)
        self.clear_button.setVisible(
            not running and bool(self.translation_store.uploaded_files)
        )
        if running:
            self.notice.hide()

    def _clear_queue(self) -> None:
        if not self.translation_store.is_running:
            self.translation_store.clear_uploaded_files()

    def _choose_files(self) -> None:
        if self.translation_store.is_running:
            return
        files = select_files(self, "PDF Files (*.pdf)", multiple=True)
        if files:
            self._add_files(files)

    def _add_files(self, file_paths: List[str]) -> None:
        if self.translation_store.is_running:
            return
        accepted, reasons, details = collect_pdfs(
            file_paths, self.translation_store.uploaded_files, MAX_FILE_SIZE
        )
        self.translation_store.add_uploaded_files(accepted)
        if details:
            summary = "、".join(
                f"{reason} {count} 份" for reason, count in reasons.items()
            )
            self.notice.setText(f"已跳过 {len(details)} 份文档（{summary}）")
            self.notice.setToolTip(
                "\n".join(details[:12] + (["…"] if len(details) > 12 else []))
            )
            self.notice.show()

    def update_file_list(self) -> None:
        self.notice.hide()
        files = self.translation_store.uploaded_files
        self._update_drop_area()
        self.file_list.setVisible(bool(files))
        self._sync_rows(files)
        self.files_changed.emit()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._update_drop_area()

    def _update_drop_area(self) -> None:
        files = self.translation_store.uploaded_files
        compact = bool(
            files
            or self.translation_store.is_running
            or (self.translation_store.result_files and not self.isVisible())
        )
        self.content.setStretch(self.content.count() - 1, 1 if compact else 0)
        self.content.setStretch(0, 0 if compact else 1)
        self.icon.setVisible(not compact)
        self.hint.setVisible(not compact)
        self.clear_button.setVisible(
            bool(files) and not self.translation_store.is_running
        )
        self.upload_area.setMinimumHeight(0 if compact else 295)
        self.upload_area.setMaximumHeight(64 if compact else 16777215)
        self.upload_area.setProperty("compact", compact)
        self.upload_area.style().polish(self.upload_area)
        self.title.style().polish(self.title)
        if compact:
            self.drop_layout.setDirection(QBoxLayout.Direction.LeftToRight)
            self.drop_layout.setContentsMargins(14, 8, 8, 8)
            self.drop_layout.setStretch(1, 1)
            self.drop_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
            self.title.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            size = format_file_size(sum(f.size for f in files))
            self.title.setText(
                f"{len(files)} 份文档 · {size}" if files else "拖入下一份 PDF"
            )
            self.browse_button.setText("继续添加")
        else:
            self.drop_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            self.drop_layout.setContentsMargins(24, 22, 24, 22)
            self.drop_layout.setStretch(1, 0)
            self.drop_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.title.setText("将 PDF 拖到这里")
            self.browse_button.setText(" 选择 PDF 文件")

    def _sync_rows(self, files: list[UploadedFile]) -> None:
        # The store only appends or removes. Keep unchanged widgets and their focus.
        ids = {file.id for file in files}
        for row in reversed(range(self.file_list.count())):
            if self.file_list.item(row).data(Qt.ItemDataRole.UserRole) not in ids:
                self.file_list.takeItem(row)
        for file in files[self.file_list.count() :]:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, file.id)
            item.setSizeHint(QSize(0, 62))
            self.file_list.addItem(item)
            self.file_list.setItemWidget(item, self._create_file_item(file))

        visible_rows = min(len(files), 4)
        self.file_list.setFixedHeight(
            visible_rows * (62 + 2 * self.file_list.spacing())
        )

    def _create_file_item(self, file: UploadedFile) -> QFrame:
        item = QFrame()
        item.setObjectName("file_item")

        layout = QHBoxLayout(item)
        layout.setContentsMargins(12, 8, 10, 8)
        layout.setSpacing(10)

        badge = QLabel("PDF")
        badge.setObjectName("file_badge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(badge)

        info = QVBoxLayout()
        info.setSpacing(2)
        info.addWidget(FileNameLabel(file))
        meta = QLabel(format_file_size(file.size))
        meta.setObjectName("file_meta")
        info.addWidget(meta)
        layout.addLayout(info, 1)

        preview = QPushButton(icon("eye"), " 预览")
        preview.setObjectName("ghost_button")
        preview.setAccessibleName(f"预览 {file.name}")
        preview.setDisabled(self.translation_store.is_running)
        preview.clicked.connect(lambda: self._preview(file))
        layout.addWidget(preview)
        remove_button = QPushButton("移除")
        remove_button.setObjectName("file_remove_button")
        remove_button.setDisabled(self.translation_store.is_running)
        remove_button.setToolTip(f"从队列移除 {file.name}")
        remove_button.clicked.connect(lambda _checked=False: self._remove_file(file.id))
        layout.addWidget(remove_button)
        return item

    def _preview(self, file: UploadedFile) -> None:
        from src.ui.widgets.pdf_preview import PdfPreview

        dialog = PdfPreview(file.path, self)
        if dialog.exec():
            self.page_chosen.emit(dialog.page.value())
        dialog.document.close()
        dialog.deleteLater()

    def _remove_file(self, file_id: str) -> None:
        if not self.translation_store.is_running:
            self.translation_store.remove_uploaded_file(file_id)
