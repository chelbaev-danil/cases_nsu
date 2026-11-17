"""Главная точка входа приложения «Файловый археолог»."""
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
    """Проверяет ОС и предупреждает о неподдерживаемой платформе."""
    if not utils.is_windows_os():
        print("Внимание: проект рассчитан на Windows. Часть функций атрибутов "
              "и списка дисков недоступна на этой ОС.")
        return False
    return True


def display_windows_banner() -> None:
    """Показывает название, версию ОС и текущий диск."""
    print("=" * 58)
    print("             FILE ARCHAEOLOGIST")
    print("       Терминальный навигатор Windows FS")
    print("=" * 58)
    print(f"ОС: {platform.platform()}")
    print(f"Текущий диск: {navigation.get_current_drive()}")


def display_main_menu(current_path: str) -> None:
    """Показывает команды главного меню."""
    print("\n" + "-" * 58)
    print(f"Текущий путь: {current_path}")
    print("Доступные диски:", ", ".join(navigation.list_available_drives()) or "не определены")
    print("1. Показать содержимое каталога")
    print("2. Анализ текущего каталога")
    print("3. Поиск файлов")
    print("4. Показать специальные папки Windows")
    print("5. Перейти в подкаталог")
    print("6. На уровень выше")
    print("7. Перейти на другой диск")
    print("0. Выход")


def handle_windows_navigation(command: str, current_path: str) -> str:
    """Обрабатывает команды перемещения."""
    if command == "5":
        target = input("Имя подкаталога: ").strip()
        ok, new_path = navigation.move_down(current_path, target)
        if not ok:
            print("Не удалось перейти: каталог не найден или недоступен.")
        return new_path
    if command == "6":
        return navigation.move_up(current_path)
    if command == "7":
        drives = navigation.list_available_drives()
        if not drives:
            print("Доступные диски не обнаружены.")
            return current_path
        print("Диски:", ", ".join(drives))
        drive = input("Введите диск (например, D:): ").strip().upper()
        if drive not in drives:
            print("Такого доступного диска нет.")
            return current_path
        return drive + "\\"
    return current_path


def handle_windows_analysis(command: str, current_path: str) -> None:
    """Вызывает анализ каталога."""
    if command == "2":
        analysis.show_windows_directory_stats(current_path)


def handle_windows_search(command: str, current_path: str) -> None:
    """Запускает интерактивное меню поиска."""
    if command == "3":
        search.search_menu_handler(current_path)


def run_windows_command(command: str, current_path: str) -> str:
    """Маршрутизирует команду к нужному модулю."""
    match command:
        case "1":
            ok, items = navigation.list_directory(current_path)
            if ok:
                navigation.format_directory_output(items)
            else:
                print("Не удалось прочитать каталог.")
        case "2" | "4":
            handle_windows_analysis(command, current_path)
            if command == "4":
                folders = navigation.get_windows_special_folders()
                print("\nСпециальные папки:")
                for name, path in folders.items():
                    print(f"  {name:<12} {path}")
        case "3":
            handle_windows_search(command, current_path)
        case "5" | "6" | "7":
            current_path = handle_windows_navigation(command, current_path)
        case "0":
            raise SystemExit
        case _:
            print("Неизвестная команда. Выберите пункт от 0 до 7.")
    return current_path


def main() -> NoReturn:
    """Основной цикл приложения."""
    check_windows_environment()
    display_windows_banner()
    drives = navigation.list_available_drives()
    current_path = os.getcwd()
    if os.name == "nt" and not os.path.exists(current_path):
        current_path = (drives[0] + "\\") if drives else "C:\\"
    while True:
        try:
            display_main_menu(current_path)
            command = input("Команда: ").strip()
            current_path = run_windows_command(command, current_path)
        except KeyboardInterrupt:
            print("\nРабота прервана пользователем.")
            raise SystemExit(0)
        except SystemExit:
            print("Завершение работы. До новых раскопок!")
            raise SystemExit(0)
        except Exception as error:
            print(f"Непредвиденная ошибка: {error}")


if __name__ == "__main__":
    main()
