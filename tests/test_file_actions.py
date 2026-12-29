import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.utils.file_utils import open_file, open_file_location, select_files


class FileActionsTests(unittest.TestCase):
    def test_missing_result_is_not_reported_as_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "deleted.pdf")
            self.assertFalse(open_file(path))
            self.assertFalse(open_file_location(path))

    def test_rejected_launch_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.pdf"
            path.touch()
            with (
                patch("platform.system", return_value="Darwin"),
                patch("subprocess.run") as launch,
            ):
                launch.return_value.returncode = 1
                self.assertFalse(open_file_location(str(path)))

    def test_csv_choice_is_labelled_as_a_glossary(self):
        with patch(
            "PySide6.QtWidgets.QFileDialog.getOpenFileNames", return_value=([], "")
        ) as dialog:
            select_files(None, "CSV Files (*.csv)")
            self.assertIn("术语表", dialog.call_args.args[1])
