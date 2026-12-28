# ground, stitching, teardrops, stiffeners, legend, save (runs inside gen_board.py)
import legend as LG
B0 = b.b; S1, S2, S3, S4 = pcbnew.User_1, pcbnew.User_2, pcbnew.User_3, pcbnew.User_4
for l, n in ((S1, "Stiffener_rear_FR4_0.3mm"), (S2, "Stiffener_front_FR4_0.2mm"), (S3, "Fold_lines"), (S4, "Flex_mask_areas")): B0.SetLayerName(l, n)
from shapely.geometry import Polygon, Point, box as sbox, LineString
OUT = Polygon(G.polygon()); lim = lambda p, d: OUT.buffer(-d).contains(Point(p))
HX = (62.9, 73.0)                                                      # the hinge: nothing stiff between these two
inT = lambda p: HX[0]-0.3 < abs(p[0]) < HX[1]+0.3 and p[1] > 10.5
def inC(p):
    x, y = abs(p[0])-G.F[0], p[1]-G.F[1]; k = x*G.F0[0]+y*G.F0[1]; u = x*G.U[0]+y*G.U[1]; return G.KA-0.35 < k < G.KB+0.35 and -4 < u < 5.7
inS = lambda p: 5.6 < abs(p[0]) < 9.6 and 8.4 < p[1] < 13.2             # step of the LED branch
ITEMS = [t for t in B0.GetTracks()]+[q for f in B0.GetFootprints() for q in f.Pads()]; GNDV = []
def free(p, r=VD/2, c=0.13, own="GND"):
    q = V(*X(p))
    if any(math.dist(p, f) < 0.5+r+0.03 for f, _ in FID): return False
    for it in ITEMS:
        if it.HitTest(q, mm(r+(c if it.GetNetname() != own or it.GetClass() in ("PAD", "PCB_VIA") else 0.0))): return False
    return all(math.dist(p, g) > 0.7 for g in GNDV)
def inL(p):
    k, v = (p[0]-G.XT)*G.CD-(p[1]-G.YT)*G.SD, (p[0]-G.XT)*G.SD+(p[1]-G.YT)*G.CD
    return p[0] > 74 and (9.5 < k < 26.0 and -4.2 < v < 1.0 or 35.2 < k < 42.5 and -3.0 < v < 3.0 and k < 38.2)
def gv(p, force=False):
    if force or (not inL(p) and lim(p, 0.45) and not inT(p) and not inC(p) and not inS(p) and free(p)): b.via("GND", *X(p), VD, VH); GNDV.append(p); return True
    return False
def hand(s, v, *pts, w=.14):
    """ground via at (s, v) on the right tail and traces from it"""
    gv(tl(s, v), True)
    for q in pts: path("GND", FC, w, [tl(s, v)]+[tl(*k) for k in q], .1)
hand(20.62, .70, [(20.4, 1.355)]); hand(22.4, .70, [(22.4, 1.355)], [(22.4, .3), (22.4, -1.355)]); hand(26.75, .48, [(26.4, 1.355)], [(26.5, .2), (26.4, -1.355)]); hand(27.45, .60, [(27.2, 1.355)]); hand(28.05, 3.9, [(28.0, 1.355)])
path("GND", FC, .14, [tl(22.4, .70), tl(23.2, -.2), tl(23.2, -1.355)], .1); path("GND", FC, .14, [tl(20.62, .70), tl(20.8, .3), tl(20.8, -1.355)], .1)
for x in (-0.8, -0.27, 0.27, 0.8): gv((x, 14.3), True)
path("GND", FC, .2, [tl(29.285, 1.355), tl(29.285, .75), tl(28.0, .60), tl(27.45, .60)], .1); gv(tl(18.2, -1.32), True); path("GND", FC, .2, [tl(18.2, -1.32), tl(18.715, -1.355)], .1)
gv((4.0, 13.37), True); path("GND", FC, .2, [(4.0, 13.37), pad("C14", 2)])
for sd, rf_ in ((1, "J3"), (-1, "J2")):
    for n_ in (3, 10): l_ = pl(sd, n_); gv(G.flap(sd, -.10, l_), True); path("GND", BC, .1, [G.flap(sd, -.10, l_), pad(rf_, n_)])
ITEMS += [t for t in B0.GetTracks()]
for f in B0.GetFootprints():
    for q in f.Pads():
        if q.GetNetname() == "GND" and q.GetNumber() not in ("B4",):
            c = q.GetPosition(); p = (ToMM(c.x)-100, 100-ToMM(c.y))
            for r in (0.45, 0.55, 0.62, 0.75, 0.9, 1.1, 1.35):
                if any(gv((p[0]+r*math.cos(a*math.pi/8), p[1]+r*math.sin(a*math.pi/8))) for a in range(16)): break
