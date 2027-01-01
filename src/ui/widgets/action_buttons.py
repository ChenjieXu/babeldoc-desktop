"""Translation controls and request assembly."""

from typing import Callable, Optional

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models.settings import ModelConfig
from src.models.translation import RuntimeOverrides
from src.services.translation_request_factory import build_translation_request
from src.stores.settings_store import get_settings_store
from src.stores.translation_store import get_translation_store
from src.ui.styles import icon


class ActionButtons(QWidget):
    """Issue commands to stores and render batch completion feedback."""

    def __init__(
        self,
        runtime_config_provider: Optional[Callable[[], RuntimeOverrides]] = None,
    ):
        super().__init__()
        self.translation_store = get_translation_store()
        self.settings_store = get_settings_store()
        self._runtime_config_provider = runtime_config_provider
        self.setup_ui()
        self.setup_connections()
        self.update_buttons()

    def setup_ui(self):
        self.setObjectName("action_footer")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 12, 22, 20)
        layout.setSpacing(10)

        self.action_summary = QLabel()
        self.action_summary.setObjectName("action_summary")
        self.action_summary.setWordWrap(True)
        layout.addWidget(self.action_summary)

        commands = QHBoxLayout()
        self.retry_button = QPushButton("仅重试失败项")
        self.retry_button.setObjectName("primary_button")
        self.retry_button.setMinimumHeight(44)
        self.retry_button.clicked.connect(lambda: self._on_start_clicked(retry=True))
        commands.addWidget(self.retry_button)
        self.start_button = QPushButton(icon("play", "#ffffff"), "  开始翻译")
        self.start_button.setObjectName("start_button")
        self.start_button.setMinimumHeight(44)
        self.start_button.clicked.connect(self._on_start_clicked)
        commands.addWidget(self.start_button)
        layout.addLayout(commands)

        self.cancel_button = QPushButton("取消翻译")
        self.cancel_button.setObjectName("cancel_button")
        self.cancel_button.setMinimumSize(184, 44)
        self.cancel_button.clicked.connect(self._on_cancel_clicked)
        layout.addWidget(self.cancel_button)

    def setup_connections(self):
        self.translation_store.is_running_changed.connect(self.update_buttons)
        self.translation_store.uploaded_files_changed.connect(self.update_buttons)
        self.settings_store.selected_model_changed.connect(self.update_buttons)
        self.settings_store.providers_changed.connect(self.update_buttons)

    def update_buttons(self):
        is_running = self.translation_store.is_running
        has_files = bool(self.translation_store.uploaded_files)
        has_model = self.settings_store.get_selected_model() is not None

        error = ""
        if not is_running:
            try:
                self._current_runtime_config()
            except ValueError as exc:
                error = str(exc)
        failed = self.translation_store.failed_upload
        count = len(self.translation_store.uploaded_files)
        self.retry_button.setVisible(bool(failed) and not is_running)
        self.retry_button.setEnabled(
            bool(failed) and has_model and not error and not is_running
        )
        self.start_button.setVisible(not is_running and (not failed or count > 1))
        self.start_button.setText(f"翻译队列 {count} 份" if failed else "  开始翻译")
        style = "secondary_button" if failed else "start_button"
        if self.start_button.objectName() != style:
            self.start_button.setObjectName(style)
            self.start_button.style().unpolish(self.start_button)
            self.start_button.style().polish(self.start_button)
            self.start_button.setIcon(QIcon() if failed else icon("play", "#ffffff"))
        self.start_button.setEnabled(
            has_files and has_model and not is_running and not error
        )
        self.cancel_button.setVisible(is_running)
        self.cancel_button.setEnabled(
            is_running and self.translation_store.stage != "正在取消..."
        )

        if is_running:
            summary = "正在翻译，取消后将保留已生成的文件。"
        elif error:
            summary = error
        elif not has_model:
            summary = (
                "请先选择翻译模型"
                if self.settings_store.get_all_models()
                else "请先配置翻译模型"
            )
        elif failed:
            summary = "重试使用当前设置，可能再次计费。"
        elif not has_files:
            summary = "添加 PDF 后即可开始翻译"
        else:
            summary = f"已就绪 · 将依次翻译 {count} 份文档"
        self.action_summary.setText(summary)

    def _current_runtime_config(self) -> RuntimeOverrides:
        if self._runtime_config_provider is None:
            settings = self.settings_store.get_settings().translation
            return RuntimeOverrides(
                lang_in=settings.lang_in,
                lang_out=settings.lang_out,
                pages=None,
                qps=settings.qps,
            )
        return self._runtime_config_provider()

    def _term_extraction_model(self) -> Optional[ModelConfig]:
        term = self.settings_store.get_settings().term_extraction
        if not term.model_config_id:
            return None
        for item in self.settings_store.get_all_models():
            model = item["model"]
            if model.id == term.model_config_id:
                return model
        return None

    def _on_start_clicked(self, *, retry=False):
        model = self.settings_store.get_selected_model()
        if not model:
            QMessageBox.warning(self, "提示", "请先选择翻译模型")
            return

        files = self.translation_store.uploaded_files
        if retry:
            failed = self.translation_store.failed_upload
            if not failed:
                return
            files = [failed]
        if not files:
            QMessageBox.warning(self, "提示", "请先上传 PDF 文件")
            return

        settings = self.settings_store.get_settings()
        try:
            runtime = self._current_runtime_config()
        except ValueError:
            self.update_buttons()
            return
        try:
            term_model = self._term_extraction_model()
            requests = [
                build_translation_request(
                    settings=settings,
                    model=model,
                    file=file,
                    runtime=runtime,
                    term_model=term_model,
                )
                for file in files
            ]
            existing = self.translation_store.validate_destinations(requests)
            if existing:
                sample = "\n".join(str(path) for path in existing[:4])
                reply = QMessageBox.question(
                    self,
                    "检测到已有文件",
                    f"此任务可能覆盖 {len(existing)} 个文件。继续翻译吗？\n\n{sample}\n\n选择“否”可先更改保存位置。",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return
            self.translation_store.start_batch(requests)
        except Exception as exc:
            QMessageBox.critical(self, "错误", f"翻译失败: {exc}")

    def _on_cancel_clicked(self):
        self.cancel_button.setEnabled(False)
        self.translation_store.cancel_batch()
