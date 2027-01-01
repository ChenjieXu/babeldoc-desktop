"""Print a sha256sum manifest for exactly one complete desktop release."""

from email.parser import BytesHeaderParser
import gzip
import hashlib
from pathlib import Path
import plistlib
import stat
import sys
import tarfile
from zipfile import BadZipFile, ZipFile


def _entry(archive: ZipFile, name: str):
    matches = [info for info in archive.infolist() if info.filename == name]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name}")
    entry = matches[0]
    kind = stat.S_IFMT(entry.external_attr >> 16)
    if not entry.file_size or entry.is_dir() or kind not in (0, stat.S_IFREG):
        raise ValueError(f"Missing or invalid file: {name}")
    return entry


def _wheel(archive: ZipFile, version: str):
    metadata = f"babeldoc_desktop-{version}.dist-info/METADATA"
    if [
        name for name in archive.namelist() if name.endswith(".dist-info/METADATA")
    ] != [metadata]:
        raise ValueError(f"Expected only {metadata}")
    headers = BytesHeaderParser().parsebytes(archive.read(_entry(archive, metadata)))
    if headers.get_all("Name") != ["babeldoc-desktop"] or headers.get_all(
        "Version"
    ) != [version]:
        raise ValueError("Wheel project name or version mismatch")


def _mac(archive: ZipFile, version: str, arm: bool):
    prefix = "BabelDOC.app/Contents/"
    info = plistlib.loads(archive.read(_entry(archive, prefix + "Info.plist")))
    if (
        not isinstance(info, dict)
        or info.get("CFBundleExecutable") != "BabelDOC"
        or info.get("CFBundleShortVersionString") != version
        or info.get("CFBundleVersion") != version
    ):
        raise ValueError("Bundle executable or version mismatch")
    # Each build targets one runner architecture (thin 64-bit Mach-O).
    cpu = b"\x0c\0\0\x01" if arm else b"\x07\0\0\x01"
    entry = _entry(archive, prefix + "MacOS/BabelDOC")
    if not (entry.external_attr >> 16) & 0o111:
        raise ValueError("Missing execute permission for macOS")
    with archive.open(entry) as executable:
        if executable.read(8) != b"\xcf\xfa\xed\xfe" + cpu:
            raise ValueError("Unexpected Mach-O architecture")


def _windows(archive: ZipFile):
    with archive.open(_entry(archive, "BabelDOC.exe")) as executable:
        dos = executable.read(64)
        offset = int.from_bytes(dos[60:64], "little")
        if not dos.startswith(b"MZ") or offset < 64:
            raise ValueError("Invalid DOS header")
        executable.seek(offset)
        if executable.read(6) != b"PE\0\0\x64\x86":
            raise ValueError("Expected x64 PE executable")


def _linux(path: Path):
    # Read through the gzip trailer so truncation after the tar end marker fails.
    with (
        gzip.open(path, "rb") as stream,
        tarfile.open(fileobj=stream, mode="r|") as archive,
    ):
        found = False
        for item in archive:
            if item.name != "BabelDOC":
                continue
            if found or not item.isfile() or not item.mode & 0o111:
                raise ValueError("Expected one executable BabelDOC")
            executable = archive.extractfile(item)
            if executable is None:
                raise ValueError("Missing executable")
            header = executable.read(20)
            if not header.startswith(b"\x7fELF\x02\x01") or header[18:20] != b"\x3e\0":
                raise ValueError("Expected x64 ELF executable")
            found = True
        if not found:
            raise ValueError("Missing BabelDOC")
        while stream.read(1024 * 1024):
            pass


def _validate(path: Path, version: str):
    if path.name.endswith(".tar.gz"):
        _linux(path)
        return
    with ZipFile(path) as archive:
        if path.suffix == ".whl":
            _wheel(archive, version)
        elif path.name.endswith("-manual.zip"):
            for page in (
                "index.html",
                "assets/field-notes.pdf",
                "assets/field-terms.csv",
            ):
                _entry(archive, "manual/" + page)
        elif path.name.endswith("-windows-x64.zip"):
            _windows(archive)
        else:
            _mac(archive, version, path.name.endswith("-arm64.zip"))
        corrupt = archive.testzip()
        if corrupt is not None:
            raise ValueError(f"Bad ZIP checksum: {corrupt}")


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
        try:
            _validate(path, version)
        except (BadZipFile, tarfile.TarError, EOFError, OSError, ValueError) as exc:
            raise ValueError(f"Invalid asset {name}: {exc}") from exc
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
