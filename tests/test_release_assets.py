"""Protect the files distributed to desktop users and offline readers."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseAssetTests(unittest.TestCase):
    def test_every_branch_build_verifies_files_before_the_tag_only_job(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        before, publish = workflow.split("\n  release:\n")
        self.assertIn("scripts/release_checksums.py", before)
        self.assertNotIn("contents: write", before)
        self.assertIn("needs: assemble", publish)
        self.assertIn("if: github.ref_type == 'tag'", publish)
        self.assertIn("sha256sum --strict --check", publish)
        self.assertNotIn("assets=(release-assets/*)", publish)

    def test_compatibility_job_does_not_skip_runtime_tests(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("if: matrix.python != '3.10'", ci)

    def test_manifest_is_complete_and_rejects_stray_or_empty_files(self):
        from scripts.release_checksums import checksums

        names = [
            "BabelDOC-v1.2.3-linux-x64.tar.gz",
            "BabelDOC-v1.2.3-macos-arm64.zip",
            "BabelDOC-v1.2.3-macos-x64.zip",
            "BabelDOC-v1.2.3-manual.zip",
            "BabelDOC-v1.2.3-windows-x64.zip",
            "babeldoc_desktop-1.2.3-py3-none-any.whl",
        ]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in reversed(names):
                (root / name).write_bytes(name.encode())
            expected = "".join(
                f"{hashlib.sha256(name.encode()).hexdigest()}  {name}\n"
                for name in names
            )
            self.assertEqual(checksums(root, "1.2.3"), expected)
            with self.assertRaises(ValueError):
                checksums(root, "1.2.4")
            extra = root / "settings.json"
            extra.touch()
            with self.assertRaisesRegex(ValueError, "settings.json"):
                checksums(root, "1.2.3")
            extra.unlink()
            wheel = root / names[-1]
            wheel.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "empty"):
                checksums(root, "1.2.3")
            wheel.unlink()
            with self.assertRaisesRegex(ValueError, "whl"):
                checksums(root, "1.2.3")
