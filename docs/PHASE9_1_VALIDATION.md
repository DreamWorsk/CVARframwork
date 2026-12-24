# Phase 9.1 — Release Validation

Дата: 2026-12-23  
Среда проверки: Windows 11 (10.0.26300), эта машина. Python 3.15.2 здесь установлен.  
Phase 10 не запускалась. Runtime не переписывался.

Итог: техническая сборка и большая часть локальной проверки пройдены. Окончательное закрытие Phase 9 для выпуска всё ещё ждёт чистую Windows VM и живой AR с физической меткой.

## Что изменено в 9.1

- Логи установленной/обычной frozen-сборки пишутся в `%LOCALAPPDATA%\ARStudio\logs`.
- Portable-режим включается только файлом `portable.marker`. Тогда логи пишутся в `logs/` пакета.
- Записываемый каталог рядом с EXE больше не считается portable.
- В frozen Editor добавлен `--preview-self-test`: запускает Qt Preview и сохраняет кадр.
- В portable-пакет и в обе onedir-сборки копируются notices и тексты лицензий.

## Проверки

| Проверка | Результат |
|---|---|
| Чистая Windows VM без Python / Qt / зависимостей | Не выполнена. Hyper-V и Windows Sandbox выключены, VirtualBox/VMware нет. На этой машине EXE запускались с PATH без Python. |
| Frozen Qt Preview внутри Editor EXE | Пройдена. Окно `ARStudio.exe` показало Preview: метка, меш совы, `Score 15`, «Сова проснулась», tracking active. Кадр также сохранён `--preview-self-test`. |
| Живой AR: камера + физическая метка 0 + сова | Не выполнена. Camera 0 открывается, frozen Player получает кадры и освобождает камеру. iVCam сейчас отдаёт экран ожидания/чёрный кадр, физической метки в кадре нет. |
| Логи в каталоге без права записи | Пройдена. Каталог с ACL `(RX)` не дал создать `logs/` рядом с EXE. Editor self-test завершился с кодом 0, лог появился в `%LOCALAPPDATA%\ARStudio\logs`. |
| Portable logs | Пройдена. `dist\ARStudio_Portable\logs\editor.log` содержит `portable=True`. |
| Still-frame AR в frozen Player | Пройдена. Метка 0 / entrance, меш, `detected=['entrance']`, `score=15`. |
| Тесты Phase 2–9 | 114/114 |

Скриншоты:

- `docs/phase9_1_frozen_editor_preview.png` — Preview внутри frozen Editor
- `docs/phase9_1_frozen_preview.png` — кадр `--preview-self-test`
- `docs/phase9_1_frozen_player_ar.png` — frozen Player на demo frame
- `docs/phase9_1_frozen_player_live.png` — frozen Player на camera 0 без метки
- `docs/phase9_1_live_camera_raw.png` — сырой кадр iVCam

## Лицензии: что реально лежит в дистрибутиве

Проверены файлы в `dist/ARStudio`, не только `THIRD_PARTY_LICENSES.md`.

Qt / PySide6 6.12.1, отдельные DLL в `_internal/PySide6/`:

- `Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll`, `Qt6Network.dll`, `Qt6OpenGL.dll`
- `Qt6Qml.dll`, `Qt6QmlMeta.dll`, `Qt6QmlModels.dll`, `Qt6QmlWorkerScript.dll`, `Qt6Quick.dll`
- `Qt6Pdf.dll`, `Qt6Svg.dll`, `Qt6VirtualKeyboard.dll`
- platform plugin `plugins/platforms/qwindows.dll`
- `pyside6.abi3.dll`, `shiboken6/shiboken6.abi3.dll`

Это onedir: библиотеки не вшиты в один непрозрачный EXE, их можно заменить совместимой сборкой.

В пакет скопированы:

- `THIRD_PARTY_LICENSES.md`
- `licenses/LGPL-3.0-only.txt`, `licenses/GPL-3.0-only.txt`, `licenses/Apache-2.0.txt`
- notices PySide6/Shiboken: `LicenseRef-Qt-Commercial.txt`
- OpenCV `LICENSE.txt` и `LICENSE-3RD-PARTY.txt`
- notices NumPy, PyYAML, Pillow

Ограничения, которые остаются до распространения:

- Полное corresponding source Qt/PySide6 в пакет не входит. Указаны версии и upstream-источники.
- Колёса PySide6 кладут `LicenseRef-Qt-Commercial.txt`; коммерческая лицензия Qt в этом проекте не используется, выбран LGPL-путь.
- Это инвентаризация поставки, не юридическое заключение.

## Что ещё нужно для закрытия выпуска

1. Запустить Editor и Player на чистой Windows 10/11 VM без Python, Qt SDK и зависимостей.
2. Подключить iVCam или другую камеру, показать физическую метку 0 и подтвердить меш совы в собранном Player/Editor.
3. При необходимости для магазина или внешней поставки — отдельно закрыть вопрос предоставления исходников Qt по LGPL.

Phase 9 остаётся реализованной. Финальная приёмка распространения не объявляется закрытой.
