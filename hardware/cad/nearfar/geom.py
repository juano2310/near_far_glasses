"""Small helpers around CadQuery. Profiles are point lists or shapely polygons, solids are extrusions along Z."""
import math

import cadquery as cq
import numpy as np
from shapely.geometry import MultiPolygon, Polygon, box as sbox
from shapely.ops import unary_union


def poly(pts):
    return Polygon(pts)


def off(g, d):
    """Offset with sharp corners."""
    g = g if hasattr(g, "exterior") or isinstance(g, MultiPolygon) else Polygon(g)
    return g.buffer(d, join_style=2, mitre_limit=8)


def _clean(ring):
    """Corner list of a ring without doubled and collinear points."""
    q = []
    for x, y in ring.coords:
        if not q or math.dist(q[-1], (x, y)) > 1e-6:
            q.append((float(x), float(y)))
    if math.dist(q[0], q[-1]) < 1e-6:
        q.pop()
    out = []
    for i, c in enumerate(q):
        a, b = q[i - 1], q[(i + 1) % len(q)]
        cr = (c[0] - a[0]) * (b[1] - c[1]) - (c[1] - a[1]) * (b[0] - c[0])
        if abs(cr) > 1e-9 * max(1, math.dist(a, c) * math.dist(c, b)):
            out.append(c)
    return out


def prism(g, z0, z1):
    """Extrude a point list or a shapely (multi)polygon from z0 to z1."""
    if not hasattr(g, "geom_type"):
        g = Polygon(g)
    if g.geom_type == "GeometryCollection":
        g = MultiPolygon([q for q in g.geoms if q.geom_type == "Polygon"])
    parts = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
    r = None
    for q in parts:
        if q.area < 1e-6:
            continue
        w = cq.Workplane("XY", origin=(0, 0, z0)).polyline(_clean(q.exterior)).close()
        for h in q.interiors:
            w = w.polyline(_clean(h)).close()
        s = w.extrude(z1 - z0)
        r = s if r is None else r.union(s)
    return r


def spl(pts, z0, z1):
    """Extrude a smooth closed curve through the points."""
    e = cq.Edge.makeSpline([cq.Vector(float(x), float(y), z0) for x, y in pts], periodic=True)
    return cq.Workplane(obj=cq.Solid.extrudeLinear(cq.Wire.assembleEdges([e]), [], cq.Vector(0, 0, z1 - z0)))


def spl_flare(a, b, z0, z1):
    """Loft between two smooth closed curves with matching points."""
    w = [cq.Wire.assembleEdges([cq.Edge.makeSpline([cq.Vector(float(x), float(y), z) for x, y in q], periodic=True)]) for q, z in ((a, z0), (b, z1))]
    return cq.Workplane(obj=cq.Solid.makeLoft(w, True))


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(x, y, z0, z1, d, d2=None):
    if d2 is None:
        return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, z1 - z0, cq.Vector(x, y, z0)))
    return cq.Workplane(obj=cq.Solid.makeCone(d / 2, d2 / 2, z1 - z0, cq.Vector(x, y, z0)))


def rod(p0, p1, d):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    v = p1 - p0
    n = np.linalg.norm(v)
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, n, cq.Vector(*p0), cq.Vector(*(v / n))))


def octo(cx, cy, w, h, c):
    """Rectangle w x h with 45 degree corners c."""
    a, b = w / 2, h / 2
    return [(cx + a, cy + b - c), (cx + a - c, cy + b), (cx - a + c, cy + b), (cx - a, cy + b - c),
            (cx - a, cy - b + c), (cx - a + c, cy - b), (cx + a - c, cy - b), (cx + a, cy - b + c)]


def flare(pts, z0, z1, grow):
    """Frustum: profile pts at z0, the same profile offset by grow at z1 (45 degrees if grow = |z1 - z0|)."""
    a = _clean(Polygon(pts).exterior)
    b = _clean(off(Polygon(pts), grow).exterior)
    if len(a) != len(b):
        raise ValueError("flare: corner count changed")
    k = min(range(len(b)), key=lambda i: math.dist(a[0], b[i]))
    b = b[k:] + b[:k]
    if len(a) > 2 and math.dist(a[1], b[1]) > math.dist(a[1], b[-1]):
        b = [b[0]] + b[:0:-1]
    wa = cq.Wire.makePolygon([cq.Vector(x, y, z0) for x, y in a], close=True)
    wb = cq.Wire.makePolygon([cq.Vector(x, y, z1) for x, y in b], close=True)
    return cq.Workplane(obj=cq.Solid.makeLoft([wa, wb], True))