x = -97.0
while x < 110:
    y = -8.0
    while y < 20.5:
        if all(math.dist((x, y), g) > 2.2 for g in GNDV): gv((x, y))
        y += 0.2
    x += 0.2
print("ground vias", len(GNDV))
# ground copper: solid where the flex stays flat, 45 degree hatch where it moves or folds
o = [X(p) for p in G.polygon(n=6)]
b.zone("GND", [FC, BC], o, "GND", clear=0.13, minw=0.12, prio=0, thermal=(0.15, 0.2))
for s in (1, -1):
    b.zone("GND", [FC, BC], [X(p) for p in ((s*HX[0], 18), (s*HX[1], 18), (s*HX[1], 10), (s*HX[0], 10))], f"GND hatch hinge {'L' if s == 1 else 'R'}", clear=0.13, minw=0.12, prio=2, hatch=(0.2, 0.35, 45))
    b.zone("GND", [FC, BC], [X(G.fold(s, u, k)) for u, k in ((-4, G.KA-.2), (5.7, G.KA-.2), (5.7, G.KB+.2), (-4, G.KB+.2))], f"GND hatch camera fold {'L' if s == 1 else 'R'}", clear=0.13, minw=0.12, prio=2, hatch=(0.2, 0.35, 45))
import pour
def reload():
    global B0
    B0.Save("/tmp/w/revb_stage.kicad_pcb"); b.reload("/tmp/w/revb_stage.kicad_pcb"); B0 = b.b; B0.GetDesignSettings().m_CopperEdgeClearance = mm(0.2); B0.GetDesignSettings().m_HoleClearance = mm(0.2); B0.BuildConnectivity()
reload(); ITEMS = [t for t in B0.GetTracks()]+[q for f in B0.GetFootprints() for q in f.Pads()]
# short ground bars across every border between solid and hatched copper: one real conductor, not two polygons that touch
for z in B0.Zones(): z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
pcbnew.ZONE_FILLER(B0).Fill(B0.Zones()); PCS = [(l, g.buffer(-0.02)) for l, g, _ in pour.pieces(B0, "GND")]
def bar(p, d, l, h, w, done):
    q = [(p[0]+d[0]*k, p[1]+d[1]*k) for k in (-h, -h/2, 0, h/2, h)]
    if not all(lim(t, 0.32) for t in q): return False
    e = [next((i for i, (m, g) in enumerate(PCS) if m == l and g.contains(Point(*X(q[k])))), None) for k in (0, -1)]
    if None in e or any(k[:3] == (l, *e) and math.dist(k[3], p) < 0.8 for k in done): return False
    if any(it.IsOnLayer(l) and it.GetNetname() != "GND" and any(it.HitTest(V(*X(t)), mm(w/2+0.12)) for t in q) for it in ITEMS): return False
    b.track("GND", l, w, X(q[0]), X(q[-1])); done.append((l, *e, p)); return True
nb = 0
def row(c):
    done = []
    for p, d in c:
        for l in (FC, BC): any(bar(p, d, l, h, w, done) for h, w in ((0.45, 0.2), (0.32, 0.2), (0.25, 0.2), (0.32, 0.12), (0.25, 0.12)))
    return len(done)
for s in (1, -1):
    for xb in HX: nb += row([((s*xb, 10.6+0.04*i), (1, 0)) for i in range(170)])
    for k in (G.KA-.2, G.KB+.2): nb += row([(G.fold(s, -3.0+0.04*i, k), (s*G.F0[0], G.F0[1])) for i in range(215)])
print("ground bars", nb)
for z in B0.Zones(): z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
B0.BuildConnectivity()
# teardrops at the vias of thin traces
nt = 0; done = set()
for t in list(B0.GetTracks()):
    if t.GetClass() != "PCB_TRACK" or t.GetNetname() == "GND" or t.GetWidth() > mm(0.26): continue
    for e, a in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
        for n, p in VIAS:
            v = V(*X(p))
            if n == t.GetNetname() and abs(v.x-e.x) < 2000 and abs(v.y-e.y) < 2000:
                L = math.hypot(a.x-e.x, a.y-e.y)/1e6
                if L < 0.33: continue
                d = ((a.x-e.x)/L/1e6, (a.y-e.y)/L/1e6); ln = min(0.5, L); w = ToMM(t.GetWidth())/2; r = VD/2*0.92; ex, ey = ToMM(e.x)-100, ToMM(e.y)-100; k = (n, t.GetLayer(), p, round(d[0], 2), round(d[1], 2))
                if k in done: continue
                done.add(k); z = b.zone(None, [t.GetLayer()], [(ex-d[1]*r, ey+d[0]*r), (ex+d[0]*ln-d[1]*w, ey+d[1]*ln+d[0]*w), (ex+d[0]*ln+d[1]*w, ey+d[1]*ln-d[0]*w), (ex+d[1]*r, ey-d[0]*r)], "teardrop", clear=0.1, minw=0.05, prio=30+nt, solid=True)
                z.SetNet(t.GetNet()); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER); nt += 1
