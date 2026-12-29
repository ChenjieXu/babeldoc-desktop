"""Outputs produced by the current desktop session."""

from pathlib import Path

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models.translation import ResultFile
from src.stores.translation_store import get_translation_store
from src.ui.styles import icon
from src.ui.widgets.file_name import FileNameLabel
from src.utils.file_utils import open_file, open_file_location


class ResultsDisplay(QWidget):
    """结果显示组件"""

    def __init__(self):
        super().__init__()
        self.translation_store = get_translation_store()
        self._active: bool | None = None
        self.setup_ui()
        self.translation_store.result_files_changed.connect(self._sync_results)
        self._sync_results()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.results_card = QFrame()
        self.results_card.setObjectName("card_results")
        layout.addWidget(self.results_card)

        card_layout = QVBoxLayout(self.results_card)
        card_layout.setContentsMargins(20, 16, 20, 18)
        card_layout.setSpacing(12)
        header_layout = QHBoxLayout()
        title_label = QLabel("翻译结果")
        title_label.setObjectName("card_title")
        header_layout.addWidget(title_label)
        self.count_label = QLabel()
        self.count_label.setObjectName("count_chip")
        header_layout.addWidget(self.count_label)
        header_layout.addStretch()
        self.add_button = QPushButton(icon("plus"), " 添加文档")
        self.add_button.setObjectName("link_button")
        header_layout.addWidget(self.add_button)
        card_layout.addLayout(header_layout)
        self.search = QLineEdit()
        self.search.setPlaceholderText("按文件名、路径或类型搜索本次会话的结果")
        self.search.setAccessibleName("搜索翻译结果")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        card_layout.addWidget(self.search)
        self.empty = QLabel()
        self.empty.setObjectName("hint")
        self.empty.setMinimumHeight(90)
        card_layout.addWidget(self.empty)

        self.results_list = QFrame()
        self.rows = QVBoxLayout(self.results_list)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(8)
        card_layout.addWidget(self.results_list)

    def _sync_results(self):
        """Store appends or clears; preserve keyboard focus on existing rows."""
        files = self.translation_store.result_files
        while self.rows.count() > len(files):
            widget = self.rows.takeAt(self.rows.count() - 1).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        for file in files[self.rows.count() :]:
            self.rows.insertWidget(0, self._create_result_item(file))
        self._filter()
        self.setVisible(bool(files) if self._active is None else self._active)

    def set_active(self, active: bool) -> None:
        self._active = active
        self.setVisible(active)

    def _filter(self) -> None:
        query = self.search.text().strip().casefold()
        total = self.rows.count()
        count = total
        if query or self.search.property("filtered"):
            count = 0
            for i in range(total):
                row = self.rows.itemAt(i).widget()
                if row is not None:
                    match = query in row.property("keywords")
                    row.setVisible(match)
                    count += int(match)
        self.search.setProperty("filtered", bool(query))
        self.count_label.setText(
            f"{count} / {total} 个文件" if query else f"{total} 个文件"
        )
        self.empty.setVisible(not count)
        self.empty.setText(
            "未找到匹配的结果"
            if total
            else "暂无结果。完成翻译后，生成的文件会出现在这里。"
        )

    def _create_result_item(self, file: ResultFile) -> QFrame:
        row = QFrame()
        row.setObjectName("result_item")
        row.setProperty(
            "keywords", f"{file.name} {file.path} {file.file_type}".casefold()
        )
        layout = QHBoxLayout(row)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        info = QVBoxLayout()
        info.setSpacing(3)
        info.addWidget(FileNameLabel(file))
        kind = QLabel(file.file_type)
        kind.setObjectName("result_icon")
        info.addWidget(kind)
        layout.addLayout(info, 1)

        for title, reveal in (("打开", False), ("打开位置", True)):
            button = QPushButton(title)
            button.setObjectName("ghost_button" if reveal else "secondary_button")
            button.setAccessibleName(f"{title} {file.name}")
            button.setToolTip(file.path)
            button.clicked.connect(
                lambda checked=False, location=reveal: self._open_output(
                    file.path, location
                )
            )
            layout.addWidget(button)
        return row

    def _open_output(self, path: str, reveal: bool):
        action = open_file_location if reveal else open_file
        if not action(path):
            QMessageBox.warning(
                self,
                "无法打开位置" if reveal else "无法打开文件",
                f"请检查文件是否被移动或删除。\n{Path(path).absolute()}",
            )
