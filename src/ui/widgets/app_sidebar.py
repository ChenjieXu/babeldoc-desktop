"""High-frequency, per-translation controls for the main workspace."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models.translation import RuntimeOverrides
from src.services.document_queue import normalize_pages
from src.stores.settings_store import get_settings_store
from src.ui.styles import icon
from src.utils.constants import LANGUAGE_ITEMS
from src.utils.file_utils import select_files


class AppSidebar(QWidget):
    """Collect task-level overrides without mutating persisted defaults."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings_store = get_settings_store()
        self.setup_ui()
        self.load_settings()
        self._connect_signals()

    def setup_ui(self) -> None:
        self.setObjectName("quick_settings")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)

        self.lang_in_combo = self._language_combo()
        self.lang_out_combo = self._language_combo()
        grid.addWidget(self._field("源语言", self.lang_in_combo), 0, 0)
        self.swap_button = QPushButton(icon("swap"), "")
        self.swap_button.setObjectName("swap_button")
        self.swap_button.setAccessibleName("交换源语言和目标语言")
        self.swap_button.setToolTip(self.swap_button.accessibleName())
        self.swap_button.setFixedSize(32, 36)
        self.swap_button.clicked.connect(self._swap_languages)
        grid.addWidget(self.swap_button, 0, 1, Qt.AlignmentFlag.AlignBottom)
        grid.addWidget(self._field("目标语言", self.lang_out_combo), 0, 2)

        self.model_combo = QComboBox()
        self.model_combo.setPlaceholderText("请选择翻译模型")
        self.model_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.model_combo.currentIndexChanged.connect(self._on_model_changed)
        model_row = QHBoxLayout()
        model_row.addWidget(self._field("翻译模型", self.model_combo), 1)
        self.configure_button = QPushButton("配置模型")
        self.configure_button.setObjectName("secondary_button")
        model_row.addWidget(self.configure_button, 0, Qt.AlignmentFlag.AlignBottom)
        grid.addLayout(model_row, 1, 0, 1, 3)

        self.pages_input = QLineEdit()
        self.pages_input.setPlaceholderText("全部，如 1-5, 8")
        self.pages_input.setClearButtonEnabled(True)
        self.pages_input.setToolTip("留空翻译全部页面。支持 1-5, 8 和 10-")
        self.output_mode_combo = QComboBox()
        self.output_mode_combo.addItem("双语 + 单语", "both")
        self.output_mode_combo.addItem("仅双语 PDF", "dual")
        self.output_mode_combo.addItem("仅单语 PDF", "mono")
        self.output_mode_combo.currentIndexChanged.connect(
            self._sync_bilingual_controls
        )
        output_row = QHBoxLayout()
        output_row.setSpacing(12)
        output_row.addWidget(self._field("页面范围", self.pages_input), 1)
        output_row.addWidget(self._field("输出模式", self.output_mode_combo), 1)
        grid.addLayout(output_row, 2, 0, 1, 3)

        self.bilingual_layout_combo = QComboBox()
        self.bilingual_layout_combo.addItem("左右并排 · 原文在左", "standard")
        self.bilingual_layout_combo.addItem("左右并排 · 译文在左", "translated_left")
        self.bilingual_layout_combo.addItem("页面交替 · 原文在前", "source_first")
        self.bilingual_layout_combo.addItem("页面交替 · 译文在前", "translated_first")
        grid.addWidget(self._field("双语排版", self.bilingual_layout_combo), 3, 0, 1, 3)
        layout.addLayout(grid)

        divider = QFrame()
        divider.setObjectName("section_divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(divider)

        terminology_header = QHBoxLayout()
        terminology_header.setSpacing(8)
        mark = QLabel()
        mark.setPixmap(icon("book").pixmap(18, 18))
        terminology_header.addWidget(mark)
        terminology_title = QLabel("术语表")
        terminology_title.setObjectName("compact_section_title")
        terminology_header.addWidget(terminology_title)
        terminology_header.addStretch()
        self.auto_glossary_check = QCheckBox("自动提取术语")
        self.auto_glossary_check.setObjectName("feature_toggle")
        terminology_header.addWidget(self.auto_glossary_check)
        layout.addLayout(terminology_header)

        glossary_row = QHBoxLayout()
        glossary_row.setSpacing(8)
        self.glossary_input = QLineEdit()
        self.glossary_input.setPlaceholderText("可选，CSV 格式")
        self.glossary_input.setAccessibleName("CSV 术语表路径")
        self.glossary_input.setClearButtonEnabled(True)
        glossary_row.addWidget(self.glossary_input, 1)
        self.glossary_button = QPushButton("选择文件")
        self.glossary_button.setObjectName("secondary_button")
        self.glossary_button.clicked.connect(self._choose_glossaries)
        glossary_row.addWidget(self.glossary_button)
        layout.addLayout(glossary_row)

    def _connect_signals(self) -> None:
        self.settings_store.providers_changed.connect(self._load_models)
        self.settings_store.translation_settings_changed.connect(self._sync_defaults)
        self.settings_store.pdf_settings_changed.connect(self._sync_defaults)
        self.settings_store.path_settings_changed.connect(self._sync_defaults)

    def _swap_languages(self) -> None:
        source, target = self.lang_in_combo, self.lang_out_combo
        before = source.currentIndex()
        source.setCurrentIndex(target.currentIndex())
        target.setCurrentIndex(before)

    @staticmethod
    def _language_combo() -> QComboBox:
        combo = QComboBox()
        combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        for label, code in LANGUAGE_ITEMS:
            combo.addItem(label, code)
        return combo

    @staticmethod
    def _field(label_text: str, control: QWidget) -> QFrame:
        field = QFrame()
        field.setObjectName("field_block")
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        label = QLabel(label_text)
        label.setObjectName("field_label")
        label.setBuddy(control)
        control.setAccessibleName(label_text)
        layout.addWidget(label)
        layout.addWidget(control)
        layout.addStretch()
        return field

    def _sync_defaults(self) -> None:
        self.load_settings(keep_overrides=True)

    def load_settings(self, *, keep_overrides: bool = False) -> None:
        settings = self.settings_store.get_settings()
        trans = settings.translation
        pdf = settings.pdf

        if pdf.output_dual and pdf.output_mono:
            output_mode = "both"
        elif pdf.output_dual:
            output_mode = "dual"
        else:
            output_mode = "mono"

        if not pdf.use_alternating_pages_dual:
            layout_mode = "translated_left" if pdf.dual_translate_first else "standard"
        elif pdf.dual_translate_first:
            layout_mode = "translated_first"
        else:
            layout_mode = "source_first"
        defaults = {
            self.lang_in_combo: trans.lang_in,
            self.lang_out_combo: trans.lang_out,
            self.output_mode_combo: output_mode,
            self.bilingual_layout_combo: layout_mode,
            self.auto_glossary_check: trans.auto_extract_glossary,
            self.glossary_input: settings.paths.glossary_files or "",
        }
        for control, value in defaults.items():
            if keep_overrides and self._defaults[control] == value:
                continue
            if isinstance(control, QComboBox):
                self._set_combo_data(control, value)
            elif isinstance(control, QCheckBox):
                control.setChecked(value)
            else:
                control.setText(value)
        if not keep_overrides:
            self.output_dir: str | None = None
            self._load_models()
        self._defaults = defaults
        self._sync_bilingual_controls()

    @staticmethod
    def _set_combo_data(combo: QComboBox, value) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _load_models(self, _providers=None) -> None:
        selected_model = self.settings_store.get_selected_model()
        selected_model_id = selected_model.id if selected_model else None
        models = [
            (model.id, f"{provider.name} · {model.display_name}")
            for provider in self.settings_store.get_providers()
            for model in provider.models
        ]

        self.configure_button.setVisible(not models)
        with QSignalBlocker(self.model_combo):
            self.model_combo.clear()
            if not models:
                self.model_combo.addItem("尚未配置模型")
                self.model_combo.setCurrentIndex(0)
                self.model_combo.setEnabled(False)
            else:
                self.model_combo.setEnabled(True)
                for model_id, display_name in models:
                    self.model_combo.addItem(display_name, model_id)
                index = self.model_combo.findData(selected_model_id)
                # Loading an old or partial configuration must never select a
                # different endpoint or write normalized defaults to disk.
                self.model_combo.setCurrentIndex(index)

        self.model_combo.setToolTip(self.model_combo.currentText())

    def _on_model_changed(self, index: int) -> None:
        self.model_combo.setToolTip(self.model_combo.currentText())
        model_id = self.model_combo.itemData(index)
        if model_id:
            self._commit_model(model_id)

    def _commit_model(self, model_id: str) -> None:
        try:
            if not self.settings_store.select_model(model_id):
                raise ValueError("模型已不存在")
        except (OSError, ValueError) as error:
            current = self.settings_store.get_selected_model()
            with QSignalBlocker(self.model_combo):
                self.model_combo.setCurrentIndex(
                    self.model_combo.findData(current.id) if current else -1
                )
                self.model_combo.setToolTip(self.model_combo.currentText())
            QMessageBox.warning(self, "模型切换失败", f"未更改当前模型。{error}")

    def _sync_bilingual_controls(self, _index: int = -1) -> None:
        self.bilingual_layout_combo.setEnabled(
            self.output_mode_combo.currentData() != "mono"
        )

    def _choose_glossaries(self) -> None:
        files = select_files(self, "CSV Files (*.csv)", multiple=True)
        if any("," in path for path in files):
            QMessageBox.warning(
                self,
                "未更改术语表",
                "英文逗号用于分隔多份术语表。请移除文件名或目录名中的英文逗号后重新选择。",
            )
        elif files:
            self.glossary_input.setText(",".join(files))

    def get_config(self) -> RuntimeOverrides:
        settings = self.settings_store.get_settings()
        output_mode = self.output_mode_combo.currentData()
        layout_mode = self.bilingual_layout_combo.currentData()
        glossary_files = self.glossary_input.text().strip()

        return RuntimeOverrides(
            lang_in=self.lang_in_combo.currentData() or settings.translation.lang_in,
            lang_out=self.lang_out_combo.currentData() or settings.translation.lang_out,
            pages=normalize_pages(self.pages_input.text()),
            qps=settings.translation.qps,
            output_dual=output_mode in ("both", "dual"),
            output_mono=output_mode in ("both", "mono"),
            use_alternating_pages_dual=layout_mode
            in ("source_first", "translated_first"),
            dual_translate_first=layout_mode in ("translated_first", "translated_left"),
            auto_extract_glossary=self.auto_glossary_check.isChecked(),
            glossary_files=glossary_files,
            output_dir=self.output_dir,
        )
