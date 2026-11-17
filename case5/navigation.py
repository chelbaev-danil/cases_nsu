"""Navigation through Windows drives and directories."""
from __future__ import annotations

import os
import string
from datetime import datetime
from typing import Any, Dict, List, Tuple

import utils


def get_current_drive() -> str:
    """Return the drive of the current working directory."""
    drive, _ = os.path.splitdrive(os.getcwd())
    return drive or os.path.splitdrive(os.path.abspath(os.sep))[0] or "C:"


def list_available_drives() -> List[str]:
    """Return available Windows drive letters."""
    if os.name == "nt":
        try:
            import ctypes
            mask = ctypes.windll.kernel32.GetLogicalDrives()
            return [f"{letter}:" for i, letter in enumerate(string.ascii_uppercase)
                    if mask & (1 << i)]
        except (AttributeError, OSError):
            pass
    return [f"{letter}:" for letter in string.ascii_uppercase
            if os.path.exists(f"{letter}:\\")]


def list_directory(path: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """Return information about directory entries."""
    valid, _ = utils.validate_windows_path(path)
    if not valid:
        return False, []
    items: List[Dict[str, Any]] = []
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                try:
                    info = entry.stat(follow_symlinks=False)
                    is_dir = entry.is_dir(follow_symlinks=False)
                    modified = datetime.fromtimestamp(info.st_mtime).strftime("%Y-%m-%d %H:%M")
                    items.append({
                        "name": entry.name,
                        "type": "dir" if is_dir else "file",
                        "size": 0 if is_dir else info.st_size,
                        "modified": modified,
                        "hidden": utils.is_hidden_windows_file(entry.path),
                        "system": utils.is_system_windows_file(entry.path),
                        "readonly": utils.is_readonly_windows_file(entry.path),
                    })
                except (PermissionError, FileNotFoundError, OSError):
                    continue
        items.sort(key=lambda item: (item["type"] != "dir", item["name"].casefold()))
        return True, items
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return False, []


def format_directory_output(items: List[Dict[str, Any]]) -> None:
    """Print a table of directory contents."""
    print(f"{'TYPE':<8} {'NAME':<36} {'SIZE':>12} {'MODIFIED':<18} ATTRIBUTES")
    print("-" * 92)
    for item in items:
        kind = "<DIR>" if item["type"] == "dir" else "FILE"
        attrs = " ".join(name for flag, name in (
            (item.get("hidden"), "HIDDEN"),
            (item.get("system"), "SYSTEM"),
            (item.get("readonly"), "READONLY"),
        ) if flag) or "-"
        size = "-" if item["type"] == "dir" else utils.format_size(item["size"])
        print(f"{kind:<8} {item['name'][:36]:<36} {size:>12} "
              f"{item['modified']:<18} {attrs}")


def move_up(current_path: str) -> str:
    """Go to the parent directory, staying at the drive root."""
    parent = utils.get_parent_path(current_path)
    valid, _ = utils.validate_windows_path(parent)
    return parent if valid else current_path


def move_down(current_path: str, target_dir: str) -> Tuple[bool, str]:
    """Go into an existing subdirectory of the current directory."""
    candidate = os.path.abspath(os.path.join(current_path, target_dir))
    valid, message = utils.validate_windows_path(candidate)
    if not valid or not os.path.isdir(candidate):
        return False, current_path
    return True, candidate


def get_windows_special_folders() -> Dict[str, str]:
    """Return typical Windows user directories."""
    profile = os.environ.get("USERPROFILE", "")
    if not profile:
        return {}
    candidates = {
        "Desktop": os.path.join(profile, "Desktop"),
        "Documents": os.path.join(profile, "Documents"),
        "Downloads": os.path.join(profile, "Downloads"),
        "Pictures": os.path.join(profile, "Pictures"),
        "Music": os.path.join(profile, "Music"),
        "Videos": os.path.join(profile, "Videos"),
    }
    return {name: path for name, path in candidates.items() if os.path.isdir(path)}
