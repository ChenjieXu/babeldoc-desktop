"""Regression coverage for the PDF queue and its drop surface."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from src.stores.translation_store import TranslationStore
from src.ui.widgets.file_uploader import FileUploader


class FileQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.store = TranslationStore()
        self.addCleanup(self.store.deleteLater)
        with patch(
            "src.ui.widgets.file_uploader.get_translation_store",
            return_value=self.store,
        ):
            self.queue = FileUploader()
        self.addCleanup(self.queue.deleteLater)
        self.queue.resize(440, 360)
        self.queue.show()
        self.addCleanup(self.queue.close)
        self.first = self.pdf("paper.PDF")

    def pdf(self, name):
        path = self.root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"%PDF-1.7\n")
        return str(path)

    def test_single_add_and_remove_preserve_original_file(self):
        changed = QSignalSpy(self.queue.files_changed)
        self.assertTrue(self.queue.file_list.isHidden())
        self.queue.upload_area.files_dropped.emit([self.first])
        self.assertEqual(self.queue.file_list.count(), 1)
        self.assertEqual(self.store.uploaded_files[0].name, "paper.PDF")
        remove = self.queue.file_list.findChild(QPushButton, "file_remove_button")
        assert remove is not None
        remove.click()
        self.assertTrue(self.queue.file_list.isHidden())
        self.assertEqual(changed.count(), 2)
        self.assertTrue(Path(self.first).exists())

    def test_batch_refreshes_once_and_only_skips_duplicate_paths(self):
        changed = QSignalSpy(self.store.uploaded_files_changed)
        other = self.pdf("other/paper.PDF")
        self.queue._add_files([self.first, other, self.first])
        self.assertEqual(changed.count(), 1)
        self.assertEqual(
            [f.path for f in self.store.uploaded_files], [self.first, other]
        )
        self.assertIn("重复", self.queue.notice.text())
        self.queue._add_files([other])
        self.assertEqual(changed.count(), 1)
        self.queue.clear_button.click()
        self.assertFalse(self.store.uploaded_files)
        self.assertTrue(self.queue.notice.isHidden())
        self.assertTrue(Path(other).exists())

    @patch("PySide6.QtWidgets.QMessageBox.warning")
    def test_rejections_are_grouped_inline(self, warning):
        broken = self.root / "broken.pdf"
        broken.write_text("no PDF here")
        with patch("src.ui.widgets.file_uploader.MAX_FILE_SIZE", 20):
            large = self.root / "large.pdf"
            large.write_bytes(b"%PDF-" + b"x" * 21)
            self.queue._add_files(
                [self.first, str(broken), str(large), "other.txt", "absent.pdf"]
            )
        warning.assert_not_called()
        self.assertEqual(self.queue.file_list.count(), 1)
        self.assertIn("4", self.queue.notice.text())
        self.assertIn("broken.pdf", self.queue.notice.toolTip())
        self.assertIn("large.pdf", self.queue.notice.toolTip())

    def test_long_name_keeps_extension_and_remove_action(self):
        path = self.pdf("long-" * 38 + ".pdf")
        self.queue._add_files([path])
        self.app.processEvents()
        name = self.queue.file_list.findChild(QLabel, "file_name")
        assert name is not None
        self.assertIn("…", name.text())
        self.assertTrue(name.text().endswith(".pdf"))
        self.assertEqual(name.toolTip(), path)
        # Font metrics and the space occupied by action buttons vary by platform.
        full_name = Path(path).name
        available = name.contentsRect().width()
        needed = name.fontMetrics().horizontalAdvance(full_name)
        self.assertLess(available, needed)
        self.queue.resize(self.queue.width() + needed - available + 32, 360)
        self.app.processEvents()
        self.assertGreaterEqual(name.contentsRect().width(), needed)
        self.assertEqual(name.text(), full_name)

    def test_four_rows_fit_without_clipping_then_scroll(self):
        self.queue._add_files([self.pdf(f"{i}.pdf") for i in range(4)])
        self.app.processEvents()
        bar = self.queue.file_list.verticalScrollBar()
        self.assertEqual(bar.maximum(), 0)
        self.queue._add_files([self.first])
        self.app.processEvents()
        self.assertGreater(bar.maximum(), 0)

    def test_running_queue_rejects_changes_until_worker_stops(self):
        self.queue._add_files([self.first])
        self.store.set_is_running(True)
        self.assertFalse(self.queue.browse_button.isEnabled())
        self.assertFalse(self.queue.clear_button.isEnabled())
        self.assertTrue(self.queue.file_list.isEnabled())
        remove = self.queue.file_list.findChild(QPushButton, "file_remove_button")
        assert remove is not None
        self.assertFalse(remove.isEnabled())
        self.queue._remove_file(self.store.uploaded_files[0].id)
        self.queue._add_files([self.pdf("next.pdf")])
        self.assertEqual([f.path for f in self.store.uploaded_files], [self.first])
        self.store.set_is_running(False)
        self.assertTrue(self.queue.browse_button.isEnabled())
        self.queue.clear_button.click()
        self.assertFalse(self.store.uploaded_files)

    def test_unchanged_row_survives_additions_and_completed_files(self):
        self.queue._add_files([self.first, self.pdf("keep.pdf")])
        view = self.queue.file_list
        second = view.itemWidget(view.item(1))
        self.queue._add_files([self.pdf("third.pdf")])
        self.assertIs(view.itemWidget(view.item(1)), second)
        self.store.remove_uploaded_file(self.store.uploaded_files[0].id)
        self.assertIs(view.itemWidget(view.item(0)), second)
