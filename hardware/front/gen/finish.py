# ground, stitching, teardrops, stiffeners, legend, save (runs inside gen_board.py)
import legend as LG
B0 = b.b; DWG = pcbnew.Dwgs_User; S1, S2, S3, S4 = pcbnew.User_1, pcbnew.User_2, pcbnew.User_3, pcbnew.User_4
for l, n in ((S1, "Stiffener_rear_FR4_0.3mm"), (S2, "Stiffener_front_FR4_0.2mm"), (S3, "Fold_lines"), (S4, "Flex_mask_areas")): B0.SetLayerName(l, n)
from shapely.geometry import Polygon, Point, box as sbox, LineString
OUT = Polygon(G.polygon()); lim = lambda p, d: OUT.buffer(-d).contains(Point(p))
def inT(p, m=2.2): return any(abs(abs(p[0])-66.0-0.0) < m for _ in (0,)) and p[1] > 5
def inC(p):
    for s in (1, -1):
        x, y = s*p[0]-G.F[0], p[1]-G.F[1]; k = x*G.F0[0]+y*G.F0[1]; u = x*G.U[0]+y*G.U[1]
        if -1.9 < k < 1.8 and -4 < u < 6: return True
    return False
ITEMS = [t for t in B0.GetTracks()]+[q for f in B0.GetFootprints() for q in f.Pads()]; GNDV = []
def free(p, r=VD/2, c=0.13, own="GND"):
    q = V(*X(p))
    if any(math.dist(p, f) < 0.5+r+0.03 for f, _ in FID): return False
    for it in ITEMS:
        if it.HitTest(q, mm(r+(c if it.GetNetname() != own or it.GetClass() in ("PAD", "PCB_VIA") else 0.0))) : return False
    return all(math.dist(p, g) > 0.7 for g in GNDV)
def inL(p):
    """under the legend: no stitching vias through the letters"""
    if 60.3 < abs(p[0]) < 62.4 and 12.4 < p[1] < 19.8: return True
    k, v = (p[0]-66)*G.CD-(p[1]-G.YF)*G.SD, (p[0]-66)*G.SD+(p[1]-G.YF)*G.CD
    return p[0] > 60 and (4.9 < k < 26.5 and -1.6 < v < 5.0 or 35.2 < k < 42.5 and -3.0 < v < 3.0 and k < 38.2)
def gv(p, force=False):
    if force or (not inL(p) and lim(p, 0.45) and not inT(p) and not inC(p) and free(p)):
        b.via("GND", *X(p), VD, VH); GNDV.append(p); return True
    return False
# by hand: contacts of J1 between the lanes, thermal land of the depth sensor
for s, v in ((20.4, 0.68), (22.4, 0.68), (24.0, 0.68), (26.4, 0.68), (27.2, 0.68)): gv(tl(s, v), True)
for s in (20.4, 22.4, 26.4, 27.2): path("GND", FC, 0.15, [tl(s, 0.68), tl(s, 1.355)])
for a, c in ((20.4, 20.8), (22.4, 22.4), (24.0, 23.2), (26.4, 26.4)): path("GND", FC, 0.15, [tl(a, 0.68), tl(a, 0.3), tl(c, -0.3), tl(c, -1.355)], 0.1)
gv(G.flap(-1, -1.75, -1.06), True); path("GND", BC, 0.12, [G.flap(-1, -1.75, -1.06), pad("C23", 2)])
gv(tl(28.05, 3.6), True); path("GND", FC, 0.12, [tl(28.0, 1.355), tl(28.0, 3.6)])
for x in (-0.8, -0.27, 0.27, 0.8): gv((x, 12.5), True)
ITEMS += [t for t in B0.GetTracks()]
for i in range(63): gv((-62+2*i, 23.14))                    # the strip above the camera bus
for i in range(16): gv((24.8+2*i, 20.15))                  # below the camera bus, above the left cell's lane
# next to every ground pad, then a loose grid
for f in B0.GetFootprints():
    for q in f.Pads():
        if q.GetNetname() == "GND" and q.GetNumber() not in ("B4",):
            c = q.GetPosition(); p = (ToMM(c.x)-100, 100-ToMM(c.y)); 
            for r in (0.62, 0.75, 0.9, 1.1, 1.35):
                if any(gv((p[0]+r*math.cos(a*math.pi/8), p[1]+r*math.sin(a*math.pi/8))) for a in range(16)): break
