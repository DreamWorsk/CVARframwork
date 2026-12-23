from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = ROOT / "settings.yaml"

_state = {"language": "ru", "theme": "dark"}

STRINGS = {
    "ru": {
        "app.title": "AR Studio",
        "menu.file": "Файл",
        "menu.route": "Маршрут",
        "menu.play": "Запуск",
        "menu.view": "Вид",
        "file.new": "Новый",
        "file.open": "Открыть...",
        "file.demo": "Пример маршрута",
        "file.open_package": "Открыть папку пакета...",
        "file.save": "Сохранить",
        "file.export": "Экспорт пакета...",
        "route.add": "Добавить точку",
        "route.delete": "Удалить точку",
        "route.markers": "Метки для печати",
        "play.run": "Запустить проигрыватель",
        "view.language": "Язык",
        "view.theme": "Тема",
        "lang.ru": "Русский",
        "lang.en": "English",
        "theme.dark": "Тёмная",
        "theme.light": "Светлая",
        "toolbar.new": "Новый",
        "toolbar.open": "Открыть",
        "toolbar.save": "Сохранить",
        "toolbar.demo": "Пример",
        "toolbar.markers": "Метки",
        "toolbar.package": "Пакет",
        "toolbar.play": "▶   Запуск",
        "camera.live": "Камера 0 / iVCam",
        "camera.still": "Готовый кадр",
        "panel.hierarchy": "ИЕРАРХИЯ",
        "panel.scene": "СЦЕНА",
        "panel.inspector": "ИНСПЕКТОР",
        "hierarchy.scene": "Сцена",
        "hierarchy.points": "Коллекция  ·  Точки",
        "hierarchy.empty": "Нет точек",
        "hierarchy.add": "+  Точка",
        "hierarchy.remove": "−  Удалить",
        "inspector.point": "Точка",
        "inspector.name": "Название",
        "inspector.marker": "ID метки",
        "inspector.object": "Объект",
        "inspector.mesh": "Модель",
        "inspector.gizmo": "Цвет",
        "inspector.task": "Задание",
        "inspector.apply": "Записать",
        "inspector.import": "Импорт OBJ / PLY",
        "object.cube": "Куб",
        "object.pyramid": "Пирамида",
        "object.hearthstone": "Камень",
        "object.waver": "Фигурка с рукой",
        "object.owl": "Сова",
        "object.custom": "Свой файл",
        "viewport.perspective": "Перспектива",
        "viewport.shaded": "Заливка",
        "viewport.ar": "AR-сцена",
        "viewport.empty": "Выберите точку в иерархии",
        "viewport.marker": "Метка {id}    {object}    ArUco 4×4_50",
        "status.new": "Новый проект. Добавьте точки, сохраните файл и распечатайте метки.",
        "status.saved": "Сохранено: {path}",
        "status.markers": "Метки сохранены: {path}",
        "status.player": "Проигрыватель запущен.",
        "status.point": "Точка записана.",
        "status.model": "Модель: {path}",
        "status.package": "Пакет: {path}",
        "status.stats": "{count} точек    метка {marker}    DICT_4X4_50",
        "project.untitled": "Новый маршрут",
        "project.point": "Точка {n}",
        "dialog.route": "Маршрут",
        "dialog.all": "Все файлы",
        "dialog.model": "Модель",
        "dialog.open_fail": "Не удалось открыть",
        "dialog.save_fail": "Нельзя сохранить",
        "dialog.save_error": "Не удалось сохранить",
        "dialog.need_title": "У маршрута должно быть название.",
        "dialog.need_points": "Добавьте хотя бы одну точку.",
        "dialog.markers": "Метки",
        "dialog.need_point_first": "Сначала добавьте точки.",
        "dialog.markers_info": "Лист для печати:\n{path}\n\nОтдельные файлы лежат в папке markers.",
        "dialog.point": "Точка",
        "dialog.marker_number": "Номер метки должен быть числом.",
        "dialog.marker_range": "Номер метки должен быть от 0 до 49.",
        "dialog.marker_used": "Метка {id} уже стоит у другой точки.",
        "dialog.need_name": "У точки должно быть название.",
        "dialog.need_model": "Выберите файл модели или объект из списка.",
        "dialog.model_title": "Модель",
        "dialog.pick_point": "Сначала выберите точку.",
        "dialog.package": "Пакет",
        "dialog.package_dir": "Папка пакета для запуска без редактора",
        "dialog.package_info": "Маршрут собран в папку:\n{path}\n\nЗапуск без редактора: play.bat\nМетки: папка markers",
        "player.window": "AR-экскурсия",
        "player.unknown": "Метка есть в кадре, но её нет в этом маршруте",
        "player.aim": "Наведите камеру на метку точки маршрута",
        "player.route": "Маршрут: {title}",
        "player.source_fail": "Не удалось открыть источник изображения: {error}",
        "player.help": "Файл route.yaml или папка пакета маршрута",
        "player.desc": "Проигрыватель AR-маршрута",
    },
    "en": {
        "app.title": "AR Studio",
        "menu.file": "File",
        "menu.route": "Route",
        "menu.play": "Play",
        "menu.view": "View",
        "file.new": "New",
        "file.open": "Open...",
        "file.demo": "Open demo route",
        "file.open_package": "Open package folder...",
        "file.save": "Save",
        "file.export": "Export package...",
        "route.add": "Add point",
        "route.delete": "Delete point",
        "route.markers": "Printable markers",
        "play.run": "Launch player",
        "view.language": "Language",
        "view.theme": "Theme",
        "lang.ru": "Русский",
        "lang.en": "English",
        "theme.dark": "Dark",
        "theme.light": "Light",
        "toolbar.new": "New",
        "toolbar.open": "Open",
        "toolbar.save": "Save",
        "toolbar.demo": "Demo",
        "toolbar.markers": "Markers",
        "toolbar.package": "Package",
        "toolbar.play": "▶   Play",
        "camera.live": "Camera 0 / iVCam",
        "camera.still": "Still frame",
        "panel.hierarchy": "HIERARCHY",
        "panel.scene": "SCENE",
        "panel.inspector": "INSPECTOR",
        "hierarchy.scene": "Scene",
        "hierarchy.points": "Collection  ·  Points",
        "hierarchy.empty": "Empty collection",
        "hierarchy.add": "+  Point",
        "hierarchy.remove": "−  Delete",
        "inspector.point": "Point",
        "inspector.name": "Name",
        "inspector.marker": "Marker ID",
        "inspector.object": "Object",
        "inspector.mesh": "Mesh",
        "inspector.gizmo": "Gizmo",
        "inspector.task": "Task",
        "inspector.apply": "Apply",
        "inspector.import": "Import OBJ / PLY",
        "object.cube": "Cube",
        "object.pyramid": "Pyramid",
        "object.hearthstone": "Stone",
        "object.waver": "Waving figure",
        "object.owl": "Owl",
        "object.custom": "Custom file",
        "viewport.perspective": "Perspective",
        "viewport.shaded": "Shaded",
        "viewport.ar": "AR Scene",
        "viewport.empty": "Select a point in Hierarchy",
        "viewport.marker": "Marker {id}    {object}    ArUco 4×4_50",
        "status.new": "New project. Add points, save the file, and print the markers.",
        "status.saved": "Saved: {path}",
        "status.markers": "Markers saved: {path}",
        "status.player": "Player launched.",
        "status.point": "Point saved.",
        "status.model": "Model: {path}",
        "status.package": "Package: {path}",
        "status.stats": "{count} points    marker {marker}    DICT_4X4_50",
        "project.untitled": "New route",
        "project.point": "Point {n}",
        "dialog.route": "Route",
        "dialog.all": "All files",
        "dialog.model": "Model",
        "dialog.open_fail": "Could not open",
        "dialog.save_fail": "Cannot save",
        "dialog.save_error": "Could not save",
        "dialog.need_title": "The route needs a title.",
        "dialog.need_points": "Add at least one point.",
        "dialog.markers": "Markers",
        "dialog.need_point_first": "Add points first.",
        "dialog.markers_info": "Print sheet:\n{path}\n\nIndividual files are in the markers folder.",
        "dialog.point": "Point",
        "dialog.marker_number": "Marker ID must be a number.",
        "dialog.marker_range": "Marker ID must be between 0 and 49.",
        "dialog.marker_used": "Marker {id} is already used by another point.",
        "dialog.need_name": "The point needs a name.",
        "dialog.need_model": "Choose a model file or an object from the list.",
        "dialog.model_title": "Model",
        "dialog.pick_point": "Select a point first.",
        "dialog.package": "Package",
        "dialog.package_dir": "Folder for a player-only package",
        "dialog.package_info": "Route packaged to:\n{path}\n\nRun without the editor: play.bat\nMarkers: markers folder",
        "player.window": "AR tour",
        "player.unknown": "This marker is in view, but it is not part of this route",
        "player.aim": "Point the camera at a route marker",
        "player.route": "Route: {title}",
        "player.source_fail": "Could not open the image source: {error}",
        "player.help": "route.yaml file or package folder",
        "player.desc": "AR route player",
    },
}

