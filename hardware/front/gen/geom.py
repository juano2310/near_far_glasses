"""FRONT flex geometry, pure python. Head frame seen from the front: x = wearer's left, y = up (mm). side = +1 left, -1 right."""
import math
DROOP = 13.0
CD, SD = math.cos(math.radians(DROOP)), math.sin(math.radians(DROOP))
XF, YF, WT = 66.0, 17.6, 12.0                        # temple fold, tail centreline there, tail width (CAD R10)
LEN = {1: 44.0, -1: 30.6}                            # tail lengths
SJ1 = 24.0                                           # J1 centre along the right tail
F = (53.012, -9.429); U = (0.702, 0.7122); F0 = (0.7122, -0.702)   # camera fold (left): point, direction, across (outwards)
CC = (57.100, -13.458); TF = (0.9766, 0.2149); LF = (0.2149, -0.9766)  # receptacle centre, tail direction, row direction (left)
def tail(side, s, v): return (side*(XF+s*CD+v*SD), YF-s*SD+v*CD)     # s along the tail from the fold, v up across it
def flap(side, t, l): return (side*(CC[0]+t*TF[0]+l*LF[0]), CC[1]+t*TF[1]+l*LF[1])   # t away from the camera head, l along the rows, outwards
def fold(side, u, k): return (side*(F[0]+u*U[0]+k*F0[0]), F[1]+u*U[1]+k*F0[1])       # u along the camera fold, k past it
def half(side):
    """outline vertices (x, y, radius) from the top centre clockwise on the left side, mirrored for the right side"""
    L = LEN[side]; t = lambda s, v: tail(1, s, v); f = lambda a, b: flap(1, a, b); s0 = (YF+6*CD-23.6)/SD
    v = [(*t(s0, 6), 3.0), (*t(L, 6), 1.5), (*t(L, -6), 1.5), (*t(-0.35, -6), 1.5), (58.7, 5.45, 2.5), (58.7, -1.6, 2.0),
         (*fold(1, 4.7, -1.0), 1.5), (*f(2.75, -3.75), 1.0), (*f(2.75, 4.2), 1.0), (*f(-3.35, 4.2), 1.0), (*f(-3.35, 0.0), 1.5),
         (*fold(1, -2.6, 1.0), 1.5), (*fold(1, -2.8, -1.4), 1.0), (51.1, -5.4, 2.0), (51.8, -1.5, 3.0), (53.0, 4.0, 3.0), (53.0, 16.6, 1.5),
         (9.0, 16.6, 1.5), (9.0, 11.6, 1.5), (11.96, 4.79, 2.0), (15.52, -10.07, 1.55), (12.41, -10.82, 1.55), (8.84, 4.04, 1.5), (4.6, 8.0, 1.5)]
    return [(side*x, y, r) for x, y, r in v]
def outline():
    return half(1)+half(-1)[::-1]
def fillet(vs):
    """closed polygon with corner radii -> [('L', a, b) | ('A', a, mid, b)]"""
    n = len(vs); cut = []
    for i in range(n):
        a, b, c = vs[i-1], vs[i], vs[(i+1) % n]; cut.append(corner(a[:2], b[:2], c[:2], b[2]))
    out = []
    for i in range(n):
        out.append(("A",)+cut[i]); out.append(("L", cut[i][2], cut[(i+1) % n][0]))
    return out
def corner(a, b, c, r):
    """arc that rounds the corner a-b-c: (start, mid, end)"""
    ux, uy = a[0]-b[0], a[1]-b[1]; vx, vy = c[0]-b[0], c[1]-b[1]; lu, lv = math.hypot(ux, uy), math.hypot(vx, vy); ux, uy, vx, vy = ux/lu, uy/lu, vx/lv, vy/lv
    cosw = max(-1, min(1, ux*vx+uy*vy)); w = math.acos(cosw)            # inside angle
    if w > math.pi-1e-4 or r <= 0: return (b, b, b)
    d = r/math.tan(w/2); d = min(d, lu*0.499 if lu > 0 else d, lv*0.499) if d > min(lu, lv) else d; r = d*math.tan(w/2)
    p, q = (b[0]+ux*d, b[1]+uy*d), (b[0]+vx*d, b[1]+vy*d); bx, by = ux+vx, uy+vy; lb = math.hypot(bx, by); h = r/math.sin(w/2)
    cx, cy = b[0]+bx/lb*h, b[1]+by/lb*h; return (p, (cx-bx/lb*r, cy-by/lb*r), q)
def arcpts(a, m, b, n=10):
    if a == b: return [a]
    ax, ay, bx, by, cx, cy = *a, *m, *b; D = 2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
    if abs(D) < 1e-12: return [a, b]
    ux = ((ax*ax+ay*ay)*(by-cy)+(bx*bx+by*by)*(cy-ay)+(cx*cx+cy*cy)*(ay-by))/D; uy = ((ax*ax+ay*ay)*(cx-bx)+(bx*bx+by*by)*(ax-cx)+(cx*cx+cy*cy)*(bx-ax))/D
    r = math.dist((ux, uy), a); t0, tm, t1 = (math.atan2(p[1]-uy, p[0]-ux) for p in (a, m, b)); g = lambda t: (t-t0) % (2*math.pi); e = g(t1)
    if g(tm) > e: e -= 2*math.pi
    return [(ux+r*math.cos(t0+e*i/n), uy+r*math.sin(t0+e*i/n)) for i in range(n+1)]
def polygon(prims=None, n=10):
    out = []
    for p in prims or fillet(outline()):
        if p[0] == "A": out += arcpts(*p[1:], n)
    return out
def keepouts():
    """what CAD asked for (R2, R11): polygons the flat part must stay out of"""
    from shapely.geometry import Point, Polygon
    out = [("bezel screw", Point(0, 2.5).buffer(2.6))]
    for m in (1, -1):
        out.append(("R11 outside", Polygon([(m*58.9, -5.9), (m*58.9, 5.4), (m*65.1, 11.6), (m*80, 11.6-0.2309*(80-65.1)-2), (m*80, -5.9)])))
        out.append(("R11 plate seat", Polygon([(m*50.9, -6), (m*50.9, 16.0), (m*20, 16.0), (m*20, -6)])))
    return out
if __name__ == "__main__":
    from shapely.geometry import Polygon, Point
    P = Polygon(polygon()); print("valid", P.is_valid, "area", round(P.area, 1), "bounds", [round(v, 2) for v in P.bounds])
    for n, g in keepouts(): print(n, "distance", round(P.distance(g), 2), "overlap", round(P.intersection(g).area, 3))
    from PIL import Image, ImageDraw
    S = 12; im = Image.new("RGB", (230*S, 47*S), "white"); d = ImageDraw.Draw(im); T = lambda p: ((p[0]+105)*S, (26-p[1])*S)
    d.polygon([T(p) for p in polygon()], fill=(230, 180, 90), outline="black")
    for n, g in keepouts(): d.line([T(p) for p in g.exterior.coords], fill="red")
    for s in (1, -1):
        d.line([T(fold(s, -5, 0)), T(fold(s, 5, 0))], fill="blue"); d.line([T((s*66, 0)), T((s*66, 20))], fill="blue")
        q = [flap(s, a, b) for a, b in ((-1.45, -3.55), (1.45, -3.55), (1.45, 3.55), (-1.45, 3.55))]; d.polygon([T(p) for p in q], outline="green")
    im.save("/tmp/w/outline.png")
