import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.models.settings import ModelConfig, create_default_settings
from src.models.translation import UploadedFile
from src.services.settings_service import SettingsService
from src.stores.settings_store import SettingsStore
from src.stores.translation_store import TranslationStore
from src.ui.main_window import MainWindow


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        defaults = create_default_settings()
        defaults.paths.glossary_files = "default.csv"
        defaults.providers.providers[0].models.append(
            ModelConfig(
                id="m", display_name="Test" * 40, model_name="test", api_key="test"
            )
        )
        defaults.providers.selected_model_id = "m"
        self.settings = SettingsStore(SettingsService(defaults, persist=False))
        self.store = TranslationStore()
        for name, store in [
            ("src.stores.settings_store._settings_store", self.settings),
            ("src.stores.translation_store._translation_store", self.store),
        ]:
            p = patch(name, store)
            p.start()
            self.addCleanup(p.stop)
        self.window = MainWindow()
        self.addCleanup(self.window.deleteLater)
        self.bar = self.window.sidebar
        self.actions = self.window.action_buttons
        self.store.add_uploaded_file(
            UploadedFile("id", "test.pdf", "/tmp/test.pdf", 200)
        )

    def test_missing_model_selection_never_rewrites_configuration_on_startup(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as root:
            location = Path(root) / "settings.json"
            raw = (
                b'{"providers":{"selectedModelId":"gone","providers":'
                b'[{"id":"openai","models":[{"id":"m","modelName":"demo"}]}]},'
                b'"future":{"retain":true}}'
            )
            location.write_bytes(raw)
            store = SettingsStore(SettingsService())
            with (
                patch("src.stores.settings_store._settings_store", store),
                patch("src.utils.config.get_settings_path", return_value=location),
            ):
                other = MainWindow()
                self.addCleanup(other.deleteLater)
                self.assertEqual(location.read_bytes(), raw)
                self.assertIsNone(store.get_selected_model())
                combo = other.sidebar.model_combo
                self.assertEqual(combo.currentIndex(), -1)
                self.assertFalse(other.action_buttons.start_button.isEnabled())
                self.assertEqual(other.header.status.text(), "待选择模型")
                combo.setCurrentIndex(0)
                self.assertIn("待翻译", other.header.status.text())
                self.assertEqual(store.get_settings().providers.selected_model_id, "m")
                self.assertTrue(other.action_buttons.start_button.isEnabled())

    def test_corrupt_configuration_reports_only_the_recovery_filename(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as root:
            location = Path(root) / "settings.json"
            location.write_bytes(b'{"apiKey":"mock-private"')
            with (
                patch(
                    "src.stores.settings_store._settings_store",
                    SettingsStore(SettingsService()),
                ),
                patch("src.utils.config.get_settings_path", return_value=location),
            ):
                other = MainWindow()
                self.addCleanup(other.deleteLater)
                self.assertEqual(
                    other.sidebar.model_combo.currentText(), "尚未配置模型"
                )
                message = other.statusBar().currentMessage()
                self.assertIn("settings.json.bak", message)
                self.assertNotIn("mock-private", message)
                self.assertNotIn(root, message)
                self.assertFalse(location.exists())

    def test_import_temporarily_disables_translation_and_closing_discards_it(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as root:
            pdf = Path(root) / "new.pdf"
            pdf.write_bytes(b"%PDF-1.7")
            self.window.show()
            self.app.processEvents()
            uploader = self.window.file_uploader
            uploader.upload_area.files_dropped.emit([str(pdf)])
            self.assertFalse(self.actions.start_button.isEnabled())
            self.assertFalse(self.window.open_shortcut.isEnabled())
            self.assertFalse(self.window.results_display.add_button.isEnabled())
            uploader.cancel_button.click()
            self.assertTrue(self.actions.start_button.isEnabled())
            self.assertTrue(self.window.open_shortcut.isEnabled())
            uploader.upload_area.files_dropped.emit([str(pdf)])
            self.window.close()
            self.app.processEvents()
            self.assertFalse(uploader.importing)
            self.assertEqual(len(self.store.uploaded_files), 1)

    def test_retry_only_failed_upload_uses_current_options_and_waits_for_worker(self):
        from test_engine_lifecycle import Service

        service = Service()
        with patch(
            "src.stores.translation_store.get_translation_service", return_value=service
        ):
            store = TranslationStore()
        with patch("src.stores.translation_store._translation_store", store):
            window = MainWindow()
            self.addCleanup(window.deleteLater)
            window.resize(1000, 680)
            window.show()
            for name in ("success", "failed", "pending"):
                store.add_uploaded_file(
                    UploadedFile(name, name + ".pdf", f"/tmp/{name}.pdf", 1)
                )
            actions = window.action_buttons
            actions.start_button.click()
            service.translation_finished.emit(
                {"monoPdfPath": "/tmp/success.zh.mono.pdf"}
            )
            service.worker_finished.emit()
            service.error_occurred.emit("offline")
            self.assertFalse(actions.retry_button.isVisible())
            service.worker_finished.emit()
            self.app.processEvents()
            self.assertIn("failed.pdf", store.stage)
            self.assertTrue(actions.retry_button.isVisible())
            self.assertIn("2", actions.start_button.text())
            for button in (actions.retry_button, actions.start_button):
                self.assertEqual(button.visibleRegion().boundingRect(), button.rect())
            window.sidebar.pages_input.setText("0")
            self.assertFalse(actions.retry_button.isEnabled())
            window.sidebar.pages_input.setText("3")
            actions.retry_button.click()
            self.assertFalse(actions.retry_button.isVisible())
            requests = [c.args[0] for c in service.start_translation.call_args_list]
            self.assertEqual(
                [Path(r.input_file).stem for r in requests],
                ["success", "failed", "failed"],
            )
            self.assertEqual(requests[-1].pages, "3")
            service.translation_finished.emit(
                {"monoPdfPath": "/tmp/failed.zh.mono.pdf"}
            )
            service.worker_finished.emit()
            self.assertEqual([f.id for f in store.uploaded_files], ["pending"])
            self.assertEqual(len(store.result_files), 2)
            self.assertFalse(actions.retry_button.isVisible())
            self.assertFalse(window.header.results_button.isChecked())
            self.assertEqual(service.start_translation.call_count, 3)

    def test_primary_action_stays_visible_at_minimum_size(self):
        self.window.resize(1000, 680)
        self.window.show()
        self.app.processEvents()
        button = self.actions.start_button
        self.assertTrue(button.isEnabled())
        self.assertEqual(button.visibleRegion().boundingRect(), button.rect())
        area = self.window.workspace_scroll
        self.assertLessEqual(area.widget().width(), area.viewport().width())

    def test_page_validation_precedes_batch_and_preserves_open_ranges(self):
        with patch.object(self.store, "start_batch") as start:
            for value in ("0", "1,,2", "8-3", "-", "3--4", "1 2", "abc"):
                self.bar.pages_input.setText(value)
                self.actions.start_button.click()
                self.assertFalse(self.actions.start_button.isEnabled(), value)
            start.assert_not_called()
            self.bar.pages_input.setText(" -3，5 – 8,10- ")
            self.actions.start_button.click()
            self.assertEqual(start.call_args.args[0][0].pages, "-3,5-8,10-")

    def test_pasted_page_numbers_are_normalized_before_start(self):
        with patch.object(self.store, "start_batch") as start:
            for invalid in ("０", "８−３", "１、、２", "①", "２³"):
                self.bar.pages_input.setText(invalid)
                self.assertFalse(self.actions.start_button.isEnabled(), invalid)
            self.bar.pages_input.setText("１ − ５、８，１０－")
            self.actions.start_button.click()
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0][0].pages, "1-5,8,10-")

    @patch("src.ui.widgets.app_sidebar.QMessageBox.warning")
    @patch("src.ui.widgets.app_sidebar.select_files")
    def test_ambiguous_csv_path_keeps_previous_selection(self, choose, warning):
        choose.return_value = ["a.csv", "b.csv"]
        self.bar.glossary_button.click()
        warning.assert_not_called()
        choose.return_value = ["ok.csv", "a,b/terms.csv"]
        self.bar.glossary_button.click()
        warning.assert_called_once()
        self.assertIn("逗号", warning.call_args.args[2])
        self.assertEqual(self.bar.get_config().glossary_files, "a.csv,b.csv")

    def test_clearing_glossaries_overrides_default_for_one_task(self):
        self.bar.glossary_input.clear()
        with patch.object(self.store, "start_batch") as start:
            self.actions.start_button.click()
            self.assertFalse(start.call_args.args[0][0].glossary_files)
        self.assertEqual(
            self.settings.get_settings().paths.glossary_files, "default.csv"
        )

    def test_swap_reset_and_running_lock(self):
        old = self.bar.get_config()
        self.bar.swap_button.click()
        self.assertEqual(self.bar.get_config().lang_out, old.lang_in)
        self.bar.pages_input.setText("8")
        self.window.reset_button.click()
        self.assertEqual(self.bar.get_config(), old)
        self.store.set_is_running(True)
        self.assertFalse(self.bar.isEnabled())
        self.assertTrue(self.actions.cancel_button.isEnabled())
        self.store.set_is_running(False)
        self.assertTrue(self.bar.isEnabled())

    def test_saving_model_does_not_reset_task_overrides(self):
        from copy import deepcopy

        self.bar.swap_button.click()
        self.bar.glossary_input.clear()
        self.bar.output_mode_combo.setCurrentIndex(2)
        before = self.bar.get_config()
        changed = deepcopy(self.settings.get_settings())
        changed.providers.providers[0].models[0].display_name = "New name"
        self.settings.replace_settings(changed)
        self.assertEqual(self.bar.get_config(), before)
        self.assertIn("New name", self.bar.model_combo.currentText())

    def test_results_leave_room_for_open_actions(self):
        from src.models.translation import ResultFile

        self.window.resize(1000, 680)
        self.window.show()
        self.store.clear_uploaded_files()
        self.store.set_progress(100)
        self.store.add_result_file(ResultFile("a.pdf", "/tmp/a.pdf", "双语 PDF"))
        self.store.add_result_file(ResultFile("b.pdf", "/tmp/b.pdf", "单语 PDF"))
        for _ in range(3):
            self.app.processEvents()
        self.assertLess(self.window.file_uploader.upload_area.height(), 100)
        self.assertEqual(self.window.workspace_scroll.verticalScrollBar().maximum(), 0)

    def test_workspace_switches_views_without_discarding_queue(self):
        from src.models.translation import ResultFile

        self.window.show()
        self.window.header.results_button.click()
        self.assertFalse(self.window.file_uploader.isVisible())
        self.assertTrue(self.window.results_display.isVisible())
        self.store.add_result_file(ResultFile("a.pdf", "/tmp/a.pdf", "双语 PDF"))
        self.store.add_result_file(ResultFile("b.csv", "/tmp/b.csv", "术语表 CSV"))
        view = self.window.results_display
        view.search.setText("A.PDF")
        self.assertEqual(view.count_label.text(), "1 / 2 个文件")
        view.search.setText("csv")
        self.assertEqual(view.count_label.text(), "1 / 2 个文件")
        view.search.clear()
        self.assertEqual(view.count_label.text(), "2 个文件")
        self.window.header.work_button.click()
        self.assertTrue(self.window.file_uploader.isVisible())
        self.assertEqual(len(self.store.uploaded_files), 1)

    def test_dark_theme_reaches_controls_and_settings(self):
        from src.ui.widgets.settings_dialog import SettingsDialog

        self.window.header.theme_button.click()
        dialog = SettingsDialog(self.window)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.property("dark"), self.window.property("dark"))
        self.assertIn("QComboBox", dialog.styleSheet())
        self.assertNotIn("@surface", dialog.styleSheet())
        self.window.header.theme_button.click()

    def test_task_output_folder_is_used_but_does_not_mutate_defaults(self):
        folder = str(Path("translated") / "target")
        self.bar.output_dir = folder
        with patch.object(self.store, "start_batch") as start:
            self.actions.start_button.click()
            self.assertEqual(start.call_args.args[0][0].output_dir, folder)
        self.assertEqual(self.settings.get_settings().paths.output_dir, "")
        self.window.reset_button.click()
        self.assertIsNone(self.bar.get_config().output_dir)

    def test_model_persistence_failure_restores_selection(self):
        provider = self.settings.get_providers()[0]
        self.settings.add_model(provider.id, ModelConfig("two", "B", "b", "key"))
        with (
            patch.object(
                self.settings, "select_model", side_effect=OSError("disk full")
            ),
            patch("PySide6.QtWidgets.QMessageBox.warning") as warning,
        ):
            self.bar.model_combo.setCurrentIndex(1)
            self.assertEqual(self.bar.model_combo.currentData(), "m")
            warning.assert_called_once()

    def test_request_validation_never_starts_worker_on_failure(self):
        with (
            patch(
                "src.ui.widgets.action_buttons.build_translation_request",
                side_effect=ValueError("bad input"),
            ),
            patch("PySide6.QtWidgets.QMessageBox.critical") as alert,
            patch.object(self.store, "start_batch") as start,
        ):
            self.actions._on_start_clicked()
            start.assert_not_called()
            alert.assert_called_once()

    def test_side_by_side_order_is_not_silently_reversed(self):
        self.settings.update_pdf_settings(
            dual_translate_first=True, use_alternating_pages_dual=False
        )
        self.bar.load_settings()
        runtime = self.bar.get_config()
        self.assertTrue(runtime.dual_translate_first)
        self.assertFalse(runtime.use_alternating_pages_dual)

    def test_existing_output_needs_explicit_overwrite_choice(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from PySide6.QtWidgets import QMessageBox

        with TemporaryDirectory() as folder:
            self.bar.output_dir = folder
            existing = Path(folder) / "test.zh.dual.pdf"
            existing.write_bytes(b"original")
            with (
                patch.object(
                    QMessageBox, "question", return_value=QMessageBox.StandardButton.No
                ) as confirm,
                patch.object(self.store, "start_batch") as start,
            ):
                self.actions._on_start_clicked()
                confirm.assert_called_once()
                start.assert_not_called()
                self.assertEqual(existing.read_bytes(), b"original")

    def test_success_returns_to_full_drop_target_when_starting_another_task(self):
        from src.models.translation import ResultFile

        self.window.show()
        self.store.clear_uploaded_files()
        self.store.set_progress(100)
        self.store.add_result_file(
            ResultFile("test.pdf", "/tmp/result.pdf", "双语 PDF")
        )
        self.store.batch_finished.emit(1)
        self.window.header.work_button.click()
        self.app.processEvents()
        self.assertFalse(self.window.progress_display.isVisible())
        self.assertTrue(self.window.file_uploader.icon.isVisible())

    def test_font_and_watermark_codes_round_trip(self):
        from src.ui.widgets.tabs.pdf_output_tab import PDFOutputTab
        from src.ui.widgets.tabs.processing_tab import ProcessingTab

        for font, mode in (
            ("serif", "both"),
            ("script", "no_watermark"),
            (None, "watermarked"),
        ):
            self.settings.update_pdf_settings(
                primary_font_family=font, watermark_mode=mode
            )
            ProcessingTab(self.settings).save_settings()
            PDFOutputTab(self.settings).save_settings()
            pdf = self.settings.get_settings().pdf
            self.assertEqual(pdf.primary_font_family, font)
            self.assertEqual(pdf.watermark_mode, mode)

    def test_results_offer_a_direct_path_to_add_files(self):
        self.window.show()
        self.window.header.results_button.click()
        with patch(
            "src.ui.widgets.file_uploader.select_files", return_value=[]
        ) as select:
            self.window.results_display.add_button.click()
            select.assert_called_once()
        self.assertTrue(self.window.file_uploader.isVisible())

    def test_output_summary_matches_temporary_folder_and_watermark_mode(self):
        self.window._set_output_dir("/tmp/demo")
        self.settings.update_pdf_settings(watermark_mode="both")
        self.assertEqual(self.window.output_summary.destination.toolTip(), "/tmp/demo")
        self.assertIn("无水印", self.window.output_summary.details.text())
        self.window.output_summary.source_folder.click()
        self.assertEqual(self.bar.get_config().output_dir, "")
