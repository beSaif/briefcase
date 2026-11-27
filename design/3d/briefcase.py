"""Briefcase hero: a soft toy briefcase with the logo on a luggage tag, rendered in Blender.

    blender -b -P design/3d/briefcase.py -- --pose closed --out design/3d/renders/closed.png
    blender -b -P design/3d/briefcase.py -- --pose open --out design/3d/renders/open.png
    blender -b -P design/3d/briefcase.py -- --pose closed --notag --res 1100 --out design/3d/renders/closed_notag_t.png
    blender -b -P design/3d/briefcase.py -- --anim --out design/3d/renders/anim/   (frames 1..N)
    blender -b -P design/3d/briefcase.py -- --drop --res 1100 --out design/3d/renders/drop/   (start screen intro)
    blender -b -P design/3d/briefcase.py -- --launcher --res 360 --frames 30 --out design/3d/renders/launcher/   (chat button)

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
    p.add_argument("--drop", action="store_true", help="the case drops in, its tag swings down and becomes the title card")
    p.add_argument("--only", default="", help="comma separated frame numbers to render (for checking a sequence)")
    p.add_argument("--notag", action="store_true", help="hide the luggage tag (the start screen drops it in separately)")
    p.add_argument("--intro", action="store_true", help="pages rain into the open case, then it shuts")
    p.add_argument("--launcher", action="store_true", help="chat button: the case opens and the Apertus mark rises out")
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


def run_drop(rig, out, frames=96, only=None):
    """1-18: the case falls in. 18-31: squash and one bounce. 34-56: the tag comes off, its string slides
    off the handle, and it tumbles down and forward. 56-72: it lands propped in front of the case, facing
    the camera, as the title card. Rest: hold."""
    from mathutils import Euler, Matrix
    sc = bpy.context.scene
    case, tg, strap = rig["case"], rig["tag"], rig["tag_parts"][-1]
    for o in rig["page"].children:
        o.hide_render = True
    floor = [o for o in bpy.data.objects if o.is_shadow_catcher]
    # Pull back and look lower, so the whole case and the card below it both fit.
    cam = sc.camera
    cam.data.lens = 48
    target = Vector((-0.37, -1.11, 0.78))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    # Hang the tag and its string straight off the case, so they ride the drop and can then move freely.
    for o in (tg, strap):
        m = o.matrix_world.copy()
        o.parent = case
        o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = m
    strap_inv = strap.matrix_basis.inverted()
    pts0 = [strap_inv @ (strap.matrix_basis @ bp.co) for bp in strap.data.splines[0].bezier_points]
    e0 = tg.location.copy()
    r0 = Vector(tg.rotation_euler[:])
    handle = Vector((-0.44, -0.02, H + 0.22))

    # Final title-card pose: on the floor in front of the case, leaning back a little, facing the camera.
    scale1 = 1.4
    rot1 = Vector((math.radians(-22), 0.0, math.radians(-24)))
    tag_h = 0.54
    c1 = Vector((-1.03, -2.52, 0.0))
    c1.z = tag_h * scale1 / 2 * math.cos(math.radians(22)) + 0.012
    eye_to_center = Vector((1.08 / 2 - 0.1, 0.0, -(tag_h / 2 - 0.1)))
    e1 = c1 - Euler(rot1[:], "XYZ").to_matrix() @ (eye_to_center * scale1)

    def smooth(t):
        t = min(max(t, 0.0), 1.0)
        return t * t * (3 - 2 * t)

    def set_strap(eye=None, rot=None, s=1.0, k=0.0):
        """k = 0: the long string up to the handle. k = 1: a short loop left on the eyelet."""
        sp = strap.data.splines[0].bezier_points
        if eye is None:
            pts = pts0
        else:
            R = Euler(rot, "XYZ").to_matrix()
            mid = handle.lerp(eye, 0.35)
            mid.y = min(mid.y, -D / 2 - 0.14)
            mid.z += 0.06
            long_ = [eye, mid, handle]
            short = [eye, eye + R @ (Vector((-0.13, -0.01, 0.09)) * s), eye + R @ (Vector((-0.05, -0.01, 0.21)) * s)]
            pts = [strap_inv @ (a.lerp(b, k) + Vector((0, -0.005, 0))) for a, b in zip(long_, short)]
        for bp, p in zip(sp, pts):
            bp.co = p

    out.mkdir(parents=True, exist_ok=True)
    for f in range(1, frames + 1):
        # The floor shadow only shows once the case is close, so there is no smear while it is out of frame.
        for o in floor:
            o.hide_render = f < 15

        # The case: free fall, squash on landing, one small bounce.
        z, sxy, sz = 0.0, 1.0, 1.0
        if f < 18:
            t = (f - 1) / 17
            z = 6.5 * (1 - t * t)
        elif f < 22:
            k = math.sin(math.pi * (f - 18) / 4)
            sz, sxy = 1 - 0.09 * k, 1 + 0.045 * k
        elif f < 28:
            z = 0.16 * math.sin(math.pi * (f - 22) / 6)
        elif f < 31:
            k = math.sin(math.pi * (f - 28) / 3)
            sz, sxy = 1 - 0.03 * k, 1 + 0.015 * k
        case.location = (0, 0, z)
        case.scale = (sxy, sxy, sz)

        # The tag: jiggles on impact, comes off, tumbles down and forward, lands propped up.
        if f < 34:
            swing = 0.0 if f < 18 else 16 * math.exp(-(f - 18) / 5) * math.sin((f - 18) * 0.9)
            tg.location = e0
            tg.rotation_euler = (r0.x, r0.y + math.radians(swing), r0.z)
            tg.scale = (1, 1, 1)
            set_strap()
        else:
            u = (f - 34) / 22
            if u <= 1:
                fall = u * u                       # gravity
                fwd = 1 - (1 - u) ** 2             # pushed off the case, slowing
                eye = Vector((e0.x + (e1.x - e0.x) * smooth(u), e0.y + (e1.y - e0.y) * fwd, e0.z + (e1.z - e0.z) * fall))
                eye.z += 0.35 * math.sin(math.pi * min(u * 1.6, 1.0)) * (1 - u)  # a small hop as it leaves
                swing = 22 * math.sin(math.pi * u) * (1 - u * 0.4)
                rot = r0.lerp(rot1, smooth(u))
                s = 1 + (scale1 - 1) * smooth(u)
                k = smooth(u / 0.45)
            else:
                g = f - 56
                eye = e1.copy()
                eye.z += 0.07 * abs(math.sin(g * 0.55)) * math.exp(-g / 4)   # settles on the floor
                swing = -6 * math.exp(-g / 5) * math.sin(g * 0.7)
                rot = rot1
                s = scale1
                k = 1.0
            r = (rot.x, rot.y + math.radians(swing), rot.z)
            tg.location = eye
            tg.rotation_euler = r
            tg.scale = (s, s, s)
            set_strap(eye, r, s, k)
        if only and f not in only:
            continue
        sc.render.filepath = str(out / f"f{f:03d}.png")
        bpy.ops.render.render(write_still=True)


def apertus_mark(height=1.5, depth=0.14):
    """The red A from the HackApertus logo: a sharp Λ with a notch under the apex and flat-cut feet,
    extruded and softly bevelled. Measured off the logo (apex 27, notch 53, feet 116, feet 68-77 and
    127-136 px). Origin at the middle of the base, so it tilts from its feet."""
    m_red = mat("mark_red", (0.636, 0.027, 0.019, 1), rough=0.36, coat=0.5)
    k = height / 89.5
    outline = [(0, 89.5), (34.5, 0), (24.5, 0), (0, 63.5), (-24.5, 0), (-34.5, 0)]   # x, up
    verts = [(x * k, y, z * k) for y in (-depth / 2, depth / 2) for x, z in outline]
    n = len(outline)
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new("mark")
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new("mark", me)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bev = o.modifiers.new("bevel", "BEVEL")
    bev.width = 0.022
    bev.segments = 5
    bev.limit_method = "ANGLE"
    bev.harden_normals = True
    bpy.ops.object.shade_smooth()
    o.data.materials.append(m_red)
    return o, [o]


def run_launcher(rig, out, frames=30, only=None):
    """The chat button: a closed case with no tag. Hovering plays 1..N: the lid cracks open, the
    Apertus logo peeks out with its feet still inside, has a little look left and right, and settles.
    Leaving plays it backwards, so frame 1 is the resting button and frame N the held hover."""
    sc = bpy.context.scene
    case = rig["case"]
    for o in rig["tag_parts"] + list(rig["page"].children):
        o.hide_render = True
    mark, mark_parts = apertus_mark()
    mark.parent = case

    cam = sc.camera
    cam.data.lens = 70
    cam.location = (-3.0, -8.4, 3.4)
    target = Vector((0.04, 0, 1.32))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_y = sc.render.resolution_x

    def clamp(t):
        return min(max(t, 0.0), 1.0)

    def smooth(t):
        t = clamp(t)
        return t * t * (3 - 2 * t)

    def back_out(t, k=1.9):
        t = clamp(t) - 1
        return 1 + (k + 1) * t ** 3 + k * t ** 2

    out.mkdir(parents=True, exist_ok=True)
    z_in, z_peek = -0.2, H - 0.42
    for f in range(1, frames + 1):
        u = (f - 1) / (frames - 1)
        # the lid cracks open, a little past and back
        ang = 17 * back_out(u / 0.32, 1.3)
        rig["front"].rotation_euler = (math.radians(ang), 0, 0)
        # a small squash as it opens
        k = math.sin(math.pi * clamp(u / 0.3))
        case.scale = (1 + 0.025 * k, 1 + 0.025 * k, 1 - 0.04 * k)
        # the logo pops up to peek, then looks left and right and settles
        r = back_out((u - 0.14) / 0.4, 2.2)
        v = clamp((u - 0.5) / 0.5)
        look = math.sin(2 * math.pi * v) * (1 - v) ** 1.3
        mark.location = (0.04 * look, -0.12, z_in + (z_peek - z_in) * r)
        mark.rotation_euler = (0, math.radians(-8 * (1 - smooth((u - 0.14) / 0.4)) + 7 * look), 0)
        for o in mark_parts:
            o.hide_render = u < 0.1
        if only and f not in only:
            continue
        sc.render.filepath = str(out / f"f{f:03d}.png")
        bpy.ops.render.render(write_still=True)


def main():
    a = args()
    reset()
    stage(a.res, a.samples)
    rig = build(a.pose)
    sc = bpy.context.scene
    if a.launcher:
        only = {int(x) for x in a.only.split(",") if x}
        run_launcher(rig, Path(a.out), frames=a.frames, only=only)
        return
    if a.intro:
        run_intro(rig, Path(a.out))
        return
    if a.drop:
        only = {int(x) for x in a.only.split(",") if x}
        run_drop(rig, Path(a.out), only=only)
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
        if a.notag:
            # The start screen drops the case in, so its floor shadow is drawn in CSS instead.
            for o in rig["tag_parts"] + [o for o in bpy.data.objects if o.is_shadow_catcher]:
                o.hide_render = True
        if a.pose in ("logo", "icon"):
            shot(rig, a.pose)
        sc.render.filepath = str(Path(a.out).resolve())
        bpy.ops.render.render(write_still=True)


main()
