#!/usr/bin/env python3
"""Step 1 of the page's 3D glasses: everything in one frame, as triangles. The printed parts and lenses (hardware/cad/revb), both boards with
their real components (KiCad's STEP export), batteries, camera modules, screws.   Run `python3 -m revb.build mesh` in hardware/cad first.
python3 parts.py      -> out/parts.pkl, then polish.py (Blender), then glasses.py"""
import json, math, pathlib, pickle, subprocess, sys
import cadquery as cq
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.Quantity import Quantity_Color
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool
R = pathlib.Path(__file__).resolve().parents[2]; O = pathlib.Path(__file__).resolve().parent / 'out'; O.mkdir(exist_ok=True); CAD = R / 'hardware/cad'; sys.path.insert(0, str(CAD))
from nearfar import bought
from nearfar.geom import temple_loc
from revb import model as M
from revb.pb import B
p = B(); tp = M.temple_params(p); J = json.load(open(CAD / 'revb/out/mesh.json')); out = []

# ---- STEP with colours -------------------------------------------------------------------------------------------------------------
def step(f, tol=.02):
    doc = TDocStd_Document(TCollection_ExtendedString('x')); r = STEPCAFControl_Reader(); r.SetColorMode(True); r.SetNameMode(True); r.ReadFile(str(f)); r.Transfer(doc); res = []
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    def name(l): n = TDataStd_Name(); return n.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), n) else ''
    def col(s, d):
        c = Quantity_Color()
        for t in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
            if ct.GetColor(s, t, c): return (c.Red(), c.Green(), c.Blue())
        return d
    def leaf(l, loc):
        sh = st.GetShape_s(l); BRepMesh_IncrementalMesh(sh, tol, False, .35, True); V, F, C = [], [], []; e = TopExp_Explorer(sh, TopAbs_SOLID); bodies = []
        while e.More(): bodies.append(e.Current()); e.Next()
        for b in bodies or [sh]:
            cb = col(b, col(sh, None)); x = TopExp_Explorer(b, TopAbs_FACE)
            while x.More():
                fc = TopoDS.Face_s(x.Current()); L = TopLoc_Location(); t = BRep_Tool.Triangulation_s(fc, L)
                if t is not None:
                    T = loc.Transformation().Multiplied(L.Transformation()); n = len(V)
                    for i in range(1, t.NbNodes()+1): q = t.Node(i).Transformed(T); V.append((q.X(), q.Y(), q.Z()))
                    rev = fc.Orientation() == TopAbs_REVERSED; c = col(fc, cb) or (.5, .5, .5)
                    for i in range(1, t.NbTriangles()+1): a, b2, d = t.Triangle(i).Get(); F.append((n+a-1, n+(d if rev else b2)-1, n+(b2 if rev else d)-1)); C.append(c)
                x.Next()
        if F: res.append((name(l), np.array(V), np.array(F), np.array(C)))
    def walk(l, loc):
        if st.IsReference_s(l): d = TDF_Label(); st.GetReferredShape_s(l, d); return walk(d, loc.Multiplied(st.GetLocation_s(l)))
        if st.IsAssembly_s(l):
            q = TDF_LabelSequence(); st.GetComponents_s(l, q); [walk(q.Value(i), loc) for i in range(1, q.Length()+1)]; return
        leaf(l, loc)
    q = TDF_LabelSequence(); st.GetFreeShapes(q); [walk(q.Value(i), TopLoc_Location()) for i in range(1, q.Length()+1)]; return res
def board(n):
    f = O / (n + '.step'); subprocess.run(['kicad-cli', 'pcb', 'export', 'step', '--force', '--subst-models', '-o', str(f), str(R / {'core': 'hardware/core/core.kicad_pcb', 'front': 'hardware/front_revb/front.kicad_pcb'}[n])], check=True, capture_output=True); return step(f)
TIN, GOLD = (.40, .40, .39, 1.), (.86, .60, .27, 1.)
def paint(name, V, F, C):
    """KiCad's colours in linear light, last number: metal or not. Parts without a colour are tin; the ends of capacitors and resistors too."""
    o = np.zeros((len(F), 4))
    for i, c in enumerate(C):
        r, g, b = c
        if abs(r-.5)+abs(g-.5)+abs(b-.5) < .02 or (abs(r-.55) < .02 and abs(b-.54) < .02): o[i] = TIN
        elif r > .6 and b < .2: o[i] = GOLD
        elif abs(r-.71) < .03 and b > .6: o[i] = (.5, .5, .49, 0)                 # print on resistors
        else: o[i] = (max(r, .012), max(g, .012), max(b, .013), 0)
    if name.startswith('C_'):                                                    # ceramic: brown body between tin ends
        c = V[F].mean(1); a = np.argmax(np.ptp(V[:, :2], axis=0)); m = (V[:, a].min()+V[:, a].max())/2; h = np.ptp(V[:, a])/2; o[:] = (.23, .135, .07, 0); o[abs(c[:, a]-m) > h*.52] = TIN
    if name.startswith('R_') : c = V[F].mean(1); a = np.argmax(np.ptp(V[:, :2], axis=0)); m = (V[:, a].min()+V[:, a].max())/2; h = np.ptp(V[:, a])/2; o[abs(c[:, a]-m) > h*.60] = TIN
    if name.startswith('ANT'): o[:] = (.62, .60, .55, 0)
    return o
