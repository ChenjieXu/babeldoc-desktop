"""Exercise worker events and the batch state machine without paid APIs."""

import asyncio
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QObject, Signal

from src.models.settings import ModelConfig, Settings
from src.models.translation import RuntimeOverrides, TranslationConfig, UploadedFile
from src.services.translation_request_factory import build_translation_request
from src.services.translation_service import TranslationService, TranslationWorker
from src.stores.translation_store import TranslationStore


def request(path="a.pdf", **kwargs):
    return TranslationConfig(path, "en", "zh", "main", "main-secret", **kwargs)


class Service(QObject):
    progress_update = Signal(str, int, int, int)
    error_occurred = Signal(str)
    translation_finished = Signal(dict)
    log_message = Signal(str)
    worker_finished = Signal()

    def __init__(self):
        super().__init__()
        self.start_translation = Mock()
        self.cancel_translation = Mock()


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.service = Service()
        with patch(
            "src.stores.translation_store.get_translation_service",
            return_value=self.service,
        ):
            self.store = TranslationStore()
        self.stops = []
        self.store.batch_stopped.connect(lambda: self.stops.append(True))
        self.files = [request(), request("b.pdf")]

    def test_recovery_protects_pending_sources_and_previous_outputs(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "a.pdf"
            pending = root / "a.zh.mono.pdf"
            first = root / "previous.pdf"
            translated = root / "previous.zh.mono.pdf"
            for path in (first, source, pending, translated):
                path.write_bytes(b"original")
            for path in (first, source, pending):
                self.store.add_uploaded_file(
                    UploadedFile(path.name, path.name, str(path), 8)
                )
            self.store.start_batch(
                [
                    request(str(path), output_dir=str(root / "old"))
                    for path in (first, source, pending)
                ]
            )
            self.service.translation_finished.emit({"monoPdfPath": str(translated)})
            self.service.worker_finished.emit()
            self.service.error_occurred.emit("offline")
            self.service.worker_finished.emit()
            assert self.store.failed_upload is not None
            self.assertEqual(self.store.failed_upload.name, "a.pdf")
            self.assertEqual(self.store._requests, [])
            retry = [request(str(source), output_dir=tmp)]
            with self.assertRaises(ValueError):
                self.store.start_batch(retry)
            self.store.remove_uploaded_file(pending.name)
            pending.unlink()
            pending.hardlink_to(translated)
            with self.assertRaises(ValueError):
                self.store.start_batch(retry)
            self.assertEqual(self.service.start_translation.call_count, 2)
            self.assertEqual(translated.read_bytes(), b"original")

    def test_failed_upload_is_bound_to_queue_identity_not_a_readded_path(self):
        self.store.add_uploaded_file(UploadedFile("old", "a.pdf", "a.pdf", 10))
        self.service.start_translation.side_effect = OSError("offline")
        self.store.start_batch(self.files)
        assert self.store.failed_upload is not None
        self.assertEqual(self.store.failed_upload.id, "old")
        self.store.remove_uploaded_file("old")
        self.store.add_uploaded_file(UploadedFile("new", "a.pdf", "a.pdf", 10))
        self.assertIsNone(self.store.failed_upload)

    def test_cancelled_retry_still_offers_a_single_document_retry(self):
        original = UploadedFile("first", "a.pdf", "a.pdf", 1)
        self.store.add_uploaded_file(original)
        self.store.start_batch(self.files)
        self.service.error_occurred.emit("offline")
        self.service.worker_finished.emit()
        self.store.start_batch(self.files[:1])
        self.store.cancel_batch()
        self.service.worker_finished.emit()
        self.assertEqual(self.store.failed_upload, original)
        self.store.clear_uploaded_files()
        self.assertIsNone(self.store.failed_upload)

    def test_batch_progress_is_monotonic_across_files_until_worker_exit(self):
        self.store.start_batch(self.files)
        self.service.progress_update.emit("OCR", 80, 8, 10)
        self.assertEqual(self.store.progress, 40)
        self.service.progress_update.emit("OCR", 60, 6, 10)
        self.assertEqual(self.store.progress, 40)
        self.service.translation_finished.emit({"monoPdfPath": "one.pdf"})
        self.service.worker_finished.emit()
        self.assertEqual(self.store.progress, 50)
        self.assertEqual(self.store.stage_total, 0)
        self.service.progress_update.emit("Typesetting", 120, 9, 9)
        self.assertEqual(self.store.progress, 99)
        self.assertIn("2/2", self.store.stage)
        self.service.translation_finished.emit({"monoPdfPath": "two.pdf"})
        self.service.worker_finished.emit()
        self.assertEqual(self.store.progress, 100)
        self.assertEqual(self.stops, [True])

    def test_cancel_freezes_stage_and_rejects_stale_events(self):
        self.store.start_batch(self.files)
        self.store.cancel_batch()
        self.service.progress_update.emit("OCR", 50, 5, 10)
        self.assertEqual(self.store.stage, "正在取消...")
        self.service.translation_finished.emit({"monoPdfPath": "too-late.pdf"})
        self.service.worker_finished.emit()
        self.service.progress_update.emit("OCR", 100, 10, 10)
        self.assertEqual(self.store.stage, "已取消")
        self.assertEqual(self.store.progress, 0)
        self.assertFalse(self.store.result_files)
        self.assertFalse(self.store._requests)
        self.assertEqual(self.stops, [True])

    def test_cancel_after_confirmed_finish_keeps_current_result_and_skips_next(self):
        self.store.start_batch(self.files)
        self.service.translation_finished.emit({"monoPdfPath": "done.pdf"})
        self.store.cancel_batch()
        self.service.worker_finished.emit()
        self.assertEqual([item.path for item in self.store.result_files], ["done.pdf"])
        self.assertEqual(self.store.stage, "已取消")
        self.service.start_translation.assert_called_once()
        self.assertEqual(self.stops, [True])

    def test_missing_output_is_failure_and_keeps_pending_source(self):
        self.store.add_uploaded_file(UploadedFile("src", "a.pdf", "a.pdf", 5))
        self.store.start_batch(self.files)
        self.service.translation_finished.emit(
            {"autoExtractedGlossaryPath": "terms.csv"}
        )
        self.service.worker_finished.emit()
        self.assertTrue(self.store.error)
        self.assertFalse(self.store.is_running)
        self.assertFalse(self.store._requests)
        self.assertEqual(len(self.store.uploaded_files), 1)
        self.service.start_translation.assert_called_once()
        self.assertEqual(self.stops, [True])

    def test_batch_output_conflicts_fail_before_first_request(self):
        with self.assertRaisesRegex(ValueError, "同名"):
            self.store.start_batch(
                [
                    request("a/paper.pdf", output_dir="out"),
                    request("b/paper.pdf", output_dir="out/./"),
                ]
            )
        self.service.start_translation.assert_not_called()
        self.assertFalse(self.store.is_running)
        self.store.start_batch(
            [
                request("a/paper.pdf", output_dir="a"),
                request("b/paper.pdf", output_dir="b"),
            ]
        )
        self.service.start_translation.assert_called_once()

    def test_next_attempt_resets_diagnostics_but_not_history(self):
        self.store.start_batch(self.files)
        self.service.log_message.emit("old")
        self.service.translation_finished.emit({"monoPdfPath": "done.pdf"})
        self.service.worker_finished.emit()
        self.service.error_occurred.emit("bad")
        self.service.worker_finished.emit()
        self.store.start_batch([request("b.pdf")])
        self.assertFalse(self.store.error)
        self.assertNotIn("old", self.store.logs)
        self.assertEqual([item.path for item in self.store.result_files], ["done.pdf"])


class WorkerTests(unittest.TestCase):
    def test_overrides_can_override_or_clear_output_directory(self):
        settings = Settings()
        settings.paths.output_dir = "default"
        for value, expected in [
            (None, "default"),
            ("other", "other"),
            ("", str(Path("src").absolute())),
        ]:
            config = build_translation_request(
                settings=settings,
                model=ModelConfig("demo", "Demo", "main", "main-secret"),
                file=UploadedFile("a", "a.pdf", "src/a.pdf", 1),
                runtime=RuntimeOverrides("en", "zh", None, 1, output_dir=value),
            )
            self.assertEqual(config.output_dir, expected)

    def test_term_provider_never_inherits_another_providers_key(self):
        worker = TranslationWorker(
            request(
                term_extraction_use_separate_config=True,
                auto_extract_glossary=True,
                term_extraction_model="local",
                term_extraction_base_url="http://localhost:5001/v1",
            )
        )
        constructor = Mock()
        with patch.object(worker, "_OpenAITranslator", constructor):
            worker._build_translator(for_term_extraction=True)
        self.assertEqual(constructor.call_args.kwargs["api_key"], "")

    def test_clients_close_even_if_config_fails_after_construction(self):
        worker = TranslationWorker(request())
        constructor = Mock()
        with patch.object(worker, "_OpenAITranslator", constructor):
            worker._build_translator()
            worker._cleanup()
            worker._cleanup()
        constructor.return_value.client.close.assert_called_once()

    def test_missing_env_key_fails_before_initialization(self):
        config = request()
        config.api_key = "env:BABELDOC_TEST_MISSING"
        worker = TranslationWorker(config)
        errors = []
        worker.error_occurred.connect(errors.append)
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(worker, "_initialize") as init,
            patch.object(worker, "_translate"),
        ):
            worker.run()
        init.assert_not_called()
        self.assertIn("BABELDOC_TEST_MISSING", errors[0])

    def test_open_error_does_not_reveal_the_input_directory(self):
        source = str(Path.cwd() / "private-input" / "report.pdf")
        worker = TranslationWorker(request(source))
        error = worker._redact(f"Failed to open file '{source}'.")
        self.assertIn("无法打开 PDF", error)
        self.assertNotIn("private-input", error)
        self.assertEqual(worker._redact(f"Loading {source}"), "Loading report.pdf")

    def test_event_stream_includes_stage_boundaries_and_filters_secrets(self):
        worker = TranslationWorker(request())
        errors, progress = [], []
        worker.error_occurred.connect(errors.append)
        worker.progress_update.connect(lambda *args: progress.append(args))

        async def stream(_config):
            yield {"type": "progress_start", "stage": "OCR", "stage_total": 1}
            yield {
                "type": "progress_end",
                "stage": "OCR",
                "stage_current": 1,
                "stage_total": 1,
                "overall_progress": 10.0,
            }
            yield {"type": "error", "error": "Unauthorized main-secret"}

        with (
            patch.object(
                worker, "_high_level", SimpleNamespace(async_translate=stream)
            ),
            patch.object(worker, "_build_babeldoc_config"),
        ):
            asyncio.run(worker._translate())
        self.assertNotIn("main-secret", errors[0])
        self.assertEqual(progress, [("OCR", 0, 0, 1), ("OCR", 10, 1, 1)])

    def test_service_waits_for_finished_signal_before_replacing_worker(self):
        service = TranslationService()
        with patch("src.services.translation_service.TranslationWorker") as constructor:
            constructor.return_value.isRunning.return_value = False
            service.start_translation(request())
            with self.assertRaises(RuntimeError):
                service.start_translation(request())


