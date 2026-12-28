"""Nose pads (TPU), left side, in the frame of the front."""
import math

import cadquery as cq
import numpy as np

from .geom import box, cyl, hull, lean_loc, one, place, pts_of
from . import head


PAD_A, PAD_B = 7.6, 3.9            # half length and half width of a pad


def contact(p, size):
    """Contact plane on the nose flank, in the head frame: point and unit normal pointing away from the nose."""
    y = -12.5
    z = 6.3
    x = float(head.half_width(head.ridge(y) - z))
    n = np.array([1.0, 0.715 * head.SLOPE, 0.715])
    n /= np.linalg.norm(n)
    return np.array([x, y, z]) + n * size, n


def _slab(o, q, w, n):
    """Limit of a corner cut: only the 2 mm behind the skin side (local frame of the cut)."""
    y = np.cross(w, q)                                                          # local y of the cut plane in the frame
    lo, hi = sorted((float(np.dot(n, y)) * -0.5, float(np.dot(n, y)) * 2.0))
    return box(-20, 20, lo, hi, -1, 21)


def nose_pad(p, size=0.0):
    """size: extra distance to the nose flank (S = 0, L = wider or lower nose: the pad gets thicker inwards when negative)."""
    c, n = contact(p, size)
    inv = lean_loc(p).inverse
    c = np.array(pts_of(inv, [c])[0])
    n = np.array(pts_of(inv, [n])[0]) - np.array(pts_of(inv, [(0, 0, 0)])[0])
    d = np.array([0.30, -0.95, 0.0])                                         # long axis of the pad: down and out along the flank
    d = d - d.dot(n) * n
    d /= np.linalg.norm(d)
    e = np.cross(n, d)
    a, b, k = PAD_A, PAD_B, 2.0                                                    # half length, half width, 45 degree corner
    face = [(a, b), (a, -b), (-a, -b), (-a, b)]
    top = [c + d * u + e * v for u, v in face]
    # foot on the body, along the 45 degree nose cut
    z = p.z_rear
    (x0, y0), (x1, y1) = p.pegs
    m = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    t = np.array([x1 - x0, y1 - y0])
    L = np.linalg.norm(t)
    t /= L
    r = np.array([-t[1], t[0]])
    k1, k2 = 1.5, 1.9                                                          # the side of the lower LED is narrower
    f = [(L / 2 + 1.9, k1), (L / 2 + 1.9, -k2), (-L / 2 - 1.9, -k2), (-L / 2 - 1.9, k1)]
    foot = [(*(m + t * u + r * v), z) for u, v in f]
    s = hull(top + foot)
    for su in (1, -1):                                                         # corners of the skin side cut at 45 degrees
        for sv in (1, -1):
            o = c + d * su * (a - k / 2) + e * sv * (b - k / 2)
            w = d * su + e * sv
            w /= np.linalg.norm(w)
            q = np.cross(w, n)
            pl = cq.Location(cq.Plane(origin=tuple(o), xDir=tuple(q), normal=tuple(w)))
            s = s.cut(place(box(-20, 20, -20, 20, 0, 20).intersect(_slab(o, q, w, n)), pl))
    s = s.union(hull(foot + [(x, y, z - 1.0) for x, y, _ in foot]))
    for x, y in p.pegs:                                                         # push-in pegs with a head
        s = s.union(cyl(x, y, z - 0.5, z + 1.15, 2.3)).union(cyl(x, y, z + 1.1, z + 1.5, 2.8)).union(cyl(x, y, z + 1.5, z + 2.3, 2.8, 1.6))
    return one(s)
