# Architecture Audit — GD-AR-Studio

Дата: 2026-12-23  
Спецификация: `docs/AR_STUDIO.md`  
Статус: Phase 8 Game Systems implemented. YAML остаётся источником истины. AR Core без PySide6.

---

## 1. Текущая структура

```text
GD/
├── main.py                 # вход редактора → editor.main()
├── player.py               # вход проигрывателя
├── editor.py               # Tkinter UI (~800 строк)
├── requirements.txt        # opencv, numpy, pyyaml, pillow
├── settings.yaml           # язык, тема
├── config.yaml             # legacy YAML-сборка пайплайна (excursion)
├── config.plastic.yaml     # legacy YOLO-пластик
│
├── framework/              # ядро маршрута + пайплайн
│   ├── core.py             # IVideoSource, IDetector, IRenderer
│   ├── pipeline.py         # ARPipeline цикл
│   ├── loader.py           # фабрика компонентов из YAML
│   ├── route.py            # load/save YAML маршрутов
│   ├── markers.py          # генерация ArUco PNG
│   ├── package.py          # экспорт папки + play.bat
│   └── i18n.py             # ru/en + dark/light
│
├── sources/                # камеры
│   ├── camera.py           # USB / DirectShow (iVCam)
│   ├── ip_camera.py        # MJPEG
│   └── image_source.py     # статичный кадр
│
├── detectors/
│   ├── marker_detector.py  # ArUco + solvePnP (рабочий путь)
│   ├── yolo_classifier.py  # пластик, не используется редактором
│   └── dummy_detector.py   # тест
│
├── renderers/
│   ├── excursion_renderer.py  # AR-наложение; headless без окна cv2
│   ├── obj_mesh.py            # OBJ/PLY, owl/waver
│   └── opengl_renderer.py     # GLFW, сценарий пластика
│
├── runtime/                # Phase 3: tick без UI
│   ├── engine.py           # start / tick / stop
│   ├── adapters.py         # камера, детектор, рендерер
│   ├── session.py          # эксклюзивный захват
│   └── sinks.py            # OpenCV window; Qt sink позже
│
├── routes/demo_museum.yaml
├── routes/markers/
├── models/                 # hearthstone, waver, owl, exhibit
├── exports/                # пакет без редактора (play.bat → python)
├── tools/                  # Blender-скрипты генерации моделей
├── stand/                  # старый HTML-стенд, не часть рантайма
└── docs/AR_STUDIO.md
```

Тесты: `tests/test_phase2.py`, `tests/test_phase3_runtime.py`. `pyproject.toml` нет. PySide6 в `requirements.txt`.

---

## 2. Назначение модулей

| Модуль | Роль | Состояние |
|---|---|---|
| `framework.core` | Контракты пайплайна | Работает, узкий API |
| `framework.pipeline` | Цикл кадр → detect → render | Работает; `run()` блокирующий; есть `process_frame()` |
| `framework.route` | YAML маршрут, builtins, пакет как папка | Работает |
| `framework.markers` | Печать ArUco 4×4_50 | Работает |
| `framework.package` | Копия маршрута + модели + play.bat | Работает, не EXE |
| `framework.i18n` | Локаль и цвета Tk-редактора | Работает |
| `framework.loader` | Сборка из config.yaml | Частично: ссылается на несуществующий `simple_renderer` |
| `sources.camera` | DirectShow на Windows | Работает с iVCam как camera 0 |
| `sources.ip_camera` / `image_source` | Альтернативные источники | Работают |
| `detectors.marker_detector` | ArUco + pose | Работает; камера не калибрована |
| `detectors.yolo_classifier` | Классификация пластика | Legacy, живой продукт его не зовёт |
| `renderers.obj_mesh` | Загрузка сеток | Работает; owl/waver — спецслучаи |
| `renderers.excursion_renderer` | Меш на метке + HUD + **окно OpenCV** | Работает; UI внутри рендерера |
| `renderers.opengl_renderer` | GLFW-окно для пластика | Legacy |
| `editor.py` | Авторский инструмент Tkinter | Работает |
| `player.py` | CLI-рантайм | Работает |
| `tools/*` | Генерация ассетов в Blender | Офлайн, не рантайм |

---

## 3. Точки входа и связи

```text
python main.py
    └── editor.Editor (Tkinter)
            ├── load/save  → framework.route
            ├── метки      → framework.markers
            ├── импорт OBJ → framework.package.import_model
            ├── пакет      → framework.package.export_package
            └── Play       → subprocess player.py  (не in-process)

python player.py <route.yaml|dir>
    └── RuntimeEngine.start() / tick() / stop()
            └── OpenCVWindowSink (окно не в рендерере)
            └── headless ExcursionRenderer

python -c "from runtime import create_runtime"   # без PySide6
```

