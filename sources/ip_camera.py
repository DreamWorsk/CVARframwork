import cv2
import urllib.request
import numpy as np
from framework.core import IVideoSource

class IPCameraSource(IVideoSource):   
    def __init__(self, url: str, use_mjpg: bool = True, width: int = 640, height: int = 480):
        self.url = url
        self.use_mjpg = use_mjpg
        self.width = width
        self.height = height
        self.cap = None
        
        if use_mjpg:
            self.cap = cv2.VideoCapture(url)
            if not self.cap.isOpened():
                raise RuntimeError(f"Не удалось открыть MJPEG-поток: {url}")
        else:
            if not url.endswith('shot.jpg'):
                self.url = url.rstrip('/') + '/shot.jpg'
            self.cap = None
    
    def read(self):
        if self.use_mjpg:
            ret, frame = self.cap.read()
            if not ret:
                return None
            if frame.shape[1] != self.width or frame.shape[0] != self.height:
                frame = cv2.resize(frame, (self.width, self.height))
            return frame
        else:
            try:
                with urllib.request.urlopen(self.url, timeout=1) as resp:
                    img_data = resp.read()
                    img_array = np.frombuffer(img_data, dtype=np.uint8)
                    frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
                    if frame is None:
                        return None
                    if frame.shape[1] != self.width or frame.shape[0] != self.height:
                        frame = cv2.resize(frame, (self.width, self.height))
                    return frame
            except Exception as e:
                print(f"Ошибка получения кадра: {e}")
                return None
    
    def stop(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None