THEMES = {
    "dark": {
        "bg": "#191919",
        "panel": "#303030",
        "header": "#3a3a3a",
        "field": "#1f1f1f",
        "border": "#111111",
        "line": "#4a4a4a",
        "text": "#e8e8e8",
        "muted": "#8d8d8d",
        "accent": "#e08a3c",
        "select": "#4c7ab5",
        "play": "#67a33f",
        "play_hover": "#79b84c",
        "toolbar": "#222222",
        "status": "#141414",
        "menu": "#303030",
        "dropdown": "#262626",
        "button_hover": "#3d3d3d",
        "header_text": "#bdbdbd",
        "apply": "#3f5f8a",
        "apply_hover": "#4d73a4",
        "viewport": "#121212",
        "chip": "#2a2a2a",
        "chip_line": "#444444",
        "chip_text": "#d0d0d0",
    },
    "light": {
        "bg": "#d8d8d8",
        "panel": "#f3f3f3",
        "header": "#e8e8e8",
        "field": "#ffffff",
        "border": "#bdbdbd",
        "line": "#c8c8c8",
        "text": "#1e1e1e",
        "muted": "#6a6a6a",
        "accent": "#c46a20",
        "select": "#c5d8ef",
        "play": "#4d8c2f",
        "play_hover": "#5aa338",
        "toolbar": "#ececec",
        "status": "#dcdcdc",
        "menu": "#f3f3f3",
        "dropdown": "#ffffff",
        "button_hover": "#e2e2e2",
        "header_text": "#555555",
        "apply": "#3f5f8a",
        "apply_hover": "#4d73a4",
        "viewport": "#121212",
        "chip": "#2a2a2a",
        "chip_line": "#444444",
        "chip_text": "#d0d0d0",
    },
}


def load_settings() -> dict:
    if SETTINGS_PATH.is_file():
        data = yaml.safe_load(SETTINGS_PATH.read_text(encoding="utf-8")) or {}
        if data.get("language") in STRINGS:
            _state["language"] = data["language"]
        if data.get("theme") in THEMES:
            _state["theme"] = data["theme"]
    return dict(_state)


def save_settings() -> None:
    SETTINGS_PATH.write_text(
        yaml.safe_dump(dict(_state), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def language() -> str:
    return _state["language"]


def theme_name() -> str:
    return _state["theme"]


def theme() -> dict:
    return THEMES[_state["theme"]]


def set_language(lang: str, persist: bool = True) -> None:
    if lang in STRINGS:
        _state["language"] = lang
        if persist:
            save_settings()


def set_theme(name: str) -> None:
    if name in THEMES:
        _state["theme"] = name
        save_settings()


def t(key: str, **kwargs) -> str:
    table = STRINGS.get(_state["language"]) or STRINGS["en"]
    text = table.get(key) or STRINGS["en"].get(key) or key
    return text.format(**kwargs) if kwargs else text