Редактор **не** импортирует пайплайн, камеру и детектор. Это уже почти нужное разделение Core / UI.

Проигрыватель собирает пайплайн вручную и **не** использует `loader.py`.

---

## 4. Что работает / частично / отсутствует

### Работает

- Редактор: точки, объекты, задания, ru/en, dark/light.
- YAML-маршрут, уникальность меток 0–49.
- ArUco DICT_4×4_50, pose IPPE_SQUARE.
- USB / iVCam / IP / картинка.
- Наложение cube / pyramid / hearthstone / waver / owl / custom OBJ|PLY.
- Печать меток, экспорт папки проекта.

### Частично

- «Плеер без редактора»: `play.bat` вызывает локальный `python.exe` и `player.py` репозитория.
- 3D: software fillConvexPoly, не сцена с камерой редактора.
- Scene в Tk — превью **метки**, не модели.
- `ARPipeline.process_frame` есть, UI его не использует.
- Калибровка камеры: фокус = ширина кадра, distortion = 0.
- i18n завязан на Tk-строки и `settings.yaml`.

### Отсутствует (по `docs/AR_STUDIO.md`)

- Scene Editor (transform, multi-select, undo).
- Asset Library как сущность (сейчас файл на точку).
- TrackingProvider / TrackingResult.
- Interaction Engine — Phase 5: пакет `interaction/`, YAML-правила, Runtime hook.
- Visual logic editor.
- Animation / game systems как платформа (есть только эвристика крыльев/руки).
- Новый формат `project.json` + миграция YAML.
- Preview in-process / Qt FrameSink.
- EXE / PyInstaller, `THIRD_PARTY_LICENSES.md`.
- QThread для камеры.

---

## 5. Зависимости UI ↔ движок

| Направление | Факт |
|---|---|
| Editor → Core | route, markers, package, i18n. Движок не знает про Tk. |
| Core → Editor | Нет. |
| Renderer → UI | Phase 3: `headless=True` не создаёт окно. CLI-окно — `OpenCVWindowSink`. Старый путь без headless сохранён. |
| Pipeline → UI | `ARPipeline.run()` жив. Живой CLI идёт через `RuntimeEngine.tick()`. |
| Player → Editor | Preview по-прежнему subprocess `player.py`. In-process runtime общий, Qt sink — Phase 4+. |

Целевой принцип «движок без Qt/Tk»: `runtime` не импортирует PySide6. Окно CLI вынесено в sink.

---

## 6. Проблемы

1. Монолит `editor.py` (Tk + вся авторская логика).
2. CLI-окно вынесено в `OpenCVWindowSink`; без `headless` старый renderer всё ещё может открыть cv2.
3. Два мира: excursion (продукт) и plastic/OpenGL (учебный каркас).
4. `loader` ссылается на `renderers.simple_renderer`, файла нет.
5. `requirements.txt` не фиксирует ultralytics/glfw/PyOpenGL, которые тянет legacy.
6. Экспорт не автономен без установленного Python.
7. Нет калибровки — pose плывёт на широком угле.
8. Тесты Phase 2/3 есть; нет e2e живой камеры.
9. Python на машине разработки — 3.15; спецификация просит 3.12+. Совместимость проверить до PySide6.
10. PySide6 LGPL ещё не оформлен.

---

## 7. Что сохранить без изменений (на старте)

Не трогать поведение, пока нет адаптера и теста:

- `framework/core.py`, `pipeline.process_frame`
- `sources/*` (DirectShow обязателен)
- `detectors/marker_detector.py` (сигнатуру можно обернуть, не ломать)
- `framework/route.py` + `routes/demo_museum.yaml`
- `renderers/obj_mesh.py` и модели
- `framework/markers.py`, `package.py`
- `player.py` как CLI до появления Qt-player
- `tools/*` (Blender)

Legacy YOLO/OpenGL не удалять, пока нет замены; не подключать к новому UI.

---

## 8. Рекомендуемая целевая архитектура

Не раскладывать все папки из спецификации сразу. Первый каркас:

```text
core/          ← переезд framework.core + pipeline + route (без Tk/Qt)
ar/            ← sources + marker_detector + markers, обёртка TrackingResult
rendering/     ← obj_mesh + наложение без окна
runtime/       ← цикл кадра, общий для Preview и Player
editor/        ← только PySide6
editor_tk.py   ← текущий Tk, пока нет паритета
```

