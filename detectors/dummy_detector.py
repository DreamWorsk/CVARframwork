import random
from framework.core import IDetector

class DummyDetector(IDetector):
    """
    Тестовый детектор, который всегда возвращает случайный объект.
    Нужен для проверки работы фреймворка без реальной модели.
    """
    
    def __init__(self, fake_class: str = "plastic_bottle"):
        self.fake_class = fake_class
    
    def detect(self, frame):
        h, w = frame.shape[:2]
        # Генерируем случайный прямоугольник в центре
        fake_bbox = (w//4, h//4, w//2, h//2)
        
        return {
            "valid": True,
            "detections": [
                {
                    "class": self.fake_class,
                    "bbox": fake_bbox,
                    "confidence": round(random.uniform(0.7, 0.95), 2)
                }
            ]
        }