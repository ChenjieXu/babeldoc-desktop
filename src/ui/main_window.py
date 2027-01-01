"""Main application workspace."""

import os
from collections.abc import Callable
from typing import NoReturn

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.stores.translation_store import get_translation_store
from src.ui.styles import apply_theme, icon
from src.ui.widgets.action_buttons import ActionButtons
from src.ui.widgets.app_header import AppHeader
from src.ui.widgets.app_sidebar import AppSidebar
from src.ui.widgets.file_uploader import FileUploader
from src.ui.widgets.output_summary import OutputSummary
from src.ui.widgets.progress_display import ProgressDisplay
from src.ui.widgets.results_display import ResultsDisplay
from src.ui.widgets.settings_dialog import SettingsDialog

SHUTDOWN_GRACE_PERIOD_MS = 5_000


class MainWindow(QMainWindow):
    """Coordinate the main translation workflow and its visible state."""

    def __init__(self, force_exit: Callable[[int], NoReturn] = os._exit):
        super().__init__()
        self.translation_store = get_translation_store()
        self._closing_after_cancel = False
        self._force_exit = force_exit
        self._shutdown_timer = QTimer(self)
        self._shutdown_timer.setSingleShot(True)
        self._shutdown_timer.setInterval(SHUTDOWN_GRACE_PERIOD_MS)
        self._shutdown_timer.timeout.connect(self._force_close_after_timeout)
        self.setup_ui()
        self.setup_connections()
        self._set_theme()
        backup = self.sidebar.settings_store.recovery_backup
        if backup:
            self.statusBar().showMessage(
                f"设置文件损坏，已使用默认设置。原文件已保留为 {backup.name}，请勿公开。"
            )

    def setup_ui(self) -> None:
        self.setWindowTitle("BabelDOC Desktop")
        self.setMinimumSize(1000, 680)
        self.resize(1140, 744)

        central_widget = QWidget()
        central_widget.setObjectName("app_root")
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.header = AppHeader()
        main_layout.addWidget(self.header)

        workspace = QHBoxLayout()
        workspace.setSpacing(0)
        main_layout.addLayout(workspace, 1)
        self.workspace_scroll = self._scroll_area(self._create_left_area())
        self.workspace_scroll.setObjectName("workspace_scroll")
        workspace.addWidget(self.workspace_scroll, 1)

        panel = QFrame()
        panel.setObjectName("task_panel")
        panel.setMinimumWidth(388)
        panel.setMaximumWidth(450)
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        panel_layout.addWidget(self._scroll_area(self._create_quick_settings_card()), 1)
        self.action_buttons = ActionButtons(
            runtime_config_provider=self.sidebar.get_config
        )
        self.action_buttons.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        panel_layout.addWidget(self.action_buttons)
        workspace.addWidget(panel)
        self.open_shortcut = QShortcut(
            QKeySequence(QKeySequence.StandardKey.Open), self
        )
        self.open_shortcut.activated.connect(self._add_files)
        self.results_display.add_button.clicked.connect(self._add_files)
        self.file_uploader.browse_button.setToolTip("添加 PDF 文件（⌘/Ctrl + O）")

        self.settings_shortcut = QShortcut(
            QKeySequence(QKeySequence.StandardKey.Preferences), self
        )
        self.settings_shortcut.activated.connect(self._open_settings_dialog)

    @staticmethod
    def _scroll_area(page: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(page)
        return area

    def _set_theme(self, dark: bool | None = None) -> None:
        apply_theme(self, dark)
        night = self.property("dark")
        button = self.header.theme_button
        button.setIcon(icon("sun" if night else "moon"))
        button.setToolTip("切换到浅色模式" if night else "切换到深色模式")
        button.setAccessibleName(button.toolTip())

    def _create_left_area(self) -> QWidget:
        page = QWidget()
        page.setObjectName("workspace_page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)
        self.progress_display = ProgressDisplay()
        layout.addWidget(self.progress_display)

        self.queue_page = QWidget()
        queue = QVBoxLayout(self.queue_page)
        queue.setContentsMargins(0, 0, 0, 0)
        queue.setSpacing(16)
        heading = QHBoxLayout()
        title = QLabel("待翻译文档")
        title.setObjectName("page_title")
        heading.addWidget(title)
        heading.addStretch()
        self.open_hint = QLabel(
            QKeySequence(QKeySequence.StandardKey.Open).toString(
                QKeySequence.SequenceFormat.NativeText
            )
            + "  添加文件"
        )
        self.open_hint.setObjectName("hint")
        heading.addWidget(self.open_hint)
        queue.addLayout(heading)
        self.file_uploader = FileUploader()
        queue.addWidget(self.file_uploader, 1)
        self.output_summary = OutputSummary()
        self.output_summary.folder_changed.connect(self._set_output_dir)
        queue.addWidget(self.output_summary)
        layout.addWidget(self.queue_page, 1)
        self.results_display = ResultsDisplay()
        layout.addWidget(self.results_display, 1, Qt.AlignmentFlag.AlignTop)
        return page

    def _set_output_dir(self, path: str | None) -> None:
        self.sidebar.output_dir = path
        self._update_preview()

    def _create_quick_settings_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("quick_settings_card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(16)

        heading = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(icon("sliders").pixmap(20, 20))
        heading.addWidget(mark)
        title = QLabel("翻译设置")
        title.setObjectName("card_title")
        heading.addWidget(title)
        heading.addStretch()
        self.reset_button = QPushButton(icon("reset"), " 恢复默认")
        self.reset_button.setObjectName("link_button")
        self.reset_button.setToolTip("恢复默认翻译选项，保留当前模型和文档")
        self.reset_button.clicked.connect(self._reset_task)
        heading.addWidget(self.reset_button)
        layout.addLayout(heading)

        self.sidebar = AppSidebar()
        layout.addWidget(self.sidebar)
        layout.addStretch()

        return card

    def setup_connections(self) -> None:
        self.header.theme_button.clicked.connect(
            lambda: self._set_theme(not self.property("dark"))
        )
        self.header.results_button.toggled.connect(self._show_results)
        self.file_uploader.page_chosen.connect(self._use_preview_page)
        self.file_uploader.importing_changed.connect(self._on_importing)
        self.sidebar.configure_button.clicked.connect(self._open_settings_dialog)
        self.header.settings_requested.connect(self._open_settings_dialog)
        self.translation_store.batch_stopped.connect(self._finish_deferred_close)
        store = self.translation_store
        store.is_running_changed.connect(self._on_running)
        store.batch_finished.connect(self._show_completed)
        store.uploaded_files_changed.connect(self._on_queue_changed)
        store.stage_changed.connect(self._update_header)
        store.error_occurred.connect(self._update_header)
        store.result_files_changed.connect(self._reveal_results)
        self.sidebar.pages_input.textChanged.connect(self.action_buttons.update_buttons)
        self.sidebar.pages_input.textChanged.connect(self._update_preview)
        for combo in (
            self.sidebar.output_mode_combo,
            self.sidebar.bilingual_layout_combo,
        ):
            combo.currentIndexChanged.connect(self._update_preview)
        self.sidebar.settings_store.path_settings_changed.connect(self._update_preview)
        self.sidebar.settings_store.pdf_settings_changed.connect(self._update_preview)
        self.sidebar.settings_store.providers_changed.connect(self._update_header)
        self.sidebar.settings_store.selected_model_changed.connect(self._update_header)
        self._on_running(store.is_running)
        self._show_results(False)
        self._update_preview()

    def _add_files(self) -> None:
        self.header.work_button.setChecked(True)
        self.file_uploader.browse_button.click()

    def _use_preview_page(self, page: int) -> None:
        self.sidebar.pages_input.setText(str(page))
        self.sidebar.pages_input.setFocus()

    def _show_results(self, active: bool) -> None:
        self.queue_page.setVisible(not active)
        self.results_display.set_active(active)
        if (
            not self.translation_store.is_running
            and self.translation_store.progress == 100
        ):
            self.progress_display.setVisible(active)
        self.workspace_scroll.verticalScrollBar().setValue(0)

    def _on_queue_changed(self) -> None:
        if (
            not self.translation_store.is_running
            and self.translation_store.uploaded_files
        ):
            self.header.work_button.setChecked(True)
        self._update_header()

    def _on_importing(self, importing: bool) -> None:
        self.action_buttons.setDisabled(importing)
        available = not importing and not self.translation_store.is_running
        self.open_shortcut.setEnabled(available)
        self.open_hint.setVisible(available)
        self.results_display.add_button.setEnabled(available)

    def _on_running(self, running: bool) -> None:
        for control in (
            self.sidebar,
            self.reset_button,
            self.header.settings_button,
            self.output_summary,
            self.results_display.add_button,
        ):
            control.setDisabled(running)
        self.open_shortcut.setEnabled(not running)
        self.settings_shortcut.setEnabled(not running)
        self.open_hint.setVisible(not running)
        if running:
            self.header.work_button.setChecked(True)
            self.workspace_scroll.verticalScrollBar().setValue(0)
        self._update_header()

    def _show_completed(self) -> None:
        if self.translation_store.uploaded_files:
            self.header.work_button.setChecked(True)
            return
        if self.translation_store.result_files:
            self.results_display.search.clear()
            self.header.results_button.setChecked(True)
            self.workspace_scroll.verticalScrollBar().setValue(0)

    def _reset_task(self) -> None:
        self.sidebar.pages_input.clear()
        self.sidebar.load_settings()
        self._update_preview()

    def _update_preview(self) -> None:
        settings = self.sidebar.settings_store.get_settings()
        path = self.sidebar.output_dir
        if path is None:
            path = settings.paths.output_dir.strip()
        try:
            config = self.sidebar.get_config()
        except ValueError as exc:
            config = str(exc)
        self.output_summary.refresh(config, path, settings.pdf.watermark_mode)

    def _update_header(self) -> None:
        store = self.translation_store
        running = store.is_running
        self.header.results_button.setText(
            " 翻译结果" + (f"  {len(store.result_files)}" if store.result_files else "")
        )
        if running:
            status = "正在取消" if store.stage == "正在取消..." else "翻译中"
        elif store.error:
            status = "翻译失败"
        elif store.stage == "已取消":
            status = "已取消"
        elif not self.sidebar.model_combo.currentData():
            status = (
                "待选择模型" if self.sidebar.model_combo.isEnabled() else "待配置模型"
            )
        elif store.uploaded_files:
            status = f"待翻译  {len(store.uploaded_files)} 份"
        elif store.result_files:
            status = "已有翻译结果"
        else:
            status = "等待添加文档"
        self.header.status.setText(status)

    def _reveal_results(self) -> None:
        self._update_header()
        if (
            self.translation_store.result_files
            and not self.translation_store.is_running
        ):
            self.header.results_button.setChecked(True)
            QTimer.singleShot(0, self._scroll_to_results)

    def _scroll_to_results(self) -> None:
        if self.translation_store.result_files:
            self.workspace_scroll.ensureWidgetVisible(self.results_display, 0, 24)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Allow cooperative cancellation a bounded window before hard exit."""
        self.file_uploader.cancel_import()
        if self.translation_store.is_running:
            if not self._closing_after_cancel:
                self._closing_after_cancel = True
                self.setEnabled(False)
                self.translation_store.cancel_batch()
                self._shutdown_timer.start()
            event.ignore()
            return
        self._shutdown_timer.stop()
        event.accept()

    def _finish_deferred_close(self) -> None:
        if not self._closing_after_cancel:
            return
        self._shutdown_timer.stop()
        self._closing_after_cancel = False
        self.setEnabled(True)
        QTimer.singleShot(0, self.close)

    def _force_close_after_timeout(self) -> None:
        if not self._closing_after_cancel:
            return
        if not self.translation_store.is_running:
            self._finish_deferred_close()
            return
        self._force_exit(0)

    def _open_settings_dialog(self) -> None:
        dialog = SettingsDialog(self)
        dialog.exec()
        dialog.deleteLater()
