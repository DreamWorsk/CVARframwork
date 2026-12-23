import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
BLEND_PATH = ROOT / "models" / "hearthstone.blend"
OBJ_PATH = ROOT / "models" / "hearthstone.obj"


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
        for item in list(block):
            block.remove(item)


def principled(mat):
    return next(node for node in mat.node_tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled")


def material(name, color, roughness=0.5, metallic=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    node = principled(mat)
    node.inputs["Base Color"].default_value = (*color, 1.0)
    node.inputs["Roughness"].default_value = roughness
    node.inputs["Metallic"].default_value = metallic
    for spec_name in ("Specular IOR Level", "Specular"):
        if spec_name in node.inputs:
            node.inputs[spec_name].default_value = 0.12 if metallic else 0.05
            break
    if emission is not None:
        node.inputs["Emission Color"].default_value = (*emission, 1.0)
        node.inputs["Emission Strength"].default_value = emission_strength
    return mat


def link_object(obj, mat=None):
    if mat is not None:
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
    return obj


def add_cylinder(name, radius, depth, location, mat, vertices=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location)
    obj = bpy.context.active_object
    obj.name = name
    return link_object(obj, mat)


def add_torus(name, major, minor, location, mat, major_seg=48, minor_seg=16):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=major_seg,
        minor_segments=minor_seg,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    return link_object(obj, mat)


def add_sphere(name, radius, location, mat, segments=16):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=segments, ring_count=max(8, segments // 2))
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    return link_object(obj, mat)


def mesh_from_bmesh(name, bm, mat):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return link_object(obj, mat)


def add_swirl(mat, z=0.011, radius=0.0268, width0=0.0078, name="Swirl"):
    bm = bmesh.new()
    steps = 180
    turns = 1.22
    start = math.radians(225)
    height = 0.0038
    decay = 0.22

    def point(t, offset):
        angle = start - t * turns * 2.0 * math.pi
        outer = radius * math.exp(-decay * t * turns * 2.0 * math.pi)
        width = width0 * math.exp(-0.08 * t * turns * 2.0 * math.pi)
        radial = max(0.0015, outer + offset * width)
        return (
            radial * math.cos(angle),
            radial * math.sin(angle),
            z,
        )

    outer_top = []
    inner_top = []
    outer_bot = []
    inner_bot = []
    for i in range(steps):
        t = i / (steps - 1)
        ox, oy, oz = point(t, 1.0)
        ix, iy, iz = point(t, -1.0)
        outer_top.append(bm.verts.new((ox, oy, oz + height)))
        inner_top.append(bm.verts.new((ix, iy, iz + height)))
        outer_bot.append(bm.verts.new((ox, oy, oz)))
        inner_bot.append(bm.verts.new((ix, iy, iz)))

    bm.verts.ensure_lookup_table()
    for i in range(steps - 1):
        bm.faces.new((outer_top[i], outer_top[i + 1], inner_top[i + 1], inner_top[i]))
        bm.faces.new((outer_bot[i + 1], outer_bot[i], inner_bot[i], inner_bot[i + 1]))
        bm.faces.new((outer_bot[i], outer_bot[i + 1], outer_top[i + 1], outer_top[i]))
        bm.faces.new((inner_bot[i + 1], inner_bot[i], inner_top[i], inner_top[i + 1]))
    bm.faces.new((outer_top[0], inner_top[0], inner_bot[0], outer_bot[0]))
    bm.faces.new((outer_top[-1], outer_bot[-1], inner_bot[-1], inner_top[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    obj = mesh_from_bmesh(name, bm, mat)
    bpy.ops.object.shade_smooth()
    return obj


def add_glow_halo(mat, z=0.0095):
    bm = bmesh.new()
    segs = 48
    inner_r = 0.017
    outer_r = 0.028
    verts_inner = []
    verts_outer = []
    for i in range(segs):
        a = i / segs * 2 * math.pi
        verts_inner.append(bm.verts.new((inner_r * math.cos(a), inner_r * math.sin(a), z)))
        verts_outer.append(bm.verts.new((outer_r * math.cos(a), outer_r * math.sin(a), z)))
    bm.verts.ensure_lookup_table()
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((verts_inner[i], verts_inner[j], verts_outer[j], verts_outer[i]))
    obj = mesh_from_bmesh("GlowHalo", bm, mat)
    bpy.ops.object.shade_smooth()
    return obj


def build():
    clear_scene()

    gold = material("Gold", (0.72, 0.42, 0.10), roughness=0.34, metallic=1.0)
    bronze = material("Bronze", (0.38, 0.24, 0.10), roughness=0.38, metallic=0.85)
    stone = material("Stone", (0.22, 0.20, 0.19), roughness=0.95)
    dark_stone = material("DarkStone", (0.18, 0.17, 0.16), roughness=0.8)
    swirl = material(
        "Swirl",
        (0.90, 0.97, 1.0),
        roughness=0.18,
        emission=(0.45, 0.78, 1.0),
        emission_strength=4.2,
    )
    core = material(
        "Core",
        (0.05, 0.10, 0.28),
        roughness=0.35,
        emission=(0.08, 0.18, 0.55),
        emission_strength=2.2,
    )
    halo = material(
        "Halo",
        (0.20, 0.45, 1.0),
        roughness=1.0,
        emission=(0.25, 0.55, 1.0),
        emission_strength=7.5,
    )
    spark = material(
        "Spark",
        (0.85, 0.95, 1.0),
        roughness=0.1,
        emission=(0.7, 0.9, 1.0),
        emission_strength=6.0,
    )
    rivet = material("Rivet", (0.72, 0.58, 0.28), roughness=0.3, metallic=1.0)

    body = add_cylinder("StoneBody", 0.034, 0.007, (0.0, 0.0, 0.004), stone, vertices=64)
    bpy.ops.object.shade_flat()
    well = material("Well", (0.06, 0.10, 0.24), roughness=0.92)
    bed = add_cylinder("InnerBed", 0.028, 0.0016, (0.0, 0.0, 0.0080), well, vertices=64)
    bpy.ops.object.shade_flat()
    add_torus("GoldRim", 0.0365, 0.0044, (0.0, 0.0, 0.0075), gold, major_seg=64, minor_seg=20)
    add_torus("InnerLip", 0.0292, 0.0016, (0.0, 0.0, 0.0088), bronze, major_seg=48, minor_seg=12)
    add_cylinder("CoreHole", 0.0062, 0.002, (0.0, 0.0, 0.0096), core, vertices=32)

    for i in range(16):
        angle = i / 16 * 2 * math.pi
        x = 0.0368 * math.cos(angle)
        y = 0.0368 * math.sin(angle)
        add_sphere(f"Rivet_{i:02d}", 0.0017, (x, y, 0.0112), rivet, segments=12)

    add_swirl(halo, z=0.0102, radius=0.0272, width0=0.0115, name="SwirlGlow")
    add_swirl(swirl, z=0.0114, radius=0.0266, width0=0.0076, name="Swirl")
    add_torus("GlowRing", 0.021, 0.0024, (0.0, 0.0, 0.0106), halo, major_seg=48, minor_seg=12)

    spark_points = [
        (0.018, 0.016, 0.014),
        (-0.015, 0.018, 0.0135),
        (0.006, -0.021, 0.014),
        (-0.021, -0.004, 0.0138),
        (0.022, -0.008, 0.0142),
        (-0.008, 0.022, 0.0136),
        (0.012, 0.004, 0.015),
        (-0.004, -0.012, 0.0145),
    ]
    for index, location in enumerate(spark_points):
        size = 0.0011 if index % 2 == 0 else 0.0007
        add_sphere(f"Spark_{index:02d}", size, location, spark, segments=10)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = "HearthstoneRoot"
    for obj in bpy.context.scene.objects:
        if obj != root and obj.parent is None:
            obj.parent = root

    camera_data = bpy.data.cameras.new("Camera")
    camera_data.lens = 35
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = (0.0, -0.028, 0.11)
    camera.rotation_euler = (math.radians(14), 0.0, 0.0)
    bpy.context.scene.camera = camera

    key = bpy.data.lights.new("Key", type="AREA")
    key.energy = 5
    key.size = 0.18
    key.color = (1.0, 0.82, 0.45)
    key_obj = bpy.data.objects.new("Key", key)
    bpy.context.scene.collection.objects.link(key_obj)
    key_obj.location = (-0.08, -0.05, 0.10)
    key_obj.rotation_euler = (math.radians(50), 0.0, math.radians(-35))

    fill = bpy.data.lights.new("Fill", type="AREA")
    fill.energy = 3
    fill.size = 0.22
    fill.color = (0.45, 0.65, 1.0)
    fill_obj = bpy.data.objects.new("Fill", fill)
    bpy.context.scene.collection.objects.link(fill_obj)
    fill_obj.location = (0.08, -0.04, 0.07)

    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    background = next(node for node in world.node_tree.nodes if node.bl_idname == "ShaderNodeBackground")
    background.inputs["Color"].default_value = (0.62, 0.36, 0.08, 1.0)
    background.inputs["Strength"].default_value = 0.55
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.context.scene.view_settings.look = "None"
    bpy.context.scene.render.resolution_x = 1024
    bpy.context.scene.render.resolution_y = 1024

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
