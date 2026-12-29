"""Narrow scope of the compatibility patch for the pinned PDF engine."""

import unittest
from types import SimpleNamespace

from src.services.babeldoc_config import watermark_compatibility


class CompatibilityTests(unittest.TestCase):
    def test_both_modes_use_real_typesetter_and_restore_binding_after_error(self):
        from babeldoc.format.pdf.document_il.midend.typesetting import Typesetting

        module = SimpleNamespace(Typesetting=Typesetting)
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            with watermark_compatibility(module):
                self.assertIs(
                    module.Typesetting.typsetting_document,
                    Typesetting.typesetting_document,
                )
                raise RuntimeError("cancelled")
        self.assertIs(module.Typesetting, Typesetting)
        self.assertFalse(hasattr(Typesetting, "typsetting_document"))

    def test_merge_preserves_original_stem_and_replaces_full_page_pair(self):
        from io import BytesIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch

        import pymupdf
        from babeldoc.format.pdf import high_level
        from src.services.babeldoc_config import _merge_watermark

        def pdf_bytes(labels):
            with pymupdf.open() as doc:
                for label in labels:
                    doc.new_page().insert_text((72, 72), label)
                return doc.tobytes()

        def save(doc, path, **_kwargs):
            doc.save(path)

        merge = high_level.merge_watermark_doc
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            protected = base / "report.zh.dual.pdf"
            protected.write_bytes(b"other document")
            plain = base / "report.no_watermark.no_watermark.zh.dual.pdf"
            original = pdf_bytes(["source 1", "plain 1", "source 2", "plain 2"])
            plain.write_bytes(original)
            pair = BytesIO(pdf_bytes(["source 1", "marked 1"]))
            with (
                patch.object(high_level.PDFCreater, "save_pdf_with_timeout", save),
                watermark_compatibility(high_level),
            ):
                self.assertIs(high_level.merge_watermark_doc, _merge_watermark)
                result = _merge_watermark(plain, pair, Mock(skip_clean=False))
            self.assertIs(high_level.merge_watermark_doc, merge)
            self.assertEqual(protected.read_bytes(), b"other document")
            self.assertEqual(plain.read_bytes(), original)
            self.assertEqual(result, base / "report.no_watermark.zh.dual.pdf")
            with pymupdf.open(result) as doc:
                self.assertEqual(
                    [str(page.get_text()).strip() for page in doc],
                    ["source 1", "marked 1", "source 2", "plain 2"],
                )

    def test_partial_both_result_stays_in_queue_with_diagnostic(self):
        from unittest.mock import patch

        from src.models.translation import TranslationConfig, UploadedFile
        from src.stores.translation_store import TranslationStore

        with patch("src.stores.translation_store.get_translation_service") as service:
            store = TranslationStore()
            source = UploadedFile("a", "a.pdf", "a.pdf", 42)
            store.add_uploaded_file(source)
            request = TranslationConfig(
                "a.pdf",
                "en",
                "zh",
                "demo",
                "",
                watermark_mode="both",
                output_dual=False,
            )
            store.start_batch([request])
            store._on_translation_finished(
                {"monoPdfPath": "a-plain.pdf", "noWatermarkMonoPdfPath": "a-plain.pdf"}
            )
            store._on_worker_finished()
            self.assertIn("水印", store.error or "")
            self.assertEqual(store.uploaded_files, [source])
            self.assertEqual(
                [file.path for file in store.result_files], ["a-plain.pdf"]
            )
            self.assertFalse(store.is_running)
            service.return_value.start_translation.assert_called_once()
