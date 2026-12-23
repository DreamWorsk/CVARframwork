import sys

import cv2
from framework.core import IVideoSource

class CameraSource(IVideoSource):
    
    def __init__(self, device_id: int = 0, width: int = 640, height: int = 480):
        self.device_id = device_id
        self.width = width
        self.height = height
        self.cap = None
    
    def _ensure_opened(self):
        if self.cap is None:
            if sys.platform == "win32":
                self.cap = cv2.VideoCapture(self.device_id, cv2.CAP_DSHOW)
            else:
                self.cap = cv2.VideoCapture(self.device_id)
            if not self.cap.isOpened():
                raise RuntimeError(f"Не удалось открыть камеру {self.device_id}")
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
    
    def read(self):
        self._ensure_opened()
        ret, frame = self.cap.read()
        if not ret:
            return None
        if frame.shape[1] != self.width or frame.shape[0] != self.height:
            frame = cv2.resize(frame, (self.width, self.height))
        return frame
    
    def stop(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None