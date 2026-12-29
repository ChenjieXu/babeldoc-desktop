"""
进度显示组件
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.stores.translation_store import get_translation_store

STAGES = {
    "Parse PDF and Create Intermediate Representation": "解析 PDF",
    "DetectScannedFile": "检查扫描页",
    "Parse Page Layout": "分析版面",
    "Parse Paragraphs": "识别段落",
    "Parse Formulas and Styles": "识别公式与样式",
    "Translate Paragraphs": "翻译段落",
    "Typesetting": "重新排版",
    "Add Fonts": "嵌入字体",
    "Generate drawing instructions": "生成绘制指令",
    "Subset font": "精简嵌入字体",
    "Save PDF": "保存 PDF",
}


class ProgressDisplay(QWidget):
    """进度显示组件"""

    def __init__(self):
        super().__init__()
        self.translation_store = get_translation_store()
        self.setup_ui()
        self.setup_connections()
        self.on_progress_changed(self.translation_store.progress)
        self._update_stage_info()
        self.on_error_occurred(self.translation_store.error or "")

    def setup_ui(self):
        """设置 UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 进度卡片
        self.progress_card = QFrame()
        self.progress_card.setObjectName("card_progress")

        card_layout = QVBoxLayout(self.progress_card)
        card_layout.setContentsMargins(20, 14, 20, 16)
        card_layout.setSpacing(8)

        # 标题栏
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title_label = QLabel("翻译进度")
        title_label.setObjectName("card_title")
        header_layout.addWidget(title_label)
        header_layout.addStretch()

        self.progress_percent_label = QLabel("0%")
        self.progress_percent_label.setObjectName("accent_label")
        header_layout.addWidget(self.progress_percent_label)

        self.logs_button = QPushButton("详细日志")
        self.logs_button.setObjectName("ghost_button")
        self.logs_button.setCheckable(True)
        self.logs_button.hide()
        header_layout.addWidget(self.logs_button)
        card_layout.addLayout(header_layout)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("translation_progress")
        self.progress_bar.setAccessibleName("翻译进度")
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        card_layout.addWidget(self.progress_bar)

        # 阶段信息
        self.stage_label = QLabel()
        self.stage_label.setObjectName("stage_label")
        self.stage_label.setTextFormat(Qt.TextFormat.PlainText)
        self.stage_label.setWordWrap(True)
        self.stage_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        card_layout.addWidget(self.stage_label)

        # 错误信息
        self.error_label = QLabel()
        self.error_label.setObjectName("error_chip")
        self.error_label.setTextFormat(Qt.TextFormat.PlainText)
        self.error_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.error_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        card_layout.addWidget(self.error_label)

        self.logs_container = QPlainTextEdit()
        self.logs_container.setAccessibleName("最近 50 行翻译日志")
        self.logs_container.setReadOnly(True)
        self.logs_container.setMaximumBlockCount(50)
        self.logs_container.setFixedHeight(148)
        self.logs_container.hide()
        self.logs_button.toggled.connect(self.logs_container.setVisible)
        card_layout.addWidget(self.logs_container)

        layout.addWidget(self.progress_card)

    def setup_connections(self):
        """设置信号连接"""
        self.translation_store.is_running_changed.connect(self.on_state_changed)
        self.translation_store.progress_changed.connect(self.on_progress_changed)
        self.translation_store.stage_changed.connect(self.on_stage_changed)
        self.translation_store.stage_current_changed.connect(
            self.on_stage_progress_changed
        )
        self.translation_store.stage_total_changed.connect(
            self.on_stage_progress_changed
        )
        self.translation_store.error_occurred.connect(self.on_error_occurred)
        self.translation_store.log_message.connect(self.on_log_message)

    def update_visibility(self):
        """更新可见性"""
        store = self.translation_store
        self.setVisible(
            store.is_running
            or store.progress > 0
            or bool(store.error)
            or store.stage == "已取消"
        )

    def on_state_changed(self, is_running: bool):
        if is_running:
            self.on_error_occurred("")
            self.logs_button.setChecked(False)
            self.logs_button.hide()
            self.logs_container.clear()
        self._update_stage_info()
        self.update_visibility()

    def on_progress_changed(self, progress: int):
        """进度改变"""
        self.progress_bar.setValue(progress)
        self.progress_percent_label.setText(f"{progress}%")
        self.update_visibility()

    def on_stage_changed(self, stage: str):
        """阶段改变"""
        self._update_stage_info()
        self.update_visibility()

    def on_stage_progress_changed(self, _):
        """阶段进度改变"""
        self._update_stage_info()

    def _update_stage_info(self):
        """更新阶段信息"""
        stage = self.translation_store.stage
        prefix, separator, name = stage.rpartition(" · ")
        stage = prefix + separator + STAGES.get(name, name)
        current = self.translation_store.stage_current
        total = self.translation_store.stage_total

        if (
            total > 0
            and self.translation_store.is_running
            and not stage.startswith(("翻译文件 ", "正在取消"))
        ):
            text = f"{stage} ({current}/{total})"
        else:
            text = stage

        self.stage_label.setText(text)
        self.stage_label.setToolTip(text)
        self.stage_label.setVisible(bool(text))

    def on_error_occurred(self, error: str):
        """错误发生"""
        self.error_label.setText(error)
        self.error_label.setVisible(bool(error))
        self.progress_bar.setProperty("error", bool(error))
        self.progress_bar.style().unpolish(self.progress_bar)
        self.progress_bar.style().polish(self.progress_bar)
        self.update_visibility()

    def on_log_message(self, message: str):
        self.logs_button.show()
        self.logs_container.appendPlainText(message)
