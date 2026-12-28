"""FRONT flex for the thin frame (Rev B): geometry, pure python. Flat pattern seen from the front: x = wearer's left, y = up (mm), as in
hardware/cad/revb. side = +1 left, -1 right. The front part lies at z = ZF; the temple tails bend back at x = +-XB and pass through the axis of the hinge;
the camera flaps bend back about the fold line; the two LED branches step back through the rear plate (DROP mm of extra length)."""
import math, sys, pathlib, importlib.util
_s = importlib.util.spec_from_file_location("ageom", pathlib.Path(__file__).resolve().parents[2]/"front/gen/geom.py"); _a = importlib.util.module_from_spec(_s); _s.loader.exec_module(_a)
corner, fillet, arcpts = _a.corner, _a.fillet, _a.arcpts                  # drawing helpers of Rev A
ZF, T = 14.0, 0.09                                                     # middle of the flex in the front, thickness
# ---- temples
DROOP = 13.0; CD, SD = math.cos(math.radians(DROOP)), math.sin(math.radians(DROOP))
XB, RB, AXIS, TAILZ = 63.5, 1.1, (64.2, 9.5), 5.0                        # bend starts, radius to the middle, hinge axis (x, z), from here on the flex lies in the plane of the tail
TAIL0 = (63.90925, 13.74589, 12.58594); TDS = (0.0871557, -0.2240951, -0.9706623); TDV = (0.0, 0.9743701, -0.2249511)   # tail axis in the frame of the front (cad/revb), left
def _path():
    """middle line of the bend in (x, z): points and running length"""
    s = (TAILZ-TAIL0[2])/TDS[2]; e = (TAIL0[0]+s*TDS[0], TAILZ); th = math.radians(90)
    for _ in range(50):                                               # angle at which the arc runs into the straight piece to the axis
        p = (XB+RB*math.sin(th), ZF-RB*(1-math.cos(th))); th = math.pi/2+math.atan2(p[0]-AXIS[0], p[1]-AXIS[1])
    P = [(XB, ZF)]+[(XB+RB*math.sin(th*i/12), ZF-RB*(1-math.cos(th*i/12))) for i in range(1, 13)]+[AXIS, e]; L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+math.dist(a, b))
    return P, L, s
BP, BL, S0 = _path()
XT, YT = XB+BL[-1]-S0*CD, TAIL0[1]                                       # flat position of s = 0
def tail(side, s, v): return (side*(XT+s*CD+v*SD), YT-s*SD+v*CD)         # s along the tail as in Rev A (J1 at SJ1), v up across it
SJ1 = 24.0; LEN = {1: 44.0, -1: 30.6}; HT = 6.0                          # J1, lengths, half width
PY = (11.06, 16.16)                                                    # the strip in the hinge passage
XS = XB+BL[-1]                                                         # the strip leaves the horizontal here
# ---- cameras: fold line, flap
F = (60.2221, 0.8309); U = (0.29889, 0.954288); F0 = (0.954288, -0.29889); REACH, PSI, TILT = 4.4126, math.radians(4.0), math.radians(65.087)
RC = 1.0; TN = RC*math.tan(TILT/2); KA, KB = -TN, -TN+RC*TILT           # middle radius of the fold; the arc runs from KA to KB across the fold line
CC = (F[0]+(REACH+KB-TN)*F0[0], F[1]+(REACH+KB-TN)*F0[1])                 # the arc is 0.14 mm shorter than the two straight legs
TF = (math.cos(PSI)*U[0]+math.sin(PSI)*F0[0], math.cos(PSI)*U[1]+math.sin(PSI)*F0[1]); LF = (-math.sin(PSI)*U[0]+math.cos(PSI)*F0[0], -math.sin(PSI)*U[1]+math.cos(PSI)*F0[1])
def flap(side, t, l): return (side*(CC[0]+t*TF[0]+l*LF[0]), CC[1]+t*TF[1]+l*LF[1])     # t along the tail of the module (up), l along the rows, outwards
def fold(side, u, k): return (side*(F[0]+u*U[0]+k*F0[0]), F[1]+u*U[1]+k*F0[1])
# ---- lens, brow
LX = lambda y: 60.0-6.5*(12.0-y)/26.5                                     # temporal edge of the lens
SEC = math.hypot(6.5, 26.5)/26.5
YB = (16.15, 19.70)                                                    # brow strip
def nx(o, y): return LX(y)+o*SEC                                         # x at the distance o from the lens edge
DIAG0 = 72.0                                                           # upper temporal cut of the lens: x + y
def lens_corner(o, c=None):
    """where the line x + y = c (default: at the distance o from the upper cut) meets the line at the distance o from the temporal edge"""
    c = DIAG0+o*math.sqrt(2) if c is None else c; y = (c-60.0-o*SEC+6.5*12/26.5)/(1+6.5/26.5); return (c-y, y)
