"""Run with python -I after installing the built wheel in a clean locked venv."""

from importlib import metadata
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from src.utils.file_utils import get_resource_path
from src.version import __version__


def main() -> None:
    distribution = metadata.distribution("babeldoc-desktop")
    if distribution.version != __version__:
        raise SystemExit("Installed package and runtime versions differ")
    scripts = {
        item.name: item.value
        for item in distribution.entry_points
        if item.group == "console_scripts"
    }
    if scripts.get("babeldoc-desktop") != "src.main:main":
        raise SystemExit("Missing desktop entry point")

    root = Path(__file__).resolve().parents[1]
    required = {
        "src/services/translation_service.py",
        "src/ui/widgets/tabs/translation_tab.py",
        "src/version.py",
        "resources/icons/icon.png",
    }
    for pattern in ("src/ui/styles/*.qss", "resources/icons/*.svg"):
        required.update(
            path.relative_to(root).as_posix() for path in root.glob(pattern)
        )
    installed = {path.as_posix() for path in distribution.files or []}
    missing = required - installed
    if missing:
        raise SystemExit(f"Missing wheel files: {sorted(missing)}")
    for name in required:
        actual = get_resource_path(name)
        if not actual.is_file() or not actual.samefile(
            str(distribution.locate_file(name))
        ):
            raise SystemExit(f"Runtime could not locate installed file: {name}")

    with TemporaryDirectory() as tmp:
        ready = Path(tmp) / "ready"
        child = Path(tmp) / "child"
        env = dict(
            os.environ,
            HOME=tmp,
            USERPROFILE=tmp,
            APPDATA=tmp,
            QT_QPA_PLATFORM="offscreen",
            BABELDOC_SMOKE_READY_FILE=str(ready),
            BABELDOC_MULTIPROCESS_SMOKE_READY_FILE=str(child),
        )
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "src.main",
                "--smoke-test",
                "--multiprocessing-smoke-test",
            ],
            cwd=tmp,
            env=env,
            check=True,
            timeout=90,
        )
        if (
            ready.read_text().strip() != "BABELDOC_SMOKE_READY"
            or not child.read_text().isdigit()
        ):
            raise SystemExit("Application or spawned worker failed its readiness check")
    print(f"Verified installed BabelDOC Desktop {__version__}")


if __name__ == "__main__":
    main()
