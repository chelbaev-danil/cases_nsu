"""File search utilities for the Windows file system."""
from __future__ import annotations

import fnmatch
import os
from typing import Any, Dict, List, Tuple

import utils
import navigation
import analysis


def find_files_windows(pattern: str, path: str, case_sensitive: bool = False) -> List[str]:
    """Recursively searches file names with * and ? wildcards."""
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
    """Searches for files by one or more extensions."""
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
    """Returns files that meet the minimum size in MiB."""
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
    """Finds executable and system files by extension."""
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
    """Prints search results."""
    print(f"\n=== RESULTS: {search_type} ===")
    if not results:
        print("No results found.")
        return
    for item in results:
        if isinstance(item, dict):
            print(f"{utils.format_size(int(item['size_mb'] * 1024 * 1024)):>12}  "
                  f"{item['type'] or '[no extension]'}  {item['path']}")
        else:
            print(item)


def search_menu_handler(current_path: str) -> bool:
    """Interactive search menu. Returns False to go back to the main menu."""
    while True:
        print("\n=== SEARCH ===")
        print("1. By name/pattern")
        print("2. By extension")
        print("3. Large files")
        print("4. System files")
        print("5. Directory statistics")
        print("0. Back")
        choice = input("Select an action: ").strip()
        match choice:
            case "1":
                pattern = input("Pattern (for example, *.docx): ").strip()
                results = find_files_windows(pattern, current_path)
                format_windows_search_results(results, "by name")
            case "2":
                raw = input("Comma-separated extensions (exe, .dll): ")
                extensions = [part.strip() for part in raw.split(",") if part.strip()]
                results = find_by_windows_extension(extensions, current_path)
                format_windows_search_results(results, "by extension")
            case "3":
                try:
                    minimum = float(input("Minimum size, MB: "))
                    results = find_large_files_windows(minimum, current_path)
                    format_windows_search_results(results, "large files")
                except ValueError:
                    print("Please enter a number.")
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


def recursive_content_search(root_path: str, search_pattern: str, file_extensions: List[str] = None, content_cache: Dict[str,str] = None) -> List[Tuple[str,List[int]]]:
    """Search text or regex line by line; reuse supplied cached contents."""
    import re
    cache=content_cache if content_cache is not None else {}; extensions={x.lower() if x.startswith(".") else "."+x.lower() for x in file_extensions} if file_extensions else None; results=[]
    try: regex=re.compile(search_pattern)
    except re.error: regex=re.compile(re.escape(search_pattern))
    stack=[root_path]
    while stack:
        folder=stack.pop()
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    if e.is_symlink(): continue
                    if e.is_dir(follow_symlinks=False): stack.append(e.path)
                    elif e.is_file(follow_symlinks=False) and (extensions is None or os.path.splitext(e.name)[1].lower() in extensions):
                        try:
                            text=cache.get(e.path)
                            if text is None:
                                with open(e.path,"r",encoding="utf-8",errors="replace") as f: text=f.read(); cache[e.path]=text
                            hits=[i for i,line in enumerate(text.splitlines(),1) if regex.search(line)]
                            if hits: results.append((e.path,hits))
                        except OSError: continue
        except OSError: continue
    return results

def smart_recursive_search(root_path: str, query: str, search_context: Dict[str,Any] = None, relevance_threshold: float = 0.5) -> List[Tuple[str,float]]:
    """Rank files by lightweight term-frequency relevance (not full semantic search)."""
    import re
    terms=[t.casefold() for t in re.findall(r"\w+",query)]; ranked=[]
    if not terms:return []
    cache=(search_context or {}).setdefault("cache",{})
    for e in analysis._walk_files(root_path):
        try:
            text=cache.get(e.path)
            if text is None:
                with open(e.path,"r",encoding="utf-8",errors="replace") as f:text=f.read(2_000_000)
                cache[e.path]=text
            words=re.findall(r"\w+",text.casefold()); total=len(words) or 1
            score=sum(1 for term in terms if term in words)/len(set(terms))
            if score>=relevance_threshold: ranked.append((e.path,score))
        except OSError:continue
    return sorted(ranked,key=lambda x:x[1],reverse=True)

def recursive_security_scan(root_path: str, security_rules: Dict[str,Any], scan_context: Dict[str,Any] = None) -> Dict[str,List[Dict[str,Any]]]:
    """Flag files matching configurable extension, hidden and permission rules."""
    report={"unusual_executables":[],"hidden":[],"readonly":[],"hash_matches":[]}; extset={x.lower() if x.startswith(".") else "."+x.lower() for x in security_rules.get("executable_extensions",[".exe",".bat",".cmd",".ps1",".scr"])}; hashes=set(security_rules.get("hashes",[])); context=scan_context if scan_context is not None else {}
    import hashlib
    for e in analysis._walk_files(root_path):
        item={"path":e.path,"severity":"medium"}
        ext=os.path.splitext(e.name)[1].lower()
        try:
            if ext in extset and security_rules.get("flag_executables",True): report["unusual_executables"].append(item)
            if utils.is_hidden_windows_file(e.path): report["hidden"].append(item)
            if utils.is_readonly_windows_file(e.path): report["readonly"].append(item)
            if hashes:
                h=hashlib.sha256()
                with open(e.path,"rb") as f:
                    for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
                digest=h.hexdigest(); context[e.path]=digest
                if digest in hashes: report["hash_matches"].append({**item,"hash":digest,"severity":"high"})
        except OSError:continue
    return report