print("teardrops", nt)
def addv(p):
    q = (p[0], -p[1])
    if not inL(q) and lim(q, 0.45) and not inC(q) and not inT(q) and not inS(q) and free(q, c=0.13) and all(math.dist(q, g) > 0.5 for g in GNDV): ITEMS.append(b.via("GND", *p, VD, VH)); GNDV.append(q); return True
    return False
pour.tidy(B0, "GND", addv)
# stiffeners, folds
STIFF = {"J1": (S1, [tl(13.6, 5.7), tl(30.4, 5.7), tl(30.4, -5.7), tl(13.6, -5.7)]), "depth sensor": (S1, [(-4.55, 16.05), (4.45, 16.05), (4.45, 11.3), (-4.55, 11.3)]), "left cell": (S1, [tL(26.0, 5.6), tL(43.7, 5.6), tL(43.7, -5.6), tL(26.0, -5.6)])}
for s in (1, -1): STIFF[f"camera {'left' if s == 1 else 'right'}"] = (S2, [G.flap(s, t, l) for t, l in ((-2.8, -3.29), (1.55, -3.29), (1.55, 3.8), (-2.8, 3.8))])
STIFF_OUT = {}
for n, (l, pts) in STIFF.items():
    q = Polygon(pts).intersection(OUT.buffer(-0.15)); pts = list(q.exterior.coords)[:-1]; STIFF_OUT[n] = dict(face="rear" if l == S1 else "front", polygon=[[round(a, 2) for a in p] for p in pts])
    for a, c in zip(pts, pts[1:]+pts[:1]): b.gline(X(a), X(c), l, 0.1)
for s in (1, -1):
    hx = G.XB+G.BL[-2]; b.gline(X((s*hx, 10.6)), X((s*hx, 16.6)), S3, 0.1); b.gline(X(G.fold(s, -3.4, (G.KA+G.KB)/2)), X(G.fold(s, 6.0, (G.KA+G.KB)/2)), S3, 0.1); b.gline(X((s*G.XB, 10.6)), X((s*G.XB, 16.6)), S3, 0.1)
    for y in (13.0, 9.0): b.gline(X((s*5.7, y)), X((s*8.1, y)), S3, 0.1)
AREAS = {"J1": [tl(13.3, 6.3), tl(31, 6.3), tl(31, -6.3), tl(13.3, -6.3)], "left cell": [tL(24.4, 6.2), tL(45, 6.2), tL(45, -6.2), tL(24.4, -6.2)], "bridge": [(-5.2, 17.0), (5.1, 17.0), (5.1, 10.7), (-5.2, 10.7)],
  "brow left": [(46.6, 17.3), (49.4, 17.3), (49.4, 16.1), (46.6, 16.1)], "corner left": [aq(32.3, QS+.28), aq(32.3, QS+1.6), aq(33.6, QS+1.6), aq(34.3, QS+1.2), aq(34.3, QS+.28)]}
for s in (1, -1):
    w = 'left' if s == 1 else 'right'; AREAS[f"camera {w}"] = [G.fold(s, u, k) for u, k in ((-6, G.KB+.35), (3.0, G.KB+.35), (3.0, 14), (-6, 14))]; AREAS[f"light {w}"] = [(s*x, y) for x, y in ((8.5, 5.2), (14, 5.2), (14.5, -9), (9.5, -9))]; c = G.TONGUE[0]; AREAS[f"contacts {w}"] = [(s*(c-4.4), 16.6), (s*(c+4.4), 16.6), (s*(c+4.4), 14.5), (s*(c-4.4), 14.5)]
MASKA = {}
for n, pts in AREAS.items():
    q = Polygon(pts).buffer(0).intersection(OUT); q = max(q.geoms, key=lambda g: g.area) if hasattr(q, "geoms") else q; pts = list(q.simplify(0.01).exterior.coords)[:-1]; MASKA[n] = [[round(a, 3) for a in p] for p in pts]; b.gpoly([X(p) for p in pts], S4)
