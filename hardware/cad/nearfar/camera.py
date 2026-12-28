"""Eye camera: module and flex-flap placeholders, camera mount (one part per side, open towards the body).
Two spaces share the origin in the entrance pupil and z = optical axis towards the eye:
  cam_loc  x = tail direction (the module's own axes)
  uw_loc   x = line where the module plane meets the frame plane, y = steepest way down; the mount slides along it."""
import math

import cadquery as cq
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

from .geom import box, cyl, flare, frame, hull, octo, off, one, place, poly, prism, pts_of, rod, union


def cam_loc(p):
    return frame(p.cam, p.cam_t, p.cam_d)


def uw_loc(p):
    return frame(p.cam, p.cam_u, p.cam_d)


def base(p):
    """The same parameters without camera trim: interface between mount and body."""
    from params import P
    return p if not p.cam_trim else P(**{**p.kw, "cam_trim": 0.0})


def _uw(p, g):
    """Shapely shape from the module's axes (x = tail) to the slope axes (x = fold direction, y = down the slope)."""
    r = math.radians(p.cam_roll)
    return affinity.affine_transform(g, [math.cos(r), -math.sin(r), math.sin(r), math.cos(r), 0, 0])


def flap_outline(p):
    """Flap of the FRONT flex behind the camera fold, in slope axes. From boards.json (flat pattern) if it is there."""
    from .bought import boards
    o = boards().get("FRONT", {}).get("outline_left")
    cx, (fl, fw) = p.cam_conn, p.cam_flap
    if not o:
        return _uw(p, sbox(cx - fl / 2, -fw / 2, cx + fl / 2, fw / 2))
    b = base(p)
    ep = b.cam[:2] - np.array([p.dE, 0])
    u, f = b.cam_u[:2], np.array([b.cam_u[1], -b.cam_u[0]])
    P0 = ep + f * (p.fold_c - (ep[0] - ep[1])) / math.sqrt(2)
    g = Polygon(o).intersection(Polygon([tuple(P0 + u * i + f * j) for i, j in ((-40, 0.0), (40, 0.0), (40, 40), (-40, 40))]))
    g = max(getattr(g, "geoms", [g]), key=lambda q: q.centroid.x + (100 if q.distance(Polygon([(55, -12), (56, -12), (56, -13)])) < 1 else 0))
    q = [((np.array(v) - ep) @ u, _fold_w(b) + (np.array(v) - P0) @ f) for v in g.exterior.coords]
    return Polygon(q)


def to_slope(p, g):
    """Shapely shape from the flat pattern of FRONT (left half) to the slope axes of the unfolded flap."""
    b = base(p)
    ep = b.cam[:2] - np.array([p.dE, 0])
    u, f = b.cam_u[:2], np.array([b.cam_u[1], -b.cam_u[0]])
    P0 = ep + f * (p.fold_c - (ep[0] - ep[1])) / math.sqrt(2)
    return Polygon([((np.array(v) - ep) @ u, _fold_w(b) + (np.array(v) - P0) @ f) for v in g.exterior.coords])


def footprints(p, c=0.0):
    """Head, tail, connector end with flap, in uw axes (y down the slope), grown by c."""
    h = p.cam_head / 2 + c
    cx, (el, ew) = p.cam_conn, p.cam_end
    head = sbox(-h, -h, h, h)
    tail = sbox(0, -2.5 - c, cx - el / 2, 2.5 + c)
    end = unary_union([_uw(p, sbox(cx - el / 2 - c, -ew / 2 - c, cx + el / 2 + c, ew / 2 + c)), flap_outline(p).buffer(c, join_style=2)]).simplify(0.03)
    return [_uw(p, head), _uw(p, tail), end]


def _sweep(g, up):
    """Extend a convex footprint up the slope by up."""
    return unary_union([g, affinity.translate(g, 0, -up)]).convex_hull


def _zones(p):
    zb = p.cam_ep_depth - p.cam_h                         # steel plate, back of the head
    return zb, p.cam_ep_depth, -p.cam_stack


def module(p):
    """HM01B0 module: head, barrel, tail, connector end with plug."""
    zb, zt, zf = _zones(p)
    h = p.cam_head / 2
    cx, (el, ew) = p.cam_conn, p.cam_end
    s = union(box(-h, h, -h, h, zb, zb + 1.6), cyl(0, 0, zb + 1.5, zt, 4.0), box(h - 0.2, cx, -2.5, 2.5, zb + 0.10, zb + 0.22), box(cx - el / 2, cx + el / 2, -ew / 2, ew / 2, zb + 0.08, zb + 0.41), box(cx - 1.0, cx + 1.0, -3.3, 3.3, zf + 0.10, zb + 0.1))
    return place(s, cam_loc(p))


