"""Startup logs are private, bounded and separate from networking libraries."""

import io
import logging
import os
import sys
import tempfile
import unittest
from logging.handlers import RotatingFileHandler
from pathlib import Path
from unittest.mock import patch

from src import main


class StartupLogsTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.logs = Path(home.name) / ".babeldoc-desktop" / "logs"
        location = patch.object(Path, "home", return_value=Path(home.name))
        location.start()
        self.addCleanup(location.stop)
        logger = logging.getLogger("babeldoc_desktop")
        self.addCleanup(self.close_handlers, logger)
        self.close_handlers(logger)

    @staticmethod
    def close_handlers(logger):
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()

    def test_startup_works_even_when_root_is_configured(self):
        stream = io.StringIO()
        root = logging.getLogger()
        original_level = root.level
        with patch.object(root, "handlers", [logging.StreamHandler(stream)]):
            logger = main.setup_logging()
            logger = main.setup_logging()
            logger.info("Startup marker")
            logging.getLogger("httpx").warning("Dummy request payload")
            self.assertEqual(root.level, original_level)
        data = (self.logs / "babeldoc.log").read_text(encoding="utf-8")
        self.assertEqual(data.count("Startup marker"), 1)
        self.assertNotIn("Startup marker", stream.getvalue())
        self.assertNotIn("Dummy request payload", data)
        self.assertFalse(logger.isEnabledFor(logging.DEBUG))

    def test_uncaught_exception_excludes_payload_and_paths(self):
        main.setup_logging()
        with patch.object(main.QMessageBox, "critical") as critical:
            try:
                raise RuntimeError("Bearer example-secret /private/client.pdf")
            except RuntimeError:
                main.exception_hook(*sys.exc_info())
        data = (self.logs / "babeldoc.log").read_text(encoding="utf-8")
        self.assertNotIn("example-secret", str(critical.call_args))
        self.assertIn("RuntimeError", data)
        self.assertIn("test_logging.py", data)
        self.assertNotIn("example-secret", data)
        self.assertNotIn("/private", data)

    def test_rotation_and_permissions(self):
        logger = main.setup_logging()
        handler = next(h for h in logger.handlers if isinstance(h, RotatingFileHandler))
        self.assertGreater(handler.maxBytes, 0)
        self.assertGreater(handler.backupCount, 0)
        handler.maxBytes = 150
        for i in range(25):
            logger.info("iteration %d", i)
        files = list(self.logs.glob("babeldoc.log*"))
        self.assertGreater(len(files), 1)
        self.assertLessEqual(len(files), handler.backupCount + 1)
        if os.name == "posix":
            self.assertEqual(self.logs.stat().st_mode & 0o777, 0o700)
            for path in files:
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_read_only_logging_directory_with_no_console_is_nonfatal(self):
        with (
            patch.object(Path, "mkdir", side_effect=PermissionError),
            patch.object(sys, "stdout", None),
            patch.object(sys, "stderr", None),
        ):
            logger = main.setup_logging()
            logger.warning("No console")
            self.assertTrue(logger.handlers)
