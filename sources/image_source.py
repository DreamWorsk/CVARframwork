import cv2

from framework.core import IVideoSource


class ImageSource(IVideoSource):
    """Отдаёт один и тот же кадр. Нужен для проверки маршрута без камеры."""

    def __init__(self, path: str, width: int = 1280, height: int = 720):
        self.path = path
        self.width = width
        self.height = height
        self.frame = cv2.imread(path)
        if self.frame is None:
            raise RuntimeError(f"Не удалось прочитать изображение: {path}")
        self.frame = cv2.resize(self.frame, (self.width, self.height))

    def read(self):
        return self.frame.copy()

    def stop(self):
        return None