def filt(p):
    z = p.cam_ep_depth + 0.02
    return place(box(-2.5, 2.5, -2.5, 2.5, z, z + 0.7), cam_loc(p))


def flap(p):
    """End of FRONT behind the fold, with the receptacle frame."""
    zb, zt, zf = _zones(p)
    cx = p.cam_conn
    r = box(cx - 1.75, cx + 1.75, -3.85, 3.85, zf + 0.06, zb + 0.08).cut(box(cx - 1.05, cx + 1.05, -3.35, 3.35, zf + 0.05, zb + 0.1))
    g = flap_outline(p)
    n = place(prism(g.intersection(sbox(-50, _fold_w(p) + 0.9, 50, 50)), zf - 0.06, zf + 0.06), uw_loc(p))
    return n.union(place(r, cam_loc(p)))


def _fold_w(p):
    """Slope coordinate of the fold line (mid plane of the flex) measured from the pupil line."""
    C = p.cam - p.cam_stack * p.cam_d
    return -(p.z_skin + 0.06 - C[2]) / -p.cam_w[2] * 1.0


def view_cone(p, half=(26.0, 18.0), L=26.0):
    """What the camera has to see: an eye box of 24 x 16 mm at 25 mm; also usable with the full field."""
    t = [math.tan(math.radians(a)) for a in half]
    a = [(sx * 0.6, sy * 0.6, p.cam_ep_depth + 0.02) for sx in (-1, 1) for sy in (-1, 1)]
    b = [(sx * t[0] * L, sy * t[1] * L, L) for sx in (-1, 1) for sy in (-1, 1)]
    # the eye box lies level with the frame: x of the box is the horizontal direction seen from the camera
    hx = np.cross([0, 1.0, 0], p.cam_d)
    hx /= np.linalg.norm(hx)
    return hull(pts_of(frame(p.cam, hx, p.cam_d), a + b))


def opening(p):
    """Hole in the skin: head, tail and flap, wide enough for a trim of 3 degrees and for the flap to pass from the front."""
    zb, zt, zf = _zones(p)
    head, tail, end = footprints(p, 0.45)
    head = footprints(p, 0.3)[0]
    L = uw_loc(p)
    s = union(place(prism(head, zb - 0.5, zt + 1.0), L), place(prism(_sweep(tail, 6), zb - 0.9, zt - 1.0), L))
    s = s.union(place(prism(_sweep(end, 9), zf - 0.55, zf + 2.2), L)).intersect(box(30, 99, -30, 20, p.z_rear - 1, 15.9))
    return s.union(tongue(p, 0.13, p.z_rear - 1, 16))


def rz(p, pts, u0, u1):
    """Extrude a section drawn in (rho, z) along the 45 degree direction u: rho = across the fold, away from the lens."""
    f = np.array([p.cam_u[1], -p.cam_u[0], 0.0])
    o = np.array([p.cam[0], p.cam[1], 0.0]) + p.cam_u * u0
    pl = cq.Plane(origin=tuple(o), xDir=tuple(f), normal=tuple(p.cam_u))
    s = 1 if np.cross(p.cam_u, f)[2] > 0 else -1                        # local y of the plane is +-z
    return cq.Workplane(pl).polyline([(r, s * z) for r, z in pts]).close().extrude(u1 - u0)


def slope(p, D, z):
    """rho where the plane at height D over the pupil (along the optical axis) reaches the level z."""
    f = np.array([p.cam_u[1], -p.cam_u[0], 0.0])
    return (D - p.cam_d[2] * (z - p.cam[2])) / float(np.dot(p.cam_d, f))


TONGUE_U = (8.4, 12.6)                   # inclined tongue behind the flap, along u
TONGUE_D = (-5.75, -4.25)                # and across, over the pupil plane


def tongue(p, c=0.0, z0=11.0, z1=14.6):
    """The mount slides along the slope into a slot of the body: this tongue holds the far end, one screw holds the other."""
    u0, u1 = TONGUE_U
    d0, d1 = TONGUE_D
    s = place(prism([(u0 - c, -20), (u1 + c, -20), (u1 + c, 12), (u0 - c, 12)], d0 - c, d1 + c), uw_loc(p))
    return s.intersect(box(30, 99, -40, 40, z0, z1 + c))


def tongue_bed(p):
    """Thicker skin around the slot."""
    u0, u1 = TONGUE_U
    f = np.array([p.cam_u[1], -p.cam_u[0]])
    o = p.cam[:2]
    r0, r1 = slope(p, TONGUE_D[1], p.z_rear) - 1.1, slope(p, TONGUE_D[0], p.z_seat) + 1.0
    q = [o + p.cam_u[:2] * u + f * r for u, r in ((u0 - 1.0, r0), (u1 + 1.0, r0), (u1 + 1.0, r1), (u0 - 1.0, r1))]
    return prism([tuple(v) for v in q], p.z_skin - 0.2, p.z_seat)


