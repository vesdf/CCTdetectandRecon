import bpy as b
import json
import sys
from pathlib import Path
from mathutils import Vector as V
from math import radians, cos, sin

root = Path(__file__).resolve().parent
out = root.parent / "output"
planes = json.load(open(root / "geometry.json"))["planes"]
b.ops.wm.read_factory_settings(use_empty=True)
sc = b.context.scene


def material(name, rgb, metal=0.0, rough=0.68, img=None):
    m = b.data.materials.new(name)
    m.use_nodes = True
    ps = m.node_tree.nodes.get("Principled BSDF")
    ps.inputs["Base Color"].default_value = (*rgb, 1.0)
    ps.inputs["Roughness"].default_value = rough
    ps.inputs["Metallic"].default_value = metal
    if img:
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = b.data.images.load(str(img))
        m.node_tree.links.new(tex.outputs[0], ps.inputs["Base Color"])
        tex.location = (-420, 350)
        ps.inputs["Specular IOR Level"].default_value = 0.09
    m.diffuse_color = (*rgb, 1.0)
    return m


edge = material("Panel edge", (0.50, 0.575, 0.665), 0.28, 0.48)
rear = material("Plain backing", (0.67, 0.73, 0.78), 0.12, 0.55)
metal = material("Satin alloy", (0.62, 0.69, 0.76), 0.47, 0.35)
ribs = material("Machined channel", (0.19, 0.25, 0.33), 0.48, 0.44)
cap = material("Bright metal", (0.78, 0.81, 0.84), 0.55, 0.3)
hole = material("Socket", (0.055, 0.077, 0.11), 0.5, 0.58)


def meshob(name, vs, faces, materials):
    mesh = b.data.meshes.new(name)
    mesh.from_pydata(vs, [], faces)
    mesh.update()
    ob = b.data.objects.new(name, mesh)
    sc.collection.objects.link(ob)
    for m in materials:
        mesh.materials.append(m)
    return ob


def bevel(ob, r, segments=3):
    mod = ob.modifiers.new("Rounded metal edges", "BEVEL")
    mod.width = r
    mod.segments = segments
    mod.harden_normals = True
    norm = ob.modifiers.new("Flat facets", "WEIGHTED_NORMAL")
    norm.keep_sharp = True


def panel(name, q, t):
    pic = material(
        name + " orthophoto", (1, 1, 1), 0, 0.91, root / "textures" / (name + ".png")
    )
    p = list(map(V, q))
    ex = (p[1] - p[0]).normalized()
    ey = (p[3] - p[0]).normalized()
    n = ey.cross(ex).normalized()
    vs = p + [v - t * n for v in p]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7)] + [
        (i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)
    ]
    ob = meshob("Face_" + name, vs, faces, [pic, rear, edge])
    mesh = ob.data
    tex = mesh.uv_layers.new(name="Board UV")
    for i, poly in enumerate(mesh.polygons):
        poly.material_index = min(i, 2)
        for idx in poly.loop_indices:
            tex.data[idx].uv = [(0, 1), (1, 1), (1, 0), (0, 0)][
                mesh.loops[idx].vertex_index % 4
            ]
    ob["surface"] = name
    ob["description"] = (
        "Fused rectified image on front. Back and rim follow nominal design."
    )
    return ob


def box(name, xyz, dims, mat, r=0.001):
    b.ops.mesh.primitive_cube_add(size=1, location=xyz)
    ob = b.context.object
    ob.name = name
    ob.dimensions = dims
    b.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    if r:
        bevel(ob, r)
    return ob


def cylinder(name, origin, radius, depth, m, segments=28):
    b.ops.mesh.primitive_cylinder_add(
        radius=radius, depth=depth, location=origin, vertices=segments
    )
    ob = b.context.object
    ob.name = name
    ob.data.materials.append(m)
    if segments > 6:
        bevel(ob, 0.0004, 2)
    return ob


