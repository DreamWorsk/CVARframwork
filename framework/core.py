from abc import ABC, abstractmethod
import numpy as np

class IVideoSource(ABC): #Интерфейс источника видеопотока.
    @abstractmethod
    def read(self) -> np.ndarray | None:
        pass
    
    @abstractmethod
    def stop(self) -> None:
        pass


class IDetector(ABC): #Интерфейс детектора объектов.
    
    @abstractmethod
    def detect(self, frame: np.ndarray) -> dict:
        pass


class IRenderer(ABC): #Интерфейс рендерера (наложение AR-информации).

    @abstractmethod
    def render(self, frame: np.ndarray, detection_result: dict) -> np.ndarray:
        pass