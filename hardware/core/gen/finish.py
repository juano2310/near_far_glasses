#!/usr/bin/python3.12
"""placed board + build/routes.json -> hardware/core/core.kicad_pcb: traces, supply areas, ground pours and stitching, teardrops, fiducials, legend, stack"""
import sys, json, math, pathlib, pcbnew
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); ROOT = HERE.parent
from nfpcb import *; from gen_board import RULES, CLASSES, PAT, F, I1, I2, I3, I4, BK, ALL; from place import W, H, ZONE; import planes, pour, prj, stackup, legend as LG
from shapely.geometry import Point, Polygon, LineString, box as sbox
class Q(B):
    def __init__(s, path): s.b = pcbnew.LoadBoard(str(path)); s.sync()
    def sync(s): s.nets = {str(k): v for k, v in s.b.GetNetsByName().items() if str(k)}; s.fp = {f.GetReference(): f for f in s.b.GetFootprints()}
b = Q(ROOT/"build/placed.kicad_pcb"); full = {n.split("/")[-1]: n for n in b.nets}; r = json.load(open(HERE/"routes.json"))
for n, l, w, x1, y1, x2, y2 in r["seg"]: b.track(n, b.b.GetLayerID(l), w, (x1, y1), (x2, y2), lock=False)
for n, x, y in r["via"]: b.via(n, x, y, lock=False)
print("routed:", len(r["seg"]), "segments,", len(r["via"]), "vias")
def prune():
    """a run that ends in the air is cut back to its last branch, or taken away"""
    n = 0
    while True:
        T = list(b.b.GetTracks()); PD = [q for f in b.b.GetFootprints() for q in f.Pads()]; bad = 0
        for t in T:
            if t.GetClass() == "PCB_VIA": continue
            same = [o for o in T if o.m_Uuid.AsString() != t.m_Uuid.AsString() and o.GetNetCode() == t.GetNetCode() and (o.GetClass() == "PCB_VIA" or o.GetLayer() == t.GetLayer())]; pads = [q for q in PD if q.GetNetCode() == t.GetNetCode() and q.IsOnLayer(t.GetLayer())]
            for e, z in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
                if any(o.HitTest(e) for o in same) or any(q.HitTest(e) for q in pads): continue
                J = [p for o in same for p in ((o.GetPosition(),) if o.GetClass() == "PCB_VIA" else (o.GetStart(), o.GetEnd())) if t.HitTest(p, -mm(0.04)) and p != z]
                if J: p = min(J, key=lambda p: math.hypot(p.x-e.x, p.y-e.y)); (t.SetStart if e == t.GetStart() else t.SetEnd)(pcbnew.VECTOR2I(p.x, p.y))
                else: b.b.Delete(t)
                bad += 1; break
            if bad: break
        n += bad
        if not bad: return n
print("loose ends removed", prune())
# ---- supply areas on layer 4, ground everywhere else
for n, q in planes.NETS.items(): b.zone(full[n], [I3], q, n+" rail", clear=0.12, minw=0.12, prio=5, thermal=(0.12, 0.2))
e = 0.2; gz = [(e, e), (ZONE, e), (ZONE, H-e), (e, H-e)]
b.zone("GND", [F, BK], gz, "GND pour outer", clear=0.12, minw=0.12, prio=0, thermal=(0.12, 0.15)); b.zone("GND", [I2, I3], gz, "GND pour inner", clear=0.12, minw=0.12, prio=0)
TMP = "/tmp/w/core_stage.kicad_pcb"
def stage(): b.b.Save(TMP); b.b = pcbnew.LoadBoard(TMP); b.sync()
stage()
# ---- stitching: legal places come from exact geometry
CLR, VR = 0.1, 0.2
def shapes():
    S = []
    for t in b.b.GetTracks():
        p = lambda q: (ToMM(q.x)-OX, ToMM(q.y)-OY)
        if t.GetClass() == "PCB_VIA": S.append((t.GetNetname(), Point(p(t.GetPosition())).buffer(0.2), "v"))
        else: S.append((t.GetNetname(), LineString([p(t.GetStart()), p(t.GetEnd())]).buffer(ToMM(t.GetWidth())/2), "t"))
    for f in b.b.GetFootprints():
        for q in f.Pads():
            ps = pcbnew.SHAPE_POLY_SET(); L = F if q.IsOnLayer(F) else BK
            if not (q.IsOnLayer(F) or q.IsOnLayer(BK)): continue
            q.TransformShapeToPolygon(ps, L, 0, 5000); o = ps.Outline(0); S.append((q.GetNetname(), Polygon([(ToMM(o.CPoint(j).x)-OX, ToMM(o.CPoint(j).y)-OY) for j in range(o.PointCount())]), "p"))
    return S
