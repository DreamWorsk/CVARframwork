from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
PLY_PATH = ROOT / "models" / "owl.ply"
BLEND_PATH = ROOT / "models" / "owl.blend"
HEIGHT = 0.085
FACE_TARGET = 7000


def main():
    obj = next(item for item in bpy.data.objects if item.type == "MESH")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    current_faces = len(obj.data.polygons)
    ratio = min(1.0, FACE_TARGET / max(1, current_faces))
    modifier = obj.modifiers.new("Decimate", "DECIMATE")
    modifier.ratio = ratio
    bpy.ops.object.modifier_apply(modifier="Decimate")

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")

    scale = HEIGHT / max(obj.dimensions.z, 1e-6)
    obj.scale = (scale, scale, scale)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    obj.location.z -= min(corner.z for corner in corners)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    colors = sample_vertex_colors(obj)
    write_ply(obj, colors, PLY_PATH)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    print(f"faces {len(obj.data.polygons)}")
    print(f"saved {PLY_PATH}")
    print(f"saved {BLEND_PATH}")


def sample_vertex_colors(obj):
    image = bpy.data.images.get("Image_0")
    mesh = obj.data
    count = len(mesh.vertices)
    colors = np.full((count, 3), 180, dtype=np.uint8)
    if image is None or mesh.uv_layers.active is None:
        return colors

    if max(image.size) > 1024:
        image.scale(1024, 1024)
    width, height = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(height, width, image.channels)
    uv_data = mesh.uv_layers.active.data
    accum = np.zeros((count, 3), dtype=np.float64)
    hits = np.zeros(count, dtype=np.int32)
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            vertex_index = mesh.loops[loop_index].vertex_index
            u, v = uv_data[loop_index].uv
            x = min(width - 1, max(0, int(u * (width - 1))))
            y = min(height - 1, max(0, int(v * (height - 1))))
            accum[vertex_index] += pixels[y, x, :3]
            hits[vertex_index] += 1
    hits[hits == 0] = 1
    colors = np.clip(accum / hits[:, None] * 255.0, 0, 255).astype(np.uint8)
    return colors


def write_ply(obj, colors, path):
    mesh = obj.data
    path.parent.mkdir(parents=True, exist_ok=True)
    vertices = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    faces = [tuple(polygon.vertices) for polygon in mesh.polygons]
    with path.open("w", encoding="ascii") as handle:
        handle.write("ply\nformat ascii 1.0\n")
        handle.write(f"element vertex {len(vertices)}\n")
        handle.write("property float x\nproperty float y\nproperty float z\n")
        handle.write("property uchar red\nproperty uchar green\nproperty uchar blue\n")
        handle.write(f"element face {len(faces)}\n")
        handle.write("property list uchar int vertex_indices\nend_header\n")
        for point, color in zip(vertices, colors):
            handle.write(f"{point.x:.6f} {point.y:.6f} {point.z:.6f} {int(color[0])} {int(color[1])} {int(color[2])}\n")
        for face in faces:
            handle.write("3 " + " ".join(str(index) for index in face) + "\n")


if __name__ == "__main__":
    main()