def merge(l):
    V, F, C, n = [], [], [], 0
    for v, f, c in l: V.append(v); F.append(f+n); C.append(c); n += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(C)
def solid(s, tol=.02, ang=.25):
    V, F = [], []
    for q in s.solids().vals(): v, t = q.tessellate(tol, ang); n = len(V); V += [(a.x, a.y, a.z) for a in v]; F += [(a+n, b+n, c+n) for a, b, c in t]
    return np.array(V, float), np.array(F)
def add(name, group, V, F, C=None, **k): out.append(dict(name=name, group=group, v=np.asarray(V, float), f=np.asarray(F), c=C, **k))

# ---- from the CAD
for q in J['parts']:
    if q['name'].startswith(('flap_', 'camera_L', 'camera_R', 'depth_sensor')): continue
    add(q['name'], q['group'], q['v'], q['f'])
# ---- temple space, both sides
L = temple_loc(tp).wrapped.Transformation(); T = np.array([[L.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
def temple(V, side): w = V@T[:, :3].T+T[:, 3]; return w*np.array([side, 1, 1])
def flip(F): return F[:, ::-1]
# ---- main board in the right temple: component side J1 towards the head
a, b = bought.core_x(tp); core = board('core'); z1 = bought.tz(tp, tp.core_s0); th = max(v[:, 2].max() for n, v, f, c in core if 'PCB' in n)
def core_at(V): return temple(np.stack([a-(V[:, 2]-th), V[:, 1]+100+tp.core[0]/2, z1-(V[:, 0]-100)], 1), -1)
parts = [(core_at(v), f, paint(n, v, f, c)) for n, v, f, c in core if 'PCB' not in n]; v, f, c = merge(parts); add('core_parts', 'chips', v, f, c)
for n, v, f, c in core:
    if 'PCB' in n:
        uv = np.stack([(v[:, 0]-v[:, 0].min())/np.ptp(v[:, 0]), (v[:, 1]-v[:, 1].min())/np.ptp(v[:, 1])], 1); add('core_board', 'pcb', core_at(v), f, uv=uv, top=v[:, 2] > th/2)
# ---- parts on the flex, in the flat drawing; glasses.py puts them on the folded one
flex = []
for n, v, f, c in board('front'):
    if 'PCB' in n: continue
    v = v+np.array([-100, 100, -.045]); m = (v[:, :2].min(0)+v[:, :2].max(0))/2; flex.append(dict(name=n, at=m, v=v-np.array([*m, 0]), f=f, c=paint(n, v, f, c)))
# ---- batteries: 501235, a pouch with its seam and the little protection board under yellow tape
t, h, l = tp.cell; x0 = -tp.t_w/2+tp.t_lid+.3; z = bought.tz(tp, tp.cell_s0)
pack = cq.Workplane('XY').box(t, h, l-3.4, centered=(False, True, False)).edges('|Z').fillet(1.5).faces('<Z').edges().fillet(1.0).translate((x0, 0, z-l))
tape = cq.Workplane('XY').box(t-1.2, h-.8, 3.4, centered=(False, True, False)).edges('|Z').fillet(.5).translate((x0+.5, 0, z-3.5))
def wire(y0, y1, r=.42):
    pts = [(x0+t*.45, y0, z-.3), (x0+t*.5, y0*1.1, z+2.0), (x0+t*.66, (y0+y1)/2, z+4.4), (x0+t*.8, y1, z+7.0)]; w = cq.Workplane('XY', origin=pts[0]).circle(r).sweep(cq.Workplane('XY').add(cq.Edge.makeSpline([cq.Vector(*q) for q in pts])).wire() if False else cq.Workplane(obj=cq.Wire.assembleEdges([cq.Edge.makeSpline([cq.Vector(*q) for q in pts])]))); return w
for sd, s in (('L', 1), ('R', -1)):
    v, f = solid(pack, .015, .16); uv = np.stack([(z-v[:, 2])/l, (v[:, 1]+h/2)/h], 1); w = temple(v, s); add('cell_pack_'+sd, 'pack', w, f if s > 0 else flip(f), uv=uv if s < 0 else uv, side=(v[:, 0] > x0+t/2))
    P = []
    for q, col in ((tape, (.62, .33, .035, 0)), (wire(2.6, 3.4), (.42, .012, .010, 0)), (wire(-2.6, -1.6), (.012, .012, .013, 0))):
        v, f = solid(q, .02, .3); P.append((temple(v, s), f if s > 0 else flip(f), np.tile(col, (len(f), 1))))
    add('cell_parts_'+sd, 'chips', *merge(P))
# ---- camera modules: holder, barrel, lens, tail, connector
C0, d, tt, ll = M.cam_frame(p); b0 = -(p.cam_h-p.cam_ep_depth); hd = p.cam_head/2; fr = np.stack([tt, ll, d], 1)
def cam(V): return V@fr.T+C0
hold = cq.Workplane('XY').box(2*hd, 2*hd, 1.6, centered=(True, True, False)).edges('|Z').fillet(.35).faces('>Z').edges().chamfer(.12).translate((0, 0, b0))
bar = cq.Workplane('XY').circle(2.0).extrude(p.cam_ep_depth-b0-1.5).faces('>Z').chamfer(.18).faces('>Z').workplane().circle(1.25).cutBlind(-.32).translate((0, 0, b0+1.5))
ring = cq.Workplane('XY').circle(1.62).circle(1.38).extrude(.05).translate((0, 0, p.cam_ep_depth))
tail = cq.Workplane('XY').box(p.cam_conn-hd+.2, 5.0, .2, centered=(False, True, False)).translate((hd-.1, 0, b0+.05))
end = cq.Workplane('XY').box(p.cam_end[0], p.cam_end[1], .42, centered=(True, True, False)).edges('|Z').fillet(.3).translate((p.cam_conn, 0, b0))
plug = cq.Workplane('XY').box(3.0, 7.0, .7, centered=(True, True, False)).edges('|Z').chamfer(.2).translate((p.cam_conn, 0, b0-.72))
glass = cq.Workplane('XY').sphere(2.1).translate((0, 0, -2.1+.35)).intersect(cq.Workplane('XY').circle(1.25).extrude(3)).translate((0, 0, p.cam_ep_depth-.42))
hand = np.linalg.det(fr) > 0
for sd, s in (('L', 1), ('R', -1)):
    ok = (s > 0) == hand; P = []
    for q, col in ((hold, (.016, .016, .017, 0)), (bar, (.010, .010, .011, 0)), (ring, (.55, .55, .54, 1)), (tail, (.27, .105, .022, 0)), (end, (.20, .075, .016, 0)), (plug, (.012, .012, .013, 0))): v, f = solid(q, .012, .16); P.append((cam(v)*[s, 1, 1], f if ok else flip(f), np.tile(col, (len(f), 1))))
    add('camera_'+sd, 'chips', *merge(P)); v, f = solid(glass, .006, .1); add('camera_glass_'+sd, 'window', cam(v)*[s, 1, 1], f if ok else flip(f))
# ---- one screw M1.6 x 5, DIN 965, and where the 13 sit: head face, direction
pr = [(0, 0), (1.42, 0), (1.5, .06), (1.5, .16), (.80, .86)]; y = .95
while y < 4.6: pr += [(.80, y), (.80, y+.05), (.655, y+.17), (.655, y+.22)]; y += .35
pr += [(.80, 4.75), (.55, 5.0), (0, 5.0)]
scr = cq.Workplane('XZ').polyline(pr).close().revolve(360, (0, 0, 0), (0, 1, 0))
if scr.val().BoundingBox().zmax < 1: scr = scr.rotate((0, 0, 0), (1, 0, 0), 180)
cross = cq.Workplane('XY').rect(1.75, .36).extrude(.62, taper=14).union(cq.Workplane('XY').rect(.36, 1.75).extrude(.62, taper=14))
scr = scr.cut(cross); v, f = solid(scr, .012, .24); add('screw', 'steel', v, f); at = []
for x, y in p.plate_screws: at.append(('plate', [x, y, p.z_rear-.02], [0, 0, 1]))
for s in (1, -1):
    for x, y in p.wing_screws: at.append(('nose', [s*x, y, p.z_rear-p.arm_t+.1], [0, 0, 1]))
    for x, y in p.pod_screws: at.append(('pod', [s*x, y, p.z_rear-1.0], [0, 0, 1]))
    y, zz = tp.lid_screw; q = temple(np.array([[-tp.t_w/2, y, zz], [-tp.t_w/2+1, y, zz]]), s); at.append(('lid', q[0].tolist(), (q[1]-q[0]).tolist())); print('lid screw', q[0].round(1))
assert len(at) == 13
pickle.dump(dict(meta=J['meta'], parts=out, flex=flex, screws=at), open(O / 'parts.pkl', 'wb'))
for q in out: print('%-18s %-7s %6d tri' % (q['name'], q['group'], len(q['f'])), q['v'].min(0).round(1), q['v'].max(0).round(1))
print(len(flex), 'parts on the flex,', sum(len(q['f']) for q in flex), 'triangles')
