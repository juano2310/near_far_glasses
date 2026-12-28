"""Bench fixtures: dummy eyes, vergence phantom, single-eye rig, travel gauge."""
import math

import cadquery as cq
import numpy as np
from shapely.geometry import Polygon, box as sbox

from . import front
from .geom import box, cyl, mark, octo, off, one, place, poly, prism, rod, union

CAB_D, CAB_H = 14.0, 4.9        # flat-back clear glass cabochon, 14 mm: dome radius (7^2 + 4.9^2) / (2 * 4.9) = 7.45 mm
DIOPTRES = (0.0, 1.0, 1.67, 2.5)
HOLES_R = (24.0, 30.0, 36.0, 42.0)          # one radius for each distance, so that the holes never overlap
PIN = 1.0                                   # guide rod offcut
FLOOR = -46.0                               # top of the base, y in the head frame
PLATE = 4.0


def toe_in(p, D):
    """Rotation of each eye for a target on the midline at 1/D metres from the corneal plane."""
    return math.degrees(math.atan2(p.pd / 2, 1000.0 / D + p.eye_rot)) if D else 0.0


def eye_turret(p, x=0.0, rot=0.0):
    """Dummy eye: a column with the cabochon at the corneal apex. Turns about the vertical axis through the centre of rotation.
    Modelled about that axis (x = 0, z = 0 here, y up); the apex of the glass is at z = eye_rot."""
    R = p.eye_rot
    zf = R - CAB_H                                                  # flat back of the glass: iris print sits here
    up = 9.0
    col = [(-8.5, zf + 1.6), (-8.5, -5.5), (-5.5, -8.5), (5.5, -8.5), (8.5, -5.5), (8.5, zf + 1.6)]
    s = cq.Workplane("XZ", origin=(0, up, 0)).polyline(col).close().extrude(up - (FLOOR + 0.3))
    s = s.cut(cq.Workplane(obj=cq.Solid.makeCylinder(CAB_D / 2 + 0.12, 10, cq.Vector(0, 0, zf), cq.Vector(0, 0, 1))))
    s = s.cut(cq.Workplane(obj=cq.Solid.makeCylinder(1.0, 40, cq.Vector(0, 0, -20), cq.Vector(0, 0, 1))))         # push the glass out, light from behind
    # arm with the detent holes
    y0 = FLOOR + 0.3
    arm = Polygon([(-8.5, -4), (-5, -14), (-5, -46), (5, -46), (5, -14), (8.5, -4)])
    a = cq.Workplane("XZ", origin=(0, y0 + 3.0, 0)).polyline(list(arm.exterior.coords)[:-1]).close().extrude(3.0)
    s = s.union(a)
    s = s.cut(cq.Workplane(obj=cq.Solid.makeCylinder(4.1, 14, cq.Vector(0, FLOOR - 0.1, 0), cq.Vector(0, 1, 0))))   # sits on the pivot of the base
    for r in HOLES_R:
        s = s.cut(cq.Workplane(obj=cq.Solid.makeCylinder(PIN / 2 + 0.04, 9, cq.Vector(0, y0 - 1, -r), cq.Vector(0, 1, 0))))
    return one(s)


def cabochon():
    """Flat back at z = 0, dome forward."""
    r = (CAB_D ** 2 / 4 + CAB_H ** 2) / (2 * CAB_H)
    s = cq.Workplane(obj=cq.Solid.makeSphere(r, cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), -90, 90, 360).translate(cq.Vector(0, 0, CAB_H - r)))
    return s.intersect(cyl(0, 0, 0, CAB_H, CAB_D))


def turret_loc(p, side, D):
    """side +1 left eye, -1 right eye. Both turn towards the nose."""
    a = -side * toe_in(p, D)
    return cq.Location(cq.Vector(side * p.pd / 2, 0, -p.eye_rot)) * cq.Location(cq.Vector(), cq.Vector(0, 1, 0), a)


def _pivot(p, x):
    return cq.Workplane(obj=cq.Solid.makeCylinder(4.0, 12.5, cq.Vector(x, FLOOR - 0.5, -p.eye_rot), cq.Vector(0, 1, 0)))


def _detents(p, s, sides=(1, -1)):
    for sd in sides:
        for D, r in zip(DIOPTRES, HOLES_R):
            a = math.radians(-sd * toe_in(p, D))
            x, z = sd * p.pd / 2 - r * math.sin(a), -p.eye_rot - r * math.cos(a)
            s = s.cut(cq.Workplane(obj=cq.Solid.makeCylinder(PIN / 2 + 0.04, PLATE - 0.8, cq.Vector(x, FLOOR - PLATE + 0.8, z), cq.Vector(0, 1, 0))))
    return s


def xz_plate(g, y0, y1):
    """Extrude an (x, z) area upwards."""
    w = cq.Workplane("XZ", origin=(0, y1, 0)).polyline(list(g.exterior.coords)[:-1]).close()
    for h in g.interiors:
        w = w.polyline(list(h.coords)[:-1]).close()
    return w.extrude(y1 - y0)