# ---- LED branches
DROP = 0.60; STEP = ((13.0, 14.0), (11.5, 13.25), (9.6, 11.94))          # (y, z) of the step through the rear plate
LEDS = ((10.9, 4.0-DROP), (12.3, -5.0-DROP)); BW = 1.02                   # flat positions, half width
_k = (LEDS[1][0]-LEDS[0][0])/(LEDS[1][1]-LEDS[0][1])
BR = [(6.9, 13.0), (6.9, 9.6-DROP), (LEDS[0][0]+2.2*_k, LEDS[0][1]+2.2), LEDS[0], LEDS[1], (LEDS[1][0]-1.65*_k, LEDS[1][1]-1.65)]
def tg(side, i, d, q):
    """d down the straight piece from LED i, q outwards (away from the nose)"""
    L = math.dist(*LEDS); e = ((LEDS[1][0]-LEDS[0][0])/L, (LEDS[1][1]-LEDS[0][1])/L); return (side*(LEDS[i][0]+e[0]*d-e[1]*q), LEDS[i][1]+e[1]*d+e[0]*q)
SLIT = 13.35                                                            # between a branch and the bridge, up to here
TONGUE = (34.5, 4.7, 14.93)                                            # contacts of the cell: middle, half width, lower edge
FT = (-2.95, 5.40); FE = 3.95                                            # flap: from t to u of the upper edge, outer end
def half(side):
    """outline (x, y, radius) from the top centre clockwise on the left side, mirrored for the right"""
    L = LEN[side]; t = lambda s, v: tail(1, s, v); f = lambda a, b: flap(1, a, b)
    off = lambda o: DIAG0+o*math.sqrt(2)                              # line x + y = const at the distance o from the upper temporal cut
    up = 79.35 if side == 1 else 78.30                                  # outer edge of the diagonal; on the left the lines of the camera change layers there
    e = 0.89; y1 = PY[0]; xr = lambda y: nx(2.75, y)              # inner edge of the neck, its outer edge
    ut = FT[1]
    lo = [(up-YB[1], YB[1], 0.6), (up-PY[1], PY[1], 0.6), (XS, PY[1], 2.5), (*t(12.6, HT), 2.5), (*t(L, HT), 1.5), (*t(L, -HT), 1.5), (*t(12.6, -HT), 2.5), (XS-0.3, PY[0], 2.0),
          (xr(y1), y1, 0.7), (xr(6.35), 6.35, 0.2), (*fold(1, ut, -0.52), 0.3), (*fold(1, ut, 3.9), 1.0), (*f(3.6, FE), 1.0), (*f(FT[0], FE), 1.0), (*f(FT[0], -3.45), 0.8), (*fold(1, -2.2, 0.75), 0.6), (*fold(1, -2.35, -0.75), 0.5),
          (nx(e, -1.9), -1.9, 0.5), (*lens_corner(e), 1.0), (off(e)-YB[0], YB[0], 1.2)]
    c, h, yb = TONGUE; lo += [(c+h, YB[0], 0.4), (c+h, yb, 0.4), (c-h, yb, 0.4), (c-h, YB[0], 0.4)]
    a, b2, c2, d2 = BR[1], BR[2], BR[3], BR[5]
    out, inn = off_line(BR[1:], BW), off_line(BR[1:], -BW)
    lo += [(7.9, YB[0], 0.6), (7.9, out[0][1], 1.2)]+[(*p, 1.2) for p in out[1:-1]]+[(*out[-1], 0.5), (*inn[-1], 0.5)]+[(*p, 1.2) for p in inn[1:-1][::-1]]+[(5.9, inn[0][1], 1.2), (5.9, SLIT, 0.29), (5.3, SLIT, 0.29), (5.3, 9.55, 0.8)]
    return [(side*x, y, r) for x, y, r in lo]
def off_line(P, o):
    """polyline shifted o to the left of its direction (down = towards the outside); starts on the vertical"""
    ls = []
    for a, b in zip(P, P[1:]): L = math.dist(a, b); d = ((b[0]-a[0])/L, (b[1]-a[1])/L); ls.append(((a[0]-d[1]*o, a[1]+d[0]*o), d))
    pts = []
    first = (P[0][0]+o, P[0][1]); L0 = ((first[0], 0), (0, -1)); pts.append(isect(L0, ls[0]))
    for l1, l2 in zip(ls, ls[1:]):
        if abs(l1[1][0]*l2[1][1]-l1[1][1]*l2[1][0]) < 1e-6: continue
        pts.append(isect(l1, l2))
    q, d = ls[-1]; n = math.dist(P[-2], P[-1]); pts.append((q[0]+d[0]*n, q[1]+d[1]*n)); return pts
