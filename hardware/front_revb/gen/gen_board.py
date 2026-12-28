#!/usr/bin/python3.12
"""FRONT flex Rev B: outline, placement and every trace, drawn from geom.py. No autorouter. The traces run in ordered bundles; every lane is a chain of
lines (brow, corner of the lens, neck, fold, flap) and the script cuts them with each other. -> front.kicad_pcb
All helpers work on the left side (positive x); side = -1 mirrors."""
import sys, pathlib, json, math
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; CG = HERE.parents[1]/"core/gen"
sys.path[:0] = [str(HERE), str(CG)]
import importlib.util
def mod(n, p): s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
from nfpcb import *; from netread import read; from j1map import T, B as BR; import prj
P = mod("fparts", HERE/"parts.py").P; G = mod("geom", HERE/"geom.py"); sys.modules["geom"] = G
FC, BC = pcbnew.F_Cu, pcbnew.B_Cu; W2 = math.sqrt(2)
X = lambda p: (p[0], -p[1])          # head frame -> board
nets, comps = read(ROOT/"build/front.net"); b = B(2, 0.09, "Near Far FRONT"); b.b.GetTitleBlock().SetRevision("B"); b.ds.m_CopperEdgeClearance = mm(0.2); b.ds.m_HoleClearance = mm(0.2); b.ds.m_SolderMaskExpansion = mm(0.05); b.load(ROOT/"nf.pretty", P); b.set_nets(nets)
assert set(comps) == set(P), set(comps) ^ set(P)
VD, VH = 0.45, 0.20
def N(n): return n if n in b.nets else [k for k in b.nets if k.split("/")[-1] == n][0]
VIAS = []; TR = []
def via(n, p, side=1): p = (side*p[0], p[1]); b.via(N(n), *X(p), VD, VH); VIAS.append((N(n), p)); return p
def path(n, layer, w, pts, r=0.3, side=1):
    """polyline with rounded corners. r: one radius or a list for the inner points"""
    pts = [(side*x, y) for x, y in pts]; pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i-1]) > 1e-3]
    R = list(r) if isinstance(r, (list, tuple)) else [r]*(len(pts)-2); assert len(R) == len(pts)-2, (n, len(R), len(pts)); prev = pts[0]; TR.append((N(n), layer, w, pts))
    for i in range(1, len(pts)-1):
        c = G.corner(pts[i-1], pts[i], pts[i+1], R[i-1]); b.track(N(n), layer, w, X(prev), X(c[0]))
        if math.dist(c[0], c[2]) > 1e-4: b.arc(N(n), layer, w, X(c[0]), X(c[1]), X(c[2]))
        prev = c[2]
    b.track(N(n), layer, w, X(prev), X(pts[-1]))
def corners(ls): return [G.isect(a, c) for a, c in zip(ls, ls[1:])]
# ---- lines (left side)
H = lambda y: ((0, y), (1, 0)); VX = lambda x: ((x, 0), (0, 1))
DG = lambda c: ((c, 0), (-1/W2, 1/W2)); Q = lambda q: DG(q*W2)                         # x + y = c; q: distance from the origin
NK = lambda o: ((G.nx(o, 0), 0), (6.5/27.2855, 26.5/27.2855))                          # beside the temporal edge of the lens, at the distance o
FL = lambda u: (G.fold(1, u, 0), G.F0); FK = lambda k: (G.fold(1, 0, k), G.U)          # across the camera fold; along it
LT = lambda t: (G.flap(1, t, 0), G.LF); LL = lambda l: (G.flap(1, 0, l), G.TF); L45 = lambda c: (G.flap(1, c, 0), ((G.LF[0]-G.TF[0])/W2, (G.LF[1]-G.TF[1])/W2))
aq = lambda a, q: ((q+a)/W2, (q-a)/W2)                                                 # along and across the diagonal at the corner of the lens
t1 = lambda s, v: G.tail(1, s, v); tl = lambda s, v: G.tail(-1, s, v)
# ------------------------------------------------------------------ placement
def fit(ref, side, want):
    """places a part so that its pads fall on the wanted points: {pad: (x, y)}, head frame"""
    ks = list(want); f = b.place(ref, 0, 0, 0, side); q = [(lambda c: (c[0], -c[1]))(b.pad(ref, k)) for k in ks]
    a = math.atan2(want[ks[1]][1]-want[ks[0]][1], want[ks[1]][0]-want[ks[0]][0])-math.atan2(q[1][1]-q[0][1], q[1][0]-q[0][0])
    f.SetOrientationDegrees(round(f.GetOrientationDegrees()+math.degrees(a), 1 if len(ks) == 2 else 2)); q = [(lambda c: (c[0], -c[1]))(b.pad(ref, k)) for k in ks]
    dx = sum(want[k][0]-p[0] for k, p in zip(ks, q))/len(ks); dy = sum(want[k][1]-p[1] for k, p in zip(ks, q))/len(ks); c = f.GetPosition(); f.SetPosition(pcbnew.VECTOR2I(c.x+mm(dx), c.y-mm(dy)))
    e = max(math.dist(want[k], (lambda c: (c[0], -c[1]))(b.pad(ref, k))) for k in ks); assert e < (0.02 if len(ks) > 2 else 2.0), (ref, e); return f
