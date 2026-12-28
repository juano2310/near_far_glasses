"""Risso Design mark and brand type as silkscreen polygons. put(x, y) maps local mm (x right, y down, reading direction) to the board."""
import json, math, pathlib
G = json.loads(pathlib.Path(__file__).with_name("silk_glyphs.json").read_text())
def frame(ox, oy, a=0, mirror=False):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    def put(x, y):
        if mirror: x = -x
        return (ox+x*c+y*s, oy-x*s+y*c)          # a counter-clockwise, y down
    return put
def bridge(outer, holes):
    """one ring with the holes keyed in, for polygon fills"""
    r = list(outer)
    for h in holes:
        i, j = min(((i, j) for i in range(len(r)) for j in range(len(h))), key=lambda t: math.dist(r[t[0]], h[t[1]])); r = r[:i+1]+h[j:]+h[:j+1]+r[i:]
    return r
def area(p): return sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(p, p[1:]+p[:1]))/2
def inside(p, q):
    c = False
    for a, b in zip(p, p[1:]+p[:1]):
        if (a[1] > q[1]) != (b[1] > q[1]) and q[0] < (b[0]-a[0])*(q[1]-a[1])/(b[1]-a[1])+a[0]: c = not c
    return c
def width(t, cap): return len(t)*G["adv"]*cap
def text(b, t, put, cap, layer, align="left"):
    x0 = {"left": 0, "center": -width(t, cap)/2, "right": -width(t, cap)}[align]
    for i, ch in enumerate(t):
        cs = [[tuple(p) for p in c[:-1]] if c[0] == c[-1] else [tuple(p) for p in c] for c in G["glyph"].get(ch, [])]
        big = [c for c in cs if not any(o is not c and inside(o, c[0]) for o in cs)]
        for o in big:
            ring = bridge(o, [h for h in cs if h is not o and inside(o, h[0])]); b.gpoly([put(x0+(i*G["adv"]+x)*cap, y*cap) for x, y in ring], layer)
def mark(b, put, size, layer):
    """48-unit box, frame stroke 2.5, letter stroke 3.5, corner cut top left"""
    k = size/48; q = lambda pts: [put(x*k, y*k) for x, y in pts]
    def pl(pts, w):
        r = q(pts)
        for a, c in zip(r, r[1:]): b.gline(a, c, layer, w*k)
    pl([(12, 3), (45, 3), (45, 45), (3, 45), (3, 12), (12, 3)], 2.5)
    pl([(17, 37), (17, 13), (27, 13), (32, 18), (32, 22), (27, 27), (17, 27)], 3.5); pl([(23, 27), (30, 34), (30, 37)], 3.5)
