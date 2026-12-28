"""Blender 4.0: blender -b -P render.py -- <view> [width] [samples]
Views: hero front side inner top exploded section worn dock phantom rig optics. Reads assembly/mesh, writes renders/<view>.png"""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(HERE, "assembly", "mesh")
A = sys.argv[sys.argv.index("--") + 1:]
VIEW = A[0]
W = int(A[1]) if len(A) > 1 else 1200
SPP = int(A[2]) if len(A) > 2 else 24
META = json.load(open(os.path.join(MD, "meta.json")))
S = 0.01                                    # 1 unit = 100 mm

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SPP
sc.cycles.use_denoising = False              # this build has no denoiser: use enough samples
sc.cycles.max_bounces = 6
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 3
sc.cycles.transparent_max_bounces = 24
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.cycles.sample_clamp_indirect = 1.0
sc.cycles.sample_clamp_direct = 6.0
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.005             # black parts are dark: a loose limit stops them too early and leaves grain
sc.cycles.adaptive_min_samples = min(32, SPP)
sc.render.threads_mode = "FIXED"
sc.render.threads = 2
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"


def mat(name, col, rough=0.5, metal=0.0, spec=0.5, trans=0.0, ior=1.49, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    b.inputs["Alpha"].default_value = alpha
    return m


def lens(name, tint, ior, extra=0.0):
    """Clear plastic or glass without refraction: Fresnel reflection over a transparent body. Quiet and fast."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o, mx, fr, gl, tr = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeFresnel", "ShaderNodeBsdfGlossy", "ShaderNodeBsdfTransparent"))
    fr.inputs["IOR"].default_value = ior + extra
    gl.inputs["Roughness"].default_value = 0.02
    tr.inputs["Color"].default_value = (*tint, 1)
    ge, ma = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeMath")          # only the entry face reflects: there is no refraction here
    ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value = -1.0
    ma.inputs[2].default_value = 1.0
    mu = nt.nodes.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"
    nt.links.new(ge.outputs["Backfacing"], ma.inputs[0])
    nt.links.new(ma.outputs[0], mu.inputs[0])
    nt.links.new(fr.outputs[0], mu.inputs[1])
    nt.links.new(mu.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o.inputs[0])
    return m


def layered(name, col, rough):
    """Printed plastic: matt black with a trace of layer lines."""
    m = mat(name, col, rough, spec=0.42)
    nt = m.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 900
    n.inputs["Detail"].default_value = 1
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.05
    b.inputs["Distance"].default_value = 0.002
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


BLACK = (0.011, 0.011, 0.0105)
M = {"ASA": layered("asa", BLACK, 0.44), "PA-CF": layered("pacf", (0.02, 0.02, 0.02), 0.6), "TPU": mat("tpu", (0.016, 0.016, 0.0155), 0.62, spec=0.3), "PMMA": lens("pmma", (0.93, 0.955, 0.965), 1.49),
     "steel": mat("steel", (0.62, 0.62, 0.63), 0.22, 1.0), "flex": mat("flex", (0.035, 0.032, 0.028), 0.35), "FR4": mat("fr4", (0.02, 0.02, 0.02), 0.4), "module": mat("module", (0.03, 0.03, 0.03), 0.25), "acrylic": mat("filter", (0.02, 0.003, 0.006), 0.06),
     "led": mat("led", (0.85, 0.82, 0.7), 0.3), "ic": mat("ic", (0.02, 0.02, 0.02), 0.3), "cell": mat("cell", (0.55, 0.56, 0.58), 0.32, 0.7), "board": mat("board", (0.012, 0.012, 0.012), 0.3), "PETG": mat("orange", (1.0, 0.16, 0.012), 0.42), "PLA": mat("pla", (0.36, 0.352, 0.335), 0.6, spec=0.3),
     "glass": lens("glass", (0.9, 0.92, 0.93), 1.52, 0.3), "gloss": mat("gloss", (0.003, 0.003, 0.003), 0.10, spec=0.55), "PLATE": lens("plate", (0.965, 0.98, 0.985), 1.06), "black_steel": mat("blk", (0.05, 0.05, 0.05), 0.35, 0.9), "head": mat("head", (0.30, 0.29, 0.275), 0.62, spec=0.25), "eye": mat("eye", (0.55, 0.54, 0.52), 0.15)}


def read_stl(path):
    """Binary STL with welded vertices (the add-on needs numpy, which this Blender build lacks)."""
    raw = open(path, "rb").read()
    n = struct.unpack_from("<I", raw, 80)[0]
    ids, v, f = {}, [], []
    for q in struct.iter_unpack("<12fH", raw[84:84 + 50 * n]):
        t = []
        for k in (3, 6, 9):
            p = (round(q[k], 4), round(q[k + 1], 4), round(q[k + 2], 4))
            i = ids.get(p)
            if i is None:
                i = ids[p] = len(v)
                v.append(p)
            t.append(i)
        if t[0] != t[1] and t[1] != t[2] and t[0] != t[2]:
            f.append(t)
    me = bpy.data.meshes.new(os.path.basename(path))
    me.from_pydata(v, [], f)
    me.update()
    return me


def load(name, m, off=(0, 0, 0), T=None):
    o = bpy.data.objects.new(name, read_stl(os.path.join(MD, name + ".stl")))
    sc.collection.objects.link(o)
    # model: x left, y up, z forward  ->  Blender: x left, -y forward, z up
    B = Matrix(((S, 0, 0, off[0] * S), (0, 0, -S, -off[2] * S), (0, S, 0, off[1] * S), (0, 0, 0, 1)))
    o.matrix_world = B @ T if T else B
    o.data.materials.clear()
    o.data.materials.append(M[m])
    for f in o.data.polygons:
        f.use_smooth = True
    o.data.use_auto_smooth = True
    o.data.auto_smooth_angle = math.radians(22)
    if m == "head":
        o.data.auto_smooth_angle = math.radians(80)
    if m in ("ASA", "PETG", "PLA", "TPU", "PA-CF"):                       # a hair of edge radius catches the light like a real print
        b = o.modifiers.new("edge", "BEVEL")
        b.width = 0.12
        b.segments = 2
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(28)
        b.harden_normals = True
    return o


def light(kind, loc, rot, size, power, col=(1, 1, 1), sy=None):
    d = bpy.data.lights.new("l", "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size, sy or size
    d.energy = power
    d.color = col
    o = bpy.data.objects.new("l", d)
    o.location = loc
    sc.collection.objects.link(o)
    v = Vector(rot) - Vector(loc)
    o.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    return o


def world(c, k=1.0):
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*c, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = k


def ground(z, col, rough=0.5):
    me = bpy.data.meshes.new("g")
    R = 60
    pr = [(-R, -6 * 3), (R, -18), (R, 6), (-R, 6)]
    v, f = [], []
    prof = [(-18, z), (4.5, z)] + [(4.5 + 3 * math.sin(a), z + 3 - 3 * math.cos(a)) for a in [math.pi / 2 * i / 15 for i in range(1, 16)]] + [(7.5, z + 30)]
    for y, zz in prof:
        v += [(-R, y, zz), (R, y, zz)]
    for i in range(len(prof) - 1):
        f.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new("ground", me)
    sc.collection.objects.link(o)
    for q in me.polygons:
        q.use_smooth = True
    m = mat("ground", col, rough, spec=0.3)
    me.materials.append(m)
    return o


def cam(loc, at, lens=85, ortho=None):
    d = bpy.data.cameras.new("c")
    if ortho:
        d.type = "ORTHO"
        d.ortho_scale = ortho
    d.lens = lens
    d.clip_end = 1000
    o = bpy.data.objects.new("c", d)
    sc.collection.objects.link(o)
    o.location = loc
    v = Vector(at) - Vector(loc)
    o.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    return o


def shown(n, explode=0.0):
    """One part with its render material; every view goes through here so that they agree."""
    q = META[n]
    off = [v * explode for v in q["off"]]
    if n.startswith("border"):
        off[2] += 0.985                                                 # shown at the front face of the window
    return load(n, "PLATE" if n.startswith("plate_") else "black_steel" if n.startswith("screw_") else q["mat"], off)


def glasses(explode=0.0, skip=(), sets=(None,)):
    return {n: shown(n, explode) for n, q in META.items() if q.get("set") in sets and not any(n.startswith(s) for s in skip)}


def studio(bg, z, key=100, desk=True, sky=(0.27, 0.264, 0.25)):
    """Black on warm grey: broad strips draw the edges, a pool of light on the desk shows in the gloss of the windows."""
    if desk:
        ground(z, bg, 0.6)
        light("p", (2.6, -5.2, 3.0), (1.9, -4.4, z), 2.4, key * 1.2, sy=1.4)      # pool in front, mirrored by the windows
    light("k", (-4.6, -4.2, 4.4), (0, -0.1, 0), 3.4, key * 3.4, sy=1.8)            # key, from above and the wearer's right
    light("t", (0.6, 3.4, 4.6), (0, 0, 0), 5.5, key * 6.0, sy=1.3)                 # back strip: the upper edges
    light("r", (5.0, -1.6, 1.4), (0, 0, 0), 0.9, key * 2.6, sy=3.4)                # side strip
    light("f", (2.5, -8, -0.6 if not desk else 0.9), (0, 0, 0.0), 5.0, key * 0.7, sy=0.8)
    world((0.075, 0.074, 0.071) if desk else sky, 1.0)


def settle(objs):
    """Set the glasses down on the desk: turn about x until the front rim and the ear tips touch, return the level."""
    pts = [o.matrix_world @ v.co for n, o in objs.items() if n.startswith(("front_b", "ear_tip", "camera_mount")) for v in o.data.vertices]
    a = 0.0
    for _ in range(30):
        c, s = math.cos(a), math.sin(a)
        f = min(p.y * s + p.z * c for p in pts if p.y < 0.1)
        r = min(p.y * s + p.z * c for p in pts if p.y > 0.7)
        a += (f - r) / 1.2
    R = Matrix.Rotation(a, 4, "X")
    for o in objs.values():
        o.matrix_world = R @ o.matrix_world
    c, s = math.cos(a), math.sin(a)
    return min(p.y * s + p.z * c for p in pts)


def rotated(objs, R):
    for o in objs:
        o.matrix_world = R @ o.matrix_world


ratio = 0.62
DARK = (0.105, 0.102, 0.097)
PAPER = (0.80, 0.79, 0.765)
sc.render.film_transparent = False
z_desk = -0.262
if VIEW == "hero":
    z = settle(glasses())
    studio(DARK, z, 100)
    cam((-2.9, -5.6, 1.75), (0.03, 0.30, -0.02), 100)
elif VIEW == "front":
    glasses()
    studio(DARK, z_desk - 4, 100, desk=False)
    light("w", (-3.0, -7.5, 3.5), (0, 0, 0), 5.0, 260, sy=2.0)
    cam((0, -9, 0.03), (0, 0, 0.03), ortho=1.72)
    ratio = 0.42
elif VIEW == "side":
    glasses(skip=("temple_left", "ear_tip_short_L"))
    studio(DARK, z_desk - 4, 62, desk=False)
    light("s", (-6, -0.4, 2.6), (-0.7, 0.4, 0), 3.5, 150, sy=1.2)
    cam((-9, 0.48, 0.0), (0, 0.48, 0.0), ortho=1.75)
    ratio = 0.42
elif VIEW == "inner":
    glasses()
    studio(DARK, z_desk - 4, 62, desk=False)
    light("b", (0.5, 5.5, 2.2), (0, -0.2, 0), 2.6, 90, sy=1.6)
    light("b2", (-2.6, 4.0, -0.6), (0, -0.2, 0), 1.6, 40, sy=1.6)
    cam((-1.35, 4.6, 1.15), (0.02, -0.02, -0.02), 105)
elif VIEW == "eye":
    glasses(skip=("temple_", "ear_tip", "cell", "core", "screw_lid", "screw_key", "flex_tail", "flex_bend"))
    studio(DARK, z_desk - 4, 62, desk=False)
    light("b", (0.5, 5.5, 2.2), (0, -0.2, 0), 2.6, 90, sy=1.6)
    cam((1.6, 4.2, 0.7), (0.42, -0.10, -0.03), 170)
elif VIEW == "top":
    glasses()
    studio(DARK, z_desk - 4, 62, desk=False)
    cam((0, 0.42, 9), (0, 0.42, 0), ortho=1.75)
    ratio = 0.8
elif VIEW == "exploded":
    obs = glasses(1.0)
    studio(PAPER, -4.0, 100, desk=False)
    light("f2", (-5, -4, 1), (0, 0, 0), 4, 200, sy=4)
    world((0.55, 0.545, 0.53), 1.0)
    world((0.80, 0.79, 0.765), 0.9)
    co = cam((-5.4, -5.6, 3.6), (-0.10, 0.22, 0.03), 99)
    ratio = 0.66
    sc.render.resolution_x, sc.render.resolution_y = W, int(W * ratio)
    bpy.context.view_layer.update()
    pts = [c for o in obs.values() for v in o.bound_box for c in o.matrix_world @ Vector(v)]
    loc, _ = co.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), pts)      # everything in the picture, with a margin
    co.location = loc - (co.matrix_world.to_quaternion() @ Vector((0, 0, -1))) * 0.45
elif VIEW in ("section", "section_lens"):
    obs = glasses()
    cut = bpy.data.meshes.new("cut")
    x0 = 0.335 if VIEW == "section" else 0.335
    v = [(x0, -5, -5), (9, -5, -5), (9, 9, -5), (x0, 9, -5), (x0, -5, 5), (9, -5, 5), (9, 9, 5), (x0, 9, 5)]
    cut.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    co = bpy.data.objects.new("cut", cut)
    sc.collection.objects.link(co)
    co.hide_render = True
    faces = {"ASA": (0.20, 0.195, 0.19), "TPU": (0.16, 0.16, 0.155), "PMMA": (0.45, 0.62, 0.68), "steel": (0.55, 0.55, 0.56), "flex": (0.8, 0.30, 0.03), "PA-CF": (0.2, 0.2, 0.2)}
    for n, o in obs.items():
        m = META[n]["mat"]
        for q in list(o.modifiers):
            o.modifiers.remove(q)
        b = o.modifiers.new("b", "BOOLEAN")
        b.operation = "DIFFERENCE"
        b.solver = "EXACT"
        b.object = co
        if m == "PMMA":
            o.data.materials[0] = mat("sect_pmma", (0.45, 0.62, 0.68), 0.25)
        elif m in ("flex",):
            o.data.materials[0] = mat("sect_flex", (0.9, 0.25, 0.02), 0.4)
        elif m == "ASA":
            o.data.materials[0] = mat("sect_asa_" + n, (0.10, 0.098, 0.095), 0.5)
    studio(PAPER, -4, 40, desk=False)
    world((0.80, 0.79, 0.765), 0.8)
    light("s", (6, -2, 2.4), (0.3, 0, 0), 3.5, 70, sy=3)
    cam((9, -0.10, 0.03), (0, -0.10, 0.03), ortho=0.56)
    ratio = 0.95
elif VIEW == "worn":
    glasses()
    load("head", "head")
    studio(DARK, -4, 80, desk=False, sky=(0.06, 0.059, 0.056))
    cam((-3.4, -5.4, 0.9), (0.0, 0.35, -0.05), 88)
    ratio = 0.8
elif VIEW == "dock":
    want = ("temple_right_shell", "temple_right_lid", "dock_clip", "dock_cover", "dock_latch", "ear_tip_short_R", "front_body", "front_bezel", "nose_pad_S_L", "nose_pad_S_R", "camera_mount_L", "camera_mount_R", "temple_left_shell", "temple_left_lid", "ear_tip_short_L", "plate_front_L", "plate_front_R", "plate_rear_L", "plate_rear_R", "cover_window_L", "cover_window_R", "border_print_L", "border_print_R")
    z = settle({n: shown(n) for n in want})
    studio(DARK, z - 0.12, 100)
    light("s", (-5, 1.5, 2.0), (-0.7, 0.4, 0), 2.5, 120, sy=1.4)
    cam((-4.6, -2.6, 1.5), (-0.56, 0.36, -0.03), 98)
elif VIEW == "phantom":
    glasses(sets=(None, "phantom"))
    studio(DARK, -0.501, 80, desk=False, sky=(0.12, 0.118, 0.112))
    light("b", (1.5, 5.5, 3.2), (0, 0.2, 0), 2.6, 150, sy=1.6)
    cam((-2.6, 5.4, 2.5), (0.0, 0.30, -0.18), 92)
    ratio = 0.75
elif VIEW == "rig":
    glasses(sets=("rig",))
    studio(DARK, -0.501, 80, desk=False, sky=(0.12, 0.118, 0.112))
    light("b", (1.5, 5.5, 3.2), (0, 0.2, 0), 2.6, 150, sy=1.6)
    cam((2.6, 4.6, 1.6), (0.32, 0.12, -0.14), 110)
    ratio = 0.75
sc.render.resolution_x = W
sc.render.resolution_y = int(W * ratio)
os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)
sc.render.filepath = os.path.join(HERE, "renders", VIEW + ".png")
if os.environ.get("REGION"):                  # x0,x1,y0,y1 as fractions: quick test of a detail at full size
    r = sc.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (float(v) for v in os.environ["REGION"].split(","))
    r.filepath = "/tmp/region.png"
vl = sc.view_layers[0]                       # normals and positions for denoise.py
vl.use_pass_normal = vl.use_pass_position = True
sc.use_nodes = True
nt = sc.node_tree
nt.nodes.clear()
rl, cp, fo = (nt.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeComposite", "CompositorNodeOutputFile"))
nt.links.new(rl.outputs["Image"], cp.inputs[0])
fo.base_path = "/tmp/nf_guide"
fo.format.file_format = "OPEN_EXR"
fo.format.color_depth = "32"
fo.format.exr_codec = "NONE"                # plain scan lines: denoise.py reads them without a library
fo.file_slots.clear()
for k in ("Normal", "Position"):
    fo.file_slots.new(k + "_")
    nt.links.new(rl.outputs[k], fo.inputs[-1])
bpy.ops.render.render(write_still=True)
