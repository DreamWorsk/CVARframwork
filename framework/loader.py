import importlib
import yaml

def load_component(component_type: str, name: str, params: dict):
    mapping = {
        'source': {
            'camera': ('sources.camera', 'CameraSource'),
            'ip_camera': ('sources.ip_camera', 'IPCameraSource'),
            'image': ('sources.image_source', 'ImageSource'),
        },
        'detector': {
            'dummy': ('detectors.dummy_detector', 'DummyDetector'),
            'yolo': ('detectors.yolo_classifier', 'YOLOClassifier'),
            'marker': ('detectors.marker_detector', 'MarkerDetector'),
        },
        'renderer': {
            'simple': ('renderers.simple_renderer', 'SimpleRenderer'),
            'opengl': ('renderers.opengl_renderer', 'OpenGLRenderer'),
            'excursion': ('renderers.excursion_renderer', 'ExcursionRenderer'),
        }
    }
    
    if name not in mapping.get(component_type, {}):
        raise ValueError(f"Неизвестный компонент: {component_type}.{name}")
    
    module_name, class_name = mapping[component_type][name]
    module = importlib.import_module(module_name)
    component_class = getattr(module, class_name)
    return component_class(**params)

def load_config(config_path: str) -> dict:
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)