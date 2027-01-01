"""Regression coverage for the PDF queue and its drop surface."""

import os
import tempfile
from threading import Event, get_ident
from time import monotonic, sleep
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from src.services import document_queue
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

    def wait_for(self, ready):
        deadline = monotonic() + 5
        while not ready():
            self.app.processEvents()
            if monotonic() > deadline:
                self.fail("Timed out waiting for PDF check")
            sleep(0.001)

    def add_files(self, files):
        self.queue.upload_area.files_dropped.emit(files)
        self.wait_for(lambda: not self.queue.importing)

    def test_hardlinked_pdf_only_queues_once_across_selections(self):
        alias = self.root / "copy.pdf"
        alias.hardlink_to(self.first)
        self.add_files([self.first, str(alias)])
        self.assertEqual(len(self.store.uploaded_files), 1)
        self.add_files([str(alias)])
        self.assertEqual(len(self.store.uploaded_files), 1)
        self.assertIn("重复", self.queue.notice.text())

    def test_cancel_during_read_discards_partial_batch_and_allows_reselection(self):
        entered, release, returned = Event(), Event(), Event()
        reader = document_queue._read_pdf
        ui_thread = get_ident()
        seen = []
        other = self.pdf("slow.pdf")
        following = self.pdf("next.pdf")

        def delayed(path, *args):
            seen.append((path.name, get_ident()))
            if path.name == "slow.pdf":
                entered.set()
                release.wait(2)
                returned.set()
            return reader(path, *args)

        try:
            with patch.object(document_queue, "_read_pdf", delayed):
                self.queue.upload_area.files_dropped.emit(
                    [self.first, other, following]
                )
                self.wait_for(entered.is_set)
                self.assertFalse(returned.is_set(), "drop blocked the GUI thread")
                self.assertFalse(self.store.uploaded_files)
                self.assertFalse(self.queue.browse_button.isVisible())
                self.queue._add_files([following])
                self.queue.cancel_button.click()
                self.assertFalse(self.queue.importing)
                self.assertFalse(self.store.uploaded_files)
                self.add_files([following])
                self.assertEqual(
                    [f.path for f in self.store.uploaded_files], [following]
                )
        finally:
            release.set()
        self.wait_for(returned.is_set)
        self.assertTrue(all(tid != ui_thread for _, tid in seen))
        self.assertEqual(
            [name for name, _ in seen], ["paper.PDF", "slow.pdf", "next.pdf"]
        )
        self.assertEqual([f.path for f in self.store.uploaded_files], [following])

    def test_cancellation_bounds_blocked_reads_and_recovers_after_release(self):
        released = Event()
        started = []

        def block(path, *_args):
            started.append(path.name)
            released.wait(3)
            return "无法读取"

        workers = []
        try:
            with patch.object(document_queue, "_read_pdf", block):
                for n in (1, 2):
                    self.queue._add_files([self.first])
                    self.wait_for(lambda: len(started) == n)
                    assert self.queue._check is not None
                    workers.append(self.queue._check)
                    self.queue.cancel_button.click()
                self.queue._add_files([self.first])
                self.assertFalse(self.queue.importing)
                self.assertIn("稍后重试", self.queue.notice.text())
        finally:
            released.set()
            for worker in workers:
                worker.join(timeout=2)
        self.add_files([self.first])
        self.assertEqual(len(self.store.uploaded_files), 1)

    def test_external_queue_change_discards_stale_duplicate_check(self):
        self.queue._add_files([self.first])
        self.store.clear_uploaded_files()
        self.assertFalse(self.queue.importing)
        self.assertFalse(self.store.uploaded_files)

    def test_running_or_closing_drops_late_results(self):
        for reason in ("translation", "close"):
            with self.subTest(reason=reason):
                self.queue.upload_area.files_dropped.emit([self.first])
                if reason == "translation":
                    self.store.set_is_running(True)
                    self.store.set_is_running(False)
                    self.assertTrue(self.queue.upload_area.acceptDrops())
                else:
                    self.queue.close()
                self.app.processEvents()
                self.assertFalse(self.store.uploaded_files)
                self.assertFalse(self.queue.importing)

    def test_background_failure_does_not_expose_local_paths_or_disable_retry(self):
        with patch.object(
            document_queue, "_read_pdf", side_effect=KeyError(self.first)
        ):
            self.add_files([self.first])
        self.assertIn("检查失败", self.queue.notice.text())
        self.assertNotIn(self.first, self.queue.notice.text())
        self.assertTrue(self.queue.browse_button.isEnabled())
        self.add_files([self.first])
        self.assertEqual(len(self.store.uploaded_files), 1)

    def test_large_batch_builds_controls_only_as_rows_come_into_view(self):
        self.add_files([self.pdf(f"{i}.pdf") for i in range(120)])
        self.app.processEvents()
        view = self.queue.file_list
        self.assertEqual(view.count(), 120)
        self.assertLess(len(view.findChildren(QPushButton)), 30)
        view.scrollToBottom()
        self.app.processEvents()
        last = view.itemWidget(view.item(119))
        self.assertIsNotNone(last)
        name = last.findChild(QLabel, "file_name")
        remove = last.findChild(QPushButton, "file_remove_button")
        assert name is not None and remove is not None
        self.assertEqual(name.toolTip(), str(self.root / "119.pdf"))
        remove.click()
        self.assertEqual(self.store.uploaded_files[-1].name, "118.pdf")
        view.scrollToTop()
        self.app.processEvents()
        self.assertIsNotNone(view.itemWidget(view.item(0)))

    def test_single_add_and_remove_preserve_original_file(self):
        changed = QSignalSpy(self.queue.files_changed)
        self.assertTrue(self.queue.file_list.isHidden())
        self.add_files([self.first])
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
        self.add_files([self.first, other, self.first])
        self.assertEqual(changed.count(), 1)
        self.assertEqual(
            [f.path for f in self.store.uploaded_files], [self.first, other]
        )
        self.assertIn("重复", self.queue.notice.text())
        self.add_files([other])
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
            self.add_files(
                [self.first, str(broken), str(large), "other.txt", "absent.pdf"]
            )
        warning.assert_not_called()
        self.assertEqual(self.queue.file_list.count(), 1)
        self.assertIn("4", self.queue.notice.text())
        self.assertIn("broken.pdf", self.queue.notice.toolTip())
        self.assertIn("large.pdf", self.queue.notice.toolTip())

    def test_long_name_keeps_extension_and_remove_action(self):
        path = self.pdf("long-" * 38 + ".pdf")
        self.add_files([path])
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
        self.add_files([self.pdf(f"{i}.pdf") for i in range(4)])
        self.app.processEvents()
        bar = self.queue.file_list.verticalScrollBar()
        self.assertEqual(bar.maximum(), 0)
        self.add_files([self.first])
        self.app.processEvents()
        self.assertGreater(bar.maximum(), 0)

    def test_running_queue_rejects_changes_until_worker_stops(self):
        self.add_files([self.first])
        self.store.set_is_running(True)
        self.assertFalse(self.queue.browse_button.isEnabled())
        self.assertFalse(self.queue.clear_button.isEnabled())
        self.assertTrue(self.queue.file_list.isEnabled())
        remove = self.queue.file_list.findChild(QPushButton, "file_remove_button")
        assert remove is not None
        self.assertFalse(remove.isEnabled())
        self.queue._remove_file(self.store.uploaded_files[0].id)
        self.add_files([self.pdf("next.pdf")])
        self.assertEqual([f.path for f in self.store.uploaded_files], [self.first])
        self.store.set_is_running(False)
        self.assertTrue(self.queue.browse_button.isEnabled())
        self.queue.clear_button.click()
        self.assertFalse(self.store.uploaded_files)

    def test_unchanged_row_survives_additions_and_completed_files(self):
        self.add_files([self.first, self.pdf("keep.pdf")])
        view = self.queue.file_list
        second = view.itemWidget(view.item(1))
        self.add_files([self.pdf("third.pdf")])
        self.assertIs(view.itemWidget(view.item(1)), second)
        self.store.remove_uploaded_file(self.store.uploaded_files[0].id)
        self.assertIs(view.itemWidget(view.item(0)), second)