def isect(l1, l2):
    (p, d), (q, e) = l1, l2; D = d[0]*e[1]-d[1]*e[0]; t = ((q[0]-p[0])*e[1]-(q[1]-p[1])*e[0])/D; return (p[0]+t*d[0], p[1]+t*d[1])
def outline(): return half(1)+half(-1)[::-1]
def polygon(prims=None, n=10):
    out = []
    for p in prims or fillet(outline()):
        if p[0] == "A": out += arcpts(*p[1:], n)
    return out
# ---- folding: flat (x, y) -> frame of the front (x, y, z), and the direction that was "front" on the flat board
def where(p):
    """which part of the flex: tail, camera, branch or flat"""
    x, y = abs(p[0]), p[1]
    if x > XB and (y > 9.3 or x > 74): return "tail"
    k = (x-F[0])*F0[0]+(y-F[1])*F0[1]
    if x > 50 and k > KA and y < 6.6: return "camera"
    if 5.6 < x < 20 and y < STEP[0][0]: return "branch"
    return "flat"
def bend(p):
    s = 1 if p[0] >= 0 else -1; x, y = abs(p[0]), p[1]; w = where(p)
    if w == "tail":
        d = x-XB; i = 0
        if d >= BL[-1]: h = d-BL[-1]; k = (BP[-1][0]+h*TDS[0]/CD, y, BP[-1][1]+h*TDS[2]/CD); return (s*k[0], k[1], k[2]), (s*0.9959, 0.0, 0.0895)
        while BL[i+1] < d: i += 1
        f = (d-BL[i])/(BL[i+1]-BL[i]); a, b = BP[i], BP[i+1]; e = ((b[0]-a[0]), (b[1]-a[1])); n = math.hypot(*e); return (s*(a[0]+f*e[0]), y, a[1]+f*e[1]), (s*-e[1]/n, 0.0, e[0]/n)
    if w == "camera":
        X, Y = x-F[0], y-F[1]; u = X*U[0]+Y*U[1]; k = X*F0[0]+Y*F0[1]
        if k < KB: a = (k-KA)/RC; r, z = RC*math.sin(a)-TN, -RC*(1-math.cos(a))
        else: a = TILT; q = TN+k-KB; r, z = q*math.cos(TILT), -q*math.sin(TILT)
        return (s*(F[0]+u*U[0]+r*F0[0]), F[1]+u*U[1]+r*F0[1], ZF+z), (s*math.sin(a)*F0[0], math.sin(a)*F0[1], math.cos(a))
    if w == "branch":
        P = [(q, z) for q, z in STEP]; d = STEP[0][0]-y; L = [0]
        for a, b in zip(P, P[1:]): L.append(L[-1]+math.dist(a, b))
        if d >= L[-1]: return (p[0], P[-1][0]-(d-L[-1]), P[-1][1]), (0, 0, 1)
        i = 0
        while L[i+1] < d: i += 1
        f = (d-L[i])/(L[i+1]-L[i]); a, b = P[i], P[i+1]; return (p[0], a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1])), (0, 0, 1)
    return (p[0], y, ZF), (0, 0, 1)
if __name__ == "__main__":
    from shapely.geometry import Polygon, Point
    P = Polygon(polygon()); print("valid", P.is_valid, "area", round(P.area, 1), "bounds", [round(v, 2) for v in P.bounds], "XT", round(XT, 3), "XS", round(XS, 3), "S0", round(S0, 3), "drop", round(sum(math.dist(a, b) for a, b in zip(STEP, STEP[1:]))-(STEP[0][0]-STEP[-1][0]), 3))
    print("camera fold: arc", round(RC*TILT, 3), "two tangents", round(2*RC*math.tan(TILT/2), 3))
    from PIL import Image, ImageDraw
    S = 14; im = Image.new("RGB", (112*S, 48*S), "white"); d = ImageDraw.Draw(im); M = lambda p: ((p[0]+2)*S, (24-p[1])*S)
    d.polygon([M(p) for p in polygon()], fill=(230, 180, 90), outline="black")
    d.line([M(fold(1, -3, 0)), M(fold(1, 6, 0))], fill="blue"); d.line([M((XB, 9)), M((XB, 18))], fill="blue"); d.line([M((60, 12)), M((53.5, -14.5))], fill="red"); d.line([M((60, 12)), M((57, 15)), M((11.5, 15))], fill="red")
    d.polygon([M(flap(1, a, b)) for a, b in ((-1.3, -3.55), (1.3, -3.55), (1.3, 3.55), (-1.3, 3.55))], outline="green")
    for q in LEDS: d.ellipse([M((q[0]-.6, q[1]+.6)), M((q[0]+.6, q[1]-.6))], outline="green")
    im.save("/tmp/b/outline.png")
