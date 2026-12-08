"""Main entry point of the File Archaeologist application."""
from __future__ import annotations

import os
import platform
import sys
from typing import NoReturn

import utils
import navigation
import analysis
import search


def check_windows_environment() -> bool:
    """Checks the operating system and warns about unsupported platforms."""
    if not utils.is_windows_os():
        print("Warning: this project is designed for Windows. Some file attribute functions "
              "and drive listing features are unavailable on this operating system.")
        return False
    return True


def display_windows_banner() -> None:
    """Displays the operating system, version, and current drive."""
    print("=" * 58)
    print("             FILE ARCHAEOLOGIST")
    print("       Windows FS Terminal Navigator")
    print("=" * 58)
    print(f"OS: {platform.platform()}")
    print(f"Current drive: {navigation.get_current_drive()}")


def display_main_menu(current_path: str) -> None:
    """Displays the main menu commands."""
    print("\n" + "-" * 58)
    print(f"Current path: {current_path}")
    print("Available drives:", ", ".join(navigation.list_available_drives()) or "not detected")
    print("1. Show directory contents")
    print("2. Analyze current directory")
    print("3. Search for files")
    print("4. Show special Windows folders")
    print("5. Open a subdirectory")
    print("6. Go to parent directory")
    print("7. Switch drive")
    print("0. Exit")


def handle_windows_navigation(command: str, current_path: str) -> str:
    """Handles navigation commands."""
    if command == "5":
        target = input("Subdirectory name: ").strip()
        ok, new_path = navigation.move_down(current_path, target)
        if not ok:
            print("Navigation failed: directory not found or inaccessible.")
        return new_path
    if command == "6":
        return navigation.move_up(current_path)
    if command == "7":
        drives = navigation.list_available_drives()
        if not drives:
            print("No available drives were detected.")
            return current_path
        print("Drives:", ", ".join(drives))
        drive = input("Enter a drive (for example, D:): ").strip().upper()
        if drive not in drives:
            print("That drive is not available.")
            return current_path
        return drive + "\\"
    return current_path


def handle_windows_analysis(command: str, current_path: str) -> None:
    """Runs directory analysis."""
    if command == "2":
        analysis.show_windows_directory_stats(current_path)


def handle_windows_search(command: str, current_path: str) -> None:
    """Starts the interactive search menu."""
    if command == "3":
        search.search_menu_handler(current_path)


def run_windows_command(command: str, current_path: str) -> str:
    """Routes a command to the appropriate module."""
    match command:
        case "1":
            ok, items = navigation.list_directory(current_path)
            if ok:
                navigation.format_directory_output(items)
            else:
                print("Unable to read the directory.")
        case "2" | "4":
            handle_windows_analysis(command, current_path)
            if command == "4":
                folders = navigation.get_windows_special_folders()
                print("\nSpecial folders:")
                for name, path in folders.items():
                    print(f"  {name:<12} {path}")
        case "3":
            handle_windows_search(command, current_path)
        case "5" | "6" | "7":
            current_path = handle_windows_navigation(command, current_path)
        case "0":
            raise SystemExit
        case _:
            print("Unknown command. Choose an option from 0 to 7.")
    return current_path


def main() -> NoReturn:
    """Main application loop."""
    check_windows_environment()
    display_windows_banner()
    drives = navigation.list_available_drives()
    current_path = os.getcwd()
    if os.name == "nt" and not os.path.exists(current_path):
        current_path = (drives[0] + "\\") if drives else "C:\\"
    while True:
        try:
            display_main_menu(current_path)
            command = input("Command: ").strip()
            current_path = run_windows_command(command, current_path)
        except KeyboardInterrupt:
            print("\nOperation interrupted by the user.")
            raise SystemExit(0)
        except SystemExit:
            print("Exiting. Happy exploring!")
            raise SystemExit(0)
        except Exception as error:
            print(f"Unexpected error: {error}")


if __name__ == "__main__":
    main()