class PinnedEngineContractTests(unittest.TestCase):
    def test_real_config_honors_order_with_enhanced_compatibility(self):
        from tempfile import TemporaryDirectory
        from babeldoc.format.pdf.translation_config import (
            TranslationConfig as EngineConfig,
            WatermarkOutputMode,
        )

        with TemporaryDirectory() as root:
            for mode in WatermarkOutputMode:
                worker = TranslationWorker(
                    request(
                        watermark_mode=mode.value,
                        enhance_compatibility=True,
                        output_dir=root,
                        working_dir=root,
                        dual_translate_first=False,
                        use_alternating_pages_dual=True,
                    )
                )
                with (
                    patch.object(worker, "_TranslationConfig", EngineConfig),
                    patch.object(worker, "_WatermarkOutputMode", WatermarkOutputMode),
                    patch.object(worker, "_set_translate_rate_limiter"),
                    patch.object(worker, "_build_translator"),
                    patch.object(worker, "doc_layout_model", object()),
                ):
                    built = worker._build_babeldoc_config()
                self.assertTrue(built.use_alternating_pages_dual)
                self.assertTrue(built.skip_clean)
                self.assertTrue(built.disable_rich_text_translate)
                self.assertFalse(built.dual_translate_first)
                self.assertIs(built.watermark_output_mode, mode)

    def test_unused_term_credential_not_required_in_parse_only_mode(self):
        worker = TranslationWorker(
            request(
                auto_extract_glossary=True,
                only_parse_generate_pdf=True,
                term_extraction_use_separate_config=True,
                term_extraction_api_key="env:UNUSED_TERM_KEY",
            )
        )
        with (
            patch.object(worker, "_initialize"),
            patch.object(worker, "_translate") as translate,
        ):
            asyncio.run(worker._run_async())
        translate.assert_awaited_once()

    def test_split_dual_secondary_output_uses_document_name(self):
        from tempfile import TemporaryDirectory
        from babeldoc.format.pdf.translation_config import WatermarkOutputMode
        from src.services.babeldoc_config import DesktopTranslationConfig

        with TemporaryDirectory() as root:
            config = DesktopTranslationConfig(
                translator=Mock(),
                input_file="paper.pdf",
                lang_in="en",
                lang_out="zh",
                doc_layout_model=object(),
                output_dir=root,
                working_dir=root,
                split_strategy=DesktopTranslationConfig.create_max_pages_per_part_split_strategy(
                    4
                ),
                watermark_output_mode=WatermarkOutputMode.Both,
            )
            self.assertEqual(
                config.get_output_file_path("merged_no_watermark_dual.pdf"),
                Path(root) / "paper.no_watermark.zh.dual.pdf",
            )
            self.assertEqual(
                config.get_output_file_path("original.pdf"), Path(root) / "original.pdf"
            )

            config.watermark_output_mode = WatermarkOutputMode.NoWatermark
            self.assertEqual(
                config.get_output_file_path("merged_no_watermark_dual.pdf"),
                Path(root) / "merged_no_watermark_dual.pdf",
            )

    def test_batch_rejects_hard_link_collisions_before_translation(self):
        from tempfile import TemporaryDirectory

        from src.services.translation_request_factory import validate_batch_destinations

        with TemporaryDirectory() as root:
            source = Path(root) / "a.pdf"
            source.write_bytes(b"source")
            mono = Path(root) / "a.zh.mono.pdf"
            dual = Path(root) / "a.zh.dual.pdf"
            batch = [request(str(source), output_dir=root, output_dual=True)]
            try:
                os.link(source, mono)
            except OSError as exc:
                self.skipTest(f"Hard links unavailable: {exc}")
            with self.assertRaisesRegex(ValueError, "源文件"):
                validate_batch_destinations(batch)
            mono.unlink()
            mono.write_bytes(b"existing")
            self.assertEqual(validate_batch_destinations(batch), [mono])
            os.link(mono, dual)
            with self.assertRaisesRegex(ValueError, "同一"):
                validate_batch_destinations(batch)
            self.assertEqual(source.read_bytes(), b"source")

    def test_output_cannot_overwrite_another_input(self):
        from src.services.translation_request_factory import validate_batch_destinations

        with self.assertRaisesRegex(ValueError, "源文件"):
            validate_batch_destinations([request(), request("a.zh.mono.pdf")])

    def test_qthread_events_are_committed_exactly_once_and_in_order(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QEventLoop, QTimer

        app = QApplication.instance() or QApplication([])
        service = TranslationService()
        with patch(
            "src.stores.translation_store.get_translation_service", return_value=service
        ):
            store = TranslationStore()

        class OfflineWorker(TranslationWorker):
            async def _run_async(self):
                self.progress_update.emit("Formatting", 100, 1, 1)
                self.translation_finished.emit(
                    {"monoPdfPath": self.request.input_file + ".mono.pdf"}
                )

        loop = QEventLoop()
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        store.batch_stopped.connect(loop.quit)
        stops = []
        store.batch_finished.connect(stops.append)
        with patch("src.services.translation_service.TranslationWorker", OfflineWorker):
            timeout.start(3000)
            store.start_batch([request(), request("b.pdf")])
            loop.exec()
            app.processEvents()
        self.assertTrue(timeout.isActive())
        timeout.stop()
        self.assertEqual(stops, [2])
        self.assertFalse(service.is_running())
        self.assertEqual(
            [item.path for item in store.result_files],
            ["a.pdf.mono.pdf", "b.pdf.mono.pdf"],
        )


class WorkingDirectoryTests(unittest.TestCase):
    def test_sdk_split_cleanup_never_reuses_user_directories(self):
        from tempfile import TemporaryDirectory
        from babeldoc.format.pdf.translation_config import WatermarkOutputMode
        from src.services.babeldoc_config import DesktopTranslationConfig

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "paper" / "part_0" / "keep.txt"
            marker.parent.mkdir(parents=True)
            marker.write_text("user data")
            paths = []
            errors = []
            other = root / "part_0" / "keep.txt"
            other.parent.mkdir()
            other.write_text("user data")

            async def split(config):
                part = config.get_part_working_dir(0)
                paths.append(part)
                config.cleanup_part_working_dir(0)
                yield {"type": "finish"}

            for name in ("paper.pdf", "paper.pdf", "...pdf", "..pdf"):
                job = request(name, working_dir=tmp, output_dir=tmp)
                worker = TranslationWorker(job)
                worker.error_occurred.connect(errors.append)
                with (
                    patch.object(worker, "_initialize"),
                    patch.object(
                        worker, "_high_level", SimpleNamespace(async_translate=split)
                    ),
                    patch.object(
                        worker, "_TranslationConfig", DesktopTranslationConfig
                    ),
                    patch.object(worker, "_WatermarkOutputMode", WatermarkOutputMode),
                    patch.object(worker, "_set_translate_rate_limiter"),
                    patch.object(worker, "_build_translator"),
                    patch.object(worker, "doc_layout_model", object()),
                ):
                    worker.run()
                self.assertEqual(errors, [])
                self.assertEqual(job.working_dir, tmp)
                self.assertTrue(marker.is_file())
                self.assertEqual(marker.read_text(), "user data")
                self.assertEqual(other.read_text(), "user data")
                self.assertEqual(set(root.iterdir()), {root / "paper", root / "part_0"})
            self.assertEqual(len(set(paths)), 4)
            self.assertTrue(all(path.is_relative_to(root) for path in paths))

    def test_executor_can_finish_before_failed_or_cancelled_workspace_is_cleaned(self):
        from tempfile import TemporaryDirectory
        from threading import Event

        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "new"
            for error in (ValueError("failure"), asyncio.CancelledError()):
                job = request(working_dir=str(root))
                worker = TranslationWorker(job)
                observed = []
                release = Event()

                def finish(path):
                    if release.wait(timeout=2):
                        observed.append(path.is_dir())

                async def fail():
                    loop = asyncio.get_running_loop()
                    # asyncio.run drains the executor after this coroutine exits.
                    directory = worker._runtime_working_dir
                    if directory is None:
                        self.fail("Missing isolated working directory")
                    path = Path(directory)
                    loop.run_in_executor(None, finish, path)
                    loop.call_soon(release.set)
                    raise error

                with patch.object(worker, "_run_async", fail):
                    worker.run()
                self.assertEqual(observed, [True])
                self.assertEqual(job.working_dir, str(root))
                self.assertEqual(list(root.iterdir()), [])
