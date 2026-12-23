import cv2
import numpy as np

from framework.core import IDetector
from framework.route import load_route, points_by_marker


class MarkerDetector(IDetector):
    """Находит метки точек маршрута и оценивает их положение в кадре."""

    def __init__(self, route_path: str, marker_length: float = 0.08, dictionary: str = "DICT_4X4_50"):
        self.route = load_route(route_path)
        self.points = points_by_marker(self.route)
        self.marker_length = float(marker_length)
        dictionary_id = getattr(cv2.aruco, dictionary)
        self.dictionary = cv2.aruco.getPredefinedDictionary(dictionary_id)
        self.detector = cv2.aruco.ArucoDetector(self.dictionary, cv2.aruco.DetectorParameters())
        half = self.marker_length / 2.0
        self.object_points = np.array([
            [-half, half, 0.0],
            [half, half, 0.0],
            [half, -half, 0.0],
            [-half, -half, 0.0],
        ], dtype=np.float32)

    def detect(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _rejected = self.detector.detectMarkers(gray)
        if ids is None or len(ids) == 0:
            return {"valid": False, "points": [], "unknown_markers": []}

        height, width = frame.shape[:2]
        camera_matrix = _camera_matrix(width, height)
        distortion = np.zeros(5, dtype=np.float32)

        found = []
        unknown = []
        for marker_corners, marker_id in zip(corners, ids.flatten()):
            marker_id = int(marker_id)
            point = self.points.get(marker_id)
            if point is None:
                unknown.append(marker_id)
                continue

            image_points = marker_corners.reshape(4, 2).astype(np.float32)
            ok, rvec, tvec = cv2.solvePnP(
                self.object_points,
                image_points,
                camera_matrix,
                distortion,
                flags=cv2.SOLVEPNP_IPPE_SQUARE,
            )
            found.append({
                "marker_id": marker_id,
                "point": point,
                "corners": image_points.tolist(),
                "rvec": rvec.reshape(3).tolist() if ok else None,
                "tvec": tvec.reshape(3).tolist() if ok else None,
                "area": float(cv2.contourArea(image_points)),
            })

        found.sort(key=lambda item: item["area"], reverse=True)
        return {
            "valid": len(found) > 0,
            "points": found,
            "unknown_markers": unknown,
            "route_title": self.route["title"],
        }


def _camera_matrix(width: int, height: int) -> np.ndarray:
    focal = float(width)
    return np.array([
        [focal, 0.0, width / 2.0],
        [0.0, focal, height / 2.0],
        [0.0, 0.0, 1.0],
    ], dtype=np.float32)