x = -96.0
while x < 109:
    y = -17.5
    while y < 23.5:
        if all(math.dist((x, y), g) > 2.4 for g in GNDV): gv((x, y))
        y += 0.35
    x += 0.35
print("ground vias", len(GNDV))
# ground copper: solid where the flex stays flat, 45 degree hatch across the folds
o = [X(p) for p in G.polygon(n=6)]
b.zone("GND", [FC, BC], o, "GND", clear=0.13, minw=0.12, prio=0, thermal=(0.15, 0.2))
for s in (1, -1):
    b.zone("GND", [FC, BC], [X(p) for p in ((s*63.7, 25), (s*68.3, 25), (s*68.3, 9), (s*63.7, 9))], f"GND hatch temple fold {'L' if s == 1 else 'R'}", clear=0.13, minw=0.12, prio=2, hatch=(0.2, 0.35, 45))
    b.zone("GND", [FC, BC], [X(G.fold(s, u, k)) for u, k in ((-4, -1.7), (6, -1.7), (6, 1.5), (-4, 1.5))], f"GND hatch camera fold {'L' if s == 1 else 'R'}", clear=0.13, minw=0.12, prio=2, hatch=(0.2, 0.35, 45))
# short ground bars across every border between solid and hatched copper: one real conductor, not two polygons that touch
import pour
B0.Save("/tmp/w/front_stage.kicad_pcb"); b.reload("/tmp/w/front_stage.kicad_pcb"); B0 = b.b; B0.GetDesignSettings().m_CopperEdgeClearance = mm(0.2); B0.GetDesignSettings().m_HoleClearance = mm(0.2)   # KiCad 7 only fills boards that came from a file
ITEMS = [t for t in B0.GetTracks()]+[q for f in B0.GetFootprints() for q in f.Pads()]
for z in B0.Zones(): z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)                    # first with every sliver, so that the bars can tie them in
pcbnew.ZONE_FILLER(B0).Fill(B0.Zones()); PCS = [(l, g.buffer(-0.02)) for l, g, _ in pour.pieces(B0, "GND")]
BARS = []
def bar(p, d, l, h, w, done):
    q = [(p[0]+d[0]*k, p[1]+d[1]*k) for k in (-h, -h/2, 0, h/2, h)]
    if not all(lim(t, 0.32) for t in q): return False
    e = [next((i for i, (m, g) in enumerate(PCS) if m == l and g.contains(Point(*X(q[k])))), None) for k in (0, -1)]
    if None in e or any(k[:3] == (l, *e) and math.dist(k[3], p) < 0.8 for k in done): return False       # one bar per 0.8 mm and pair of pieces
    if any(it.IsOnLayer(l) and it.GetNetname() != "GND" and any(it.HitTest(V(*X(t)), mm(w/2+0.12)) for t in q) for it in ITEMS): return False
    BARS.append((b.track("GND", l, w, X(q[0]), X(q[-1])), l, q)); done.append((l, *e, p)); return True
def row(c):
    done = []
    for p, d in c:
        for l in (FC, BC):
            any(bar(p, d, l, h, w, done) for h, w in ((0.45, 0.2), (0.32, 0.2), (0.25, 0.2), (0.32, 0.12), (0.25, 0.12)))
    return len(done)
nb = 0
for s in (1, -1):
    for xb in (63.7, 68.3):
        nb += row([((s*xb, 9.2+0.04*i), (1, 0)) for i in range(375)])
    for k in (-1.7, 1.5):
        nb += row([(G.fold(s, -3.6+0.04*i, k), (s*G.F0[0], G.F0[1])) for i in range(250)])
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
                L = math.hypot(a.x-e.x, a.y-e.y)/1e6; d = ((a.x-e.x)/L/1e6, (a.y-e.y)/L/1e6); ln = min(0.55, L); w = ToMM(t.GetWidth())/2; r = VD/2*0.92; ex, ey = ToMM(e.x)-100, ToMM(e.y)-100
                k = (n, t.GetLayer(), p, round(d[0], 2), round(d[1], 2))
                if ln < 0.33 or k in done: continue
                done.add(k); z = b.zone(None, [t.GetLayer()], [(ex-d[1]*r, ey+d[0]*r), (ex+d[0]*ln-d[1]*w, ey+d[1]*ln+d[0]*w), (ex+d[0]*ln+d[1]*w, ey+d[1]*ln-d[0]*w), (ex+d[1]*r, ey-d[0]*r)], "teardrop", clear=0.1, minw=0.05, prio=30+nt, solid=True)
                z.SetNet(t.GetNet()); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER); nt += 1