def phantom_base(p):
    """Carries both dummy eyes at the wearer's PD and the glasses in their wearing position. y up is the print direction."""
    X = p.x_out + 9
    g = Polygon([(-X + 8, -80), (X - 8, -80), (X, -72), (X, 14), (X - 10, 24), (-X + 10, 24), (-X, 14), (-X, -72)])
    g = g.difference(Polygon(octo(0, -34, 24, 52, 6)))
    for sd in (1, -1):
        g = g.difference(Polygon(octo(sd * (p.pd / 2 + 25.5), -30, 17, 62, 5)))
    s = xz_plate(g, FLOOR - PLATE, FLOOR)
    s = _detents(p, s.union(_pivot(p, p.pd / 2)).union(_pivot(p, -p.pd / 2)))
    # two forks hold the lower rim between the nose pads and the camera mounts, leaned with the front
    a = math.radians(p.lean)
    yb, zm, d = p.y_bot, (p.z_rear + p.z_front) / 2, (p.z_front - p.z_rear) / 2 + 0.15
    h = lambda y, z: (y * math.cos(a) - (z - p.lean_z) * math.sin(a), p.lean_z + y * math.sin(a) + (z - p.lean_z) * math.cos(a))
    for sd in (1, -1):
        x = sd * (p.E - 3.5)
        q = [h(yb + 5.0, zm - d - 2.4), h(yb + 5.0, zm - d - 0.6), h(yb + 4.0, zm - d), h(yb - 0.05, zm - d), h(yb - 0.05, zm + d), h(yb + 2.6, zm + d), h(yb + 3.4, zm + d + 0.6), h(yb + 3.4, zm + d + 2.4)]
        y_f, z_f = q[-1]
        y_r, z_r = q[0]
        pts = q + [(FLOOR - 0.2, z_f), (FLOOR - 0.2, z_r - 3)]
        s = s.union(cq.Workplane("YZ", origin=(x - 5, 0, 0)).polyline(pts).close().extrude(10))
    # rests for the temples, 60 mm behind the joint
    from .geom import lean_loc, temple_loc, pts_of
    T = lean_loc(p) * temple_loc(p)
    c = pts_of(T, [(0, -p.t_h / 2 - 0.05, -58)])[0]
    for sd in (1, -1):
        x = sd * c[0]
        w = p.t_w / 2 + 0.4
        q = [(x - w - 2, FLOOR - 0.2), (x + w + 2, FLOOR - 0.2), (x + w + 2, c[1] + 4), (x + w + 0.8, c[1] + 4), (x + w, c[1] + 3.2), (x + w, c[1]), (x - w, c[1]), (x - w, c[1] + 3.2), (x - w - 0.8, c[1] + 4), (x - w - 2, c[1] + 4)]
        s = s.union(cq.Workplane("XY", origin=(0, 0, c[2] - 5)).polyline(q).close().extrude(10))
    return one(s)


# single-eye bench rig ------------------------------------------------------------------------------------------------------------------------

RIG_FLOOR = -46.0


def rig_face(p):
    """The left half of the real front body with two legs: same camera mount, LED windows and plate seat as the glasses."""
    b = front.body(p).intersect(box(-3.0, p.x_out - 5.2, -40, 40, 0, 40))
    legs = [prism([(x - 6, p.y_bot + 0.5), (x + 6, p.y_bot + 0.5), (x + 6, RIG_FLOOR - PLATE + 0.6), (x + 5, RIG_FLOOR - PLATE), (x - 5, RIG_FLOOR - PLATE), (x - 6, RIG_FLOOR - PLATE + 0.6)], p.z_rear, p.z_rear + 4.0) for x in (p.E - 8, p.E + 14)]
    b = b.union(union(*legs)).union(prism([(p.E - 14, p.y_bot + 0.6), (p.E + 20, p.y_bot + 0.6), (p.E + 14, p.y_bot - 6), (p.E - 8, p.y_bot - 6)], p.z_rear, p.z_rear + 4.0))
    return one(b)


def rig_base(p):
    """Base for one eye. The face plugs into two slots; the eye uses the same column as the phantom."""
    g = Polygon([(p.E - 34, -62), (p.E - 28, -68), (p.E + 28, -68), (p.E + 34, -62), (p.E + 34, 30), (p.E + 28, 36), (p.E - 28, 36), (p.E - 34, 30)])
    s = xz_plate(g, RIG_FLOOR - PLATE, RIG_FLOOR)
    s = _detents(p, s.union(_pivot(p, p.E)), (1,))
    for x in (p.E - 8, p.E + 14):
        s = s.union(box(x - 8.5, x + 8.5, RIG_FLOOR - 0.2, RIG_FLOOR + 7, p.z_rear - 2.6, p.z_rear + 6.6))
        s = s.cut(box(x - 6.12, x + 6.12, RIG_FLOOR - PLATE - 1, RIG_FLOOR + 9, p.z_rear - 0.1, p.z_rear + 4.1))
    for x, z in ((-28, -56), (28, -56), (-28, 26), (28, 26)):                                                           # screw it to a board if you like
        s = s.cut(cq.Workplane(obj=cq.Solid.makeCylinder(1.7, 20, cq.Vector(p.E + x, RIG_FLOOR - 10, z), cq.Vector(0, 1, 0))))
    return one(s)


def travel_gauge(p):
    """Steps of 0, 1, 2 and 3 mm of travel: goes between the temporal bushing and its rod support (bezel off)."""
    g0 = (p.rod_top[1] - 1.6) - (p.bush_t + p.bush_w / 2)
    s = None
    for i in range(4):
        w = g0 + i - 0.05
        b = box(i * 6.0, i * 6.0 + 6.0, 0, w, 0, 2.0)
        s = b if s is None else s.union(b)
    s = s.union(prism([(-16, 0), (0.1, 0), (0.1, g0 - 0.05), (-14, 2.05), (-16, 1.0)], 0, 2.0))
    return one(s), g0