def two(ref, side, c, d):
    """two-pad part: middle c, pad 1 towards c - d"""
    L = math.hypot(*d); return fit(ref, side, {"1": (c[0]-d[0]/L*.3, c[1]-d[1]/L*.3), "2": (c[0]+d[0]/L*.3, c[1]+d[1]/L*.3)})
b.place("J1", *X(tl(G.SJ1, 0)), G.DROOP)
pl = lambda side, n: (lambda q: q if side == 1 else -q)(-2.2+0.4*(n-1 if n <= 12 else 24-n)); pt = lambda n: -1.175 if n <= 12 else 1.175
for ref, sd in (("J2", -1), ("J3", 1)): fit(ref, "B", {str(n): G.flap(sd, pt(n), pl(sd, n)) for n in (1, 12, 13, 24)})
b.place("U1", 0, -14.3, 0)
pad = lambda r, n: (lambda q: (q[0], -q[1]))(b.pad(r, n)); padp = lambda r, n: (lambda q: (abs(q[0]), q[1]))(pad(r, n))
L_ = math.dist(*G.LEDS)
for i, (d, r, sd, k) in enumerate((("D1", "R1", -1, 0), ("D2", "R2", -1, 1), ("D3", "R3", 1, 0), ("D4", "R4", 1, 1))):
    c = L_*k; o = 1 if k == 0 else -1; a, e = G.tg(sd, 0, c, 0), G.tg(sd, 0, c+o, 0)      # anodes and resistors look at each other
    if k == 0: two(d, "B", a, (e[0]-a[0], e[1]-a[1]))
    else: two(d, "B", a, (e[0]-a[0], e[1]-a[1]))
    m = c+o*2.50; p, q = G.tg(sd, 0, m, 0), G.tg(sd, 0, m-o, 0); two(r, "B", p, (q[0]-p[0], q[1]-p[1]))
# bridge
for ref, x, y, d in (("C14", 3.95, 14.15, (0, -1)), ("R7", 3.95, 15.35, (0, 1)), ("R6", 3.95, 12.42, (0, -1)), ("R8", 2.25, 12.05, (0, -1)), ("R5", -1.45, 12.30, (1, 0)), ("C15", -4.0, 14.45, (0, 1)), ("C11", -4.0, 12.45, (0, -1))): two(ref, "F", (x, y), d)
# right tail
def tw(ref, s, v, ds, dv): c = tl(s, v); e = tl(s+ds, v+dv); two(ref, "F", c, (e[0]-c[0], e[1]-c[1]))
tw("R9", 16.6, -0.58, -1, 0); tw("R10", 16.6, -1.38, -1, 0); tw("R11", 14.75, -0.98, 0, 1); tw("C28", 14.10, -0.98, 0, 1); tw("C1", 27.35, -3.85, 1, 0); tw("C3", 27.35, -2.75, 1, 0)
tw("C16", 28.95, 3.45, 0, 1); tw("C17", 29.65, 3.45, 0, 1)
tL = lambda s, v: G.tail(1, s, v)
b.place("F1", *X(tL(30.5, 2.2)), 180-G.DROOP); b.place("BT1", *X(tL(39.5, 0)), -G.DROOP)
# contacts of the cells: pad 1 = LC_A
b.place("J4", -G.TONGUE[0], -15.80, 0, "F"); b.place("J5", G.TONGUE[0], -15.80, 0, "F")
for r in ("J4", "J5"): b.fp[r].Flip(b.fp[r].GetPosition(), True)
two("C5", "F", (48.0, 16.72), (1, 0)); c7 = aq(33.45, 54.05); two("C7", "F", c7, (1, -1))
CAP = {-1: {"C20": ("V28", -1.9, -1.3, -1.95), "C21": ("V28", 1.9, 1.3, -1.95), "C23": ("V28", 1.9, 1.3, -2.54)},
       1: {"C25": ("V28", 1.9, 1.3, -1.95), "C26": ("V15", 2.55, 3.15, -2.05), "C24": ("V28", -1.9, -1.3, -1.95), "C27": ("V28", -1.9, -1.3, -2.54)}}
