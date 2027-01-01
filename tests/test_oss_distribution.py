"""Regression contracts for installs, CI and distributable application data."""

from contextlib import redirect_stdout
from fnmatch import fnmatch
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import build

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    @unittest.skipIf(sys.version_info < (3, 11), "tomllib requires Python 3.11")
    def test_wheel_includes_icons_and_styles_without_local_data(self):
        import tomllib

        with (ROOT / "pyproject.toml").open("rb") as source:
            config = tomllib.load(source)["tool"]["setuptools"]
        packages = config["packages"]["find"]["include"]
        data = config["package-data"]
        for path in (
            "resources/icons/icon.png",
            "resources/icons/chevron.svg",
            "src/ui/styles/modern.qss",
        ):
            package = ".".join(Path(path).parts[:-1])
            with self.subTest(path=path):
                self.assertTrue(any(fnmatch(package, p) for p in packages))
                self.assertTrue(any(fnmatch(Path(path).name, p) for p in data[package]))

    def test_pyinstaller_only_copies_runtime_assets_on_every_platform(self):
        for platform in ("linux", "macos", "windows"):
            with (
                self.subTest(platform=platform),
                patch.object(
                    build, "get_platform_info", return_value=(platform, "x64")
                ),
                patch.object(build, "remove_macos_collected_directory"),
                patch.object(build, "update_macos_bundle_metadata"),
                patch.object(subprocess, "run") as run,
                redirect_stdout(StringIO()),
            ):
                build.build_with_pyinstaller()
                args = run.call_args.args[0]
                sep = ";" if platform == "windows" else ":"
                files = [
                    arg.removeprefix("--add-data=").rsplit(sep, 1)[0]
                    for arg in args
                    if arg.startswith("--add-data=")
                ]
                self.assertTrue(files)
                self.assertTrue(
                    all(Path(path).suffix in {".png", ".svg", ".qss"} for path in files)
                )
                self.assertTrue(any("modern.qss" in p or "*.qss" in p for p in files))
                self.assertTrue(any("icon.png" in p or "*.png" in p for p in files))
                self.assertTrue(any("chevron.svg" in p or "*.svg" in p for p in files))
                self.assertIn(f"--distpath={ROOT / 'dist'}", args)

    def test_private_inputs_and_translations_stay_untracked_by_default(self):
        if not (ROOT / ".git").exists():
            self.skipTest("Git checkout required to inspect ignore rules")
        names = [
            "sample.pdf",
            "paper.zh.dual.pdf",
            "paper.zh.mono.pdf",
            "paper.zh.glossary.csv",
            "settings.json",
            ".env.local",
        ]
        ignored = subprocess.run(
            ["git", "check-ignore", "--no-index", "--", *names],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertCountEqual(ignored.stdout.splitlines(), names)

    def test_pull_requests_do_not_receive_release_permissions(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request:", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertIn("uv sync --locked", workflow)
        self.assertIn("unittest discover", workflow)
        self.assertIn("ruff check", workflow)
