"""File search in the Windows filesystem."""
from __future__ import annotations

import fnmatch
import os
from typing import Any, Dict, List

import utils
import navigation
import analysis


def find_files_windows(pattern: str, path: str, case_sensitive: bool = False) -> List[str]:
    """Recursive search by name with * and ? support."""
    results: List[str] = []
    if not os.path.isdir(path):
        return results
    pattern_cmp = pattern if case_sensitive else pattern.casefold()
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_symlink():
                            continue
                        name_cmp = entry.name if case_sensitive else entry.name.casefold()
                        if fnmatch.fnmatchcase(name_cmp, pattern_cmp) and entry.is_file(follow_symlinks=False):
                            results.append(entry.path)
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                    except (PermissionError, FileNotFoundError, OSError):
                        continue
        except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
            continue
    return results


def find_by_windows_extension(extensions: List[str], path: str) -> List[str]:
    """Search files by one or more extensions."""
    normalized = {ext.lower() if ext.startswith(".") else f".{ext.lower()}"
                  for ext in extensions}
    results = []
    if not os.path.isdir(path):
        return results
    for current, dirs, names in os.walk(path, followlinks=False):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(current, d))]
        for name in names:
            if os.path.splitext(name)[1].lower() in normalized:
                results.append(os.path.join(current, name))
    return results


def find_large_files_windows(min_size_mb: float, path: str) -> List[Dict[str, Any]]:
    """Return files of at least the given size in MiB."""
    threshold = max(0, min_size_mb) * 1024 * 1024
    results = []
    if not os.path.isdir(path):
        return results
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
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            size = entry.stat(follow_symlinks=False).st_size
                            if size >= threshold:
                                results.append({
                                    "path": entry.path,
                                    "size_mb": round(size / (1024 * 1024), 2),
                                    "type": os.path.splitext(entry.name)[1].lower(),
                                })
                    except (PermissionError, FileNotFoundError, OSError):
                        continue
        except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
            continue
    return sorted(results, key=lambda item: item["size_mb"], reverse=True)


def find_windows_system_files(path: str) -> List[str]:
    """Find executable and system files by extension."""
    system_ext = {".exe", ".dll", ".sys", ".drv", ".ocx"}
    results = []
    if not os.path.isdir(path):
        return results
    for current, dirs, names in os.walk(path, followlinks=False):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(current, d))]
        for name in names:
            if os.path.splitext(name)[1].lower() in system_ext:
                results.append(os.path.join(current, name))
    return results


def format_windows_search_results(results: List, search_type: str) -> None:
    """Print search results."""
    print(f"\n=== RESULTS: {search_type} ===")
    if not results:
        print("Nothing found.")
        return
    for item in results:
        if isinstance(item, dict):
            print(f"{utils.format_size(int(item['size_mb'] * 1024 * 1024)):>12}  "
                  f"{item['type'] or '[no extension]'}  {item['path']}")
        else:
            print(item)


def search_menu_handler(current_path: str) -> bool:
    """Interactive search menu. Returns False to exit to main menu."""
    while True:
        print("\n=== SEARCH ===")
        print("1. By name/pattern")
        print("2. By extensions")
        print("3. Large files")
        print("4. System files")
        print("5. Directory statistics")
        print("0. Back")
        choice = input("Choose action: ").strip()
        match choice:
            case "1":
                pattern = input("Pattern (e.g. *.docx): ").strip()
                results = find_files_windows(pattern, current_path)
                format_windows_search_results(results, "by name")
            case "2":
                raw = input("Extensions comma-separated (exe, .dll): ")
                extensions = [part.strip() for part in raw.split(",") if part.strip()]
                results = find_by_windows_extension(extensions, current_path)
                format_windows_search_results(results, "by extensions")
            case "3":
                try:
                    minimum = float(input("Minimum size, MB: "))
                    results = find_large_files_windows(minimum, current_path)
                    format_windows_search_results(results, "large files")
                except ValueError:
                    print("Enter a number.")
            case "4":
                format_windows_search_results(find_windows_system_files(current_path),
                                               "system files")
            case "5":
                analysis.show_windows_directory_stats(current_path)
            case "0":
                return False
            case _:
                print("Unknown command.")
        input("\nPress Enter to continue...")
