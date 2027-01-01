"""Model editing stays inside the dialog's draft until explicitly applied."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox

from src.models.settings import ModelConfig, create_default_settings
from src.services.settings_service import SettingsService
from src.stores.settings_store import SettingsStore
from src.ui.widgets.tabs.provider_tab import ProviderTab
from src.ui.widgets.settings_dialog import SettingsDialog


class ModelEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.settings = create_default_settings()
        self.providers = self.settings.providers.providers
        self.store = SettingsStore(SettingsService(self.settings, persist=False))

    def test_first_use_and_keyboard_selection_do_not_insert_placeholders(self):
        tab = ProviderTab(self.store)
        self.assertEqual(tab.provider_list.currentRow(), 0)
        self.assertFalse(tab.delete_button.isEnabled())
        tab.provider_list.setCurrentRow(1)
        self.assertIs(tab.current_provider, self.providers[1])
        self.assertEqual(tab.base_url_input.text(), self.providers[1].default_base_url)
        tab.save_settings()
        self.assertFalse(self.providers[1].models)
        tab.api_key_input.setText("test")
        tab.save_settings()
        tab.save_settings()
        (model,) = self.providers[1].models
        self.assertEqual(model.display_name, model.model_name)
        self.assertEqual(model.api_key, "test")
        self.assertTrue(tab.delete_button.isEnabled())

    def test_edit_selected_model_then_create_another_without_copying_key(self):
        model = ModelConfig("active", "Internal", "custom", "dummy")
        self.providers[1].models.append(model)
        self.settings.providers.selected_model_id = model.id
        tab = ProviderTab(self.store)
        self.assertEqual(tab.model_name_input.currentText(), "custom")
        tab.display_name_input.setText("New name")
        tab.save_settings()
        self.assertEqual(self.providers[1].models[0].display_name, "New name")
        tab.add_model_button.click()
        self.assertFalse(tab.api_key_input.text())
        self.assertEqual(len(self.providers[1].models), 1)
        tab.model_name_input.setCurrentText("   ")
        with self.assertRaises(ValueError):
            tab.save_settings()
        self.assertEqual(len(self.providers[1].models), 1)

    def test_declining_discard_keeps_draft_bound_to_correct_provider(self):
        tab = ProviderTab(self.store)
        tab.api_key_input.setText("draft")
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.No
        ):
            tab.provider_list.setCurrentRow(1)
        self.assertEqual(tab.provider_list.currentRow(), 0)
        self.assertEqual(tab.api_key_input.text(), "draft")
        tab.save_settings()
        self.assertEqual(self.providers[0].models[0].api_key, "draft")
        self.assertFalse(self.providers[1].models)

    def test_dialog_saves_edits_directly_and_cancel_discards_staged_changes(self):
        with patch(
            "src.ui.widgets.settings_dialog.get_settings_store", return_value=self.store
        ):
            dialog = SettingsDialog()
        tab = dialog.provider_tab
        tab.model_name_input.setCurrentText("new-model")
        tab.api_key_input.setText("test")
        self.assertTrue(dialog._on_apply())
        (committed,) = self.store.get_providers()[0].models
        self.assertEqual(committed.model_name, "new-model")
        self.assertEqual(self.store.get_selected_model(), committed)
        tab.display_name_input.setText("Not committed")
        tab.save_button.click()
        dialog.reject()
        self.assertEqual(self.store.get_selected_model(), committed)
        self.assertEqual(committed.display_name, "new-model")

    def test_unrelated_apply_does_not_choose_a_fallback_endpoint(self):
        self.providers[0].models.append(ModelConfig("one", "One", "one", ""))
        with patch(
            "src.ui.widgets.settings_dialog.get_settings_store", return_value=self.store
        ):
            dialog = SettingsDialog()
        dialog.translation_tab.qps_spin.setValue(6)
        self.assertTrue(dialog._on_apply())
        self.assertIsNone(self.store.get_selected_model())

    def test_delete_then_apply_does_not_recreate_model(self):
        self.providers[0].models.append(ModelConfig("id", "Custom", "custom", "test"))
        tab = ProviderTab(self.store)
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
        ):
            tab.delete_button.click()
        tab.save_settings()
        self.assertFalse(self.providers[0].models)
        self.assertFalse(tab.api_key_input.text())
