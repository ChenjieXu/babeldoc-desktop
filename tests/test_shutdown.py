import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.models.settings import create_default_settings
from src.services.settings_service import SettingsService
from src.stores.settings_store import SettingsStore
from src.ui.main_window import MainWindow


class _RunningStore:
    def __init__(self):
        self.is_running = True
        self.cancel_calls = 0

    def cancel_batch(self):
        self.cancel_calls += 1


class ShutdownRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        settings = SettingsStore(
            SettingsService(create_default_settings(), persist=False)
        )
        isolated = mock.patch("src.stores.settings_store._settings_store", settings)
        isolated.start()
        self.addCleanup(isolated.stop)
        self.force_exit = mock.Mock()
        self.window = MainWindow(force_exit=self.force_exit)
        self.store = _RunningStore()
        running = mock.patch.object(self.window, "translation_store", self.store)
        running.start()
        self.addCleanup(running.stop)

    def tearDown(self):
        self.window._shutdown_timer.stop()
        self.store.is_running = False
        self.window._closing_after_cancel = False
        self.window.setEnabled(True)
        self.window.close()
        self.app.processEvents()

    def test_close_forces_process_exit_when_worker_misses_deadline(self):
        event = mock.Mock()

        self.window.closeEvent(event)

        event.ignore.assert_called_once_with()
        self.assertEqual(self.store.cancel_calls, 1)
        self.assertTrue(self.window._shutdown_timer.isActive())

        self.window._force_close_after_timeout()

        self.force_exit.assert_called_once_with(0)

    def test_worker_completion_cancels_forced_exit(self):
        event = mock.Mock()
        self.window.closeEvent(event)
        self.store.is_running = False

        self.window._finish_deferred_close()
        self.app.processEvents()

        self.assertFalse(self.window._shutdown_timer.isActive())
        self.force_exit.assert_not_called()

    def test_repeated_close_requests_do_not_restart_cancellation(self):
        first_event = mock.Mock()
        second_event = mock.Mock()

        self.window.closeEvent(first_event)
        remaining = self.window._shutdown_timer.remainingTime()
        self.window.closeEvent(second_event)

        self.assertEqual(self.store.cancel_calls, 1)
        self.assertLessEqual(self.window._shutdown_timer.remainingTime(), remaining)
        second_event.ignore.assert_called_once_with()
