import json
import math
from pathlib import Path

import bpy


ROOT = Path(__file__).resolve().parents[1]
BLEND_PATH = ROOT / "models" / "waver.blend"
BODY_PATH = ROOT / "models" / "waver_body.obj"
ARM_PATH = ROOT / "models" / "waver_arm.obj"
META_PATH = ROOT / "models" / "waver.json"
SHOULDER = (0.018, 0.0, 0.056)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(block):
            block.remove(item)


def principled(mat):
    return next(node for node in mat.node_tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled")


def material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    node = principled(mat)
    node.inputs["Base Color"].default_value = (*color, 1.0)
    node.inputs["Roughness"].default_value = roughness
    return mat


def shade(obj, mat, smooth=True):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if smooth:
        bpy.ops.object.shade_smooth()
    else:
        bpy.ops.object.shade_flat()
    obj.select_set(False)
    return obj


def add_cylinder(name, radius, depth, location, rotation=(0.0, 0.0, 0.0), vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    return obj


def add_sphere(name, radius, location, segments=16):
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=radius,
        location=location,
        segments=segments,
        ring_count=max(8, segments // 2),
    )
    obj = bpy.context.active_object
    obj.name = name
    return obj


def export_selected(path):
    bpy.ops.wm.obj_export(
        filepath=str(path),
        export_selected_objects=True,
        export_materials=True,
        forward_axis="Y",
        up_axis="Z",
    )


def build():
    clear_scene()
    cloth = material("Cloth", (0.18, 0.46, 0.42), roughness=0.62)
    skin = material("Skin", (0.86, 0.64, 0.48), roughness=0.45)
    dark = material("Dark", (0.12, 0.11, 0.10), roughness=0.4)
    sole = material("Sole", (0.22, 0.18, 0.14), roughness=0.7)

    base = add_cylinder("Base", 0.016, 0.006, (0.0, 0.0, 0.003), vertices=20)
    shade(base, sole, smooth=False)
    torso = add_cylinder("Torso", 0.014, 0.038, (0.0, 0.0, 0.030), vertices=20)
    shade(torso, cloth)
    head = add_sphere("Head", 0.015, (0.0, 0.0, 0.064), segments=20)
    shade(head, skin)
    for index, x in enumerate((-0.0055, 0.0055)):
        eye = add_sphere(f"Eye_{index}", 0.0022, (x, -0.013, 0.067), segments=12)
        shade(eye, dark)

    left = add_cylinder(
        "LeftArm",
        0.0044,
        0.032,
        (-0.018, 0.0, 0.040),
        rotation=(0.0, math.radians(18), 0.0),
        vertices=14,
    )
    shade(left, skin)
    left_hand = add_sphere("LeftHand", 0.0052, (-0.023, 0.0, 0.024), segments=12)
    shade(left_hand, skin)

    arm = add_cylinder("WaveArm", 0.0046, 0.034, (SHOULDER[0], SHOULDER[1], SHOULDER[2] - 0.017), vertices=14)
    shade(arm, skin)
    hand = add_sphere("WaveHand", 0.0056, (SHOULDER[0], SHOULDER[1], SHOULDER[2] - 0.036), segments=14)
    shade(hand, skin)

    bpy.context.scene.cursor.location = SHOULDER
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    hand.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="OBJECT")
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    camera_data = bpy.data.cameras.new("Camera")
    camera_data.lens = 35
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = (0.07, -0.14, 0.08)
    camera.rotation_euler = (math.radians(68), 0.0, math.radians(22))
    bpy.context.scene.camera = camera

    light_data = bpy.data.lights.new("Key", type="AREA")
    light_data.energy = 18
    light_data.size = 0.25
    light = bpy.data.objects.new("Key", light_data)
    bpy.context.scene.collection.objects.link(light)
    light.location = (0.06, -0.08, 0.14)

    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    background = next(node for node in world.node_tree.nodes if node.bl_idname == "ShaderNodeBackground")
    background.inputs["Color"].default_value = (0.62, 0.55, 0.46, 1.0)
    background.inputs["Strength"].default_value = 0.45
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.context.scene.render.resolution_x = 1024
    bpy.context.scene.render.resolution_y = 1024

    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (arm, hand):
        obj.select_set(True)
    export_selected(ARM_PATH)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH" and obj not in {arm, hand}:
            obj.select_set(True)
    export_selected(BODY_PATH)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    META_PATH.write_text(json.dumps({"shoulder": list(SHOULDER)}, indent=2), encoding="utf-8")
    print(f"saved {BLEND_PATH}")
    print(f"saved {BODY_PATH}")
    print(f"saved {ARM_PATH}")


if __name__ == "__main__":
    build()