print("teardrops", nt)
# every piece of ground must hang on the main one
def addv(p):
    q = (p[0], -p[1])
    if not inL(q) and lim(q, 0.45) and not inC(q) and not inT(q) and free(q, c=0.13) and all(math.dist(q, g) > 0.5 for g in GNDV):
        ITEMS.append(b.via("GND", *p, VD, VH)); GNDV.append(q); return True
    return False
pour.tidy(B0, "GND", addv)
# stiffeners, folds
STIFF = {"J1": (S1, [tl(17.4, 5.6), tl(30.3, 5.6), tl(30.3, -5.6), tl(17.4, -5.6)]), "depth sensor": (S1, [(-4, 15), (4, 15), (4, 10), (-4, 10)]), "left cell": (S1, [tL(26.0, 5.6), tL(43.7, 5.6), tL(43.7, -5.6), tL(26.0, -5.6)])}
for s in (1, -1): STIFF[f"camera {'left' if s == 1 else 'right'}"] = (S2, [G.flap(s, t, l) for t, l in ((-3.1, -2.75), (-1.2, -3.9), (2.5, -3.9), (2.5, 3.95), (-3.1, 3.95))])
STIFF_OUT = {}
for n, (l, pts) in STIFF.items():
    q = Polygon(pts).intersection(OUT.buffer(-0.15)); pts = list(q.exterior.coords)[:-1]; STIFF_OUT[n] = dict(face="rear" if l == S1 else "front", polygon=[[round(a, 2) for a in p] for p in pts])
    for a, c in zip(pts, pts[1:]+pts[:1]): b.gline(X(a), X(c), l, 0.1)
for s in (1, -1):
    b.gline(X((s*66, 7)), X((s*66, 25)), S3, 0.1); b.gline(X(G.fold(s, -4.5, 0)), X(G.fold(s, 6.5, 0)), S3, 0.1)
# black photo-imageable mask where the lands are, film coverlay over everything that bends
AREAS = {"J1": [tl(15.1, 6.2), tl(31, 6.2), tl(31, -6.2), tl(15.1, -6.2)], "left cell": [tL(24.4, 6.2), tL(45, 6.2), tL(45, -6.2), tL(24.4, -6.2)],
  "bridge": [(-16.5, 8), (-12, 16), (-26.6, 16), (-26.6, 19.6), (-11, 19.6), (-11, 18.9), (22.0, 18.9), (22.0, 19.6), (26.6, 19.6), (26.6, 16), (12, 16), (16.5, 8), (16.5, -12), (-16.5, -12)],
  "end piece right": [(-62.4, 19.4), (-52, 19.4), (-52, 5.2), (-58, 5.2), (-60, 8), (-62.4, 11.3)], "end piece left": [(62.6, 20.7), (53.2, 20.7), (52.0, 3.4), (56.6, 3.4), (62.6, 10.8)]}
for s in (1, -1): AREAS[f"camera {'left' if s == 1 else 'right'}"] = [G.fold(s, u, k) for u, k in ((-6, 1.55), (8, 1.55), (8, 14), (-6, 14))]
MASKA = {}
for n, pts in AREAS.items():
    q = Polygon(pts).buffer(0).intersection(OUT); q = max(q.geoms, key=lambda g: g.area) if hasattr(q, "geoms") else q; pts = list(q.simplify(0.01).exterior.coords)[:-1]; MASKA[n] = [[round(a, 3) for a in p] for p in pts]; b.gpoly([X(p) for p in pts], S4)
# legend
SK, SKB = pcbnew.F_SilkS, pcbnew.B_SilkS
def tf(s, v): p = X(tL(s, v)); return LG.frame(p[0], p[1], -G.DROOP)
LG.mark(b, tf(5.2, 4.6), 5.6, SK)
for i, t in enumerate(("RISSO DESIGN", "NEAR FAR FRONT", "REV A")): LG.text(b, t, tf(11.9, 3.15-1.95*i), 1.15, SK)
p = tL(39.5, 0); LG.text(b, "CELL L", tf(37.4, -0.35), 0.9, SK); LG.text(b, "+", tf(36.4, 2.2-0.5), 1.0, SK); LG.text(b, "-", tf(36.4, -2.2-0.5), 1.0, SK)
for i, n in enumerate(("V31", "V28", "V15", "GND")):
    q = b.pad(f"TP{i+1}", 1); LG.text(b, n, LG.frame(q[0]+(0.65 if i == 0 else -0.65), q[1]+0.4), 0.8, SK, "left" if i == 0 else "right")
