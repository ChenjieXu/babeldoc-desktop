"""Cross-layer regressions for configuration saves and credential references."""

import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from src.models.settings import ModelConfig, create_default_settings
from src.models.translation import TranslationConfig
from src.services.settings_service import SettingsService
from src.stores.settings_store import SettingsStore
from src.utils import config


def example_settings():
    settings = create_default_settings()
    settings.providers.providers[0].models = [
        ModelConfig("m", "Example", "echo", "mock-secret")
    ]
    settings.term_extraction.custom_api_key = "mock-term"
    return settings


class TransactionTests(unittest.TestCase):
    def test_failures_cannot_publish_partial_changes(self):
        for edit in ("model", "section", "select", "reset"):
            with self.subTest(edit=edit):
                service = SettingsService(example_settings())
                store = SettingsStore(service)
                original = deepcopy(store.get_settings())
                events = []
                store.providers_changed.connect(events.append)
                store.translation_settings_changed.connect(events.append)
                store.selected_model_changed.connect(events.append)
                with patch(
                    "src.services.settings_service.save_settings", side_effect=OSError
                ):
                    with self.assertRaises(OSError):
                        if edit == "model":
                            store.remove_model("openai", "m")
                        elif edit == "section":
                            store.update_translation_settings(qps=9)
                        elif edit == "select":
                            store.select_model("m")
                        else:
                            service.reset_to_default()
                self.assertEqual(store.get_settings(), original)
                self.assertEqual(service.get_settings(), original)
                self.assertFalse(events)

    def test_section_updates_use_the_same_validation_as_reloading(self):
        store = SettingsStore(SettingsService(example_settings(), persist=False))
        store.update_translation_settings(qps=0)
        store.update_pdf_settings(output_dual=False, output_mono=False)
        self.assertEqual(store.get_settings().translation.qps, 1)
        self.assertTrue(store.get_settings().pdf.output_dual)

    def test_model_ids_have_one_owner(self):
        store = SettingsStore(SettingsService(example_settings(), persist=False))
        self.assertFalse(
            store.add_model("deepseek", ModelConfig("m", "Other", "b", ""))
        )
        self.assertTrue(store.select_model("m"))
        self.assertTrue(store.remove_model("openai", "m"))
        self.assertEqual(store.get_settings().providers.selected_model_id, "")

    def test_events_and_reprs_hide_both_secrets(self):
        settings = example_settings()
        store = SettingsStore(SettingsService(settings, persist=False))
        snapshots, providers, terms = [], [], []
        store.settings_changed.connect(snapshots.append)
        store.providers_changed.connect(providers.append)
        store.term_extraction_settings_changed.connect(terms.append)
        store.replace_settings(settings)
        store.update_term_extraction_settings(custom_api_key="mock-term")
        request = TranslationConfig(
            "a.pdf", "en", "zh", "m", "mock-secret", term_extraction_api_key="mock-term"
        )
        for secret in ("mock-secret", "mock-term"):
            self.assertNotIn(secret, repr([settings, request, snapshots, terms]))
        self.assertFalse(providers[0][0].models[0].api_key)
        self.assertEqual(store.get_providers()[0].models[0].api_key, "mock-secret")
        self.assertEqual(
            store.get_settings().term_extraction.custom_api_key, "mock-term"
        )

    def test_environment_references_are_resolved_only_on_demand(self):
        from src.utils.config_secrets import resolve_api_key

        with patch.dict(os.environ, {"DEMO_KEY": "test-value"}, clear=True):
            self.assertEqual(resolve_api_key("env:DEMO_KEY"), "test-value")
            self.assertEqual(resolve_api_key(""), "")
            self.assertEqual(resolve_api_key("literal"), "literal")
            for value in ("env:MISSING", "env:", "env:bad name", "env:9bad"):
                with self.assertRaises(ValueError):
                    resolve_api_key(value)
            settings = example_settings()
            settings.term_extraction.custom_api_key = "env:DEMO_KEY"
            data = config.settings_to_dict(settings)
            self.assertNotIn("test-value", json.dumps(data))
            self.assertEqual(config.dict_to_settings(data), settings)


class FileIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "settings.json"
        location = patch.object(config, "get_settings_path", return_value=self.path)
        location.start()
        self.addCleanup(location.stop)

    def test_external_edits_and_deletions_are_not_overwritten(self):
        for replacement in (b'{"new":8}', b"{", None):
            with self.subTest(replacement=replacement):
                self.path.write_bytes(b'{"old":1}')
                service = SettingsService()
                original = deepcopy(service.load())
                if replacement is None:
                    self.path.unlink()
                else:
                    self.path.write_bytes(replacement)
                with self.assertRaisesRegex(OSError, "重新启动"):
                    service.update_translation_settings(qps=8)
                self.assertEqual(service.get_settings(), original)
                if replacement is None:
                    self.assertFalse(self.path.exists())
                else:
                    self.assertEqual(self.path.read_bytes(), replacement)
                self.assertFalse(list(self.path.parent.glob("*.tmp")))

    def test_only_current_instance_can_update_settings_twice(self):
        first, second = SettingsService(), SettingsService()
        first.load()
        second.load()
        first.update_translation_settings(qps=5)
        first.update_translation_settings(qps=9)
        with self.assertRaisesRegex(OSError, "重新启动"):
            second.update_translation_settings(qps=6)
        self.assertEqual(SettingsService().load().translation.qps, 9)

    def test_busy_settings_lock_protects_previous_writer(self):
        from PySide6.QtCore import QLockFile

        self.path.write_bytes(b"{}")
        service = SettingsService()
        service.load()
        lock = QLockFile(str(self.path) + ".lock")
        self.assertTrue(lock.tryLock(0))
        try:
            with self.assertRaisesRegex(OSError, "稍后重试"):
                service.update_translation_settings(qps=7)
            self.assertEqual(self.path.read_bytes(), b"{}")
        finally:
            lock.unlock()
        service.update_translation_settings(qps=7)
        self.assertEqual(SettingsService().load().translation.qps, 7)

    def test_recovered_defaults_do_not_replace_manually_restored_settings(self):
        self.path.write_bytes(b'{"apiKey":"mock-private"')
        service = SettingsService()
        service.load()
        self.assertEqual(service.recovery_backup, self.path.with_suffix(".json.bak"))
        self.path.write_bytes(b'{"translation":{"qps":7}}')
        with self.assertRaisesRegex(OSError, "重新启动"):
            service.update_translation_settings(qps=6)
        self.assertEqual(SettingsService().load().translation.qps, 7)
        self.assertEqual(
            self.path.with_suffix(".json.bak").read_bytes(), b'{"apiKey":"mock-private"'
        )

    def test_recovery_does_not_move_a_concurrent_restoration(self):
        self.path.write_bytes(b"{")
        replacement = b'{"translation":{"qps":7}}'

        def restore_then_fail(_text):
            self.path.write_bytes(replacement)
            raise ValueError

        with patch("src.utils.config.json.loads", side_effect=restore_then_fail):
            with self.assertRaisesRegex(OSError, "重新启动"):
                config.load_settings()
        self.assertEqual(self.path.read_bytes(), replacement)
        self.assertFalse(self.path.with_suffix(".json.bak").exists())

    def test_file_sync_failure_preserves_original_and_allows_retry(self):
        self.path.write_bytes(b"{}")
        service = SettingsService()
        service.load()
        with (
            patch("src.utils.config.os.fsync", side_effect=OSError),
            self.assertLogs("src.utils.config", level="ERROR"),
        ):
            with self.assertRaises(OSError):
                service.update_translation_settings(qps=9)
        self.assertEqual(self.path.read_bytes(), b"{}")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        service.update_translation_settings(qps=9)
        self.assertEqual(SettingsService().load().translation.qps, 9)

    @unittest.skipUnless(os.name == "posix", "POSIX directory synchronization")
    def test_directory_sync_failure_after_replace_does_not_undo_commit(self):
        service = SettingsService()
        service.load()
        with (
            patch("src.utils.config.os.fsync", side_effect=[None, OSError]),
            self.assertLogs("src.utils.config", level="WARNING"),
        ):
            service.update_translation_settings(qps=7)
        self.assertEqual(service.get_settings().translation.qps, 7)
        self.assertEqual(SettingsService().load().translation.qps, 7)

    def test_invalid_files_keep_previous_backups(self):
        first = self.path.with_suffix(".json.bak")
        for data in (b"{", b"\xff\xfe", b"[]"):
            self.path.write_bytes(data)
            restored = config.load_settings()
            self.assertIn("providers", restored)
            self.assertFalse(self.path.exists())
            self.assertEqual(first.read_bytes(), b"{")
            self.assertIn(
                data, [item.read_bytes() for item in self.path.parent.iterdir()]
            )

    def test_unreadable_file_does_not_fall_back_to_default_settings(self):
        self.path.write_text('{"existing": true}')
        with patch("builtins.open", side_effect=PermissionError):
            with self.assertRaises(OSError):
                config.load_settings()
        self.assertTrue(self.path.exists())

    def test_legacy_snake_fields_include_term_section(self):
        settings = config.dict_to_settings(
            {"term_extraction": {"custom_model": "local"}}
        )
        self.assertEqual(settings.term_extraction.custom_model, "local")

    def test_camel_case_is_stable_and_round_trips(self):
        settings = example_settings()
        data = config.settings_to_dict(settings)
        model = data["providers"]["providers"][0]["models"][0]
        self.assertEqual(model["apiKey"], "mock-secret")
        self.assertEqual(data["termExtraction"]["customApiKey"], "mock-term")
        self.assertEqual(config.dict_to_settings(data), settings)

    def test_permission_problem_during_backup_keeps_original(self):
        self.path.write_bytes(b"{")
        with patch.object(Path, "rename", side_effect=PermissionError):
            with self.assertRaises(OSError):
                config.load_settings()
        self.assertEqual(self.path.read_bytes(), b"{")

    @unittest.skipUnless(os.name == "posix", "POSIX file descriptors only")
    def test_permission_failure_closes_temp_descriptor(self):
        self.path.write_bytes(b"{}")
        with self.assertLogs("src.utils.config", level="ERROR"):
            with patch(
                "src.utils.config.os.fchmod", side_effect=PermissionError
            ) as chmod:
                with self.assertRaises(OSError):
                    config.save_settings({"value": 1})
                descriptor = chmod.call_args.args[0]
        with self.assertRaises(OSError):
            os.fstat(descriptor)
        self.assertEqual(self.path.read_bytes(), b"{}")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_windows_utf8_bom_preserves_settings(self):
        self.path.write_text('{"translation":{"qps":7}}', encoding="utf-8-sig")
        self.assertEqual(config.load_settings()["translation"]["qps"], 7)
        self.assertTrue(self.path.exists())
