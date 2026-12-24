# Packaging audit — Phase 9

Дата: 2026-12-23  
Среда: Windows, Python 3.15.2, opencv-python 5.1.0 (встроенный `cv2.aruco`, `DICT_4X4_50`), PySide6 6.12.1, numpy 2.5.4, PyYAML 6.0.5, Pillow 13.0.0. PyOpenGL не установлен и текущему Editor/Player не нужен. PyInstaller на момент аудита не установлен.

## Риски до сборки

1. **Пути.** `ROOT = Path(__file__).parents[1]` в `obj_mesh`, `package`, `i18n`, `project_service`, `main_window`. В frozen onedir `__file__` указывает внутрь `_internal`, cwd ярлыка часто `System32`. Нужен resolver: каталог EXE → `_MEIPASS` → исходники.
2. **Запись в каталог установки.** `settings.yaml` пишется рядом с исходниками. В Program Files это сломается. Настройки и логи — AppData или writable `logs/` portable-пакета.
3. **Экспорт проекта.** `export_package()` сохраняет только title/points и теряет `interactions`, `variables`, `game`. `play.bat` вызывает системный Python. Для standalone Player это негодно.
4. **Ресурсы.** Builtin-модели (`owl`, `hearthstone`, `waver`) ищутся от корня платформы, не от YAML. Portable обязан нести `models/`. `.blend` и `plastic_best.pt` в дистрибутив не входят.
5. **Динамические импорты.** `framework.loader` тянет YOLO/OpenGL только по имени. В Editor/Player эти модули не используются; в spec их надо исключить, иначе сборка потащит torch/GLFW.
6. **OpenCV ArUco.** В этой среде ArUco есть в `opencv-python`, contrib не требуется. После сборки всё равно проверить `cv2.aruco` внутри EXE.
7. **Qt.** Нужны platform plugin `qwindows`, imageformats, шрифты. Offscreen tofu уже чинили регистрацией Segoe UI с диска Windows — в EXE оставить тот же путь.
8. **Python 3.15.** PyInstaller ≥ 6.16 заявляет поддержку 3.15. На 3.15 возможен отдельный `python3t.dll`; если стабильный PyInstaller его не подхватит, сборка упадёт на старте EXE.
9. **Камера.** Список устройств Windows ≠ успешный `VideoCapture`. Ошибку открытия логировать отдельно. Адаптер DirectShow не менять без необходимости.
10. **Лицензии.** PySide6/Qt — LGPL. onedir оставляет DLL рядом с EXE, это нужно для замены библиотек. Одного факта «мы на PySide6» для compliance мало.
11. **Чистая машина.** На этой машине Python установлен. Проверка «без Python» — запуск EXE с очищенным PATH и без `python.exe` в командной строке; отдельная VM без интерпретатора здесь недоступна.
12. **Иконки.** Отдельных `.ico` нет. На Phase 9 будет временная общая иконка.

Инструмент сборки: PyInstaller, onedir, отдельные spec для Editor и Player. Runtime не переписывается.

## Phase 9.1 — локальная проверка выпуска

Логи frozen-сборки без `portable.marker` идут в `%LOCALAPPDATA%\ARStudio\logs`. Portable пишет в `logs/` пакета.

На этой машине пройдены frozen Preview, still-frame AR, запись логов в каталог без права записи и запуск EXE при PATH без Python. Не пройдены чистая VM и живой AR с физической меткой: iVCam не отдаёт кадр телефона. Подробности: `docs/PHASE9_1_VALIDATION.md`.
