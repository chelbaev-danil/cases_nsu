"""Navigation across Windows drives and directories."""
from __future__ import annotations

import os
import string
from datetime import datetime
from typing import Any, Dict, Generator, List, Tuple

import utils


def get_current_drive() -> str:
    """Returns the drive of the current working directory."""
    drive, _ = os.path.splitdrive(os.getcwd())
    return drive or os.path.splitdrive(os.path.abspath(os.sep))[0] or "C:"


def list_available_drives() -> List[str]:
    """Returns the available Windows drive letters."""
    if os.name == "nt":
        try:
            import ctypes
            mask = ctypes.windll.kernel32.GetLogicalDrives()
            return [f"{letter}:" for i, letter in enumerate(string.ascii_uppercase)
                    if mask & (1 << i)]
        except (AttributeError, OSError):
            pass
    # Fallback implementation for testing on Unix-like systems.
    return [f"{letter}:" for letter in string.ascii_uppercase
            if os.path.exists(f"{letter}:\\")]


def list_directory(path: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """Returns information about directory entries."""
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
    """Prints a table of directory contents."""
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
    """Moves to the parent directory while staying at the drive root."""
    parent = utils.get_parent_path(current_path)
    valid, _ = utils.validate_windows_path(parent)
    return parent if valid else current_path


def move_down(current_path: str, target_dir: str) -> Tuple[bool, str]:
    """Moves to an existing subdirectory of the current directory."""
    candidate = os.path.abspath(os.path.join(current_path, target_dir))
    valid, message = utils.validate_windows_path(candidate)
    if not valid or not os.path.isdir(candidate):
        return False, current_path
    return True, candidate


def get_windows_special_folders() -> Dict[str, str]:
    """Returns common Windows user directories."""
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


SYSTEM_DIRS = {"windows", "$recycle.bin", "system volume information"}

def build_windows_tree_recursive(path: str, depth: int = 0, max_depth: int = 5) -> Dict[str, Any]:
    """Build a nested directory tree with a depth limit."""
    node={"name":os.path.basename(os.path.normpath(path)) or path,"type":"directory","path":path,"children":[]}
    if depth >= max_depth: node["depth_limit"] = True; return node
    try:
        with os.scandir(path) as entries:
            for e in entries:
                if e.is_symlink(): continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        if e.name.casefold() not in SYSTEM_DIRS: node["children"].append(build_windows_tree_recursive(e.path,depth+1,max_depth))
                    elif e.is_file(follow_symlinks=False): node["children"].append({"name":e.name,"type":"file","path":e.path})
                except OSError: continue
    except OSError: node["error"]="inaccessible"
    node["children"].sort(key=lambda x:(x["type"]!="directory",x["name"].casefold()))
    return node

def recursive_path_explorer(start_path: str, history: List[str] = None) -> Generator[Tuple[str,List[str]],None,None]:
    """Yield directory paths in depth-first order with accumulated visit history."""
    visited=set(history or []); stack=[start_path]
    while stack:
        current=stack.pop(); norm=os.path.normcase(os.path.abspath(current))
        if norm in visited: continue
        visited.add(norm); yield current, list(visited)
        try:
            with os.scandir(current) as entries:
                children=[e.path for e in entries if not e.is_symlink() and e.is_dir(follow_symlinks=False) and e.name.casefold() not in SYSTEM_DIRS]
            stack.extend(reversed(sorted(children,key=str.casefold)) )
        except OSError: continue

def analyze_windows_structure_recursive(path: str, pattern: str = "*", level: int = 0) -> List[Tuple[int,str,str]]:
    """Return depth, element classification and path for matching entries."""
    import fnmatch
    import utils as _utils
    result=[]
    try:
        with os.scandir(path) as entries:
            for e in entries:
                if e.is_symlink(): continue
                try:
                    kind="DIR" if e.is_dir(follow_symlinks=False) else "FILE"
                    hidden=_utils.is_hidden_windows_file(e.path); system=_utils.is_system_windows_file(e.path)
                    label=kind + ("_HIDDEN" if hidden else "") + ("_SYSTEM" if system else "")
                    if fnmatch.fnmatch(e.name.casefold(),pattern.casefold()): result.append((level,label,e.path))
                    if kind=="DIR" and e.name.casefold() not in SYSTEM_DIRS: result.extend(analyze_windows_structure_recursive(e.path,pattern,level+1))
                except OSError: continue
    except OSError: pass
    return result
