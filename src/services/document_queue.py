"""Batch input validation, independent of widgets and store state."""

import re
from collections import Counter
from os import stat_result
from os.path import realpath
from pathlib import Path
from stat import S_ISREG
from threading import Event, Thread
from uuid import uuid4

from src.models.translation import UploadedFile


def _file_key(path: Path, info: stat_result) -> Path | tuple[int, int]:
    if info.st_ino:
        return info.st_dev, info.st_ino
    return Path(realpath(path))


def _read_pdf(
    path: Path, seen: set[Path | tuple[int, int]], max_size: int
) -> UploadedFile | str:
    """Return an upload or a short rejection reason for the batch summary."""
    if path.suffix.lower() != ".pdf":
        return "格式不支持"
    info = path.stat()
    key = _file_key(path, info)
    if key in seen or path.absolute() in seen:
        return "重复"
    size = info.st_size
    if not S_ISREG(info.st_mode):
        return "无法读取"
    if size > max_size:
        return "超过 500 MB"
    with path.open("rb") as stream:
        if b"%PDF-" not in stream.read(1024):
            return "无效 PDF"
    seen.add(key)
    return UploadedFile(
        id=str(uuid4()), name=path.name, path=str(path.absolute()), size=size
    )


def collect_pdfs(
    file_paths: list[str],
    existing: list[UploadedFile],
    max_size: int,
    cancelled: Event | None = None,
) -> tuple[list[UploadedFile], Counter[str], list[str]] | None:
    seen = set()
    for file in existing:
        if cancelled and cancelled.is_set():
            return None
        path = Path(file.path)
        seen.add(path.absolute())
        try:
            seen.add(_file_key(path, path.stat()))
        except OSError:
            # A disconnected source must not prevent a new local import.
            continue
    accepted = []
    reasons = Counter()
    details = []
    for file_path in file_paths:
        if cancelled and cancelled.is_set():
            return None
        path = Path(file_path)
        try:
            result = _read_pdf(path, seen, max_size)
        except (OSError, ValueError, RuntimeError):
            result = "无法读取"
        if isinstance(result, UploadedFile):
            accepted.append(result)
        else:
            reasons[result] += 1
            details.append(f"{path.name} · {result}")
    return accepted, reasons, details


class PdfCheck(Thread):
    """Read-only snapshot. Slow filesystem calls must never hold the GUI open."""

    def __init__(self, paths: list[str], existing: list[UploadedFile], limit: int):
        super().__init__(daemon=True)
        self.paths = paths.copy()
        self.existing = existing.copy()
        self.limit = limit
        self.cancelled = Event()
        self.result: tuple[list[UploadedFile], Counter[str], list[str]] | None = None

    def run(self) -> None:
        try:
            self.result = collect_pdfs(
                self.paths, self.existing, self.limit, self.cancelled
            )
        except Exception:
            # No exception message or private filename crosses into the UI.
            self.result = None


def normalize_pages(text: str) -> str | None:
    """Accept BabelDOC's open ranges, and normalize common pasted punctuation."""
    if not text.strip():
        return None
    text = text.translate(
        str.maketrans("０１２３４５６７８９，、–—－−", "0123456789,,----")
    )
    parts = []
    for part in text.split(","):
        part = re.sub(r"\s*-\s*", "-", part.strip())
        if not re.fullmatch(r"[0-9]{1,9}(-[0-9]{0,9})?|-[0-9]{1,9}", part):
            raise ValueError("页码格式有误，请输入如 1-5, 8 或 10-")
        first, _, last = part.partition("-")
        if int(first or 1) < 1 or (last and int(last) < int(first or 1)):
            raise ValueError("页码从 1 开始，结束页不能小于起始页")
        parts.append(part)
    return ",".join(parts)
