import math
from pathlib import Path

import bpy


ROOT = Path(__file__).resolve().parents[1]
BLEND_PATH = ROOT / "models" / "exhibit_stand.blend"
OBJ_PATH = ROOT / "models" / "exhibit_stand.obj"


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials):
        for item in list(block):
            block.remove(item)


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    principled = mat.node_tree.nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value = (*color, 1.0)
    principled.inputs["Roughness"].default_value = 0.55
    mat.diffuse_color = (*color, 1.0)
    return mat


def add_cylinder(name, radius, depth, location, mat, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def add_cube(name, scale, location, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    return obj


def build():
    clear_scene()
    stone = material("Stone", (0.42, 0.38, 0.32))
    clay = material("Clay", (0.62, 0.34, 0.18))
    dark = material("Dark", (0.18, 0.14, 0.12))

    add_cube("Base", (0.070, 0.070, 0.008), (0.0, 0.0, 0.004), stone)
    add_cylinder("Pedestal", 0.022, 0.046, (0.0, 0.0, 0.031), stone)
    add_cylinder("PedestalTop", 0.028, 0.008, (0.0, 0.0, 0.058), dark)

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32,
        ring_count=16,
        radius=0.020,
        location=(0.0, 0.0, 0.086),
    )
    body = bpy.context.active_object
    body.name = "ExhibitBody"
    body.scale = (1.0, 1.0, 1.25)
    bpy.ops.object.transform_apply(scale=True)
    body.data.materials.append(clay)

    add_cylinder("ExhibitNeck", 0.008, 0.016, (0.0, 0.0, 0.112), clay, vertices=24)
    add_cylinder("ExhibitLip", 0.012, 0.005, (0.0, 0.0, 0.122), dark, vertices=24)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = "ExhibitRoot"
    for obj in bpy.context.scene.objects:
        if obj != root and obj.parent is None:
            obj.parent = root

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = (0.22, -0.26, 0.16)
    camera.rotation_euler = (math.radians(68), 0.0, math.radians(40))
    bpy.context.scene.camera = camera

    light_data = bpy.data.lights.new("Key", type="AREA")
    light_data.energy = 12
    light = bpy.data.objects.new("Key", light_data)
    bpy.context.scene.collection.objects.link(light)
    light.location = (0.12, -0.10, 0.22)

    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    bpy.ops.wm.obj_export(
        filepath=str(OBJ_PATH),
        export_selected_objects=False,
        export_materials=True,
        forward_axis="Y",
        up_axis="Z",
    )
    print(f"saved {BLEND_PATH}")
    print(f"saved {OBJ_PATH}")


if __name__ == "__main__":
    build()