S = shapes(); from shapely.strtree import STRtree; TR = STRtree([s[1] for s in S]); NEW = []; j2 = b.pad("J2", 1), b.pad("J2", 4)
DOCK = sbox(j2[0][0]-1.1, j2[0][1]-1.1, j2[1][0]+1.1, j2[1][1]+1.1); NB = [(n, Polygon(q)) for n, q in planes.NETS.items()]
def ok(p, gap=0.55):
    q = Point(p)
    if not (0.42 < p[0] < ZONE-0.22 and 0.42 < p[1] < H-0.42) or DOCK.contains(q) or any(math.dist(p, v) < gap for v in NEW): return False
    for i in TR.query(q.buffer(0.5)):
        n, g, k = S[i]; d = g.distance(q)
        if n != "GND" and d < VR+CLR-1e-4: return False
        if k == "v" and d+0.2 < 0.5: return False
        if n == "GND" and k == "p" and d < VR+0.1: return False
    return True
def add(p):
    if not ok(p): return False
    b.via("GND", *p, lock=False); NEW.append(p); return True
n0 = 0; x = 0.5
while x < ZONE:                          # a loose grid, then the edge row
    y = 0.45
    while y < H-0.4:
        if all(math.dist((x, y), v) > 1.5 for v in NEW) and not any(S[i][0] == "GND" and S[i][2] == "v" and S[i][1].distance(Point(x, y)) < 1.0 for i in TR.query(Point(x, y).buffer(1.0))): add((round(x, 3), round(y, 3)))
        y += 0.1
    x += 0.1
print("stitching vias", len(NEW)); stage()
for n in ("GND", *[full[k] for k in planes.NETS]): pour.tidy(b.b, n, add if n == "GND" else (lambda p: False))
# ---- wider ground vias (0.45 mm) wherever nothing else has to move
S = shapes(); TR = STRtree([s[1] for s in S]); wide = 0; NV = 0
for t in b.b.GetTracks():
    if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
        q = Point(ToMM(t.GetPosition().x)-OX, ToMM(t.GetPosition().y)-OY); NV += 1
        if 0.43 < q.x < ZONE-0.23 and 0.43 < q.y < H-0.43 and all(S[i][0] == "GND" or S[i][1].distance(q) >= 0.225+CLR for i in TR.query(q.buffer(0.4))) and all(Polygon(p).exterior.distance(q) > 0.35 for _, p in NB): t.SetWidth(mm(0.45)); wide += 1
print("ground vias", NV, "of them 0.45 mm:", wide)
# ---- teardrops on traces up to 0.2 mm
VI = [(t.GetNetname(), t.GetPosition()) for t in b.b.GetTracks() if t.GetClass() == "PCB_VIA"]; at = {}
for n, p in VI: at.setdefault((p.x, p.y), n)
nt = 0; done = set()
for t in list(b.b.GetTracks()):
    if t.GetClass() == "PCB_VIA" or t.GetWidth() > mm(0.21) or t.GetNetname() == "GND": continue
    for s, a in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
        if at.get((s.x, s.y)) != t.GetNetname(): continue
        L = math.hypot(a.x-s.x, a.y-s.y)/1e6
        if L < 0.27: continue
        d = ((a.x-s.x)/1e6/L, (a.y-s.y)/1e6/L); k = (s.x, s.y, t.GetLayer(), round(d[0], 2), round(d[1], 2))
        if k in done: continue
        done.add(k); ln = min(0.42, L); w = ToMM(t.GetWidth())/2; rr = 0.18; ex, ey = ToMM(s.x)-OX, ToMM(s.y)-OY
        z = b.zone(None, [t.GetLayer()], [(ex-d[1]*rr, ey+d[0]*rr), (ex+d[0]*ln-d[1]*w, ey+d[1]*ln+d[0]*w), (ex+d[0]*ln+d[1]*w, ey+d[1]*ln-d[0]*w), (ex+d[1]*rr, ey-d[0]*rr)], "teardrop", clear=0.1, minw=0.05, prio=30+nt, solid=True); z.SetNet(t.GetNet()); nt += 1
