"""Briefcase hero: a soft toy briefcase with the logo on a luggage tag, rendered in Blender.

    blender -b -P design/3d/briefcase.py -- --pose closed --out design/3d/renders/closed.png
    blender -b -P design/3d/briefcase.py -- --pose open --out design/3d/renders/open.png
    blender -b -P design/3d/briefcase.py -- --anim --out design/3d/renders/anim/   (frames 1..N)

Poses: closed, open (front half tips forward, a page with a marker stroke rises), empty (tilted, no page).
Everything is built from primitives so the look stays consistent across poses and frames.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
FONT = HERE / "fonts" / "IBMPlexSans-Bold.ttf"

# Palette: cognac leather, darker rim, brass, cream tag, ink, marker yellow.
LEATHER = (0.30, 0.085, 0.022, 1)
LEATHER_DARK = (0.075, 0.022, 0.008, 1)
BRASS = (0.83, 0.60, 0.25, 1)
CREAM = (0.93, 0.89, 0.80, 1)
INK = (0.012, 0.012, 0.014, 1)
MARKER = (1.0, 0.78, 0.0, 1)
PAPER = (0.95, 0.95, 0.93, 1)
LINE = (0.30, 0.31, 0.33, 1)

W, D, H = 2.4, 0.74, 1.62      # case width, depth, height
BEVEL = 0.17                    # soft toy corners
GAP = 0.018                     # seam between the two halves


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--pose", default="closed", choices=["closed", "open", "empty", "reading", "logo", "icon"])
    p.add_argument("--out", required=True)
    p.add_argument("--anim", action="store_true")
    p.add_argument("--intro", action="store_true", help="pages rain into the open case, then it shuts")
    p.add_argument("--res", type=int, default=1600)
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--frames", type=int, default=60)
    return p.parse_args(argv)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough=0.5, metal=0.0, coat=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.35
    b.inputs["Sheen Weight"].default_value = sheen
    return m


def leather_mat():
    """Leather with a faint grain: noise into bump, so the toy look keeps some material."""
    m = mat("leather", LEATHER, rough=0.48, coat=0.25, sheen=0.15)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 180.0
    noise.inputs["Detail"].default_value = 6.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def rounded_box(name, size, loc, radius, material, segments=8):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    bev = o.modifiers.new("bevel", "BEVEL")
    bev.width = radius
    bev.segments = segments
    bev.limit_method = "NONE"
    bev.harden_normals = True
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    return o


def set_origin(o, point):
    cur = bpy.context.scene.cursor.location.copy()
    bpy.context.scene.cursor.location = point
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.context.scene.cursor.location = cur


def adopt(parent, children):
    """Parent children to parent and keep their world placement."""
    bpy.context.view_layer.update()
    inv = parent.matrix_world.inverted()
    for c in children:
        c.parent = parent
        c.matrix_parent_inverse = inv


def tube(name, pts, radius, material, res=12):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = res // 2
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(material)
    return o


def text(name, body, size, loc, rot, material, extrude=0.006):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(str(FONT))
    cu.size = size
    cu.extrude = extrude
    cu.align_x = "LEFT"
    cu.align_y = "CENTER"
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(material)
    return o


def build(pose):
    m_leather = leather_mat()
    m_dark = mat("rim", LEATHER_DARK, rough=0.55, coat=0.2)
    m_brass = mat("brass", BRASS, rough=0.28, metal=1.0)
    m_cream = mat("tag", CREAM, rough=0.6, sheen=0.2)
    m_ink = mat("ink", INK, rough=0.45)
    m_marker = mat("marker", MARKER, rough=0.85)
    m_paper = mat("paper", PAPER, rough=0.7)
    m_line = mat("line", LINE, rough=0.6)

    half = (D - GAP) / 2
    # Back half (fixed) and front half (tips forward around its bottom edge).
    back = rounded_box("back", (W, half, H), (0, half / 2 + GAP / 2, H / 2), BEVEL, m_leather)
    front = rounded_box("front", (W, half, H), (0, -half / 2 - GAP / 2, H / 2), BEVEL, m_leather)
    # Dark rim band along the seam, slightly inset so it reads as stitching/edge.
    rim = rounded_box("rim", (W - 0.06, GAP + 0.03, H - 0.06), (0, 0, H / 2), BEVEL * 0.8, m_dark)

    # Handle on top of the back half, with two brass mounts.
    hz = H + 0.0
    handle = tube("handle", [(-0.5, 0.0, hz - 0.05), (0, 0.0, hz + 0.46), (0.5, 0.0, hz - 0.05)], 0.095, m_dark)
    for sx in (-0.5, 0.5):
        rounded_box("mount", (0.24, 0.22, 0.12), (sx, 0.0, hz + 0.01), 0.05, m_brass, 4)

    # Two brass clasps on the front, near the top.
    clasps = []
    for sx in (-0.68, 0.68):
        c = rounded_box("clasp", (0.26, 0.08, 0.2), (sx, -D / 2 - 0.02, H - 0.26), 0.035, m_brass, 4)
        clasps.append(c)

    # Luggage tag: hangs from the handle, rests against the front-left face, tilted.
    tag_w, tag_h, tag_t = 1.08, 0.54, 0.035
    tag_center = Vector((-0.38, -D / 2 - 0.09, H - 0.7))
    tag = rounded_box("tag", (tag_w, tag_t, tag_h), tag_center, 0.07, m_cream, 6)
    eyelet = rounded_box("eyelet", (0.08, tag_t + 0.012, 0.08), tag_center + Vector((-tag_w / 2 + 0.1, 0, tag_h / 2 - 0.1)), 0.035, m_brass, 4)
    strap = tube("strap", [
        tuple(tag_center + Vector((-tag_w / 2 + 0.1, -0.005, tag_h / 2 - 0.1))),
        (-0.56, -D / 2 - 0.06, H + 0.0),
        (-0.44, -0.02, H + 0.22),
    ], 0.018, m_dark, 8)
    face_y = tag_center.y - tag_t / 2 - 0.001
    word = text("word", "briefcase", 0.225, (tag_center.x - 0.4, face_y, tag_center.z - 0.02), (math.radians(90), 0, 0), m_ink, 0.004)
    marker = rounded_box("marker", (0.47, 0.006, 0.1), (tag_center.x - 0.4 + 0.225, face_y + 0.0015, tag_center.z - 0.045), 0.02, m_marker, 3)
    marker.rotation_euler = (0, math.radians(-3), 0)

    # Tilt the tag a little and parent its pieces so it moves as one.
    tag_group = bpy.data.objects.new("tag_group", None)
    bpy.context.collection.objects.link(tag_group)
    tag_group.location = tag_center + Vector((-tag_w / 2 + 0.1, 0, tag_h / 2 - 0.1))
    adopt(tag_group, (tag, eyelet, word, marker))
    tag_group.rotation_euler = (0, math.radians(7), 0)

    # The page that rises out of the top when the case opens.
    page = rounded_box("page", (1.7, 0.012, 1.2), (0, -0.16, 0.95), 0.02, m_paper, 2)
    lines = []
    for i, (w, z) in enumerate([(1.3, 0.42), (1.36, 0.3), (1.2, 0.18), (1.32, 0.06), (0.9, -0.06)]):
        ln = rounded_box(f"line{i}", (w, 0.004, 0.035), (-0.05 + (1.3 - w) * -0.5 + 0.0, -0.168, 0.95 + z), 0.01, m_line, 2)
        lines.append(ln)
    hl = rounded_box("pagemarker", (0.95, 0.003, 0.085), (-0.25, -0.17, 0.95 + 0.30), 0.02, m_marker, 2)
    page_group = bpy.data.objects.new("page_group", None)
    bpy.context.collection.objects.link(page_group)
    page_group.location = (0, -0.16, 0.95)
    adopt(page_group, [page, hl] + lines)

    # Front half group: front leather, clasps and tag tip forward together.
    front_group = bpy.data.objects.new("front_group", None)
    bpy.context.collection.objects.link(front_group)
    front_group.location = (0, -GAP / 2, 0.06)
    adopt(front_group, [front, tag_group, strap] + clasps)

    case = bpy.data.objects.new("case", None)
    bpy.context.collection.objects.link(case)
    adopt(case, [o for o in (back, rim, handle, front_group, page_group) + tuple(x for x in bpy.data.objects if x.name.startswith("mount")) if o.parent is None])

    return {"case": case, "front": front_group, "page": page_group, "tag": tag_group,
            "tag_parts": [tag, eyelet, word, marker, strap], "tag_center": tag_center.copy()}


def shot(rig, pose):
    """Special framings: the tag alone as the logo, the bare case head-on as the icon."""
    sc = bpy.context.scene
    cam = sc.camera
    bpy.context.view_layer.update()
    if pose == "logo":
        keep = set(rig["tag_parts"]) - {rig["tag_parts"][-1]}
        for o in bpy.data.objects:
            if o.type in ("MESH", "CURVE", "FONT") and o not in keep and not o.is_shadow_catcher:
                o.hide_render = True
            if o.is_shadow_catcher:
                o.hide_render = True
        c = rig["tag_center"]
        cam.data.lens = 85
        cam.location = c + Vector((-0.55, -4.2, 0.5))
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_y = int(sc.render.resolution_x * 0.6)
    elif pose == "icon":
        for o in rig["tag_parts"]:
            o.hide_render = True
        for o in bpy.data.objects:
            if o.is_shadow_catcher:
                o.hide_render = True
        cam.data.lens = 70
        cam.location = Vector((0, -9.0, 2.4))
        cam.rotation_euler = (Vector((0, 0, 1.05)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_y = sc.render.resolution_x


def apply_pose(rig, pose, t=1.0):
    """t in 0..1 blends from closed to the pose (used by the animation)."""
    ease = t * t * (3 - 2 * t)
    open_angle = 0.0
    page_rise = -0.55          # hidden inside
    tilt = 0.0
    if pose in ("open", "reading"):
        open_angle = math.radians(17 if pose == "open" else 11) * ease
        page_rise = (-0.55 + (1.0 if pose == "open" else 0.62)) * 1.0
        page_rise = -0.55 + (page_rise + 0.55) * ease
    if pose == "empty":
        tilt = math.radians(-6)
    rig["front"].rotation_euler = (open_angle, 0, 0)
    rig["page"].location.z = 0.95 + page_rise
    rig["case"].rotation_euler = (0, tilt, math.radians(0))


def stage(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = res
    sc.render.resolution_y = int(res * 0.75)
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"

    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.92, 0.95, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25

    # Shadow catcher floor.
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.is_shadow_catcher = True

    def area(name, loc, power, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = power
        ld.size = size
        ld.color = color
        o = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(o)
        o.location = loc
        if name != "key":
            ld.use_shadow = False
        direction = Vector((0, 0, 0.9)) - Vector(loc)
        o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return o

    area("key", (-3.0, -4.5, 9.0), 1300, 10.0, (1.0, 0.96, 0.9))
    area("fill", (6.0, -4.0, 3.5), 260, 8.0, (0.9, 0.94, 1.0))
    area("rim", (1.5, 5.5, 5.0), 900, 3.0)

    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 62
    cam = bpy.data.objects.new("cam", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.location = (-3.3, -7.6, 3.1)
    target = Vector((0.05, 0, 1.0))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam


def intro_pages(n=26):
    """Sheets of paper that drop into the open case one after another, like letters into a slot."""
    m_paper = bpy.data.materials["paper"]
    m_line = bpy.data.materials["line"]
    m_marker = bpy.data.materials["marker"]
    sheets = []
    for i in range(n):
        g = bpy.data.objects.new(f"sheet{i}", None)
        bpy.context.collection.objects.link(g)
        parts = [rounded_box(f"sheet{i}_p", (1.5, 0.012, 1.05), (0, 0, 0), 0.02, m_paper, 2)]
        for j, (w, z) in enumerate([(1.1, 0.32), (1.18, 0.2), (0.95, 0.08)]):
            parts.append(rounded_box(f"sheet{i}_l{j}", (w, 0.004, 0.03), (-(1.18 - w) / 2, -0.008, z), 0.01, m_line, 2))
        if i % 3 == 0:
            parts.append(rounded_box(f"sheet{i}_m", (0.7, 0.003, 0.075), (-0.2, -0.009, 0.2), 0.02, m_marker, 2))
        adopt(g, parts)
        sheets.append(g)
    return sheets


def run_intro(rig, out, frames=110):
    """Frames 1-80: sheets fall in. 82-100: the front half shuts with a small bounce. Rest: hold."""
    import random
    rnd = random.Random(7)
    sc = bpy.context.scene
    rig["page"].location.z = -5  # the single rising page is not used here
    sheets = intro_pages()
    starts = sorted(rnd.uniform(4, 70) for _ in sheets)
    jit = [(rnd.uniform(-0.25, 0.25), rnd.uniform(-9, 9), rnd.uniform(-0.04, 0.04)) for _ in sheets]
    fall = 16
    out.mkdir(parents=True, exist_ok=True)
    for f in range(1, frames + 1):
        # front half: open wide while sheets arrive, then shut with overshoot
        if f < 82:
            ang = 24
        elif f < 100:
            t = (f - 82) / 18
            ang = 24 * (1 - t) ** 2 - 3 * math.sin(math.pi * t) * t
        else:
            ang = 0
        rig["front"].rotation_euler = (math.radians(ang), 0, 0)
        for g, st, (dx, rot, dy) in zip(sheets, starts, jit):
            t = (f - st) / fall
            if t <= 0:
                g.location = (dx, -0.17 + dy, 9.0)       # waiting above, out of frame
            else:
                t = min(t, 1.0)
                z = 4.6 - (4.6 - 0.55) * (t * t)          # accelerate like a drop
                g.location = (dx * (1 - 0.6 * t), -0.17 + dy, z)
            g.rotation_euler = (0, math.radians(rot * (1 - min(max(t, 0), 1) * 0.8)), 0)
        sc.render.filepath = str(out / f"f{f:03d}.png")
        bpy.ops.render.render(write_still=True)


def main():
    a = args()
    reset()
    stage(a.res, a.samples)
    rig = build(a.pose)
    sc = bpy.context.scene
    if a.intro:
        run_intro(rig, Path(a.out))
        return
    if a.anim:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        n = a.frames
        for f in range(1, n + 1):
            t = min(1.0, max(0.0, (f - 8) / (n - 20)))
            apply_pose(rig, "open", t)
            sc.render.filepath = str(out / f"f{f:03d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        apply_pose(rig, a.pose, 1.0)
        if a.pose in ("logo", "icon"):
            shot(rig, a.pose)
        sc.render.filepath = str(Path(a.out).resolve())
        bpy.ops.render.render(write_still=True)


main()
