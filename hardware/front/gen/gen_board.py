#!/usr/bin/python3.12
"""FRONT flex: outline, placement and every trace, drawn from the geometry in geom.py. No autorouter: the traces run in ordered
bundles with concentric bends, cross the temple folds at a right angle, and change layer only at a pin. -> front.kicad_pcb"""
import sys, pathlib, json, math
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; CG = HERE.parents[1]/"core/gen"
sys.path[:0] = [str(HERE), str(CG)]
import importlib.util
def mod(n, p): s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
from nfpcb import *; from netread import read; from j1map import T, B as BR, PIN; import prj
P = mod("fparts", HERE/"parts.py").P
import geom as G
FC, BC = pcbnew.F_Cu, pcbnew.B_Cu
X = lambda p: (p[0], -p[1])          # head frame -> board
nets, comps = read(ROOT/"build/front.net"); b = B(2, 0.12, "Near Far FRONT"); b.ds.m_CopperEdgeClearance = mm(0.2); b.ds.m_HoleClearance = mm(0.2); b.ds.m_SolderMaskExpansion = mm(0.05); b.load(ROOT/"nf.pretty", P); b.set_nets(nets)
assert set(comps) == set(P), set(comps) ^ set(P)
VD, VH = 0.45, 0.20
def N(n): return n if n in b.nets else [k for k in b.nets if k.split("/")[-1] == n][0]
VIAS = []; TR = []
def via(n, p): b.via(N(n), *X(p), VD, VH); VIAS.append((N(n), p))
def path(n, layer, w, pts, r=0.3):
    """polyline in the head frame with rounded corners. r: one radius or a list for the inner points"""
    R = list(r) if isinstance(r, (list, tuple)) else [r]*(len(pts)-2)
    assert len(R) == len(pts)-2, (n, len(R), len(pts))
    prev = pts[0]; TR.append((N(n), layer, w, pts))
    for i in range(1, len(pts)-1):
        c = G.corner(pts[i-1], pts[i], pts[i+1], R[i-1]); b.track(N(n), layer, w, X(prev), X(c[0]))
        if math.dist(c[0], c[2]) > 1e-4: b.arc(N(n), layer, w, X(c[0]), X(c[1]), X(c[2]))
        prev = c[2]
    b.track(N(n), layer, w, X(prev), X(pts[-1]))
def isect(l1, l2):
    (p, d), (q, e) = l1, l2; D = d[0]*e[1]-d[1]*e[0]; t = ((q[0]-p[0])*e[1]-(q[1]-p[1])*e[0])/D; return (p[0]+t*d[0], p[1]+t*d[1])
def corners(lines): return [isect(a, c) for a, c in zip(lines, lines[1:])]
def off(p, q, o):
    """line p->q shifted o to the left"""
    L = math.dist(p, q); d = ((q[0]-p[0])/L, (q[1]-p[1])/L); return ((p[0]-d[1]*o, p[1]+d[0]*o), d)
tl = lambda s, v: G.tail(-1, s, v); tL = lambda s, v: G.tail(1, s, v)
def tline(side, v): p, q = G.tail(side, 10, v), G.tail(side, 0, v); return (p, ((q[0]-p[0])/10, (q[1]-p[1])/10))
H = lambda y: ((0, y), (1, 0)); VX = lambda x: ((x, 0), (0, 1)); D45 = lambda c: ((-c, 0), (2**-0.5, -2**-0.5))
SB = 2.6                                                       # the 13 degree bend sits here, behind the fold
def v_of(Y): return (Y-G.YF+SB*G.SD)/G.CD                     # tail lane that becomes the horizontal Y
# ------------------------------------------------------------------ placement
deg = lambda a: round(math.degrees(a), 1); DR = G.DROOP
b.place("J1", *X(tl(G.SJ1, 0)), DR)
for ref, side in (("J2", -1), ("J3", 1)):
    ex = (-G.LF[0], -G.LF[1]) if side == 1 else (-G.LF[0], G.LF[1]); b.place(ref, *X(G.flap(side, 0, 0)), -deg(math.atan2(ex[1], ex[0])), "B")