def union(*a):
    r = None
    for s in a:
        if s is None:
            continue
        r = s if r is None else r.union(s)
    return r


def frame(origin, x, z):
    """Location with the given origin, x direction and normal."""
    return cq.Location(cq.Plane(origin=tuple(map(float, origin)), xDir=tuple(map(float, x)), normal=tuple(map(float, z))))


def place(w, loc):
    return cq.Workplane(obj=w.val().moved(loc)) if w.solids().size() <= 1 else cq.Workplane(obj=cq.Compound.makeCompound([s.moved(loc) for s in w.solids().vals()]))


def mir(w):
    """Left part to right part."""
    return w.mirror("YZ")


def one(w):
    """Check that the result is one solid and return it cleaned."""
    s = w.solids().vals()
    if len(s) != 1:
        raise ValueError("expected one solid, got %d (volumes %s)" % (len(s), [round(q.Volume(), 3) for q in s]))
    return cq.Workplane(obj=s[0])


def temple_loc(p):
    """Temple space (x lateral, y up, z forward, origin in the middle of the joint) to the front's frame."""
    return cq.Location(cq.Vector(p.x_t, p.y_t, p.z_rear)) * cq.Location(cq.Vector(), cq.Vector(1, 0, 0), -p.t_lean) * cq.Location(cq.Vector(), cq.Vector(0, 1, 0), -p.splay) * cq.Location(cq.Vector(0, 0, -p.key_back))


def lean_loc(p):
    """Frame to head."""
    return cq.Location(cq.Vector(0, 0, p.lean_z)) * cq.Location(cq.Vector(), cq.Vector(1, 0, 0), p.lean) * cq.Location(cq.Vector(0, 0, -p.lean_z))


def hull(points):
    """Convex solid through the points, with flat facets merged."""
    from scipy.spatial import ConvexHull
    q = []
    for v in np.array(points, float):
        if all(np.linalg.norm(v - w) > 1e-4 for w in q):
            q.append(v)
    q = np.array(q)
    h = ConvexHull(q)
    planes = []                                                        # merge facets that lie in one plane
    for eq in h.equations:
        for e in planes:
            if np.dot(e[:3], eq[:3]) > 1 - 1e-7 and abs(e[3] - eq[3]) < 1e-3:
                break
        else:
            planes.append(eq)
    faces = []
    for eq in planes:
        n = eq[:3]
        ids = {i for sx, e in zip(h.simplices, h.equations) if np.dot(n, e[:3]) > 1 - 1e-7 and abs(eq[3] - e[3]) < 1e-3 for i in sx}
        on = q[sorted(ids)]
        c = on.mean(0)
        a = on[0] - c
        a = a - a.dot(n) * n
        a /= np.linalg.norm(a)
        t = np.arctan2((on - c) @ np.cross(n, a), (on - c) @ a)
        on = on[np.argsort(t)]
        faces.append(cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*v) for v in on], close=True)))
    s = cq.Solid.makeSolid(cq.Shell.makeShell(faces))
    if s.Volume() < 0:
        s = cq.Solid(s.wrapped.Reversed())
    return cq.Workplane(obj=s)


def pts_of(loc, pts):
    """Transform points by a cq.Location."""
    return [cq.Vertex.makeVertex(*map(float, v)).moved(loc).toTuple() for v in pts]


def mark(size, cx=0.0, cy=0.0, flip=False):
    """The filled Risso Design mark (48 unit file, cut corner top left) as an area to deboss. flip for faces read from behind."""
    from shapely import affinity
    from shapely.geometry import LineString
    g = Polygon([(12, 1.75), (46.25, 1.75), (46.25, 46.25), (1.75, 46.25), (1.75, 12)])
    for q in ([(17, 37), (17, 13), (27, 13), (32, 18), (32, 22), (27, 27), (17, 27)], [(23, 27), (30, 34), (30, 37)]):
        g = g.difference(LineString(q).buffer(2.0, cap_style=2, join_style=2))
    k = size / 48
    return affinity.affine_transform(g, [(-k if flip else k), 0, 0, -k, cx + (24 * k if flip else -24 * k), cy + 24 * k])