Полные `interaction/`, `exporters/windows/` — с Phase 5 и 9.

Формат: YAML остаётся каноном Phase 3; `project.json` появляется как надстройка с миграцией, не вместо demo YAML.

---

## 9. План миграции Tkinter → PySide6

| Фаза | Результат, проект запускается |
|---|---|
| 1 | Этот аудит |
| 2 | `python -m editor.app` — QMainWindow, доки, тема, Home. `python main.py` всё ещё Tk |
| 3 | Home открывает YAML; Play/Preview дергает тот же runtime, что и `player.py` |
| 4 | Scene: hierarchy + inspector transform; viewport хотя бы меш над меткой |
| 5–6 | Interaction + ноды |
| 7 | Один RuntimeEngine, Tk можно снять с `main.py` |
| 8 | Score/timer/tasks |
| 9 | Portable + лицензии |

Правило: новый GUI только Qt; Tk не расширять новыми фичами, только чинить регрессии.

---

## 10. Риски регрессий

| Риск | Почему | Смягчение |
|---|---|---|
| iVCam пропадает | Забыть `CAP_DSHOW` | Не менять `CameraSource` в Phase 2 |
| Demo-маршрут не грузится | Ломка `load_route` | Фикстура + тест на `demo_museum.yaml` |
| Сова/waver ломаются | Спецветки в renderer | Не рефакторить mesh в Phase 2 |
| UI замирает | Камера в GUI-потоке | Phase 2 без живой камеры в Qt; камера — subprocess player как сейчас |
| Два GUI сразу | Параллельный Tk+Qt | Разные entry points |
| LGPL | Статическая линковка Qt | Только wheel PySide6, лицензии в Phase 9 |
| Python 3.15 vs 3.12 | PySide6 wheels | Проверить импорт до переписывания UI |

---

## 11. Файлы ближайшего этапа (Phase 2)

Изменять:

- `requirements.txt` — добавить PySide6 после проверки импорта
- новый пакет `editor/` (app, main_window, theme)
- этот документ — статус фаз

Не изменять: `player.py`, `framework/*`, `detectors/`, `sources/`, `routes/`.

`main.py` остаётся Tk. Файл `editor.py` при появлении пакета `editor/` переименовать в `editor_tk.py`, иначе коллизия имён.

---

## 12. Первый маленький рабочий этап

**Цель:** Qt-окно AR Studio, которое не ломает текущий продукт.

1. Проверить `import PySide6` на текущем Python.
2. Переименовать `editor.py` → `editor_tk.py`, поправить `main.py`.
3. Собрать `editor/app.py`: QMainWindow, sidebar Home/Projects/Scene (остальное disabled), тёмная тема из спецификации.
4. Home: открыть `routes/demo_museum.yaml`, показать точки, Preview запускает существующий `player.py` процессом.
5. Tk: `python main.py` как раньше.

Критерий: оба входа живы; demo YAML читается; плеер по-прежнему рисует объект на метке.

Камеру в Qt-поток на этом этапе **не** переносить.

---

## 13. Phase 3 — Runtime & Engine Decoupling (готово)

Не параллельный AR-движок: обёртки над существующими `CameraSource` / `MarkerDetector` / `ExcursionRenderer`.

```text
              AR Core
                 |
          RuntimeEngine
           start/tick/stop
                 |
        +--------+--------+
        |                 |
   FrameSink          Player
   (Qt later)         OpenCVWindowSink
```

Файлы:

- `runtime/engine.py` — `RuntimeEngine`, `create_runtime()`
- `runtime/adapters.py` — source / detector / renderer
- `runtime/session.py` — эксклюзивный захват камеры в процессе
- `runtime/sinks.py` — `FrameSink` + `OpenCVWindowSink`
- `player.py` — CLI через runtime, окно в sink
- `editor/player_adapter.py` — отказ, если `capture_busy()`
- `tests/test_phase3_runtime.py`

Не сделано в Phase 3 (намеренно): in-process Qt Preview, перепись рендерера.

---

## 14. Phase 4 — Scene Editor (готово)

YAML остаётся каноном. Точка маршрута = узел с AR Target и мешем. Transform — опциональное поле; identity, если нет.

Viewport: QGraphicsView, реальная ArUco-метка (`framework.markers`) и проекция OBJ/PLY (`obj_mesh`). Это 2D-представление 3D-геометрии, не GL-редактор.

Файлы:

