"""Print a sha256sum manifest for exactly one complete desktop release."""

import hashlib
from pathlib import Path
import sys


def checksums(folder: Path, version: str) -> str:
    expected = {
        f"BabelDOC-v{version}-{suffix}"
        for suffix in (
            "linux-x64.tar.gz",
            "macos-arm64.zip",
            "macos-x64.zip",
            "manual.zip",
            "windows-x64.zip",
        )
    }
    expected.add(f"babeldoc_desktop-{version}-py3-none-any.whl")
    actual = {path.name for path in folder.iterdir()}
    if actual != expected:
        raise ValueError(
            f"Missing: {sorted(expected - actual)}. Extra: {sorted(actual - expected)}"
        )

    lines = []
    for name in sorted(expected):
        path = folder / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Invalid or empty asset: {name}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        lines.append(f"{digest.hexdigest()}  {name}\n")
    return "".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: release_checksums.py ASSET_DIRECTORY VERSION")
    sys.stdout.write(checksums(Path(sys.argv[1]), sys.argv[2]))
