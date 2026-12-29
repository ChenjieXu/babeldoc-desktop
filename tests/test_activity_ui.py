"""Offline UI regression tests for batch status and output access."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from src.models.translation import ResultFile
from src.stores.translation_store import TranslationStore
from src.ui.widgets.progress_display import ProgressDisplay
from src.ui.widgets.results_display import ResultsDisplay


class ActivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.store = TranslationStore()
        with patch("src.stores.translation_store._translation_store", self.store):
            self.progress = ProgressDisplay()
            self.results = ResultsDisplay()
        for view in (self.progress, self.results):
            self.addCleanup(view.deleteLater)
            self.addCleanup(view.close)

    def test_progress_and_stage_counts(self):
        self.assertTrue(self.progress.isHidden())
        self.store.set_is_running(True)
        self.store.set_progress(38)
        self.store.set_stage("翻译文本")
        self.store.set_stage_current(5)
        self.store.set_stage_total(9)
        self.assertFalse(self.progress.isHidden())
        self.assertEqual(self.progress.progress_bar.value(), 38)
        self.assertEqual(self.progress.progress_percent_label.text(), "38%")
        self.assertIn("5/9", self.progress.stage_label.text())

    def test_result_count_and_reset(self):
        self.assertTrue(self.results.isHidden())
        self.store.add_result_file(ResultFile("a.pdf", "/tmp/a.pdf", "单语 PDF"))
        self.store.add_result_file(ResultFile("b.csv", "/tmp/b.csv", "术语表 CSV"))
        self.assertEqual(self.results.count_label.text(), "2 个文件")
        self.assertEqual(self.results.rows.count(), 2)
        self.store.clear_result_files()
        self.assertEqual(self.results.rows.count(), 0)
        self.assertTrue(self.results.isHidden())

    def test_failure_before_first_progress_and_retry(self):
        self.store.set_is_running(True)
        self.store.add_log("任务 A")
        self.store.set_is_running(False)
        self.store.set_error("启动失败")
        self.assertFalse(self.progress.isHidden())
        self.assertTrue(self.progress.error_label.isVisible())
        self.store.set_error(None)
        self.store.set_is_running(True)
        self.assertTrue(self.progress.error_label.isHidden())
        self.assertTrue(self.progress.logs_button.isHidden())

    def test_long_result_can_open_or_reveal_without_widening_window(self):
        name = "translation_" * 14 + ".pdf"
        path = f"/tmp/{name}"
        self.store.add_result_file(ResultFile(name, path, "双语 PDF"))
        self.results.resize(380, 200)
        self.app.processEvents()
        self.assertLessEqual(self.results.width(), 380)
        label = self.results.findChild(QLabel, "result_name")
        assert label is not None
        self.assertEqual(label.toolTip(), path)
        buttons = {b.text(): b for b in self.results.findChildren(QPushButton)}
        module = "src.ui.widgets.results_display"
        with (
            patch(f"{module}.open_file") as direct,
            patch(f"{module}.open_file_location") as reveal,
        ):
            buttons["打开"].click()
            direct.assert_called_once_with(path)
            buttons["打开位置"].click()
            reveal.assert_called_once_with(path)

    def test_cancel_before_progress_keeps_terminal_status(self):
        self.store.set_is_running(True)
        self.store.set_stage_total(12)
        self.store.set_is_running(False)
        self.store.set_stage("已取消")
        self.assertFalse(self.progress.isHidden())
        self.assertEqual(self.progress.stage_label.text(), "已取消")

    def test_log_is_bounded_plain_text_and_collapsible(self):
        self.store.set_is_running(True)
        for index in range(75):
            self.store.add_log(f"<b>{index}</b>")
        self.progress.logs_button.click()
        logs = self.progress.logs_container
        self.assertTrue(logs.isVisible())
        self.assertTrue(logs.isReadOnly())
        self.assertEqual(logs.blockCount(), 50)
        self.assertEqual(logs.toPlainText().splitlines()[0], "<b>25</b>")
        self.progress.logs_button.click()
        self.assertTrue(logs.isHidden())

    def test_open_failure_includes_output_path(self):
        module = "src.ui.widgets.results_display"
        with (
            patch(f"{module}.open_file", return_value=False),
            patch(f"{module}.QMessageBox.warning") as warning,
        ):
            missing = Path("results") / "missing.pdf"
            self.results._open_output(str(missing), False)
            self.assertIn(str(missing.absolute()), warning.call_args.args[2])
