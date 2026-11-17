"""Recursive analysis of Windows files and directories."""
from __future__ import annotations

import os
from collections import defaultdict
from typing import Any, Dict, List, Tuple

import utils
import navigation

SYSTEM_DIR_NAMES = {"windows", "$recycle.bin", "system volume information"}


def _walk_files(path: str):
    """Traverse the tree without following symlinks or junctions."""
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if entry.name.casefold() not in SYSTEM_DIR_NAMES:
                                stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            yield entry
                    except (PermissionError, FileNotFoundError, OSError):
                        continue
        except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
            continue


def count_files(path: str) -> Tuple[bool, int]:
    """Count files recursively, skipping inaccessible items."""
    if not os.path.isdir(path):
        return False, 0
    return True, sum(1 for _ in _walk_files(path))


def count_bytes(path: str) -> Tuple[bool, int]:
    """Sum file sizes; inaccessible files are skipped."""
    if not os.path.isdir(path):
        return False, 0
    total = 0
    for entry in _walk_files(path):
        try:
            total += entry.stat(follow_symlinks=False).st_size
        except (PermissionError, FileNotFoundError, OSError):
            continue
    return True, total


def analyze_windows_file_types(path: str) -> Tuple[bool, Dict[str, Dict[str, Any]]]:
    """Group files by extension, counting quantity and volume."""
    if not os.path.isdir(path):
        return False, {}
    stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"count": 0, "size": 0})
    for entry in _walk_files(path):
        ext = os.path.splitext(entry.name)[1].lower() or "[no extension]"
        try:
            size = entry.stat(follow_symlinks=False).st_size
        except OSError:
            size = 0
        stats[ext]["count"] += 1
        stats[ext]["size"] += size
    return True, dict(stats)


def get_windows_file_attributes_stats(path: str) -> Dict[str, int]:
    """Count hidden, system and read-only files."""
    result = {"hidden": 0, "system": 0, "readonly": 0}
    if not os.path.isdir(path):
        return result
    for entry in _walk_files(path):
        result["hidden"] += int(utils.is_hidden_windows_file(entry.path))
        result["system"] += int(utils.is_system_windows_file(entry.path))
        result["readonly"] += int(utils.is_readonly_windows_file(entry.path))
    return result


def show_windows_directory_stats(path: str) -> bool:
    """Print a directory summary."""
    ok_files, file_count = count_files(path)
    ok_bytes, total_bytes = count_bytes(path)
    ok_types, types = analyze_windows_file_types(path)
    if not (ok_files and ok_bytes and ok_types):
        print("Could not analyze the directory.")
        return False

    dir_count = 0
    try:
        for root, dirs, _ in os.walk(path, followlinks=False):
            dirs[:] = [d for d in dirs if d.casefold() not in SYSTEM_DIR_NAMES]
            dir_count += len(dirs)
    except OSError:
        pass

    print("\n=== DIRECTORY STATISTICS ===")
    print(f"Files: {file_count}")
    print(f"Subdirectories: {dir_count}")
    print(f"Total size: {utils.format_size(total_bytes)}")
    print("\nFile types:")
    for ext, data in sorted(types.items(), key=lambda pair: pair[1]["size"], reverse=True):
        print(f"  {ext:<18} {data['count']:>6} pcs  {utils.format_size(data['size'])}")
    print("\nAttributes:", get_windows_file_attributes_stats(path))
    largest = []
    for entry in _walk_files(path):
        try:
            largest.append((entry.stat(follow_symlinks=False).st_size, entry.path))
        except OSError:
            continue
    print("\nLargest files:")
    for size, name in sorted(largest, reverse=True)[:5]:
        print(f"  {utils.format_size(size):>12}  {name}")
    return True
