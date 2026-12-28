"""blender -b -P revb/render.py -- <view> [width] [samples] [body: black|bone] [out.png]
Views: hero front side top rear low exploded worn. Reads revb/out/mesh.json."""
import json, math, os, sys
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:]
VIEW = A[0]; W = int(A[1]) if len(A) > 1 else 900; SPP = int(A[2]) if len(A) > 2 else 48; BODY = A[3] if len(A) > 3 else "black"
OUTF = A[4] if len(A) > 4 else os.path.join(HERE, "out", "render_%s_%s.png" % (VIEW, BODY))
D = json.load(open(os.path.join(HERE, "out", "mesh.json")))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SPP; sc.cycles.use_denoising = False
sc.cycles.max_bounces = 8; sc.cycles.transparent_max_bounces = 24; sc.cycles.glossy_bounces = 4; sc.cycles.sample_clamp_indirect = 2.0
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.render.threads_mode = "FIXED"; sc.render.threads = 2
sc.view_settings.view_transform = "Filmic"; sc.view_settings.look = "Medium High Contrast"
S = 0.01


def mat(n, col, rough, spec=0.5, coat=0.0, metal=0.0):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.03; b.inputs["Metallic"].default_value = metal
    return m


def glass(n, tint=(1, 1, 1), ior=1.59, refl=1.0, dark=0.0):
    """Clear lens without refraction: Fresnel reflection over a (tinted) transparent body."""
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); mx = nt.nodes.new("ShaderNodeMixShader"); fr = nt.nodes.new("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = ior
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (*[c * (1 - dark) for c in tint], 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.01; gl.inputs["Color"].default_value = (refl, refl, refl, 1)
    nt.links.new(fr.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0])
    return m


black = BODY == "black"
bodycol = (0.012, 0.012, 0.013) if black else (0.78, 0.76, 0.70)
M = {"body": mat("body", bodycol, 0.36, 0.45),
     "soft": mat("soft", (0.02, 0.02, 0.02) if black else (0.045, 0.045, 0.045), 0.7, 0.25),
     "lens": glass("lens", (0.96, 0.985, 1.0), 1.59, 0.55),
     "cell": glass("cell", (0.93, 0.97, 0.95), 1.52, 0.5),
     "window": mat("window", (0.004, 0.004, 0.006), 0.04, 0.6, coat=1.0),
     "chip": mat("chip", (0.02, 0.02, 0.022), 0.45, 0.4),
     "metal": mat("metal", (0.55, 0.56, 0.58), 0.28, 0.5, metal=1.0)}
EX = 1.0 if VIEW == "exploded" else 0.0
lean = math.radians(D["meta"]["lean"]) if VIEW == "worn" else 0.0
EXTRA = float(os.environ.get("EXPOSE", "1.0"))
lz = D["meta"]["lean_z"]


def P(x, y, z):
    if lean:
        y, z = y * math.cos(lean) - (z - lz) * math.sin(lean), lz + y * math.sin(lean) + (z - lz) * math.cos(lean)
    return (x * S, -z * S, y * S)


zmin = 1e9
for g in D["parts"]:
    ex = [c * EX for c in g["ex"]]
    vs = [P(v[0] + ex[0], v[1] + ex[1], v[2] + ex[2]) for v in g["v"]]
    zmin = min(zmin, min(v[2] for v in vs))
    me = bpy.data.meshes.new(g["name"]); me.from_pydata(vs, [], g["f"]); me.update()
    o = bpy.data.objects.new(g["name"], me); sc.collection.objects.link(o); o.data.materials.append(M[g["group"]])
    if g["group"] in ("body", "soft"):
        ws = o.modifiers.new("w", "WELD"); ws.merge_threshold = 0.00002
        bv = o.modifiers.new("b", "BEVEL"); bv.width = 0.16 * S; bv.segments = 2; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(28); bv.harden_normals = False
        es = o.modifiers.new("e", "EDGE_SPLIT"); es.split_angle = math.radians(32)
        for pl in me.polygons: pl.use_smooth = True
    if g["group"] in ("lens", "cell", "metal"):
        for pl in me.polygons: pl.use_smooth = True
        es = o.modifiers.new("e", "EDGE_SPLIT"); es.split_angle = math.radians(40)


def light(loc, at, sx, sy, power, col=(1, 1, 1)):
    l = bpy.data.lights.new("l", "AREA"); l.shape = "RECTANGLE"; l.size = sx; l.size_y = sy; l.energy = power; l.color = col
    o = bpy.data.objects.new("l", l); o.location = loc; o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)


if VIEW == "worn":
    Bm = json.load(open(os.path.join(HERE, "out", "bust.json")))
    me = bpy.data.meshes.new("bust"); me.from_pydata([(v[0] * S, -v[2] * S, v[1] * S) for v in Bm["v"]], [], Bm["f"]); me.update()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for pl in me.polygons: pl.use_smooth = True
    o = bpy.data.objects.new("bust", me); sc.collection.objects.link(o); o.data.materials.append(mat("skin", (0.42, 0.42, 0.43), 0.55, 0.3))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.014, 0.014, 0.015, 1)
