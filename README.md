Платформа AR-экскурсий
Каркас, на котором разработчик подключает маршрут файлом. Кадр проходит через камеру, поиск метки точки и вывод объекта с заданием. Показательный маршрут лежит в `routes/demo_museum.yaml`, метки для печати — в `routes/markers`.

Запуск редактора из исходников:

```
python tools/make_markers.py
python main.py
```

Сборка Windows без установленного Python у конечного пользователя:

```
pip install -r requirements.txt -r requirements-build.txt
python build/build_windows.py
```

Готовые каталоги: `dist/ARStudio/ARStudio.exe`, `dist/ARStudioPlayer/ARStudioPlayer.exe`, `dist/ARStudio_Portable/`.

В редакторе маршрут сохраняется в файл и открывается кнопкой «Запустить». Проигрыватель берёт камеру компьютера. Без камеры тот же маршрут можно открыть на готовом кадре:

```
python player.py routes/demo_museum.yaml --image routes/markers/demo_frame.png
```

Выход из проигрывателя — клавиша `q`. Старый режим распознавания пластика сохранён в `config.plastic.yaml`.

Ниже — прежнее описание каркаса, на котором собрана платформа.

CV/AR Framework
Расширяемый фреймворк для решения задач компьютерного зрения (Computer Vision) и дополненной реальности (Augmented Reality) на Python. Фреймворк предоставляет модульную архитектуру, позволяющую подключать различные детекторы, источники видео и AR-рендереры без изменения ядра.

🎯 Возможности
Захват видео: локальная USB-камера и IP-камера (HTTP/MJPEG)

Классификация объектов: интеграция с YOLOv8 для распознавания 7 типов пластика

AR-наложение: 2D-текст и 3D-объекты (куб/пирамида) через PyOpenGL

Расширяемая архитектура: интерфейсы IVideoSource, IDetector, IRenderer

Конфигурация через YAML: настройка без изменения кода

Кроссплатформенность: Windows и Linux
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CV/AR Framework                                   │
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌─────────┐ │
│  │ VideoSource  │────▶│ ARPipeline   │────▶│  Detector    │────▶│Renderer │ │
│  └──────────────┘     └──────────────┘     └──────────────┘     └─────────┘ │
│        │                    │                    │                   │     │
│        ▼                    ▼                    ▼                   ▼     │
│   CameraSource        Управление           YOLOClassifier        OpenGL    │
│   IPCameraSource       циклом              DummyDetector         Renderer  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
# Клонирование репозитория
git clone https://github.com/ArseniyBaitursynov/cv-ar-framework.git
cd cv-ar-framework

# Создание и активация виртуального окружения
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Установка зависимостей
pip install -r requirements.txt

📖 Использование
Быстрый старт
python
from framework.pipeline import ARPipeline
from sources.camera import CameraSource
from detectors.yolo_classifier import YOLOClassifier
from renderers.opengl_renderer import OpenGLRenderer

# Создание компонентов
source = CameraSource(device_id=0)
detector = YOLOClassifier(model_path="models/plastic_best.pt")
renderer = OpenGLRenderer()

# Сборка и запуск пайплайна
pipeline = ARPipeline(source, detector, renderer)
pipeline.run()

Конфигурация через YAML
yaml
source:
  type: ip_camera
  params:
    url: "http://192.168.0.100:8080/video"
    width: 640
    height: 480

detector:
  type: yolo
  params:
    model_path: "models/plastic_best.pt"
    conf_threshold: 0.6

renderer:
  type: opengl
  params:
    width: 640
    height: 480
    show_fps: true
📊 Результаты тестирования
Метрика	Значение
Точность классификации пластика	84.5%
Частота кадров (FPS)	15-20
Время обработки кадра	45 мс
Размер модели YOLO	3 MB
📁 Структура проекта
text
cv-ar-framework/
├── framework/          # Ядро фреймворка
│   ├── core.py         # Абстрактные интерфейсы
│   ├── pipeline.py     # ARPipeline (главный цикл)
│   └── loader.py       # Загрузка конфигурации
├── sources/            # Источники видео
│   ├── camera.py       # USB-камера
│   └── ip_camera.py    # IP-камера
├── detectors/          # Детекторы
│   ├── yolo_classifier.py  # YOLO классификатор пластика
│   └── dummy_detector.py   # Тестовый детектор
├── renderers/          # AR-рендереры
│   └── opengl_renderer.py  # 3D-рендерер на OpenGL
├── models/             # Обученные модели
├── config.yaml         # Конфигурационный файл
├── main.py             # Точка входа
└── requirements.txt    # Зависимости
🔧 Добавление собственного детектора
python
from framework.core import IDetector

class CustomDetector(IDetector):
    def __init__(self):
        pass
    
    def detect(self, frame):
        # Ваша логика детекции
        return {"valid": True, "class": "custom"}
🧪 Тестирование
bash
# Запуск с конфигурацией по умолчанию
python main.py

# С указанием другого конфигурационного файла
python main.py --config custom_config.yaml
📚 Зависимости
text
opencv-python>=4.8.0
numpy>=1.24.0
pyyaml>=6.0
ultralytics>=8.0.0
PyOpenGL>=3.1.7
glfw>=2.7.0
🛠️ Требования
Python 3.9+

OpenGL 3.3+

Камера (USB или IP) для захвата видео