def stand(label, q):
    p = list(map(V, q))
    o = sum(p, V((0, 0, 0))) / 4
    n = ((p[3] - p[0]).cross(p[1] - p[0])).normalized()
    x, y, z = o.x - 0.029, o.y, o.z
    tag = "Stand_" + label + "_"
    box(tag + "foot", (x, y, -0.002), (0.150, 0.133, 0.032), metal, 0.0024)
    box(tag + "socket", (x, y, 0.027), (0.068, 0.068, 0.026), cap, 0.0015)
    box(tag + "shaft", (x, y, 0.232), (0.038, 0.038, 0.387), metal, 0.0015)
    for a in (-1, 1):
        for k in (-1, 1):
            xx = x + 0.054 * a
            yy = y + 0.047 * k
            cylinder(tag + "fastener", (xx, yy, 0.0144), 0.0077, 0.0017, cap)
            cylinder(tag + "hex", (xx, yy, 0.01526), 0.0036, 0.0002, hole, 6)
            box(
                tag + "fluteX",
                (x + a * 0.019, y + k * 0.0108, 0.231),
                (0.0004, 0.003, 0.375),
                ribs,
                0.00012,
            )
            box(
                tag + "fluteY",
                (x + k * 0.0108, y + a * 0.019, 0.231),
                (0.003, 0.0004, 0.375),
                ribs,
                0.00012,
            )
    box(tag + "clamp", (x, y, 0.439), (0.059, 0.059, 0.042), cap, 0.002)
    # The connector is normal to the back face. Its cap meets the rear surface.
    joint = cylinder(tag + "tilt", o - n * 0.048, 0.025, 0.070, metal, 36)
    joint.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
    connector = cylinder(tag + "ring", o - n * 0.020, 0.036, 0.012, ribs, 40)
    connector.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
    head = cylinder(tag + "disc", o - n * 0.015, 0.04, 0.004, cap, 40)
    head.rotation_euler = n.to_track_quat("Z", "Y").to_euler()


for name, q, t in zip(
    ["CCT", "AprilTag", "ArUco-A", "ArUco-B"], planes, [0.018, 0.018, 0.013, 0.013]
):
    panel(name, q, t)
    if name.startswith("ArUco"):
        stand(name[-1], q)
b.ops.export_scene.gltf(
    filepath=str(out / "CCT-Boards.glb"),
    export_format="GLB",
    export_apply=True,
    export_extras=True,
    export_texcoords=True,
    export_yup=True,
    export_image_format="AUTO",
    export_materials="EXPORT",
)
if "--quick" not in sys.argv:
    ground = material("Floor", (0.445, 0.495, 0.553), 0, 0.89)
    box("Floor", (0, 0, -0.0283), (80, 80, 0.02), ground, 0)
    sc.world = b.data.worlds.new("Diffuse studio")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.9, 0.945, 1, 1)
    bg.inputs[1].default_value = 0.78

    def area(name, loc, energy, size, color):
        lamp = b.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.shape = "DISK"
        lamp.size = size
        lamp.color = color
        ob = b.data.objects.new(name, lamp)
        sc.collection.objects.link(ob)
        ob.location = V(loc)
        ob.rotation_euler = (
            (V((0.28, 0.52, 0.3)) - ob.location).to_track_quat("-Z", "Y").to_euler()
        )

    area("Key", (-2, -2.5, 4.6), 175, 3.45, (1, 0.984, 0.96))
    area("Rim", (0.7, 3, 3.8), 95, 2.9, (0.89, 0.94, 1))
    cam = b.data.cameras.new("Preview")
    ob = b.data.objects.new("Camera", cam)
    sc.collection.objects.link(ob)
    sc.camera = ob
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 14
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 4
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = -0.45
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2

    def view(azimuth, elevation, size, path, quality):
        w, h = size
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        sc.cycles.samples = quality
        a, beta = map(radians, (azimuth, elevation))
        v = V((-sin(a) * cos(beta), -cos(a) * cos(beta), sin(beta)))
        cam.type = "ORTHO"
        rot = (-v).to_track_quat("-Z", "Y")
        ob.rotation_euler = rot.to_euler()
        pts = [
            rot.inverted() @ (o.matrix_world @ V(c))
            for o in sc.objects
            if o.type == "MESH" and o.name != "Floor"
            for c in o.bound_box
        ]
        lo = V(tuple(min(p[i] for p in pts) for i in range(3)))
        hi = V(tuple(max(p[i] for p in pts) for i in range(3)))
        center = rot @ ((lo + hi) * 0.5)
        ob.location = center + v * 6
        cam.ortho_scale = max(hi.x - lo.x, (hi.y - lo.y) * w / h) * 1.16
        sc.render.filepath = str(path)
        b.ops.render.render(write_still=True)

    b.context.view_layer.update()
    view(36, 59, (1600, 1250), out / "CCT-Boards.png", 48)