gm = mat("g", (0.010, 0.010, 0.011), 0.32, 0.4)
if VIEW != "worn":
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, zmin - 0.002)); bpy.context.object.data.materials.append(gm)
light((0.0, -1.2, 3.2), (0, 0.2, 0), 5.0, 0.9, 260)           # top strip: draws the line of light
light((-3.4, -1.6, 0.9), (0, 0.2, 0.1), 0.5, 2.6, 170)        # left edge
light((3.6, 0.6, 0.8), (0, 0.4, 0.1), 0.5, 2.6, 130)          # right edge
light((0, 3.4, 1.4), (0, 0.3, 0.1), 5.0, 0.5, 170)            # rim from behind
if VIEW in ("wing", "hinge", "inside", "rear"):
    light((0.5, 3.0, 2.0), (0, 0, 0), 3.0, 3.0, 420)
if VIEW in ("front", "side", "top"):
    light({"front": (0, -6, 1.6), "side": (6, -1.5, 1.6), "top": (0, -1.5, 6)}[VIEW], (0, 0.3, 0), 5.0, 2.0, 520)


def card(loc, at, sx, sy, strength, flip=False):
    """Gradient card, seen only in reflections: gives the lenses a soft sweep."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc); o = bpy.context.object; o.scale = (sx, sy, 1)
    o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("Z", "Y").to_euler()
    m = bpy.data.materials.new("card"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.15; ramp.color_ramp.elements[1].position = 1.0
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = strength
    nt.links.new(tc.outputs["UV"], sep.inputs[0]); nt.links.new(sep.outputs["X"], ramp.inputs[0]); nt.links.new(ramp.outputs[0], mul.inputs[0]); nt.links.new(mul.outputs[0], em.inputs["Strength"]); nt.links.new(em.outputs[0], out.inputs[0])
    o.data.materials.append(m); o.visible_camera = False; o.visible_diffuse = False


CARD = {"hero": ((4.6, -4.2, 2.2), (0, 0, 0.1), 6, 3, 0.9), "low": ((3.6, -5.2, 0.9), (0, 0, 0.1), 7, 3.5, 1.5), "front": ((0, -7, 3.2), (0, 0, 0.1), 6, 3.2, 1.2),
        "rear": ((-4, 5, 2.0), (0, 0, 0.1), 7, 4, 1.2), "side": ((9, -3, 2), (0.7, 0.5, 0), 6, 4, 1.0), "top": ((0, -3, 8), (0, 0.5, 0), 6, 5, 0.8),
        "exploded": ((4.2, -4.6, 1.4), (0, 0, 0.1), 7, 4, 1.3), "wing": ((-4, 5, 2.0), (0, 0, 0.1), 7, 4, 1.2), "hinge": ((-4, 5, 2.0), (0, 0, 0.1), 7, 4, 1.2), "inside": ((-4, 5, 2.0), (0, 0, 0.1), 7, 4, 1.2), "worn": ((4.6, -4.2, 2.2), (0, 0, 0.1), 6, 3, 0.9)}
card(*CARD[VIEW])
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
V = {"hero": ((-2.75, -4.05, 1.15), (0.16, 0.40, -0.04), 80, 0.58), "front": ((0, -9, 0.3), (0, 0, 0.0), 210, 0.42), "side": ((9, 0.5, 0.0), (0, 0.5, -0.06), 150, 0.42),
     "top": ((0.0, 0.47, 9), (0, 0.47, 0), 165, 0.86), "rear": ((2.6, 5.2, 1.5), (0, 0.35, -0.02), 72, 0.58), "low": ((-1.9, -4.2, 0.1), (0.0, 0.3, 0.03), 100, 0.5),
     "exploded": ((-4.6, -4.4, 3.1), (0.08, 0.5, -0.12), 84, 0.66), "wing": ((0.75, 1.35, 0.42), (0.02, -0.02, -0.08), 60, 0.7), "hinge": ((0.05, 1.15, 0.42), (0.58, -0.05, 0.03), 62, 0.7), "inside": ((0.0, 1.6, 0.25), (0, -0.12, 0.0), 40, 0.5), "worn": ((-3.4, -6.2, 0.35), (0.0, 0.55, -0.22), 88, 0.8), "wornf": ((0, -8.5, 0.1), (0, 0.5, -0.2), 110, 0.8)}
loc, at, fl, asp = V[VIEW]
co.location = loc; co.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); cam.lens = fl; cam.sensor_width = 36
sc.render.resolution_x = W; sc.render.resolution_y = int(W * asp); sc.render.filepath = OUTF; sc.render.image_settings.file_format = "PNG"
vl = sc.view_layers[0]                       # normals and positions for denoise.py
vl.use_pass_normal = vl.use_pass_position = True
sc.use_nodes = True
nt = sc.node_tree
nt.nodes.clear()
rl, cp, fo = (nt.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeComposite", "CompositorNodeOutputFile"))
nt.links.new(rl.outputs["Image"], cp.inputs[0])
fo.base_path = os.environ.get("GUIDE", "/tmp/nf_guide_b")
fo.format.file_format = "OPEN_EXR"
fo.format.color_depth = "32"
fo.format.exr_codec = "NONE"
fo.file_slots.clear()
for k in ("Normal", "Position"):
    fo.file_slots.new(k + "_")
    nt.links.new(rl.outputs[k], fo.inputs[-1])
bpy.ops.render.render(write_still=True)