b.place("U1", 0, -12.5, 0)
for ref, x in (("U2", -24.2), ("U3", 24.2)): b.place(ref, x, -18.4, 90)
for ref, x in (("J4", -59.6), ("J5", 59.6)): b.place(ref, x, -15.25, 270)
A, Bd = (11.1, 1.5), (13.5, -8.5); LT_ = math.dist(A, Bd); D_ = ((Bd[0]-A[0])/LT_, (Bd[1]-A[1])/LT_)
def tg(side, d, q): return (side*(A[0]+D_[0]*d-D_[1]*q), A[1]+D_[1]*d+D_[0]*q)      # d down the tongue from LED A, q outwards (temporal)
def orient(c, t): return deg(math.atan2(t[1]-c[1], t[0]-c[0]))
for ref, side, d, up in (("D1", -1, 0, 1), ("D2", -1, LT_, -1), ("D3", 1, 0, 1), ("D4", 1, LT_, -1)):   # pad 1 (cathode) up for A, down for B
    c, t = tg(side, d, 0), tg(side, d-up*0.95, 0); b.place(ref, *X(c), -orient(c, t), "B")
for ref, side, d, up in (("R1", -1, 2.9, 1), ("R2", -1, LT_-2.9, -1), ("R3", 1, 2.9, 1), ("R4", 1, LT_-2.9, -1)):   # pad 1 = V31, away from the LED
    c, t = tg(side, d, 0), tg(side, d-up*0.45, 0); b.place(ref, *X(c), orient(c, t))
b.place("R7", 1.95, -14.5, 180); b.place("R6", 3.6, -12.95, 90); b.place("R8", 3.6, -11.55, 270); b.place("R5", -1.65, -10.5, 0)
b.place("C14", -2.95, -10.5, 180); b.place("C15", -3.6, -12.85, 270); b.place("C11", 2.9, -16.0, 0)
b.place("C12", -23.55, -17.35, 180); b.place("C13", 24.85, -17.35, 0)
# left cell line: 1 uF + 100 nF at J1 and at the fold of the left temple
for ref, s_ in (("C16", 28.95), ("C17", 29.65)): b.place(ref, *X(tl(s_, 3.45)), DR+90)
b.place("C18", 61.6, -19.85, 0); b.place("C19", 61.6, -19.1, 0)
# 100 nF at every supply pin of the cameras, rear face, over the stiffener: (side, t, l) of the land at the pin and of the ground land
CAMC = {"C20": (1, (-2.0, 1.75), (-2.6, 1.75)), "C21": (1, (-2.0, -2.0), (-2.6, -2.0)), "C22": (1, (-2.0, 2.55), (-2.6, 2.55)),
        "C23": (-1, (-2.2, -1.62), (-2.2, -1.02)), "C24": (-1, (-2.0, 1.9), (-2.6, 1.9)), "C25": (-1, (-1.85, -2.72), (-2.45, -2.72))}
