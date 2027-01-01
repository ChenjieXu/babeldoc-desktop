import sys
import unittest
from pathlib import Path

from src.version import __version__


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ReleaseConfigurationTests(unittest.TestCase):
    @unittest.skipIf(sys.version_info < (3, 11), "tomllib requires Python 3.11")
    def test_release_version_is_consistent_across_metadata(self):
        import tomllib

        with (PROJECT_ROOT / "pyproject.toml").open("rb") as file_handle:
            project_version = tomllib.load(file_handle)["project"]["version"]

        self.assertEqual(project_version, __version__)
        self.assertIn(
            f"FileVersion', '{__version__}",
            (PROJECT_ROOT / "resources" / "version_info.txt").read_text(),
        )
        self.assertIn(
            f"## [{__version__}]",
            (PROJECT_ROOT / "CHANGELOG.md").read_text(),
        )

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib requires Python 3.11")
    def test_ci_matches_supported_python_versions(self):
        import tomllib

        # RapidOCR 1.4.4 rejects Python 3.13 during the installed-wheel check.
        with (PROJECT_ROOT / "pyproject.toml").open("rb") as stream:
            requirement = tomllib.load(stream)["project"]["requires-python"]
        self.assertEqual(requirement, ">=3.10,<3.13")
        ci = (PROJECT_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for version in ("3.10", "3.11", "3.12"):
            self.assertIn(f"'{version}'", ci)
        self.assertNotIn("'3.13'", ci)

    def test_artifact_builds_disable_shared_uv_cache(self):
        for name in ("ci.yml", "release.yml"):
            path = PROJECT_ROOT / ".github/workflows" / name
            steps = path.read_text(encoding="utf-8").split("\n      - ")
            setups = [step for step in steps if "uses: astral-sh/setup-uv@" in step]
            self.assertTrue(setups, name)
            for index, step in enumerate(setups):
                with self.subTest(workflow=name, setup=index):
                    self.assertIn(
                        "enable-cache: false",
                        [line.strip() for line in step.splitlines()],
                    )
                    self.assertNotIn("cache-suffix:", step)

    def test_native_build_selects_headless_opencv_without_changing_wheel_checks(self):
        release = (PROJECT_ROOT / ".github/workflows/release.yml").read_text(
            encoding="utf-8"
        )
        verify, build = release.split("\n  build:\n", 1)
        self.assertNotIn("--no-install-package", verify)
        self.assertIn("uv pip check", verify)
        sync = "uv sync --locked --extra dev --no-install-package opencv-python"
        probe = "uv run --no-sync python -I scripts/verify_native_opencv.py"
        self.assertIn(sync, build)
        self.assertIn(probe, build)
        self.assertLess(build.index(sync), build.index(probe))
        self.assertLess(
            build.index(probe), build.index("uv run --no-sync python build.py")
        )

    def test_release_workflow_builds_all_desktop_targets_and_publishes_assets(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )

        for required in (
            "macos-15",
            "macos-15-intel",
            "windows-latest",
            "ubuntu-22.04",
            "BabelDOC-python-wheel",
            "SHA256SUMS.txt",
            "gh release create",
            "github.ref_type == 'tag'",
            "tag/version mismatch",
        ):
            self.assertIn(required, workflow)

    def test_maintainer_release_steps_stay_out_of_the_readme(self):
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        release_guide = (PROJECT_ROOT / "docs" / "RELEASING.md").read_text(
            encoding="utf-8"
        )

        self.assertNotIn("发布新版本", readme)
        self.assertNotIn("git tag -a", readme)
        self.assertIn("## Publish", release_guide)
        self.assertIn("git tag -a", release_guide)

    def test_pages_build_and_deployment_are_separate(self):
        workflow = (PROJECT_ROOT / ".github/workflows/pages.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("pull_request", workflow)
        self.assertIn("github.ref == 'refs/heads/master'", workflow)
        self.assertNotIn("contents: write", workflow)
        build, deploy = workflow.split("\n  deploy:\n")
        self.assertIn("mkdocs build --strict", build)
        self.assertIn("actions/upload-pages-artifact@", build)
        self.assertIn("path: site", build)
        self.assertNotIn("pages: write", build)
        self.assertNotIn("id-token: write", build)
        self.assertIn("needs: build", deploy)
        self.assertIn("pages: write", deploy)
        self.assertIn("id-token: write", deploy)
        self.assertIn("actions/deploy-pages@", deploy)
        self.assertNotIn("actions/checkout@", deploy)

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib requires Python 3.11")
    def test_public_links_use_the_custom_domain(self):
        import tomllib

        url = "https://babeldoc.xiaolaohu.space/"
        mkdocs = (PROJECT_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
        self.assertIn(f"site_url: {url}", mkdocs.splitlines())
        self.assertIn("开源项目文档: https://docs.xiaolaohu.space/", mkdocs)
        guide = (PROJECT_ROOT / "docs/development.md").read_text(encoding="utf-8")
        self.assertIn(f"({url})", guide)
        with (PROJECT_ROOT / "pyproject.toml").open("rb") as stream:
            self.assertEqual(tomllib.load(stream)["project"]["urls"]["Documentation"], url)
        for name in ("README.md", "README.en.md"):
            with self.subTest(name=name):
                readme = (PROJECT_ROOT / name).read_text(encoding="utf-8")
                self.assertIn(f'href="{url}"', readme)
                self.assertIn(f"({url}assets/field-notes.pdf)", readme)
                self.assertIn(f"({url}assets/field-terms.csv)", readme)
                self.assertNotIn("babeldoc-desktop.readthedocs.io", readme)
        changes = (PROJECT_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"({url}getting-started/)", changes)

    def test_legacy_site_and_documentation_assets_remain_available(self):
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        readthedocs = (PROJECT_ROOT / ".readthedocs.yaml").read_text(
            encoding="utf-8"
        )
        mkdocs = (PROJECT_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
        requirements = (PROJECT_ROOT / "docs" / "requirements.txt").read_text(
            encoding="utf-8"
        )

        self.assertIn("version: 2", readthedocs)
        self.assertIn("configuration: mkdocs.yml", readthedocs)
        self.assertIn("fail_on_warning: true", readthedocs)
        self.assertIn("mkdocs-material==", requirements)
        self.assertIn("docs/assets/app-overview.png", readme)
        self.assertIn("actions/workflows/pages.yml/badge.svg", readme)
        self.assertIn("模型与设置: configuration.md", mkdocs)
        self.assertTrue((PROJECT_ROOT / "docs" / "assets" / "logo.png").is_file())
        self.assertTrue(
            (PROJECT_ROOT / "docs" / "assets" / "settings-overview.png").is_file()
        )


if __name__ == "__main__":
    unittest.main()
