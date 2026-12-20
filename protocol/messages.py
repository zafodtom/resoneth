"""Small versioned Core/Agent wire contract. No transport-specific imports."""
from pathlib import Path, PurePosixPath

VERSION = 1
WINDOW = 11
REFILL_AT = 5
MAX_QUEUE = 100_000

def relative_path(value: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value) or "\\" in value:
        raise ValueError("Invalid media path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(p in ("", ".", "..") for p in value.split("/")):
        raise ValueError("Media path must be relative to library root")
    return path

def media_path(root: Path, value: str) -> Path:
    base = root.resolve(strict=True)
    file = (base / relative_path(value)).resolve(strict=True)
    if not file.is_relative_to(base) or not file.is_file():
        raise ValueError("Media path outside library or unavailable")
    return file

def window(entries, cursor):
    return entries[cursor:cursor + WINDOW]
