"""Exercise the release notice collector without reading host credentials."""

from importlib.metadata import PackagePath
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class NoticeTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.out = self.root / "notices"
        self.site = self.root / "site"
        self.site.mkdir()

    def collect(self, *packages):
        from scripts.collect_licenses import collect

        with patch("scripts.collect_licenses.distributions", return_value=packages):
            collect(self.out)
        return (self.out / "INDEX.md").read_text(encoding="utf-8")

    def package(self, name, **files):
        site = self.site

        class Installed:
            files: list[PackagePath]
            version = "1.2.0"
            metadata = {"Name": name, "Home-page": "https://token@private.local"}

            def locate_file(self, path):
                return site / path

        pkg = Installed()
        pkg.files = [PackagePath(path) for path in files]
        for rel, raw in files.items():
            dest = site / rel
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(raw)
        return pkg

    def test_preserves_duplicate_filenames_and_marks_missing_qt_texts(self):
        pkg = self.package(
            "Sample_lib",
            **{
                "a/LICENSE": b"First",
                "b/LICENSE": b"Second",
                "b/ThirdPartyNotices.txt": b"Third https://example.org/license",
            },
        )
        index = self.collect(
            pkg, self.package("PySide6"), self.package("BabelDOC_desktop")
        )
        self.assertIn("Sample_lib", index)
        self.assertIn("1.2.0", index)
        self.assertIn("PySide6", index)
        self.assertIn("**MISSING**", index)
        self.assertNotIn("BabelDOC_desktop", index)
        self.assertNotIn("private.local", index)
        self.assertNotIn(str(self.root), index)
        self.assertCountEqual(
            [p.read_bytes() for p in self.out.rglob("*.txt")],
            [b"First", b"Second", b"Third https://example.org/license"],
        )

    def test_rejects_private_files_traversal_and_binary_content(self):
        pkg = self.package(
            "bad",
            **{
                "../LICENSE": b"outside",
                "a/LICENSE.env": b"credentials",
                "direct_url.json": b"token",
                "b/NOTICE": b"\x00ABC",
                "c/COPYING": b"\xff\xfe",
                "d/LICENSE.txt": b"/Users/example/private",
                "e/NOTICE.txt": b"https://user:password@example.org",
                "f/NOTICE": b"API_KEY=example",
                "LICENSE": b" ",
            },
        )
        self.assertIn("MISSING", self.collect(pkg))
        self.assertFalse(list(self.out.rglob("*.txt")))

    def test_refuses_nonempty_output(self):
        self.out.mkdir()
        (self.out / "unrelated").touch()
        with self.assertRaises(FileExistsError):
            self.collect(self.package("sample"))
