from ultralytics import YOLO
import numpy as np
from framework.core import IDetector

RECOMMENDATIONS = {
    "PET": "♻️ Перерабатывается (бутылки, флаконы)",
    "HDPE": "♻️ Перерабатывается (канистры, флаконы)",
    "PP": "♻️ Перерабатывается (контейнеры, крышки)",
    "LDPE": "♻️ Перерабатывается (пакеты, плёнка)",
    "PVC": "❌ Трудно перерабатывается",
    "PS": "❌ Обычно не перерабатывается",
    "Other": "⚠️ Уточните тип пластика"
}

class YOLOClassifier(IDetector):
    def __init__(self, model_path: str, conf_threshold: float = 0.5):
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold
        print(f"Модель загружена: {model_path}")
        print(f"Классы: {self.model.names}")
    
    def detect(self, frame):
        results = self.model(frame, verbose=False)[0]
        probs = results.probs
        
        if probs is not None and probs.top1conf > self.conf_threshold:
            class_name = self.model.names[probs.top1]
            confidence = float(probs.top1conf)
            
            if class_name in ["PET", "HDPE", "PP", "LDPE"]:
                recyclable = True
            elif class_name in ["PVC", "PS"]:
                recyclable = False
            else:
                recyclable = None
            
            return {
                "valid": True,
                "class": class_name,
                "confidence": confidence,
                "recyclable": recyclable,
                "recommendation": RECOMMENDATIONS.get(class_name, "Рекомендация отсутствует")
            }
        
        return {"valid": False}