- `editor/scene_model.py` — документ сцены, CRUD, пул меток 0–49
- `editor/scene_mesh.py` — загрузка превью-меша
- `editor/scene_viewport.py` — QGraphicsView
- `editor/scene_editor.py` — Hierarchy / Viewport / Inspector
- `editor/main_window.py` — раздел Scene, явное Save
- `framework/route.py` — transform + сохранение неизвестных полей
- `tests/test_phase4_scene.py`

Не тронуты: `player.py`, runtime, камеры, алгоритм ArUco.

Ограничения Phase 4: нет in-process Qt Preview, нет 3D-гизмо/орбиты OpenGL. Interaction — Phase 5.

---

## 15. Phase 5 — Interaction Engine (готово)

Пакет `interaction/` не зависит от PySide6. Исполнитель: EVENT → CONDITION → ACTION, белый список, без eval/exec.

YAML остаётся каноном: `interaction_version`, `variables`, `interactions` опциональны. Старые маршруты без них загружаются как раньше.

RuntimeEngine в `tick()` поднимает Detected/Lost по фронту кадра, Click по 2D hit-test метки, Timer в `update()`. Рендерер читает `_interaction` (скрытие объекта, текст, score).

Файлы:

- `interaction/schema.py`, `variables.py`, `conditions.py`, `actions.py`, `validator.py`, `serializer.py`, `engine.py`
- `runtime/engine.py` — хук событий
- `runtime/sinks.py` — mouse click
- `renderers/excursion_renderer.py` — overlay / hide
- `editor/logic_editor.py` — список правил
- `tests/test_phase5_interaction.py`

Не сделано в Phase 5 (намеренно): Visual Logic Editor, Animation System, Audio Engine, Qt Preview, Load Scene.

---

## 16. Phase 6 — Visual Logic Editor (готово)

Граф — представление тех же `Rule` из Phase 5. Компиляция `rule_to_graph` / `graph_to_rule` не исполняет логику. Player по-прежнему вызывает `InteractionEngine`.

Файлы:

- `interaction/graph.py` — граф без Qt
- `editor/logic_graph.py` — QGraphicsView, пины, рёбра
- `editor/logic_editor.py` — список правил + граф + инспектор
- `tests/test_phase6_logic_graph.py`

Layout опционален в YAML (`interactions[].layout`). Старые правила без layout получают авто-цепочку.

Не сделано в Phase 6: Blueprint-комментарии, коллапс графа, кастомные Python-ноды.

---

## 17. Phase 7 — Unified Runtime + Qt Preview

Аудит перед реализацией: `ExcursionRenderer(headless=True)` уже возвращает кадр без `imshow`. `RuntimeEngine.tick()` отдаёт этот кадр. Камера открывается в `adapt_source` / `start()`, поэтому Qt Preview создаёт runtime в рабочем потоке. Перепись рендерера не нужна: Transform применяется к вершинам один раз, затем существующий `projectPoints(rvec, tvec)`.

Порядок композиции: `p_camera = R_marker × apply_local_transform(p) + t_marker`.

Файлы: `runtime/scene_state.py`, `framework/transform.py`, `editor/qt_preview.py`, `tests/test_phase7_runtime.py`.

Не сделано: Animation System, Audio, Change Material, Load Scene, OpenGL renderer.

---

## 18. Phase 8 — Game Systems

Игровое состояние живёт в `game/`, без второго движка. YAML-блок `game` необязателен: старые маршруты без него остаются валидными.

Поток: Runtime обнаруживает метку → Interaction Engine исполняет правила → `notify_detected` собирает collectible и закрывает objective → `GameSession` проверяет победу/поражение → оверлей рисует HP, таймер, инвентарь.

Файлы: `game/state.py`, `game/serializer.py`, `editor/game_editor.py`, `tests/test_phase8_game.py`.

Не сделано: диалоги, Load Scene, Animation, Audio.

---

## 19. Phase 9 — Windows Export

Сборка: PyInstaller onedir, отдельные `build/editor.spec` и `build/player.spec`. Runtime не переписывается.

Пути: `framework/paths.py`. Логи: portable → `logs/` пакета; иначе frozen → `%LOCALAPPDATA%\ARStudio\logs`. Записываемый каталог EXE сам по себе не включает portable-режим.

Portable: `dist/ARStudio_Portable` с `Editor/`, `Player/`, `models/`, `projects/`, `portable.marker`.

Phase 9.1: локальная проверка выпуска записана в `docs/PHASE9_1_VALIDATION.md`. Чистая VM и живая физическая метка ещё не закрыты.

Не сделано: one-file как основной режим, Android/macOS/Linux, магазин шаблонов.