print("teardrops", nt)
# ---- legend
SK, SB = pcbnew.F_SilkS, pcbnew.B_SilkS; X0 = ZONE+0.35
LG.mark(b, LG.frame(X0, 0.55), 4.1, SK)
for i, t in enumerate(("NEAR", "FAR", "CORE", "REV A")): LG.text(b, t, LG.frame(X0+0.05, 6.0+1.3*i), 0.95, SK)
for i, t in enumerate(("RISSO", "DESIGN")): LG.text(b, t, LG.frame(W-0.33, 8.35+1.4*i, 0, True), 0.9, SB)
for i, t in enumerate(("5V", "D-", "D+", "G")): q = b.pad("J2", i+1); LG.text(b, t, LG.frame(q[0], 3.35), 0.8, SK, "center")
for n, t in ((1, "+"), (2, "-")): q = b.pad("BT1", n); LG.text(b, t, LG.frame(q[0], 8.12), 0.95, SK, "center")
# the front end of J1 on both boards: the two arrows point the same way when the boards mate
def arrow(x, y, d, h=0.95, layer=SK): b.gpoly([(x, y), (x+d*h, y-0.5), (x+d*h, y+0.5)], layer)
arrow(0.62, 7.64, 1); LG.text(b, "FRONT", LG.frame(1.85, 8.03), 0.78, SK)
# vias in or touching a land: filled and capped (IPC-4761 type VII), on their own drawing layer; every other via plugged and covered
b.b.SetLayerName(pcbnew.User_1, "Vias_filled_and_capped"); LANDS = [(s[1], s[0]) for s in shapes() if s[2] == "p"]; VII = []
for t in b.b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        q = Point(ToMM(t.GetPosition().x)-OX, ToMM(t.GetPosition().y)-OY); r = ToMM(t.GetWidth())/2
        if any(g.distance(q) < r for g, _ in LANDS):
            VII.append((round(q.x, 3), round(q.y, 3), t.GetNetname().split("/")[-1])); c = pcbnew.PCB_SHAPE(b.b, pcbnew.SHAPE_T_CIRCLE); c.SetCenter(t.GetPosition()); c.SetEnd(pcbnew.VECTOR2I(t.GetPosition().x+mm(0.2), t.GetPosition().y)); c.SetFilled(True); c.SetWidth(0); c.SetLayer(pcbnew.User_1); b.b.Add(c)
NALL = sum(t.GetClass() == "PCB_VIA" for t in b.b.GetTracks()); print("vias", NALL, "filled and capped:", len(VII))
json.dump(dict(vias=NALL, type7=VII, wide_gnd=wide), open(ROOT/"build/vias.json", "w"), indent=0)
json.dump(dict(new_vias=len(NEW)), open(ROOT/"build/finish.json", "w"))
for f in b.b.GetFootprints(): f.Reference().SetLayer(pcbnew.F_Fab if not f.IsFlipped() else pcbnew.B_Fab)
out = ROOT/"core.kicad_pcb"; pcbnew.ZONE_FILLER(b.b).Fill(b.b.Zones()); b.b.Save(str(out)); print("thickness", stackup.put(out, stackup.CORE))
prj.project(ROOT/"core.kicad_pro", "core", RULES, CLASSES, PAT)
