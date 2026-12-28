"""Step 2 of the page's 3D glasses, in Blender: rounds the sharp edges of the printed parts the way a real part has them, and unwraps them for
the shading picture that ao.cpp casts.
blender -b -P polish.py     out/parts.pkl -> out/polished.npz"""
import bpy, bmesh, math, os, pickle
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); D = pickle.load(open(os.path.join(H, 'out/parts.pkl'), 'rb'))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
ROUND = dict(body=(.22, 2), soft=(.35, 3), lens=(.22, 3), cell=(.12, 2), window=(.15, 2)); objs = []
TWIN = [n+'_R' for n in ('lens', 'cell', 'nose_piece', 'nose_pad', 'camera_pod', 'ear_tip')]             # the same part mirrored: drawn from the left one
for q in D['parts']:
    g = q['group']
    if g not in ROUND and g != 'pack' or q['name'].startswith('camera_glass') or q['name'] in TWIN: continue
    me = bpy.data.meshes.new(q['name']); me.from_pydata([tuple(map(float, v)) for v in q['v']], [], [tuple(map(int, f)) for f in q['f']]); o = bpy.data.objects.new(q['name'], me); sc.collection.objects.link(o)
    for n in 'ab': me.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-3); bmesh.ops.dissolve_degenerate(bm, dist=1e-3, edges=bm.edges)
    if g != 'pack': bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(.8), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    if g in ROUND: w, s = ROUND[g]; b = o.modifiers.new('b', 'BEVEL'); b.width = w; b.segments = s; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(24); b.use_clamp_overlap = True; b.miter_outer = 'MITER_ARC'; b.material = 1
    o.modifiers.new('t', 'TRIANGULATE'); objs.append(o)
dg = bpy.context.evaluated_depsgraph_get()
for o in objs: m = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.clear(); o.data = m; o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=.0006, area_weight=.3, scale_to_bounds=False); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=.0011); bpy.ops.object.mode_set(mode='OBJECT'); out = {}
for o in objs:
    m = o.data; n = len(m.loops); vi = np.empty(n, np.int32); m.loops.foreach_get('vertex_index', vi); co = np.empty(len(m.vertices)*3, np.float32); m.vertices.foreach_get('co', co); uv = np.empty(n*2, np.float32); m.uv_layers.active.data.foreach_get('uv', uv); mi = np.empty(len(m.polygons), np.int32); m.polygons.foreach_get('material_index', mi)
    out[o.name+'.v'] = co.reshape(-1, 3); out[o.name+'.f'] = vi.reshape(-1, 3); out[o.name+'.uv'] = uv.reshape(-1, 3, 2); out[o.name+'.r'] = mi
np.savez_compressed(os.path.join(H, 'out/polished.npz'), **out); print('triangles', sum(len(v) for k, v in out.items() if k.endswith('.f')))
