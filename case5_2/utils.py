"""Basic utilities for safe interaction with the Windows file system."""
from __future__ import annotations

import ctypes
import os
import platform
import stat
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union

PathString = Union[str, Path]
INVALID_NAME_CHARS = set('<>:"/\\|?*')
MAX_LEGACY_PATH = 260
FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4


def is_windows_os() -> bool:
    """Checks whether the program is running on Windows."""
    return platform.system().lower() == "windows"


def _normalise_path(path: PathString) -> str:
    return os.path.abspath(os.path.expandvars(os.path.expanduser(str(path))))


def validate_windows_path(path: PathString) -> Tuple[bool, str]:
    """Validates an existing path and basic Windows path constraints."""
    raw = str(path).strip()
    if not raw:
        return False, "The path cannot be empty."
    # The assignment prohibits '/' as a path character; the Windows API accepts it as
    # an alternative separator, but this implementation follows the assignment requirements.
    if "/" in raw:
        return False, "Use a backslash (\\) in Windows paths."
    # A colon is only allowed in the drive designator, for example C:\.
    for index, char in enumerate(raw):
        if char in '<>"|?*':
            return False, f"Invalid character in path: {char}"
        if char == ":" and not (index == 1 and raw[0].isalpha()):
            return False, "A colon is only allowed after the drive letter (for example, C:\\)."
    normal = _normalise_path(raw)
    if len(normal) >= MAX_LEGACY_PATH and not normal.startswith("\\\\?\\"):
        return False, "The path exceeds the MAX_PATH limit (260 characters)."
    if not os.path.exists(normal):
        return False, "The specified path does not exist."
    return True, ""


def format_size(size_bytes: int) -> str:
    """Converts a size to B, KB, MB, or GB (base 1024)."""
    size = float(max(0, size_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


def get_parent_path(path: PathString) -> str:
    """Returns the parent directory; the drive root remains unchanged."""
    value = os.path.abspath(str(path))
    drive, tail = os.path.splitdrive(value)
    if drive and tail in ("\\", "/", ""):
        return drive + "\\"
    parent = os.path.dirname(value)
    if drive and (parent == drive or parent == drive + ":"):
        return drive + "\\"
    return parent or value


def safe_windows_listdir(path: PathString) -> List[str]:
    """Returns directory contents; access errors do not stop the program."""
    try:
        return os.listdir(str(path))
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return []


def _windows_file_attributes(path: PathString) -> int:
    """Gets Windows file attributes; returns 0 on other operating systems."""
    if not is_windows_os():
        return 0
    try:
        return int(ctypes.windll.kernel32.GetFileAttributesW(str(path)))
    except (AttributeError, OSError):
        return 0


def is_hidden_windows_file(path: PathString) -> bool:
    """Checks the Windows hidden attribute and also considers dot-prefixed names."""
    if is_windows_os():
        attrs = _windows_file_attributes(path)
        if attrs != 0xFFFFFFFF:
            return bool(attrs & FILE_ATTRIBUTE_HIDDEN)
    return Path(str(path)).name.startswith(".")


def is_system_windows_file(path: PathString) -> bool:
    """Checks the Windows system attribute."""
    attrs = _windows_file_attributes(path)
    return bool(attrs != 0xFFFFFFFF and attrs & FILE_ATTRIBUTE_SYSTEM)


def is_readonly_windows_file(path: PathString) -> bool:
    """Checks the read-only attribute."""
    try:
        return not bool(os.stat(path).st_mode & stat.S_IWRITE)
    except OSError:
        return False


def iter_directory_entries(path: PathString):
    """Iterates over directory entries while skipping inaccessible entries."""
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                yield entry
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return


def validate_windows_path_recursive(path: PathString, depth: int = 0, max_depth: int = 64) -> Tuple[bool, List[str]]:
    """Validate path components recursively and report invalid components."""
    raw = str(path).strip()
    problems: List[str] = []
    if not raw:
        return False, ["empty path"]
    if depth >= max_depth:
        return False, ["maximum validation depth exceeded"]
    component = os.path.basename(raw.rstrip("\\/")) or raw
    if any(ch in '<>"|?*' for ch in component) or (":" in component and not (len(component)==2 and component[1]==":")):
        problems.append(component)
    parent = os.path.dirname(raw.rstrip("\\/"))
    if parent and parent != raw:
        valid_parent, parent_problems = validate_windows_path_recursive(parent, depth+1, max_depth)
        problems.extend(parent_problems)
    return not problems, problems


def collect_windows_metadata_recursive(path: PathString, max_depth: int = 10) -> Dict[str, Any]:
    """Collect directory tree, file attribute counts and extension totals."""
    root = os.path.abspath(str(path))
    def visit(folder: str, depth: int) -> Dict[str, Any]:
        node: Dict[str, Any] = {"path": folder, "depth": depth, "directories": [], "files": [], "attributes": {"hidden":0,"system":0,"readonly":0}, "extensions": {}}
        if depth >= max_depth: node["depth_limit"] = True; return node
        try:
            with os.scandir(folder) as it:
                for e in it:
                    if e.is_symlink(): continue
                    try:
                        if e.is_dir(follow_symlinks=False): node["directories"].append(visit(e.path, depth+1))
                        elif e.is_file(follow_symlinks=False):
                            ext=os.path.splitext(e.name)[1].lower() or "[no extension]"; size=e.stat(follow_symlinks=False).st_size
                            node["files"].append({"name":e.name,"size":size,"extension":ext})
                            node["extensions"].setdefault(ext,{"count":0,"size":0}); node["extensions"][ext]["count"]+=1; node["extensions"][ext]["size"]+=size
                            node["attributes"]["hidden"]+=int(is_hidden_windows_file(e.path)); node["attributes"]["system"]+=int(is_system_windows_file(e.path)); node["attributes"]["readonly"]+=int(is_readonly_windows_file(e.path))
                    except OSError: continue
        except OSError: node["error"]="directory inaccessible"
        return node
    return visit(root, 0)


def resolve_long_paths_recursive(path: PathString, prefix: str = "\\?\\", depth: int = 0, max_depth: int = 64) -> str:
    """Convert Windows long paths to extended-length syntax; preserve UNC paths."""
    value=os.path.abspath(os.path.expanduser(str(path)))
    if os.name != "nt" or len(value) < MAX_LEGACY_PATH or value.startswith(prefix): return value
    if depth >= max_depth: return value
    if value.startswith("\\\\"):
        return prefix + "UNC\\" + value.lstrip("\\")
    return prefix + value
