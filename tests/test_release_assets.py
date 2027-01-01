"""Protect the files distributed to desktop users and offline readers."""

import hashlib
from io import BytesIO
from itertools import product
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
from textwrap import dedent
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from scripts.release_checksums import checksums

ROOT = Path(__file__).resolve().parents[1]


def release_bash() -> str | None:
    # Windows can resolve an unrelated launcher before Git for Windows.
    if sys.platform == "win32":
        git = shutil.which("git")
        if git:
            bash = Path(git).parent.parent / "bin" / "bash.exe"
            if bash.is_file():
                return str(bash)
    return shutil.which("bash")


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

    def test_windows_release_shell_prefers_git_bash_over_path_launcher(self):
        with TemporaryDirectory() as folder:
            git_root = Path(folder) / "Program Files" / "Git"
            bash = git_root / "bin" / "bash.exe"
            bash.parent.mkdir(parents=True)
            bash.touch()
            git = git_root / "cmd" / "git.exe"
            with (
                patch.object(sys, "platform", "win32"),
                patch.object(
                    shutil,
                    "which",
                    side_effect={"git": str(git), "bash": "other-shell"}.get,
                ),
            ):
                self.assertEqual(release_bash(), str(bash))

    def test_missing_or_whitespace_only_release_notes_stop_publication(self):
        bash = release_bash()
        if not bash or (
            sys.platform != "win32"
            and not (shutil.which("awk") and shutil.which("grep"))
        ):
            self.skipTest("release shell required")
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        start = workflow.index("          awk -v version=")
        end = workflow.index("          prerelease=()", start)
        script = (
            "PATH=/usr/bin:$PATH\nRUNNER_TEMP=.\nGITHUB_REF_NAME=v1.2.3\n"
            + dedent(workflow[start:end])
        )
        with TemporaryDirectory() as folder:
            root = Path(folder)
            # Match Actions' file-based Bash execution without Windows -c quoting.
            (root / "notes.sh").write_bytes(script.encode("utf-8"))
            cases = (None, "", "  \t\n", "- Fixed loading.")
            for newline, body in product(("\n", "\r\n"), cases):
                with self.subTest(body=body, newline=newline):
                    section = "" if body is None else f"## [1.2.3] - today\n{body}\n"
                    (root / "CHANGELOG.md").write_text(
                        f"## [Unreleased]\nUpcoming\n{section}## [1.2.2]\nOld\n",
                        encoding="utf-8",
                        newline=newline,
                    )
                    result = subprocess.run(
                        [bash, "--noprofile", "--norc", "-e", "notes.sh"],
                        cwd=root,
                        capture_output=True,
                        timeout=20,
                    )
                    diagnostic = result.stderr.decode("utf-8", errors="replace")
                    if body and body.strip():
                        self.assertEqual(result.returncode, 0, diagnostic)
                        self.assertEqual(
                            (root / "notes.md").read_text(encoding="utf-8").strip(),
                            body,
                        )
                    else:
                        self.assertEqual(result.returncode, 1, diagnostic)
                        self.assertIn(
                            "Missing or empty CHANGELOG.md entry for v1.2.3",
                            diagnostic,
                        )

    def test_compatibility_job_does_not_skip_runtime_tests(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("if: matrix.python != '3.10'", ci)


class ReleaseContentTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.linux = self.root / "BabelDOC-v1.2.3-linux-x64.tar.gz"
        self.arm = self.root / "BabelDOC-v1.2.3-macos-arm64.zip"
        self.intel = self.root / "BabelDOC-v1.2.3-macos-x64.zip"
        self.manual = self.root / "BabelDOC-v1.2.3-manual.zip"
        self.windows = self.root / "BabelDOC-v1.2.3-windows-x64.zip"
        self.wheel = self.root / "babeldoc_desktop-1.2.3-py3-none-any.whl"
        self.metadata = "babeldoc_desktop-1.2.3.dist-info/METADATA"
        self.headers = b"Name: babeldoc-desktop\nVersion: 1.2.3\n"
        self.plist = {
            "CFBundleExecutable": "BabelDOC",
            "CFBundleVersion": "1.2.3",
            "CFBundleShortVersionString": "1.2.3",
        }
        self.elf = b"\x7fELF\x02\x01" + bytes(10) + b"\x03\0\x3e\0" + bytes(44)
        self.pe = b"MZ" + bytes(58) + b"\x40\0\0\0PE\0\0\x64\x86" + bytes(24)
        self.write_linux(self.elf)
        self.write_mac(self.arm, 12)
        self.write_mac(self.intel, 7)
        self.write_zip(self.windows, {"BabelDOC.exe": self.pe})
        self.write_zip(self.wheel, {self.metadata: self.headers})
        self.pages = {
            "manual/index.html": b"home",
            "manual/assets/field-notes.pdf": b"%PDF-1.4",
            "manual/assets/field-terms.csv": b"a,b",
        }
        self.write_zip(self.manual, self.pages)

    def write_linux(self, content, mode=0o755):
        with tarfile.open(self.linux, "w:gz") as archive:
            info = tarfile.TarInfo("BabelDOC")
            info.mode = mode
            info.size = len(content)
            archive.addfile(info, BytesIO(content))

    def write_mac(self, path, cpu, mode=0o755):
        executable = ZipInfo("BabelDOC.app/Contents/MacOS/BabelDOC")
        executable.create_system = 3
        executable.external_attr = (0o100000 | mode) << 16
        self.write_zip(
            path,
            {
                "BabelDOC.app/Contents/Info.plist": plistlib.dumps(self.plist),
                executable: b"\xcf\xfa\xed\xfe" + bytes([cpu, 0, 0, 1]) + bytes(24),
            },
        )

    def write_zip(self, path, contents):
        with ZipFile(path, "w") as archive:
            for name, data in contents.items():
                archive.writestr(name, data)

    def rejected(self, path):
        with self.assertRaisesRegex(ValueError, path.name):
            checksums(self.root, "1.2.3")

    def test_manifest_is_complete_and_rejects_stray_or_empty_files(self):
        expected = "".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            for path in sorted(self.root.iterdir())
        )
        self.assertEqual(checksums(self.root, "1.2.3"), expected)
        with self.assertRaises(ValueError):
            checksums(self.root, "1.2.4")
        extra = self.root / "settings.json"
        extra.touch()
        self.rejected(extra)
        extra.unlink()
        self.wheel.write_bytes(b"")
        self.rejected(self.wheel)
        self.wheel.unlink()
        self.rejected(self.wheel)

    def test_renamed_ambiguous_or_mismatched_wheel(self):
        old = self.metadata.replace("1.2.3", "1.2.2")
        for entries in [
            {old: self.headers},
            {old: self.headers, self.metadata: self.headers},
            {self.metadata: self.headers.replace(b"1.2.3", b"1.2.2")},
            {self.metadata: self.headers.replace(b"babeldoc-desktop", b"another")},
            {self.metadata: self.headers + b"Version: 1.2.3\n"},
        ]:
            with self.subTest(entries=entries):
                self.write_zip(self.wheel, entries)
                self.rejected(self.wheel)

    def test_missing_or_empty_manual_entries(self):
        for name in self.pages:
            with self.subTest(name=name):
                self.write_zip(self.manual, self.pages | {name: b""})
                self.rejected(self.manual)
        self.write_zip(self.manual, {})
        self.rejected(self.manual)

    def test_stale_mac_versions_and_wrong_architecture(self):
        for key in self.plist:
            with self.subTest(key=key):
                value = self.plist[key]
                self.plist[key] = "old"
                self.write_mac(self.arm, 12)
                self.plist[key] = value
                self.rejected(self.arm)
        self.write_mac(self.arm, 7)
        self.rejected(self.arm)

    def test_mac_executable_must_keep_execute_permission(self):
        self.write_mac(self.intel, 7, 0o644)
        self.rejected(self.intel)

    def test_corrupted_manual_payload_and_truncated_gzip(self):
        self.manual.write_bytes(self.manual.read_bytes().replace(b"home", b"gone"))
        self.rejected(self.manual)
        self.write_zip(self.manual, self.pages)
        self.linux.write_bytes(self.linux.read_bytes()[:-5])
        self.rejected(self.linux)

    def test_bad_windows_executable(self):
        for data in [b"", self.elf, self.pe.replace(b"\x64\x86", b"\x64\xaa")]:
            with self.subTest(data=data):
                self.write_zip(self.windows, {"BabelDOC.exe": data})
                self.rejected(self.windows)

    def test_bad_linux_executable(self):
        for data in [b"", self.pe, self.elf.replace(b"\x3e", b"\xb7")]:
            with self.subTest(data=data):
                self.write_linux(data)
                self.rejected(self.linux)
        self.write_linux(self.elf, 0o644)
        self.rejected(self.linux)

    def test_one_byte_archives(self):
        for path in list(self.root.iterdir()):
            with self.subTest(asset=path.name):
                original = path.read_bytes()
                path.write_bytes(b"x")
                try:
                    self.rejected(path)
                finally:
                    path.write_bytes(original)