for s, r in ((1, "ML"), (-1, "MR")):
    for i, n in enumerate(("A1", "A2", "B1", "B2")): q = X((s*61.35 if s < 0 else 61.72, 17.5-1.5*i-0.4)); LG.text(b, n, LG.frame(*q), 0.8, SK, "center")
    q = X((s*61.35 if s < 0 else 59.4, 18.75 if s < 0 else 18.3)); LG.text(b, r, LG.frame(*q), 0.8, SK, "center")
LG.text(b, "FRONT", LG.frame(*X(tl(14.6, -0.55)), G.DROOP), 1.0, SK)     # keying mark: this end of J1 looks to the front, as on CORE
b.gpoly([X(tl(s, v)) for s, v in ((9.1, -0.05), (10.15, 0.55), (10.15, -0.65))], SK)
json.dump(dict(stiffeners=STIFF_OUT, flex_mask=MASKA, fiducials=[[*map(lambda v: round(v, 3), p), s] for p, s in FID]), open(ROOT/"build/stiffeners.json", "w"), indent=1)
RULES = dict(allow_blind_buried_vias=False, allow_microvias=False, max_error=0.005, min_clearance=0.1, min_copper_edge_clearance=0.2, min_hole_clearance=0.2, min_hole_to_hole=0.25,
  min_microvia_diameter=0.3, min_microvia_drill=0.1, min_resolved_spokes=1, min_silk_clearance=0.0, min_text_height=0.5, min_text_thickness=0.08, min_through_hole_diameter=0.2, min_track_width=0.1, min_via_annular_width=0.12, min_via_diameter=0.45, solder_mask_clearance=0.05, solder_mask_min_width=0.0, use_height_for_length_calcs=True)
for f in B0.GetFootprints():
    f.Reference().SetLayer(pcbnew.F_Fab if not f.IsFlipped() else pcbnew.B_Fab)
# nothing stiff where the flex bends: rule areas, no vias and no parts
for s in (1, -1):
    b.keepout([FC, BC], [X(p) for p in ((s*64.2, 24.5), (s*67.8, 24.5), (s*67.8, 9.5), (s*64.2, 9.5))], f"TEMPLE FOLD {'L' if s == 1 else 'R'}", tracks=False, vias=True, pour=False, fps=True)
    b.keepout([FC, BC], [X(G.fold(s, u, k)) for u, k in ((-4, -1.2), (6, -1.2), (6, 1.2), (-4, 1.2))], f"CAMERA FOLD {'L' if s == 1 else 'R'}", tracks=False, vias=True, pour=False, fps=True)
import stackup
def again():
    """save, load, fill: the fill then knows every bar and via"""
    global B0
    B0.Save("/tmp/w/front_stage.kicad_pcb"); b.reload("/tmp/w/front_stage.kicad_pcb"); B0 = b.b; B0.GetDesignSettings().m_CopperEdgeClearance = mm(0.2); B0.GetDesignSettings().m_HoleClearance = mm(0.2); B0.BuildConnectivity(); pcbnew.ZONE_FILLER(B0).Fill(B0.Zones())
for rnd in range(6):
    again(); pc, _, comps = pour.graph(B0, "GND"); PCS = [(l, g.buffer(-0.01)) for l, g, _ in pc]; n = 0
    for t in list(B0.GetTracks()):                         # a bar must end in copper at both ends
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND" and any(abs(ToMM(t.GetWidth())-w) < 1e-6 for w in (0.2, 0.12)) and 0.49 < ToMM(int(t.GetLength())) < 0.91:
            if not all(any(m == t.GetLayer() and g.contains(Point(pour.P(e))) for m, g in PCS) for e in (t.GetStart(), t.GetEnd())): B0.Delete(t); n += 1
    print("round", rnd, "bars taken out", n)
    if n == 0: break
p = str(ROOT/"front.kicad_pcb"); B0.Save(p); print("thickness", stackup.put(p, stackup.FRONT, constraints=False)); prj.project(p.replace(".kicad_pcb", ".kicad_pro"), "front", RULES, [prj.cls("Default", 0.1, 0.1, VD, VH)], {})