# legend
SK, SKB = pcbnew.F_SilkS, pcbnew.B_SilkS
def tf(s, v): p = X(tL(s, v)); return LG.frame(p[0], p[1], -G.DROOP)
LG.mark(b, tf(11.4, .6), 3.6, SK)
for i, t in enumerate(("RISSO DESIGN", "NEAR FAR FRONT", "REV B")): LG.text(b, t, tf(15.8, .15-1.5*i), 0.95, SK)
LG.text(b, "CELL L", tf(37.4, -0.35), 0.9, SK); LG.text(b, "+", tf(36.4, 2.2-0.5), 1.0, SK); LG.text(b, "-", tf(36.4, -2.2-0.5), 1.0, SK)
json.dump(dict(stiffeners=STIFF_OUT, flex_mask=MASKA, fiducials=[[*map(lambda v: round(v, 3), p), s] for p, s in FID]), open(ROOT/"build/stiffeners.json", "w"), indent=1)
RULES = dict(allow_blind_buried_vias=False, allow_microvias=False, max_error=0.005, min_clearance=0.1, min_copper_edge_clearance=0.2, min_hole_clearance=0.2, min_hole_to_hole=0.25,
  min_microvia_diameter=0.3, min_microvia_drill=0.1, min_resolved_spokes=1, min_silk_clearance=0.0, min_text_height=0.5, min_text_thickness=0.08, min_through_hole_diameter=0.2, min_track_width=0.1, min_via_annular_width=0.12, min_via_diameter=0.45, solder_mask_clearance=0.05, solder_mask_min_width=0.0, use_height_for_length_calcs=True)
for f in B0.GetFootprints(): f.Reference().SetLayer(pcbnew.F_Fab if not f.IsFlipped() else pcbnew.B_Fab)
for s in (1, -1):
    b.keepout([FC, BC], [X(p) for p in ((s*HX[0], 17), (s*HX[1], 17), (s*HX[1], 10.5), (s*HX[0], 10.5))], f"HINGE {'L' if s == 1 else 'R'}", tracks=False, vias=True, pour=False, fps=True)
    b.keepout([FC, BC], [X(G.fold(s, u, k)) for u, k in ((-3.6, G.KA), (5.7, G.KA), (5.7, G.KB), (-3.6, G.KB))], f"CAMERA FOLD {'L' if s == 1 else 'R'}", tracks=False, vias=True, pour=False, fps=True)
    b.keepout([FC, BC], [X((s*x, y)) for x, y in ((5.7, 13.1), (8.1, 13.1), (9.4, 8.6), (5.7, 8.6))], f"LED STEP {'L' if s == 1 else 'R'}", tracks=False, vias=True, pour=False, fps=True)
import stackup, re
for rnd in range(6):
    reload(); pcbnew.ZONE_FILLER(B0).Fill(B0.Zones()); pc, _, comps_ = pour.graph(B0, "GND"); PCS = [(l, g.buffer(-0.01)) for l, g, _ in pc]; n = 0
    for t in list(B0.GetTracks()):
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND" and any(abs(ToMM(t.GetWidth())-w) < 1e-6 for w in (0.2, 0.12)) and 0.49 < ToMM(int(t.GetLength())) < 0.91:
            if not all(any(m == t.GetLayer() and g.contains(Point(pour.P(e))) for m, g in PCS) for e in (t.GetStart(), t.GetEnd())): B0.Delete(t); n += 1
    print("round", rnd, "bars taken out", n)
    if n == 0: break
# a ground via that has copper on one side only is no use: out with it
pc, _, _ = pour.graph(B0, "GND"); n = 0
for t in list(B0.GetTracks()):
    if t.GetClass() != "PCB_VIA" or t.GetNetname() != "GND": continue
    p_ = Point(pour.P(t.GetPosition())); on = {l for l, g, _ in pc if g.distance(p_) < VD/2-.03} | {o.GetLayer() for o in B0.GetTracks() if o.GetClass() != "PCB_VIA" and o.GetNetname() == "GND" and (o.HitTest(t.GetPosition()))}
    if len(on) < 2: B0.Delete(t); n += 1
print("one-sided ground vias taken out", n); B0.BuildConnectivity(); pcbnew.ZONE_FILLER(B0).Fill(B0.Zones())
THIN = stackup.around([stackup.cu("F.Cu", 0.012), stackup.di(1, "core", 0.0125, "Polyimide", 3.4, 0.004), stackup.cu("B.Cu", 0.012)], mask=0.0265, material="Polyimide coverlay, photo-imageable mask at the parts", er=3.4)
p = str(ROOT/"front.kicad_pcb"); B0.Save(p); print("thickness", stackup.put(p, THIN, constraints=False)); prj.project(p.replace(".kicad_pcb", ".kicad_pro"), "front", RULES, [prj.cls("Default", 0.1, 0.1, VD, VH)], {})