for ref, (sd, p1, p2) in CAMC.items(): q1, q2 = G.flap(sd, *p1), G.flap(sd, *p2); b.place(ref, *X(((q1[0]+q2[0])/2, (q1[1]+q2[1])/2)), -orient(q2, q1), "B")
b.place("F1", *X(tL(30.5, 2.2)), 180-DR); b.place("BT1", *X(tL(39.5, 0)), -DR)
for ref, y, a in (("C1", 13.6, 90), ("C2", 11.6, 90), ("C6", 10.05, 270), ("C3", 8.15, 90), ("C4", 6.4, 270)): b.place(ref, -55.25, -y, a)
for ref, y in (("C5", 12.6), ("C8", 10.4), ("C10", 8.8), ("C7", 6.4), ("C9", 4.4)): b.place(ref, 54.65 if y > 5 else 54.35, -y, 90)
for i, p in enumerate(((8.5, 18.0), (-11.9, 17.75), (-16.0, 17.75), (-19.4, 17.75))): b.place(f"TP{i+1}", *X(p))
# fiducials: two at J1, one on each camera flap (board only, 0.5 mm copper in a 1.0 mm window)
FID = [(tl(16.1, 0.45), "F"), (tl(29.4, -4.2), "F"), (G.flap(1, -2.5, 3.5), "B"), (G.flap(-1, -2.5, 3.2), "B")]
for i, (p, sd) in enumerate(FID, 1):
    f = pcbnew.FootprintLoad(str(ROOT/"nf.pretty"), "FID_0.5"); f.SetFPID(pcbnew.LIB_ID("nf", "FID_0.5")); f.SetReference(f"FID{i}"); f.SetValue("Fiducial"); b.b.Add(f); f.SetPosition(V(*X(p)))
    if sd == "B": f.Flip(V(*X(p)), True)
    f.SetAttributes(f.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
pad = lambda r, n: (lambda q: (q[0], -q[1]))(b.pad(r, n))
# ------------------------------------------------------------------ outline
for p in G.fillet(G.outline()):
    if p[0] == "L": b.gline(X(p[1]), X(p[2]), pcbnew.Edge_Cuts)
    elif p[1] != p[3]: b.garc(X(p[1]), X(p[2]), X(p[3]), pcbnew.Edge_Cuts)
YR = dict(V28=16.97, V15=17.47, ML_A1=17.91, ML_A2=18.24, ML_B1=18.57, ML_B2=18.90, V31=19.375, VBAT_L=20.12)
# ------------------------------------------------------------------ right tail, front copper: J1 -> fold
TL = ["CAML_MCLK", "CAML_PCLK", "CAML_D0", "CAML_D1", "CAML_D2", "CAML_D3", "SDA1", "SCL1", "CAML_LVLD", "CAML_FVLD", "CAML_TRIG", "HALL_L", "IR_K", "TOF_LPN", "TOF_INT", "SDA0", "SCL0", "HALL_R"]
CL = TL[:11]; CR = ["CAMR_LVLD", "CAMR_FVLD", "CAMR_TRIG", "CAMR_MCLK", "CAMR_PCLK", "CAMR_D0", "CAMR_D1", "CAMR_D2", "CAMR_D3"]; MR = ["MR_A1", "MR_A2", "MR_B1", "MR_B2"]
Y = {n: 22.60-0.203*i for i, n in enumerate(TL)}; Y |= dict(zip(MR, (17.5, 16.45, 15.75, 15.2))); Y |= {n: 14.50-0.21*i for i, n in enumerate(CR)}
va = {n: 1.93+0.203*i for i, n in enumerate(TL[::-1])}; va |= {n: -2.54-0.33*i for i, n in enumerate(MR)}; va |= {n: -3.80-0.203*i for i, n in enumerate(CR)}
sk = {}
for k, n in enumerate(T, 1): sk.setdefault(n, []).append((19.2+0.4*(k-1), 1.355))
for k, n in enumerate(BR, 1): sk.setdefault(n, []).append((19.2+0.4*(k-1), -1.355))
W1 = lambda n: 0.22 if n in MR else 0.10
def tail_f(n):
    """J1 pad -> lane beside the connector -> fold lane, up to s = 4"""
    s, v = sk[n][0]; path(n, FC, 0.2 if n in MR else 0.10, [tl(s, v), tl(s, va[n]), tl(17.4, va[n])], 0.18)
    path(n, FC, W1(n), [tl(17.4, va[n]), tl(17.0, va[n]), tl(5.6, v_of(Y[n])), tl(4.0, v_of(Y[n]))], [2.0, 2.0]); return tl(4.0, v_of(Y[n]))
ST = {n: tail_f(n) for n in va}; L0 = lambda n: tline(-1, v_of(Y[n]))
def hrun(n, pts, r, w=0.10):
    """from the tail over the fold on the horizontal Y, then pts"""
    path(n, FC, w, [ST[n], isect(L0(n), H(Y[n]))]+pts, [3.0]+r)
# ------------------------------------------------------------------ right motor pads
hrun("MR_A1", [pad("J4", 1)], [], 0.22); hrun("MR_A2", [(-63.2, Y["MR_A2"]), (-61.8, 16.0), pad("J4", 2)], [0.8, 0.8], 0.22)
hrun("MR_B1", [(-63.2, Y["MR_B1"]), (-61.6, 14.5), pad("J4", 3)], [0.8, 0.8], 0.22); hrun("MR_B2", [(-63.0, Y["MR_B2"]), (-60.95, 13.0), pad("J4", 4)], [0.8, 0.6], 0.22)
# ------------------------------------------------------------------ camera flaps: lanes sorted by the order in which their pins come
PINS = dict(TRIG=4, FVLD=5, LVLD=6, SCL=7, SDA=8, V28=11, V15=12, MCLK=14, PCLK=16, D0=17, D1=18, D2=19, D3=20)
def pin_l(side, num): q = -2.2+0.4*(num-1 if num <= 12 else 24-num); return q if side == 1 else -q
key = lambda n: n.split("_")[-1] if "_" in n else (n[:3] if n[0] == "S" else n)
NEAR = {1: ["CAML_TRIG", "CAML_FVLD", "CAML_LVLD", "SCL1", "SDA1"], -1: ["V15", "V28", "CAMR_LVLD", "CAMR_FVLD", "CAMR_TRIG"]}
FAR = {1: ["CAML_D3", "CAML_D2", "CAML_D1", "CAML_D0", "CAML_PCLK", "CAML_MCLK"], -1: ["CAMR_MCLK", "CAMR_PCLK", "CAMR_D0", "CAMR_D1", "CAMR_D2", "CAMR_D3"]}
FL = {}
for sd in (1, -1):
    for i, n in enumerate(NEAR[sd]): FL[(sd, n)] = dict(u=0.30+0.25*i, t=-1.375+0.2*i, vt=-1.76 if i % 2 == 0 else -2.22)
    for i, n in enumerate(FAR[sd]): FL[(sd, n)] = dict(u=1.90+0.25*i, t=0.975+0.2*i, vt=0.60 if i % 2 == 0 else 0.14)
    if sd == -1: FL[(-1, "V15")]["vt"], FL[(-1, "V28")]["vt"] = -2.22, -1.76
    for n in NEAR[sd]+FAR[sd]: FL[(sd, n)]["l"] = pin_l(sd, PINS[key(n)])
def fline(side, u): return (G.fold(side, u, 0), (side*G.F0[0], G.F0[1]))
def lline(side, t): return (G.flap(side, t, 0), (side*G.LF[0], G.LF[1]))
CAMREF = {1: "J3", -1: "J2"}
def finish(side, n, start, lines, r, w=0.10):
    """over the camera fold at a right angle, along the rows, to the via next to the pin; a stub on the rear copper"""
    q = FL[(side, n)]; f = lambda t, l: G.flap(side, t, l); vp = f(q["vt"], q["l"]); ls = lines+[fline(side, q["u"]), lline(side, q["t"])]
    path(n, FC, w, [start]+corners(ls)+[f(q["t"], q["l"]), vp], r+[0.5, 0.12]); via(n, vp); path(n, BC, 0.10, [vp, pad(CAMREF[side], PINS[key(n)])])
# left camera: brow -> down the end piece -> flap
QL = G.fold(1, 1.7, -2.4)
for i, n in enumerate(CL):
    o = 1.1-0.22*i; g = off((56.3, 2.6), QL, o); c1 = isect(L0(n), H(Y[n]))
    path(n, FC, 0.10, [ST[n], c1, (0, Y[n])], [3.0])
    finish(1, n, (0, Y[n]), [H(Y[n]), VX(57.85-0.22*i), g], [0.9+0.21*(10-i), 2.2+o, 2.2-o])
# right camera
QR = G.fold(-1, 1.95, -2.4); WR = (-57.25, 7.0)
for i, n in enumerate(CR):
    o = 0.88-0.22*i; g = off(WR, QR, o); finish(-1, n, ST[n], [L0(n), H(Y[n]), D45(48.45+0.283*i), g], [3.0, 1.0, 2.6+o, 2.0+o])
for n, x, o, y0, r1 in (("V28", -55.95, 1.15, YR["V28"], 2.6), ("V15", -54.55, 1.42, YR["V15"], 2.0)):
    via(n, (x, y0)); path(n, FC, 0.25, [(x, y0), (x, 9.0 if n == "V28" else 6.0)]); finish(-1, n, (x, 9.0 if n == "V28" else 6.0), [VX(x), off(WR, QR, o)], [r1, 2.0+o])
# ------------------------------------------------------------------ bridge: depth sensor. Supplies cross on the rear at y = 16.42
YI, YL = 9.95, 9.72
hrun("SCL0", [(0.0, Y["SCL0"]), pad("U1", "C4")], [0.6]); hrun("SDA0", [(0.75, Y["SDA0"]), pad("U1", "C3")], [0.6])
hrun("TOF_INT", [(4.70, Y["TOF_INT"]), (4.70, YI), (0.75, YI), pad("U1", "A3")], [0.6, 0.3, 0.2]); hrun("TOF_LPN", [(4.95, Y["TOF_LPN"]), (4.95, YL), (-0.75, YL), pad("U1", "A5")], [0.6, 0.4, 0.3])
hrun("IR_K", [(5.45, Y["IR_K"]), (5.45, 15.9)], [0.6]); via("IR_K", (5.45, 15.9))
path("TOF_INT", FC, 0.10, [(4.70, 13.25), pad("R6", 2)]); path("TOF_LPN", FC, 0.10, [(-0.75, 10.5), pad("R5", 2)])
path("TOF_IO", FC, 0.10, [pad("U1", "C2"), (1.5, 14.35), pad("R7", 2)], 0.1); path("TOF_RST", FC, 0.10, [pad("U1", "A1"), (3.1, 11.45), (3.5, 11.85), pad("R8", 1)], [0.1, 0.05])
# ------------------------------------------------------------------ rear copper, brow, from the lower edge up: V28, V15, left motor, V31, left cell, ground.
# No signal of the front copper runs along a motor line (check_overlap.py).
YV = YR["V31"]; YB = 16.42
for x in (6.6, 7.15): via("V31", (x, YV))
path("V31", FC, 0.40, [(6.6, YV), (7.15, YV), (6.9, 16.4), (6.9, 10.6), tg(1, -4.4, -0.2), tg(1, -3.0, -1.05), tg(1, LT_-3.35, -1.05), pad("R4", 1)], [0.2, 0.4, 0.8, 0.8, 0.8, 0.3])
for p in ((6.9, YB), (1.9, YB), (-3.75, YB), (-4.35, YB)): via("V31", p)
path("V31", BC, 0.35, [(6.9, YB), (-4.35, YB)])
path("V31", FC, 0.40, [(1.9, YB), (2.15, 16.1), pad("C11", 1)], 0.1); path("V31", FC, 0.30, [pad("C11", 1), (2.45, 15.0), pad("R7", 1)], 0.1)
path("V31", FC, 0.25, [(2.45, 15.0), (2.98, 14.3), (2.98, 12.72), pad("U1", "B1")], [0.2, 0.15]); path("V31", FC, 0.2, [(2.98, 12.66), pad("R6", 1)])
path("V31", FC, 0.40, [(-3.75, YB), (-4.35, YB), (-4.35, 9.9), (-5.4, 8.6), tg(-1, -4.4, -0.2), tg(-1, -3.0, -1.05), tg(-1, LT_-3.35, -1.05), pad("R2", 1)], [0.2, 0.4, 0.8, 0.8, 0.8, 0.3])
path("V31", FC, 0.30, [(-3.75, YB), (-3.6, 14.9), pad("C15", 1)], 0.2); path("V31", FC, 0.25, [pad("C15", 1), (-3.0, 13.0), (-2.95, 12.7), pad("U1", "B7")], 0.1)
path("V31", FC, 0.25, [(-4.35, 9.9), (-2.3, 9.9), (-2.3, 10.5)], 0.2); path("V31", FC, 0.25, [pad("C14", 1), pad("R5", 1)])
via("V31", (0.0, 10.62)); path("V31", FC, 0.2, [(0.0, 10.62), pad("U1", "A4")]); via("V31", (-2.75, 9.9)); path("V31", BC, 0.25, [(0.0, 10.62), (-2.03, 10.62), (-2.75, 9.9)], 0.2)
# ------------------------------------------------------------------ tongues: light
path("IR_K", BC, 0.2, [(5.45, 15.9), (5.45, 9.6), tg(1, -5.2, 0.0), tg(1, -3.4, 1.1), tg(1, LT_+0.95, 1.1), pad("D4", 1)], [0.6, 0.6, 0.8, 0.3])
path("IR_K", BC, 0.2, [(5.45, 9.9), (4.9, 8.75), (-4.7, 8.75), tg(-1, -5.0, 0.2), tg(-1, -3.4, 1.1), tg(-1, LT_+0.95, 1.1), pad("D2", 1)], [0.6, 0.8, 0.6, 0.8, 0.3])
for side, dk in ((1, "D3"), (-1, "D1")): path("IR_K", BC, 0.2, [tg(side, -0.95, 1.1), pad(dk, 1)])
for side, r in ((1, "R3"), (-1, "R1")): path("V31", FC, 0.25, [tg(side, 3.35, -1.05), pad(r, 1)])
for side, r, dd, d in ((1, "R3", "D3", 1.74), (1, "R4", "D4", LT_-1.74), (-1, "R1", "D1", 1.74), (-1, "R2", "D2", LT_-1.74)):
    n = b.padnet[(r, "2")]; p = tg(side, d, 0); via(n, p); path(n, FC, 0.25, [p, pad(r, 2)]); path(n, BC, 0.3, [p, pad(dd, 2)])
# ------------------------------------------------------------------ Hall sensors
via("V31", (22.45, YV)); path("V31", FC, 0.2, [(22.45, YV), (22.45, 18.4), (22.85, 18.15), pad("U3", 1)], 0.1); path("V31", FC, 0.2, [(22.85, 18.15), (23.1, 17.35), pad("C13", 1)], 0.2)
path("V31", FC, 0.2, [(-3.75, YB), (-3.75, 18.6), (-22.1, 18.6), (-22.1, 17.6), (-22.4, 17.35), pad("C12", 1)], [0.4, 0.4, 0.2, 0.1])
path("V31", FC, 0.15, [pad("C12", 1), (-23.25, 17.755), (-24.75, 17.755), pad("U2", 1)], 0.1)
hrun("HALL_R", [(-25.40, Y["HALL_R"]), (-25.2, 18.65), pad("U2", 4)], [0.2, 0.1]); hrun("HALL_L", [(23.05, Y["HALL_L"]), (23.05, 18.65), pad("U3", 4)], [0.6, 0.15])
# ------------------------------------------------------------------ rear copper of the right tail. The lanes nest like the contacts of J1: the first contact
# from the fold takes the lowest lane. net, width in the tail, width in the brow, lane under J1, place s of the via below the lower row
RL = [("V28", .35, .34, -1.60, 25.6), ("V15", .30, .28, -1.15, 26.0), ("ML_A1", .22, .22, -0.78, 26.8), ("ML_A2", .22, .22, -0.44, 27.2), ("ML_B1", .22, .22, -0.10, 27.6), ("ML_B2", .22, .22, 0.24, 28.0), ("V31", .44, .45, 1.24, 29.15)]
VO = -2.15                                                    # row of vias outside the lower row of lands
for n, wt, wb, vl, sv in RL:
    yy = YR[n]; vb = v_of(yy); vo = VO-0.45 if n in ("V15", "ML_A2", "ML_B2") else VO; via(n, tl(sv, vo))   # two rows, so that a trace fits between the vias
    if n == "V31": path(n, FC, 0.2, [tl(28.4, -1.45), tl(28.8, -1.45)]); path(n, FC, 0.3, [tl(28.8, -1.55), tl(28.8, -1.72), tl(sv, VO)], 0.08)
    else: path(n, FC, 0.14, [tl(sv, -1.355), tl(sv, vo)])
    if n == "V31": via(n, tl(29.72, VO)); path(n, FC, 0.35, [tl(sv, VO), tl(29.72, VO)]); path(n, BC, 0.35, [tl(sv, VO), tl(29.72, VO)])
    path(n, BC, 0.14 if n != "V31" else 0.4, [tl(sv, vo), tl(sv, vl)]); path(n, BC, wt, [tl(sv, vl), tl(24.5, vl)])
    path(n, BC, wt, [tl(24.5, vl), tl(17.0, vl), tl(5.6, vb), tl(4.0, vb)], [2.0, 2.0])
    path(n, BC, wb, [tl(4.0, vb), isect(tline(-1, vb), H(yy)), (0, yy)], [3.0])
XML = {"ML_A1": (60.35, 17.5, 1), "ML_A2": (61.30, 16.0, 2), "ML_B1": (61.65, 14.5, 3), "ML_B2": (62.00, 13.0, 4)}
for n, (x, y, k) in XML.items():
    yy = YR[n]; path(n, BC, 0.22, [(0, yy), (x, yy), (60.75, y)] if k == 1 else [(0, yy), (x, yy), (x, y), (60.75, y)], [0.3] if k == 1 else [0.5, 0.3]); via(n, (60.75, y)); path(n, FC, 0.25, [(60.75, y), pad("J5", k)])
path("V31", BC, 0.45, [(0, YV), (22.45, YV)])
# left cell: contacts 1 and 3 -> three vias -> lane above V31 -> brow -> left tail. Behind the depth sensor's branch it moves down, so that ground vias fit above it
for s in (28.4, 28.8): path("VBAT_L", FC, 0.18, [tl(s, 1.355), tl(s, 2.1)])
path("VBAT_L", FC, 0.9, [tl(28.72, 2.45), tl(29.65, 2.45)])
for s in (28.55, 29.12, 29.69): via("VBAT_L", tl(s, 2.1)); path("VBAT_L", FC, 0.4, [tl(s, 2.1), tl(s, 2.6)])
vb = v_of(YR["VBAT_L"]); path("VBAT_L", BC, 1.0, [tl(29.55, 2.1), tl(17.2, 2.1)]); path("VBAT_L", BC, 0.80, [tl(17.2, 2.1), tl(16.8, 2.1), tl(5.6, vb), tl(4.0, vb)], [2.0, 2.0]); path("VBAT_L", BC, 0.80, [tl(4.0, vb), isect(tline(-1, vb), H(YR["VBAT_L"])), (0, YR["VBAT_L"])], [3.0])
YB2 = 19.47; vb = v_of(YB2); path("VBAT_L", BC, 0.62, [(0, YR["VBAT_L"]), (22.9, YR["VBAT_L"]), (24.4, YB2), isect(H(YB2), tline(1, vb)), tL(8.0, vb)], [1.0, 1.0, 3.0]); path("VBAT_L", BC, 1.0, [tL(8.0, vb), tL(24.5, 2.2), tL(28.0, 2.2)], 3.0)
for ds in (26.85, 27.45):
    for dv in (1.6, 2.2, 2.8): via("VBAT_L", tL(ds, dv))
path("VBAT_L", FC, 1.5, [tL(27.1, 2.2), pad("F1", 2)]); path("CELL_L", FC, 1.7, [pad("F1", 1), pad("BT1", 1)])
for r in ("C16", "C17"): path("VBAT_L", FC, 0.3, [pad(r, 1), tl(28.95 if r == "C16" else 29.65, 2.6)])
via("VBAT_L", (60.65, 19.48)); path("VBAT_L", FC, 0.3, [(60.65, 19.48), pad("C18", 1)]); path("VBAT_L", FC, 0.3, [(60.65, 19.48), pad("C19", 1)])
# I2C of the right camera: front copper between the rows, over the ground strip there, then rear copper below the camera bus, across it in the end piece
for n, s, vi, sv, vj, yb_, c, o, u, t in (("SCL0", 19.6, 0.82, 17.65, -5.52, 12.36, 46.28, 1.15, -0.72, -3.06), ("SDA0", 20.0, 0.55, 18.20, -5.72, 12.14, 46.62, 0.90, -0.47, -2.85)):
    path(n, FC, 0.10, [tl(s, 1.355), tl(s, vi), tl(sv, vi), tl(sv, -2.10)], [0.15, 0.15]); via(n, tl(sv, -2.10))
    vb = v_of(yb_); path(n, BC, 0.10, [tl(sv, -2.10), tl(sv, vj), tl(17.0, vj), tl(5.6, vb), tl(4.0, vb)], [0.3, 2.0, 2.0])
    ls = [tline(-1, vb), H(yb_), D45(c), off(WR, QR, o), fline(-1, u), lline(-1, t)]; q = pad("J2", PINS[n[:3]]); l = pin_l(-1, PINS[n[:3]])
    path(n, BC, 0.10, [tl(4.0, vb)]+corners(ls)+[G.flap(-1, t, l), q], [3.0, 1.0, 2.6+o, 2.0+o, 0.5, 0.12])
# camera supplies on the rear copper: right V28 11 -> 2; left from the brow, inside the rows
path("V28", BC, 0.15, [pad("J2", 11), G.flap(-1, -0.6, -1.8), G.flap(-1, -0.6, 1.8), pad("J2", 2)], 0.2)
for n, x, o, u, t, w in (("V28", 53.75, -1.75, 1.27, -0.60, .1), ("V15", 55.05, -0.90, 1.55, -0.30, .1)):
    yy = YR[n]; g = off((56.3, 2.6), QL, o); ls = [H(yy), VX(x), g, fline(1, u), lline(1, t)]; l = 1.8 if n == "V28" else 2.2
    path(n, BC, 0.34 if n == "V28" else 0.28, [(0, yy), (x, yy), (x, 8.0)], [1.0]); path(n, BC, w+0.05, [(x, 8.0)]+corners(ls[1:])+[G.flap(1, t, l), pad("J3", 11 if n == "V28" else 12)], [2.5, 2.2-o, 0.6, 0.2])
path("V28", BC, 0.15, [G.flap(1, -0.60, -1.8), pad("J3", 2)])
for ref, (sd, p1, _) in CAMC.items():
    n = b.padnet[(ref, "1")]; src = {"C20": pad("J3", 11), "C21": pad("J3", 2), "C22": pad("J3", 12), "C23": G.flap(-1, -1.76, -1.8), "C24": pad("J2", 2), "C25": G.flap(-1, -2.22, -2.2)}[ref]; path(n, BC, 0.18, [src, pad(ref, 1)])
path("V31", FC, 0.3, [(7.0, 18.0), (8.5, 18.0)]); via("V28", (-9.8, 16.97)); path("V28", FC, 0.3, [(-9.8, 16.97), (-10.6, 17.75), (-11.9, 17.75)], 0.3); via("V15", (-15.2, 17.47)); path("V15", FC, 0.3, [(-15.2, 17.47), (-16.0, 17.75)])
# ------------------------------------------------------------------ capacitors in the end pieces
for r in ("C1", "C2", "C6"): p = pad(r, 1); path("V28", FC, 0.2, [(-55.95, p[1]), p])
for r in ("C3", "C4"): p = pad(r, 1); path("V15", FC, 0.2, [(-54.55, p[1]), p])
for r in ("C5", "C8", "C10"): p = pad(r, 1); v = (53.75, p[1]); via("V28", v); path("V28", FC, 0.2, [v, p])
for r in ("C7", "C9"):
    p = pad(r, 1); g = off((56.3, 2.6), QL, -0.90); xv = 55.05 if p[1] > 3.5 else isect(g, H(p[1]))[0]; v = (55.05, p[1]-0.62); via("V15", v); path("V15", FC, 0.2, [v, p])
exec((HERE/"finish.py").read_text())
