import time
import numpy as np
from .core import IVideoSource, IDetector, IRenderer

class ARPipeline:

    
    def __init__(self, source: IVideoSource, detector: IDetector, renderer: IRenderer):
        self.source = source
        self.detector = detector
        self.renderer = renderer
        self._running = False
        self._fps = 0
        self._last_detection = None
    
    def run(self) -> None:
        self._running = True
        print("AR Framework started. Press 'q' in the window to exit.")
        
        frame_count = 0
        start_time = time.time()
        
        while self._running:
            frame = self.source.read()
            if frame is None:
                print("No video stream. Exiting...")
                break
            
            detection_result = self.detector.detect(frame)
            self._last_detection = detection_result

            frame_count += 1
            if time.time() - start_time >= 1.0:
                self._fps = frame_count
                frame_count = 0
                start_time = time.time()

            detection_result['_fps'] = self._fps
            
            output_frame = self.renderer.render(frame, detection_result)

            if hasattr(self.renderer, 'should_close') and self.renderer.should_close():
                self.stop()

            time.sleep(0.001)
        
        self.source.stop()
        if hasattr(self.renderer, 'stop'):
            self.renderer.stop()
        print("AR Framework stopped.")
    
    def stop(self) -> None:
        self._running = False
    
    def process_frame(self) -> np.ndarray:
        frame = self.source.read()
        if frame is None:
            return None
        detection_result = self.detector.detect(frame)
        detection_result['_fps'] = self._fps
        return self.renderer.render(frame, detection_result)
    
    def get_last_fps(self) -> int:
        return self._fps
    
    def get_last_detection(self) -> dict:
        return self._last_detection