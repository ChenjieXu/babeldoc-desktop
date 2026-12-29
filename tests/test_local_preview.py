"""Generated PDFs keep the preview tests independent of network and user files."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPainter, QPdfWriter
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication

from src.ui.widgets.pdf_preview import PdfPreview


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_page_selection_and_navigation(self):
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root) / "sample.pdf")
            writer = QPdfWriter(path)
            with QPainter(writer) as painter:
                painter.drawText(120, 120, "first")
                writer.newPage()
                painter.drawText(120, 120, "second")
            del writer
            dialog = PdfPreview(path)
            self.assertEqual(dialog.document.pageCount(), 2)
            self.assertFalse(dialog.previous.isEnabled())
            dialog.next_page.click()
            self.assertEqual(dialog.page.value(), 2)
            self.assertFalse(dialog.next_page.isEnabled())
            dialog.use_page.click()
            self.assertEqual(dialog.result(), 1)
            self.assertEqual(dialog.document.status(), QPdfDocument.Status.Null)
            self.assertFalse(dialog.source.isOpen())
            self.assertEqual(dialog.page.value(), 2)

            cancelled = PdfPreview(path)
            self.assertEqual(cancelled.document.pageCount(), 2)
            cancelled.reject()
            self.assertFalse(cancelled.source.isOpen())
            # Windows forbids removing a file still held open by a preview.
            Path(path).unlink()

    def test_missing_document_has_no_apply_action(self):
        with tempfile.TemporaryDirectory() as root:
            dialog = PdfPreview(str(Path(root) / "missing.pdf"))
            self.assertFalse(dialog.use_page.isEnabled())
            self.assertFalse(dialog.message.isHidden())
            dialog.close()
