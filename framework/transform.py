"""Object local transform in marker space. Shared by editor preview and runtime renderer."""

from __future__ import annotations

import numpy as np

from framework.route import normalize_transform

POSITION_LIMIT = 5.0
ROTATION_LIMIT = 720.0
SCALE_MIN = 0.05
SCALE_MAX = 20.0


def rotation_matrix(degrees: list[float]) -> np.ndarray:
    rx, ry, rz = (np.radians(float(angle)) for angle in degrees)
    cx, sx = np.cos(rx), np.sin(rx)
    cy, sy = np.cos(ry), np.sin(ry)
    cz, sz = np.cos(rz), np.sin(rz)
    rot_x = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=np.float32)
    rot_y = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
    rot_z = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    return rot_z @ rot_y @ rot_x


def clamp_transform(transform) -> dict:
    data = normalize_transform(transform)
    return {
        "position": [min(POSITION_LIMIT, max(-POSITION_LIMIT, float(v))) for v in data["position"]],
        "rotation": [min(ROTATION_LIMIT, max(-ROTATION_LIMIT, float(v))) for v in data["rotation"]],
        "scale": [min(SCALE_MAX, max(SCALE_MIN, float(v))) for v in data["scale"]],
    }


def apply_local_transform(vertices: np.ndarray, transform) -> np.ndarray:
    """Marker-space local transform: scale, then Rz*Ry*Rx, then translate.

    Camera pose is applied afterwards by projectPoints(rvec, tvec):
    p_camera = R_marker * apply_local_transform(p) + t_marker
    """
    data = clamp_transform(transform)
    scaled = vertices.astype(np.float32) * np.array(data["scale"], dtype=np.float32)
    rotated = scaled @ rotation_matrix(data["rotation"]).T
    return rotated + np.array(data["position"], dtype=np.float32)
