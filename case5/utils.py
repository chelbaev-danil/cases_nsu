"""Base utilities for safe Windows filesystem operations."""
from __future__ import annotations

import ctypes
import os
import platform
import stat
from pathlib import Path
from typing import List, Tuple, Union

PathString = Union[str, Path]
INVALID_NAME_CHARS = set('<>:"/\\|?*')
MAX_LEGACY_PATH = 260
FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4


def is_windows_os() -> bool:
    """Check if running on Windows."""
    return platform.system().lower() == "windows"


def _normalise_path(path: PathString) -> str:
    return os.path.abspath(os.path.expandvars(os.path.expanduser(str(path))))


def validate_windows_path(path: PathString) -> Tuple[bool, str]:
    """Validate a Windows path against basic rules."""
    raw = str(path).strip()
    if not raw:
        return False, "Path cannot be empty."
    if "/" in raw:
        return False, "Use backslash (\\) in Windows paths."
    for index, char in enumerate(raw):
        if char in '<>"|?*':
            return False, f"Invalid character in path: {char}"
        if char == ":" and not (index == 1 and raw[0].isalpha()):
            return False, "Colon is only allowed after a drive letter (e.g., C:\\)."
    normal = _normalise_path(raw)
    if len(normal) >= MAX_LEGACY_PATH and not normal.startswith("\\\\?\\"):
        return False, "Path reaches MAX_PATH limit (260 characters)."
    if not os.path.exists(normal):
        return False, "The specified path does not exist."
    return True, ""


def format_size(size_bytes: int) -> str:
    """Convert size to B, KB, MB, GB or TB (divisor 1024)."""
    size = float(max(0, size_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


def get_parent_path(path: PathString) -> str:
    """Return parent directory; drive root stays unchanged."""
    value = os.path.abspath(str(path))
    drive, tail = os.path.splitdrive(value)
    if drive and tail in ("\\", "/", ""):
        return drive + "\\"
    parent = os.path.dirname(value)
    if drive and (parent == drive or parent == drive + ":"):
        return drive + "\\"
    return parent or value


def safe_windows_listdir(path: PathString) -> List[str]:
    """Return directory contents; access errors do not crash the program."""
    try:
        return os.listdir(str(path))
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return []


def _windows_file_attributes(path: PathString) -> int:
    """Get Windows file attributes; returns 0 on other OS."""
    if not is_windows_os():
        return 0
    try:
        return int(ctypes.windll.kernel32.GetFileAttributesW(str(path)))
    except (AttributeError, OSError):
        return 0


def is_hidden_windows_file(path: PathString) -> bool:
    """Check hidden attribute; also considers dot-prefixed names."""
    if is_windows_os():
        attrs = _windows_file_attributes(path)
        if attrs != 0xFFFFFFFF:
            return bool(attrs & FILE_ATTRIBUTE_HIDDEN)
    return Path(str(path)).name.startswith(".")


def is_system_windows_file(path: PathString) -> bool:
    """Check system attribute."""
    attrs = _windows_file_attributes(path)
    return bool(attrs != 0xFFFFFFFF and attrs & FILE_ATTRIBUTE_SYSTEM)


def is_readonly_windows_file(path: PathString) -> bool:
    """Check read-only attribute."""
    try:
        return not bool(os.stat(path).st_mode & stat.S_IWRITE)
    except OSError:
        return False


def iter_directory_entries(path: PathString):
    """Iterate directory entries, skipping inaccessible records."""
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                yield entry
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return

