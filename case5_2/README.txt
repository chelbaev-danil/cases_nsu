Файловый археолог — II этап

Запуск: python main.py

Дополнения II этапа:
utils.py: validate_windows_path_recursive, collect_windows_metadata_recursive, resolve_long_paths_recursive
navigation.py: build_windows_tree_recursive, recursive_path_explorer, analyze_windows_structure_recursive
analysis.py: find_duplicate_files_recursive, analyze_file_dependencies_recursive, predict_storage_growth_recursive
search.py: recursive_content_search, smart_recursive_search, recursive_security_scan

Функции ориентированы на Windows. Для проверки и демонстрации часть возможностей можно запускать на других ОС, однако атрибуты Windows и преобразование длинных путей требуют Windows.

Прогноз роста — приближённая оценка по времени изменения файлов и их размеру, не полноценная историческая модель: файловая система не хранит историю размеров.
Интеллектуальный поиск реализован как простое совпадение терминов, не полноценный TF-IDF, семантическая модель или морфологический поиск.
Сканер безопасности — эвристический отчет, не антивирус и не интеграция с Windows Security Center.