a_, c_ = G.flap(-1, -1.92, -2.50), G.flap(-1, -2.53, -2.50); two("C22", "B", ((a_[0]+c_[0])/2, (a_[1]+c_[1])/2), (c_[0]-a_[0], c_[1]-a_[1]))
for sd, cs in CAP.items():
    for ref, (_, l1, l2, t) in cs.items(): p, q = G.flap(sd, t, l1), G.flap(sd, t, l2); two(ref, "B", ((p[0]+q[0])/2, (p[1]+q[1])/2), (q[0]-p[0], q[1]-p[1]))
FID = [(tl(29.7, 5.05), "F"), (tl(19.5, -5.15), "F"), (G.flap(1, 2.3, 2.9), "B"), (G.flap(-1, 2.3, 2.9), "B")]
for i, (p, sd) in enumerate(FID, 1):
    f = pcbnew.FootprintLoad(str(ROOT/"nf.pretty"), "FID_0.5"); f.SetFPID(pcbnew.LIB_ID("nf", "FID_0.5")); f.SetReference(f"FID{i}"); f.SetValue("Fiducial"); b.b.Add(f); f.SetPosition(V(*X(p)))
    if sd == "B": f.Flip(V(*X(p)), True)
    f.SetAttributes(f.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
# ------------------------------------------------------------------ outline
for p in G.fillet(G.outline()):
    if p[0] == "L": b.gline(X(p[1]), X(p[2]), pcbnew.Edge_Cuts)
    elif p[1] != p[3]: b.garc(X(p[1]), X(p[2]), X(p[3]), pcbnew.Edge_Cuts)
# ------------------------------------------------------------------ lanes
BROW = ["SCL0", "SDA0", "TOF_INT", "TOF_LPN", "IR_K", "CAML_TRIG", "CAML_FVLD", "CAML_LVLD", "SCL1", "SDA1", "CAML_D3", "CAML_D2", "CAML_D1", "CAML_D0", "CAML_PCLK", "CAML_MCLK"]   # front copper, from the lower edge up
YF = {n: 16.40+0.20*k for k, n in enumerate(BROW)}; PF = {n: 12.90+0.20*k for k, n in enumerate(BROW)}; OF = {n: 1.15+0.20*k for k, n in enumerate(BROW)}   # brow, hinge, distance from the corner of the lens
RB_ = {"LC_A": (16.42, 12.96, 1.165, .12), "LC_B": (16.64, 13.18, 1.385, .12), "GND": (16.97, 13.515, 1.67, .20), "V31": (17.33, 13.88, 2.035, .30), "V28": (17.69, 14.24, 2.395, .20), "V15": (17.99, 14.545, 2.705, .20), "VBAT_L": (18.48, 15.03, 3.19, .55)}   # rear copper: brow, hinge, corner, width
c_of = lambda o: G.DIAG0+o*W2
sk = {}
for k, n in enumerate(T, 1): sk.setdefault(n, []).append((19.2+0.4*(k-1), 1.355))
for k, n in enumerate(BR, 1): sk.setdefault(n, []).append((19.2+0.4*(k-1), -1.355))
XS, XB = G.XS, G.XB; RT = 1.6
TLN = lambda v: (t1(0, v), (G.CD, -G.SD))
def tail_in(va, y, va0=None, y0=None, s0=17.4, x0=None):
    """tail lane at va -> slanted piece -> horizontal y of the hinge. Lanes with the same va0, y0 run parallel, at their full distance"""
    own = va0 is None; va0 = va if own else va0; y0 = y if own else y0; x0 = XS+.6 if x0 is None else x0; e = t1(12.8, va0); d = (e[0]-x0, e[1]-y0); th = math.atan2(-d[1], d[0]); q = (x0-((12.9 if own else y0)-y)*math.tan(th/2), y); d = (e[0]-q[0], e[1]-q[1]) if own else d
    return [t1(s0, va), G.isect(TLN(va), (q, d)), q]
# right side, front copper, brow group: J1 -> hinge -> corner -> brow
for k, n in enumerate(BROW):
    s, v = sk[n][0]; va = 1.93+0.20*k; path(n, FC, .1, [t1(s, v), t1(s, va)]+tail_in(va, PF[n], 1.93, 12.90)+corners([H(PF[n]), DG(c_of(OF[n])), H(YF[n])])+[(56, YF[n])], [0.18, RT, RT, 1.0, 1.0][:0] or [0.18, 0.5, RT, RT, 0.8, 0.8], -1)
# camera group on the front copper
RF = {"SDA0": (0, 12.70), "SCL0": (1, 12.50), "CAMR_LVLD": (2, 12.30), "CAMR_FVLD": (3, 12.10), "CAMR_TRIG": (4, 11.90)}; UF = [3.80, 4.00, 4.20, 4.40, 4.60, 4.82, 5.08]
VT = lambda i: -0.60 if i % 2 == 0 else -0.14
FP_ = {-1: {"SDA0": 8, "SCL0": 7, "CAMR_LVLD": 6, "CAMR_FVLD": 5, "CAMR_TRIG": 4}, 1: {"CAML_TRIG": 4, "CAML_FVLD": 5, "CAML_LVLD": 6, "SCL1": 7, "SDA1": 8}}; REF = {1: "J3", -1: "J2"}
def flap_f(side, n, i, start, lines, r, w=.1):
    """front copper: over the fold, between the rows of the receptacle, down to a pin of the lower row"""
    pin = FP_[side][n]; l = pl(side, pin); c = l+1.0; vt = VT(i); ls = lines+[NK(1.15+0.20*i), FL(UF[i]), L45(c), LL(l)]
    path(n, FC, w, start+corners(ls)+[G.flap(1, vt, l)], r+[0.25, 0.4, 0.2], side); via(n, G.flap(1, vt, l), side); path(n, BC, .1, [G.flap(1, vt, l), padp(REF[side], pin)], side=side)
Rh = [0.5, RT, RT]
def btail(n, va, y): s, v = sk[n][0]; return [t1(s, v), t1(s, va)]+tail_in(va, y, -1.93, 12.30)
for n in ("CAMR_LVLD", "CAMR_FVLD", "CAMR_TRIG"): i, y = RF[n]; flap_f(-1, n, i, btail(n, -1.93-0.20*(i-2), y), [H(y)], [0.18]+Rh+[0.5])
# the bus of the right camera leaves J1 between the rows. SDA0 hops over SCL0 on the rear copper
via("SDA0", t1(20.0, .70), -1); path("SDA0", FC, .1, [t1(20.0, 1.355), t1(20.0, .70)], side=-1); via("SDA0", t1(18.0, .75), -1); path("SDA0", BC, .1, [t1(20.0, .70), t1(18.6, .70), t1(18.0, .75)], 0.2, -1)
i, y = RF["SDA0"]; flap_f(-1, "SDA0", i, [t1(18.0, .75)]+tail_in(.75, y)[1:], [H(y)], [RT, RT, 0.5])
i, y = RF["SCL0"]; flap_f(-1, "SCL0", i, [t1(19.6, 1.355), t1(19.6, .25)]+tail_in(.25, y)[1:], [H(y)], [0.15, RT, RT, 0.5])
# V28 for the right camera: front copper, the outermost lane
s = 25.6; ln = [H(11.67), NK(2.16), FL(UF[5]), L45(2.80), LL(1.80)]; path("V28", FC, .12, [t1(s, -1.355), t1(s, -3.75), t1(20.6, -3.75), t1(18.4, -5.10), t1(14.6, -5.10), t1(12.6, -4.4), (XS+.4, 11.67)]+corners(ln)+[G.flap(1, .35, 1.80)], [0.25, 0.5, 0.5, 0.8, 1.0, 1.2, 0.5, 0.25, 0.4, 0.2], -1); via("V28", G.flap(1, .35, 1.80), -1)
path("V28", FC, .25, [t1(25.6, -3.75), t1(26.9, -3.85)], side=-1)
path("V28", BC, .12, [padp("J2", 2), G.flap(1, .35, 1.80), G.flap(1, .35, -1.80), padp("J2", 11)], 0.15, -1)
path("GND", FC, .2, [t1(14.2, -5.55), t1(12.3, -4.85), (XS+.25, 11.40)]+corners([H(11.40), NK(2.42), FL(UF[6]), L45(3.35), LL(2.90)])+[G.flap(1, .1, 2.90)], [1.2, 1.2, 0.5, 0.25, .4, .3], -1); via("GND", G.flap(1, .1, 2.90), -1)
# data of the right camera: to the rear copper beside J1, then the same way
DR = ["CAMR_MCLK", "CAMR_PCLK", "CAMR_D0", "CAMR_D1", "CAMR_D2", "CAMR_D3"]; PD = {"MCLK": 14, "PCLK": 16, "D0": 17, "D1": 18, "D2": 19, "D3": 20}; UB = [3.80, 4.05, 4.25, 4.45, 4.65, 4.85, 5.05]
def flap_b(side, n, i, start, lines, r, w=.1):
    """rear copper: over the fold, along the receptacle, from above into the upper row"""
    pin = PD[n.split("_")[1]]; l = pl(side, pin); far = side == 1 and i == 6
    ct = 2.2 if i == 1 and side == -1 else 2.0; c = l+ct if not far else 3.30; ls = lines+[NK(1.165+0.20*i), FL(UB[i]), L45(c)]+([LT(2.05)] if far else [])+[LL(l)]
    path(n, BC, w, start+corners(ls)+[padp(REF[side], pin)], r+[0.25, 0.3]+([0.2] if far else [])+[0.2], side)
for j, n in enumerate(DR):
    s, v = sk[n][0]; va = -2.53-0.20*j; vb = -2.75-0.38*j; sv = 15.9 if j % 2 == 0 else 15.3; path(n, FC, .1, [t1(s, v), t1(s, va), t1(17.7+.42*j, va), t1(16.5, vb), t1(sv, vb)], [0.18, 0.5, 0.5], -1); via(n, t1(sv, vb), -1)
    y = 12.31-0.20*j; flap_b(-1, n, j+1, [t1(sv, vb)]+tail_in(vb, y)[1:], [H(y)], [RT, RT, 0.5])
def v_near(side, n, u, start, lines, r, rest, rr, w=.12):
    """supply on the rear copper: over the fold, along it, then between the rows from the near end"""
    path(n, BC, w, start+corners(lines+[NK(1.15), FL(u), FK(0.80), LT(rest[0][0])])+[G.flap(1, *q) for q in rest], r+[0.25, 0.2, 0.2]+rr, side)
via("V15", t1(26.0, -2.15), -1); path("V15", FC, .14, [t1(26.0, -1.355), t1(26.0, -2.15)], side=-1); path("V15", FC, .25, [t1(26.0, -2.15), t1(26.9, -2.75)], side=-1)
v_near(-1, "V15", UB[0], [t1(26.0, -2.15), t1(26.0, -1.75)]+tail_in(-1.75, 12.52)[1:], [H(12.52)], [0.2, RT, RT, 0.5], [(-.30, -2.20)], []); path("V15", BC, .12, [G.flap(1, -.30, -2.20), padp("J2", 12)], side=-1)
# ------------------------------------------------------------------ rear copper of the right tail
def rear(n, start, vl, vm, r0, w1=None):
    """start -> lane vl under J1 -> lane vm in front of it -> hinge -> corner -> brow"""
    yb, yp, o, w = RB_[n]; pts = [t1(14.9, vm)]+tail_in(vm, yp, .12, 13.51)[1:]+corners([H(yp), DG(c_of(o)), H(yb)])+[(56, yb)]; path(n, BC, w1 or w, start+[t1(17.5, vl), t1(15.3, vm), t1(14.9, vm)], r0+[0.4, 0.4], -1); path(n, BC, w, pts, [RT, RT, 0.8, 0.8], -1)
for s in (28.4, 28.8): path("V31", FC, .18, [t1(s, -1.355), t1(s, -.60)], side=-1)
path("V31", FC, .35, [t1(28.4, -.575), t1(29.25, -.575)], side=-1); via("V31", t1(28.6, -.575), -1); via("V31", t1(29.2, -.575), -1); rear("V31", [t1(29.2, -.575)], -.575, .54, []); rear("GND", [t1(18.6, -1.06)], -1.06, .12, [])
via("V28", t1(25.6, -.10), -1); path("V28", FC, .14, [t1(25.6, -1.355), t1(25.6, -.10)], side=-1); rear("V28", [t1(25.6, -.10)], -.10, .95, [])
via("V15", t1(26.1, .30), -1); path("V15", FC, .14, [t1(26.0, -1.355), t1(26.0, .1), t1(26.1, .30)], .1, -1); rear("V15", [t1(26.1, .30)], .30, 1.28, [], .15)
for s in (28.4, 28.8): path("VBAT_L", FC, .18, [t1(s, 1.355), t1(s, 2.1)], side=-1)
path("VBAT_L", FC, .9, [t1(28.72, 2.45), t1(29.65, 2.45)], side=-1)
for s in (28.55, 29.12, 29.69): via("VBAT_L", t1(s, 2.1), -1); path("VBAT_L", FC, .4, [t1(s, 2.1), t1(s, 2.6)], side=-1)
path("VBAT_L", BC, .8, [t1(29.6, 2.0), t1(16.6, 2.0)], side=-1); yb, yp, o, w = RB_["VBAT_L"]; path("VBAT_L", BC, w, [t1(17.4, 2.0)]+tail_in(1.86, yp, .12, 13.51)[1:]+corners([H(yp), DG(c_of(o)), H(yb)])+[(50, yb)], [RT, RT, 0.8, 0.8], -1)
for r in ("C16", "C17"): path("VBAT_L", FC, .3, [pad(r, 1), tl(28.95 if r == "C16" else 29.65, 2.6)])
# liquid crystal: resistors, bleeder, then the lowest two lanes
path("MR_A2", FC, .12, [t1(19.6, -1.355), t1(19.6, -.58), padp("R9", 1)], .15, -1); path("MR_A1", FC, .12, [t1(19.2, -1.355), t1(19.2, -.80), t1(18.0, -.80), padp("R10", 1)], .15, -1)
for n, r, v in (("LC_B", "R9", -.62), ("LC_A", "R10", -1.36)):
    via(n, t1(15.45, v), -1); path(n, FC, .2, [padp(r, 2), t1(15.45, v)], side=-1); path(n, FC, .15, [t1(15.45, v), padp("R11", 2 if n == "LC_B" else 1), padp("C28", 2 if n == "LC_B" else 1)], .1, -1)
    yb, yp, o, w = RB_[n]; path(n, BC, w, [t1(15.45, v)]+tail_in(v if n == "LC_B" else -1.05, yp)[1:]+corners([H(yp), DG(c_of(o)), H(yb)])+[(56, yb)], [RT, RT, .8, .8], -1)
# ------------------------------------------------------------------ brow, right half
D = 0.0
for n in ("V28", "V15"): path(n, BC, .2, [(-56, RB_[n][0]), (45, RB_[n][0])])
path("V31", BC, .3, [(-56, 17.33), (2.80, 17.33), (2.80, 12.65), (-3.3, 12.65), (-3.3, 14.3)], [0.4, 0.3, 0.3]); path("GND", BC, .2, [(-56, 16.97), (2.40, 16.97), (2.40, 15.0)], .2); path("VBAT_L", BC, .55, [(-50, RB_["VBAT_L"][0]), (56, RB_["VBAT_L"][0])])
def cell(side, x0, x1, end):
    """contacts of a cell: LC_B comes from above, LC_A goes round below it"""
    a, c = pad("J4" if side == -1 else "J5", 1), pad("J4" if side == -1 else "J5", 2); assert a[0] > c[0] or side == 1
    first, last = sorted((a, c)); s_ = 1 if last is a else -1
    # seen along +x the LC_B pad comes first
    A, Bp = a, c
    return A, Bp
for ref in ("J4", "J5"):
    a, c = pad(ref, 1), pad(ref, 2); lo, hi = min(a[0], c[0]), max(a[0], c[0]); mid = (lo+hi)/2
    if a[0] > c[0]: x0, x1 = c[0]-1.55, a[0]                                              # pad LC_B first
    path("LC_B", BC, .12, [(c[0], 16.64), (c[0], c[1])])
    path("LC_A", BC, .12, [(c[0]-1.75, 16.42), (c[0]-1.4, 16.42), (c[0]-1.15, 15.20), (c[0]+1.15, 15.20), (a[0]-1.2, a[1]), a], [.2, .2, .2, .2])
    if ref == "J4": path("LC_A", BC, .12, [a, (a[0]+.5, 16.42), (a[0]+1.2, 16.42)], .1)
a4, c4, a5, c5 = pad("J4", 1), pad("J4", 2), pad("J5", 1), pad("J5", 2)
path("LC_A", BC, .12, [(-56, 16.42), (c4[0]-1.75, 16.42)]); path("LC_B", BC, .12, [(-56, 16.64), (1.2, 16.64), (1.9, 16.42)], .3)
path("LC_A", BC, .12, [(a4[0]+1.2, 16.42), (.9, 16.42), (1.3, 16.20)], .2); path("LC_A", BC, .12, [(3.95, 16.20), (4.3, 16.42), (c5[0]-1.75, 16.42)], .2); path("LC_B", BC, .12, [(3.35, 16.42), (3.9, 16.64), (c5[0], 16.64)], .3)
for n, x, y in (("LC_A", 1.3, 16.20), ("LC_B", 1.9, 16.42), ("LC_B", 3.35, 16.42), ("LC_A", 3.95, 16.20)): via(n, (x, y))
path("LC_A", FC, .12, [(1.3, 16.20), (1.5, 16.03), (3.75, 16.03), (3.95, 16.20)], .1); path("LC_B", FC, .12, [(1.9, 16.42), (3.35, 16.42)])
# ------------------------------------------------------------------ bridge: depth sensor
for n in BROW[5:]: path(n, FC, .1, [(-56, YF[n]), (45, YF[n])])
path("SCL0", FC, .1, [(-56, 16.4), (0, 16.4), pad("U1", "C4")], .3); path("SDA0", FC, .1, [(-56, 16.6), (.75, 16.6), pad("U1", "C3")], .3)
path("TOF_INT", FC, .1, [(-56, 16.8), (4.55, 16.8), (4.55, 11.40), (.75, 11.40), pad("U1", "A3")], .3); path("TOF_LPN", FC, .1, [(-56, 17.0), (4.76, 17.0), (4.76, 11.16), (-.75, 11.16), pad("U1", "A5")], .3)
path("TOF_INT", FC, .1, [(3.95, 11.40), pad("R6", 2)]); path("TOF_LPN", FC, .1, [(-.75, 12.3), pad("R5", 2)])
path("TOF_IO", FC, .1, [pad("U1", "C2"), (1.5, 15.72), (1.62, 15.81), (3.6, 15.81), pad("R7", 2)], .08); path("TOF_RST", FC, .1, [pad("U1", "A1"), pad("R8", 1)])
for p in ((3.3, 14.3), (-3.3, 14.3), (0, 12.65), (-2.4, 12.65)): via("V31", p)
path("V31", BC, .3, [(2.80, 14.3), (3.3, 14.3)]); path("V31", FC, .3, [(3.3, 14.3), pad("U1", "B1")]); path("V31", FC, .3, [(-3.3, 14.3), pad("U1", "B7")]); path("V31", FC, .2, [(0, 12.65), pad("U1", "A4")])
path("V31", FC, .25, [(3.3, 14.3), pad("C14", 1)]); path("V31", FC, .2, [pad("C14", 1), pad("R7", 1)]); path("V31", FC, .15, [(3.3, 14.3), (3.36, 13.0), pad("R6", 1)], .15)
path("V31", FC, .3, [(-3.3, 14.3), pad("C15", 1)]); path("V31", FC, .3, [pad("C15", 1), pad("C11", 1)]); path("V31", FC, .2, [(-2.4, 12.65), pad("R5", 1)])
# ------------------------------------------------------------------ light
path("IR_K", FC, .1, [(-56, 17.2), (6.4, 17.2)]); kk = G.BR
def lanes(q, d1):
    """down a branch at the distance q outwards from its middle, up to d1 along the straight piece"""
    return [(6.9+q, 13.6)]+G.off_line(G.BR[1:4], q)[:2]+[G.tg(1, 0, d1, q)]
path("IR_K", FC, .1, [(6.4, 17.2)]+lanes(-.5, -2.0)+[G.tg(1, 0, -1.72, 0)], [.8, .8, .8, .2]); path("IR_K", FC, .1, [(4.97, 17.2), (4.97, 9.95), (-4.97, 9.95), (-4.97, 13.95), (-6.4, 13.95)]+[(-x, y) for x, y in lanes(-.5, -2.0)[1:]+[G.tg(1, 0, -1.72, 0)]], [.3, .3, .3, .4, .8, .8, .2])
path("V31", BC, .3, [(3.3, 14.3), (7.35, 14.3)]); path("V31", BC, .3, [(-3.3, 14.3), (-7.35, 14.3)])
for sd in (1, -1):
    via("V31", (7.35, 14.3), sd); path("V31", FC, .25, [(7.35, 14.3), (7.4, 13.6)]+lanes(.5, 4.2)[1:]+[G.tg(1, 0, L_/2, 0)], [.2, .8, .8, .3], sd); m = G.tg(1, 0, L_/2, 0); via("V31", m, sd); r1, r2, d1, d2 = ("R3", "R4", "D3", "D4") if sd == 1 else ("R1", "R2", "D1", "D2")
    path("V31", BC, .25, [m, padp(r1, 1)], side=sd); path("V31", BC, .25, [m, padp(r2, 1)], side=sd); via("IR_K", G.tg(1, 0, -1.72, 0), sd)
    for r, d in ((r1, d1), (r2, d2)): path(b.padnet[(r, "2")], BC, .3, [padp(r, 2), padp(d, 2)], side=sd)
    path("IR_K", BC, .1, [G.tg(1, 0, -1.72, 0), padp(d1, 1)], side=sd); path("IR_K", BC, .1, [G.tg(1, 0, -1.72, 0), G.tg(1, 0, -1.72, -.4), G.tg(1, 0, -1.2, -.757), G.tg(1, 0, L_+.95, -.757), G.tg(1, 0, L_+.95, -.4)], .15, sd)
# ------------------------------------------------------------------ left brow and corner: the data lines change to the rear copper in a staircase
DL = ["CAML_MCLK", "CAML_PCLK", "CAML_D0", "CAML_D1", "CAML_D2", "CAML_D3"]; FL_ = ["CAML_TRIG", "CAML_FVLD", "CAML_LVLD", "SCL1", "SDA1"]
Q0 = G.DIAG0/W2; QV = Q0+1.15+0.8+0.2+1.175+.02; A0, DA = 28.28, .68; SH = lambda n: [(45, YF[n]), (50.6+.414*(YF[n]-17.4), YF[n]), (51.5+.414*(YF[n]-17.4), YF[n]-.9)]; YL = {n: y-.9 for n, y in YF.items()}; AV = A0+4.20
for i, n in enumerate(FL_): flap_f(1, n, i, SH(n), [H(YL[n]), Q(Q0+1.15+.2*i)], [.3, .3, 0.8, 0.8])
for i, n in enumerate(DL):
    q0 = lambda j: QV-.375-.2*(i-j-1) if j < i else QV; aj = lambda j: A0+DA*j; y = YL[n]; pts = SH(n)+[G.isect(H(y), Q(q0(0)))]      # front: below the vias of the lanes before it, then up into its own
    for j in range(i): s_ = aj(j)+.165+.083*(i-j-1); d = q0(j+1)-q0(j); pts += [aq(s_, q0(j)), aq(s_+d, q0(j+1))]
    pts.append(aq(aj(i), QV)); path(n, FC, .1, pts, .12); via(n, aq(aj(i), QV))
    qb = lambda j: QV+.375+.2*(j-i-1) if j > i else QV; qe = Q0+2.75+.2*(5-i); st = [aq(aj(i), QV)]                                    # rear: above the vias of the lanes after it, then together
    for j in range(i+1, 6): e_ = aj(j)-.165-.083*(j-1-i); d = qb(j)-qb(j-1); st += [aq(e_-d, qb(j-1)), aq(e_, qb(j))]
    s5 = aj(5)+.255; s_ = s5 if i == 5 else s5-.092+.083*(4-i); st += [aq(s_, qb(5)), aq(s_+qb(5)-qe, qe)]; flap_b(1, n, 6-i, st, [Q(qe)], [.12]*(len(st)-1)+[.6])
QS = Q0+2.33; yv = RB_["V15"][0]; via("V15", aq(AV, QS)); path("V15", BC, .2, [(45, yv), G.isect(H(yv), Q(QS)), aq(AV, QS)], .8)
ls = [Q(QS), NK(2.16), FL(UF[5]), L45(2.90), LL(2.20)]; path("V15", FC, .12, [aq(AV, QS)]+corners(ls)+[G.flap(1, .42, 2.20)], [0.6, 0.25, 0.4, 0.2]); via("V15", G.flap(1, .42, 2.20)); path("V15", BC, .12, [G.flap(1, .42, 2.20), padp("J3", 12)])
path("V15", FC, .2, [aq(AV, QS), pad("C7", 1)])
v_near(1, "V28", UB[0], [(45, RB_["V28"][0])], [H(RB_["V28"][0]), Q(Q0+1.4)], [0.8, 0.8], [(.35, 1.80), (-.9, 1.80)], [.15]); path("V28", BC, .12, [G.flap(1, -.9, 1.80), padp("J3", 11)]); path("V28", BC, .12, [G.flap(1, .35, -1.80), padp("J3", 2)])
via("V28", (46.6, 16.93)); path("V28", BC, .2, [(46.6, 16.93), (46.6, RB_["V28"][0])]); path("V28", FC, .25, [(46.6, 16.93), pad("C5", 1)])
path("GND", FC, .2, [aq(33.7, QS+.27)]+corners([Q(QS+.27), NK(2.42), FL(UF[6]), L45(3.35), LL(2.90)])+[G.flap(1, .1, 2.90)], [0.5, 0.25, .4, .3]); via("GND", G.flap(1, .1, 2.90))
for x in (53.0, 54.0, 55.0): via("GND", (x, 19.22)); path("GND", FC, .3, [(53.0, 19.22), (55.0, 19.22)]); path("GND", BC, .3, [(53.0, 19.22), (55.0, 19.22)])
# left battery cell
qv = 55.74; yL = 15.55; path("VBAT_L", BC, .3, [(56, RB_["VBAT_L"][0]), (56.8, RB_["VBAT_L"][0]), (57.3, 18.90), G.isect(H(18.90), Q(qv)), G.isect(Q(qv), H(yL)), (64.6, yL)], [.3, .3, .6, .6])
path("VBAT_L", BC, .7, [(64.2, 15.40), (XS+.6, 15.40), tL(12.6, 2.2), tL(28.0, 2.2)], [1.2, 1.2])
for ds in (26.85, 27.45):
    for dv in (1.6, 2.2, 2.8): via("VBAT_L", tL(ds, dv))
path("VBAT_L", BC, 1.6, [tL(26.6, 2.2), tL(27.7, 2.2)]); path("VBAT_L", FC, 1.5, [tL(27.1, 2.2), pad("F1", 2)]); path("CELL_L", FC, 1.7, [pad("F1", 1), pad("BT1", 1)])
# ------------------------------------------------------------------ capacitors on the flaps
for sd, cs in CAP.items():
    for ref, (n, l1, l2, t) in cs.items():
        pin = {"C20": 11, "C21": 2, "C22": 12, "C24": 2, "C25": 11, "C26": 12}.get(ref); src = padp(REF[sd], pin) if pin else padp({"C23": "C21", "C27": "C24"}[ref], 1); path(n, BC, .15, [src, padp(ref, 1)], side=sd)
path("V15", BC, .15, [padp("J2", 12), padp("C22", 1)], side=-1)
exec((HERE/"finish.py").read_text())
