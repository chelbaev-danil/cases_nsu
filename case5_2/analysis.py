"""Recursive analysis of Windows files and directories."""
from __future__ import annotations

import os
from collections import defaultdict
from typing import Any, Callable, Dict, List, Set, Tuple

import utils
import navigation

SYSTEM_DIR_NAMES = {"windows", "$recycle.bin", "system volume information"}


def _walk_files(path: str):
    """Walks the directory tree without following symbolic links or junction-like points."""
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
    """Recursively counts files while skipping inaccessible entries."""
    if not os.path.isdir(path):
        return False, 0
    return True, sum(1 for _ in _walk_files(path))


def count_bytes(path: str) -> Tuple[bool, int]:
    """Calculates the total size of files; inaccessible files are skipped."""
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
    """Groups files by extension and calculates their count and total size."""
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
    """Counts hidden, system, and read-only files."""
    result = {"hidden": 0, "system": 0, "readonly": 0}
    if not os.path.isdir(path):
        return result
    for entry in _walk_files(path):
        result["hidden"] += int(utils.is_hidden_windows_file(entry.path))
        result["system"] += int(utils.is_system_windows_file(entry.path))
        result["readonly"] += int(utils.is_readonly_windows_file(entry.path))
    return result


def show_windows_directory_stats(path: str) -> bool:
    """Prints a directory summary."""
    ok_files, file_count = count_files(path)
    ok_bytes, total_bytes = count_bytes(path)
    ok_types, types = analyze_windows_file_types(path)
    if not (ok_files and ok_bytes and ok_types):
        print("Unable to analyze the directory.")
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
        print(f"  {ext:<18} {data['count']:>6} items  {utils.format_size(data['size'])}")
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


def find_duplicate_files_recursive(path: str, checksum_func: Callable = None, visited: Set[str] = None) -> Dict[str,List[str]]:
    """Group duplicate files by content hash, reading in chunks."""
    import hashlib
    visited=visited if visited is not None else set(); groups: Dict[str,List[str]]=defaultdict(list)
    def digest_file(filename):
        if checksum_func: return checksum_func(filename)
        h=hashlib.sha256()
        with open(filename,"rb") as f:
            for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
        return h.hexdigest()
    for e in _walk_files(path):
        norm=os.path.normcase(os.path.abspath(e.path))
        if norm in visited: continue
        visited.add(norm)
        try: groups[digest_file(e.path)].append(e.path)
        except (OSError,ValueError): continue
    return {h:files for h,files in groups.items() if len(files)>1}

def analyze_file_dependencies_recursive(root_path: str, target_extensions: List[str] = None, dependency_tree: Dict[str,List[str]] = None) -> Dict[str,Any]:
    """Scan source files for include/import references and report cycles."""
    import re
    extensions={x.lower() if x.startswith(".") else "."+x.lower() for x in (target_extensions or [".h",".hpp",".cpp",".c",".py"])}
    graph=dependency_tree if dependency_tree is not None else {}; files=[]
    for e in _walk_files(root_path):
        if os.path.splitext(e.name)[1].lower() in extensions: files.append(e.path)
    basename_map={os.path.basename(f).casefold():f for f in files}
    for f in files:
        graph.setdefault(f,[])
        try:
            with open(f,"r",encoding="utf-8",errors="replace") as stream:
                for line in stream:
                    match=re.search(r'(?:#\s*include|import|from)\s*[<\" ]([^>\" ]+)',line)
                    if match:
                        candidate=os.path.basename(match.group(1)).casefold()
                        if candidate in basename_map: graph[f].append(basename_map[candidate])
        except OSError: continue
    cycles=[]; visiting=set(); done=set()
    def dfs(n,path_stack):
        if n in visiting: cycles.append(path_stack[path_stack.index(n):]+[n]); return
        if n in done: return
        visiting.add(n); path_stack.append(n)
        for nxt in graph.get(n,[]): dfs(nxt,path_stack)
        path_stack.pop(); visiting.remove(n); done.add(n)
    for n in graph: dfs(n,[])
    return {"files_scanned":len(files),"dependencies":graph,"cycles":cycles}

def predict_storage_growth_recursive(path: str, days_back: int = 30, growth_data: Dict[str,List] = None) -> Dict[str,float]:
    """Estimate daily size change using file modification timestamps as a rough proxy."""
    import time
    now=time.time(); cutoff=now-max(1,days_back)*86400; data=growth_data if growth_data is not None else {}
    for e in _walk_files(path):
        try:
            st=e.stat(follow_symlinks=False); bucket=os.path.dirname(e.path); data.setdefault(bucket,[]).append((st.st_mtime,st.st_size))
        except OSError: continue
    forecast={}
    for folder,records in data.items():
        # Estimate a simple rate from sizes of files modified within the selected period.
        recent=[(t,s) for t,s in records if t>=cutoff]
        if len(recent)<2: forecast[folder]=0.0; continue
        span=max(1,(max(t for t,_ in recent)-min(t for t,_ in recent))/86400)
        forecast[folder]=round((sum(s for _,s in recent)/1024/1024)/span,4)
    return forecast
