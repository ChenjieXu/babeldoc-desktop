"""Export installed distribution license texts to a fresh release directory."""

import argparse
from importlib.metadata import Distribution, distributions
from pathlib import Path
import re

# Only known notice names. Never copy metadata, source trees or arbitrary files
# from a directory called "licenses".
NOTICE = re.compile(
    r"(?:dragon4_)?(?:licen[cs]es?|copying|copyright|notices?|attributions?|third[-_ ]?party[-_ ]?notices?)"
    r"(?:[._-](?:apache2?|bsd|mit|3rd-party|eigen|markdown-it|dop|geos|qhull|zstd|lesser))?"
    r"(?:\.(?:txt|md|rst))?",
    re.I | re.ASCII,
)
PRIVATE = re.compile(
    r"(?<![a-z0-9])/(?:users|home|private|var/folders|root|tmp)/|(?<![a-z0-9])[a-z]:[\\/]|file://|https?://[^/\s]+@|"
    r"Bearer\s+[a-z0-9._~-]+|(?:sk-|ghp_|github_pat_)[a-z0-9_-]{12,}|"
    r"(?:api[_-]?key|password|token|secret)\s*[:=]|-----BEGIN [\w ]*PRIVATE KEY-----",
    re.I,
)
LIMIT = 4 * 1024 * 1024


def notice_text(root: Path, path: Path) -> bytes | None:
    try:
        if not path.is_relative_to(root) or not path.is_file():
            return None
        with path.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            return None
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeError):
        return None
    if (
        not text.strip()
        or PRIVATE.search(text)
        or re.search(r"[\x00-\x08\x0e-\x1f]", text)
    ):
        return None
    return raw


def copy_texts(package: Distribution, folder: Path) -> int:
    root = Path(str(package.locate_file(""))).resolve()
    count = 0
    for item in sorted(package.files or [], key=str):
        if not NOTICE.fullmatch(item.name) or item.is_absolute() or ".." in item.parts:
            continue
        path = root.joinpath(*item.parts)
        if path.is_symlink() or path.resolve() != path:
            continue
        raw = notice_text(root, path)
        if raw is None:
            continue
        count += 1
        folder.mkdir(exist_ok=True)
        filename = item.name.removesuffix(".txt")
        (folder / f"{count:03}-{filename}.txt").write_bytes(raw)
    return count


def collect(output: Path) -> None:
    if output.is_symlink() or (
        output.exists() and (not output.is_dir() or any(output.iterdir()))
    ):
        raise FileExistsError("Use a new or empty notices directory")
    output.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Third-party notices",
        "",
        "Inventory of installed Python distributions in the build environment. "
        "It can include build tools and omit bundled native libraries, fonts, models and other assets. "
        "PyPI links identify projects for lookup only and do not establish installation provenance.",
        "",
        "MISSING means no eligible UTF-8 notice was collected. Check upstream terms separately, "
        "including Qt, PySide6, Shiboken and their bundled components. "
        "Collected files alone do not establish complete license coverage.",
        "",
        "| Distribution | Version | Project lookup | Notice texts |",
        "| --- | --- | --- | --- |",
    ]
    for package in sorted(distributions(), key=lambda p: p.metadata["Name"].lower()):
        name = package.metadata["Name"]
        version = package.version
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", name) or not re.fullmatch(
            r"[a-zA-Z0-9._+!-]+", version
        ):
            raise ValueError("Invalid package name or version in build metadata")
        slug = re.sub(r"[-_.]+", "-", name.lower())
        if slug == "babeldoc-desktop":
            continue
        folder = output / f"pkg-{slug}-{version}"
        count = copy_texts(package, folder)
        state = f"[{count}]({folder.name}/)" if count else "**MISSING**"
        lines.append(
            f"| {name} | {version} | [PyPI](https://pypi.org/project/{slug}/{version}/) | {state} |"
        )
    (output / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    collect(parser.parse_args().output)