FOOT = 2.6            # level of the flat rear face of the mount, z


def mount(p):
    """Camera mount, left (with the trim cam_trim, if any): a wedge that runs parallel to the 45 degree edge of the front. Its sloped face looks at the eye and
    carries the window; its rear face is parallel to the front and is the face it prints on. No supports."""
    zb, zt, zf = _zones(p)
    L = uw_loc(p)
    head, tail, end = footprints(p, p.cam_fit)
    end = footprints(p, 0.3)[2]
    zfil = zt + 0.05 + p.filt                                            # the filter rests against the rim here
    zr = p.z_rear
    ro = 9.6                                                             # beyond the outline, trimmed below
    u_a, u_b, u_d = -9.3, 4.5, 13.9
    d1, d2 = zfil + p.cam_rim, zb + 0.75 + p.cam_wall
    sec = lambda D, foot: [(slope(p, D, zr), zr), (slope(p, D, foot), foot), (ro, foot), (ro, zr)]
    hs = rz(p, sec(d1, FOOT), u_a, u_b + 3)
    cs = rz(p, sec(d2, FOOT), u_a, u_d)
    # 45 degree facets: at both ends, and where the window block meets the lower part
    s = hs.union(cs)
    s = s.cut(_facet(p, u_a, +1, zr - 1.7)).cut(_facet(p, u_d, -1, zr - 6.0))
    hblock = _step(p, u_b, d2, d1)
    s = s.cut(hblock)
    s = s.intersect(prism(off(poly(p.outline_full()), -0.06), 0, zr))
    up = 16.0
    cav = union(place(prism(_sweep(head, up), zb - 0.35, zfil), L), place(prism(_sweep(end, up), zf - 0.4, zb + 0.75), L), place(prism(_sweep(tail, up), zf - 0.4, zb + 0.75), L))
    w = 4.3
    win = place(prism(octo(0, 0, w, w, 1.25), 0, zfil + 4).union(flare(octo(0, 0, w, w, 1.25), zfil + p.cam_rim - 0.4, zfil + p.cam_rim + 0.4, 0.8)), cam_loc(p))
    cav = cav.union(win.intersect(box(0, 120, -60, 40, -20, zr - 0.8)))                                 # leaves a rim under the front's rear face
    s = s.cut(cav)
    # the solid corner outside the flap is hollowed from the front
    s = s.cut(_hollow(p, zf - 0.4 - p.cam_wall).intersect(prism(off(poly(p.outline_full()), -0.06 - p.cam_wall), 0, zr + 1)))
    x, y = p.E + p.cam_ear[0], p.cam_ear[1]
    s = s.cut(cyl(x, y, 0, 13, p.s_free)).cut(cyl(x, y, 0, zr - 1.65, 3.3)).cut(cyl(x, y, zr - 1.66, zr - 0.8, 3.3, 1.7))
    s = s.union(tongue(base(p)))
    parts = sorted(s.solids().vals(), key=lambda q: -q.Volume())
    return cq.Workplane(obj=parts[0])


def _halfspace(p, o, n):
    """Large block on the side of the plane (o, n) that n points to."""
    n = np.array(n, float)
    n /= np.linalg.norm(n)
    h = np.array([0, 0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0, 0])
    x = np.cross(n, h)
    return place(box(-60, 60, -60, 60, 0, 80), frame(o, x / np.linalg.norm(x), n))


def _facet(p, u, sg, z):
    """End of the wedge: straight for the thickness of the flange, then 45 degrees inwards towards the foot."""
    o = np.array([p.cam[0], p.cam[1], z]) + p.cam_u * u
    n = -p.cam_u * sg - np.array([0, 0, 1.0])
    return _halfspace(p, o, n)


def _step(p, u, d2, d1):
    """Everything above the lower slope that lies beyond u, cut along a 45 degree facet that starts at the upper slope."""
    o = p.cam + p.cam_d * d1 + p.cam_u * u
    n = p.cam_u + p.cam_d
    a = _halfspace(p, o, n)
    b = _halfspace(p, p.cam + p.cam_d * d2, p.cam_d)
    return a.intersect(b)


def _hollow(p, D):
    """Space between the flap and the outer wall, open towards the front."""
    r = lambda z: slope(p, D, z)
    return rz(p, [(r(p.z_rear + 1), p.z_rear + 1), (r(FOOT + 1.0), FOOT + 1.0), (20, FOOT + 1.0), (20, p.z_rear + 1)], -2.0, TONGUE_U[0] - 0.8)
