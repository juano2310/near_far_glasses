"""Dock clip for the right temple: holds the DOCK board against the USB window of the inner lid. Temple space of the left-hand
model; the parts are exported mirrored, for the right side. x = lateral.

The clip hangs on one long edge of the temple and latches on the other. Which edge depends on the order of the four pads on
CORE: the USB-C opening points away from the roof of the clip. Everything is built with the opening down and turned over at the
end if it has to point up."""
import csv
import os

import cadquery as cq
from shapely import affinity
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

from .bought import BOARDS, boards, core_x
from .geom import box, mark, octo, one, rod, union
from .temples import dock_dir, usb_window, zy

DEF = {"outline": [[0, 0], [15, 0], [15, 25], [0, 25]], "thickness": 1.2, "pogo": [[3.69, 22.4], [6.23, 22.4], [8.77, 22.4], [11.31, 22.4]],
       "pogo_height": {"working": 4.3}, "usb_c": {"x": 7.5, "body_w": 8.94, "body_l": 7.35, "body_h": 3.26}, "notches": [{"x": 0, "y": 16.8}, {"x": 15, "y": 16.8}], "led": {"x": 1.35, "y": 7.5}}


def small_parts():
    """(ref, x, y, width, height, needs a through hole) of the parts beside the contacts, from the placement file of DOCK."""
    size = {"C": (0.8, 1.6, True), "R": (0.8, 1.6, True), "F": (1.6, 3.2, True), "U": (2.9, 2.8, True)}
    f = os.path.join(os.path.dirname(BOARDS), "dock", "fab", "dock_centroid.csv")
    rows = [("C1", 4.75, 17.0), ("F1", 11.25, 16.8), ("R1", 6.05, 11.6), ("R2", 9.35, 11.6), ("R3", 3.05, 17.6), ("U1", 7.5, 16.8)]
    if os.path.exists(f):
        rows = [(r["Designator"], float(r["Mid X (mm)"]), float(r["Mid Y (mm)"])) for r in csv.DictReader(open(f)) if r["Designator"][0] in size]
    return [(n, x, y, size[n[0]][0] + 0.7, size[n[0]][1] + 0.7, size[n[0]][2]) for n, x, y in rows]


def geo(p):
    d = {**DEF, **boards().get("DOCK", {})}
    s = dock_dir(p)
    cz, cy, w, h = usb_window(p)
    xs = [q[0] for q in d["pogo"]]
    x0, y0 = (min(xs) + max(xs)) / 2, d["pogo"][0][1]
    cy *= s                                                                             # y runs away from the USB-C opening
    m = lambda x, y: (cz + s * (x - x0), cy + (y - y0))                               # board (x, y) to (z, y)
    xf = core_x(p)[0] - d["pogo_height"]["working"]                                   # parts side of the board
    return d, s, m, xf, (cz, cy, w, h)


def _turn(p, w):
    """Back to temple space."""
    return w if dock_dir(p) > 0 else w.mirror("XZ")


def board(p):
    """DOCK board with its tall parts, spring contacts at working height."""
    d, s, m, xf, _ = geo(p)
    t = d["thickness"]
    b = zy(Polygon([m(*q) for q in d["outline"]]), xf - t, xf)
    for q in d["pogo"]:
        z, y = m(q[0], q[1])
        b = b.union(rod((xf - t - 0.55, y, z), (xf + 2.4, y, z), 1.5)).union(rod((xf + 2.3, y, z), (core_x(p)[0] - 0.01, y, z), 1.07))
    u = d["usb_c"]
    q = [m(u["x"] - u["body_w"] / 2, 0.02), m(u["x"] + u["body_w"] / 2, 0.02), m(u["x"] + u["body_w"] / 2, u["body_l"]), m(u["x"] - u["body_w"] / 2, u["body_l"])]
    b = b.union(zy(Polygon(q), xf - 0.01, xf + u["body_h"]))
    z, y = m(7.5, 16.8)
    return _turn(p, b.union(box(xf - 0.01, xf + 1.55, y - 1.45, y + 1.45, z - 1.4, z + 1.4)))


def _span(p):
    d, s, m, xf, w = geo(p)
    q = [m(*v) for v in d["outline"]]
    return min(v[0] for v in q), max(v[0] for v in q), min(v[1] for v in q), max(v[1] for v in q)


def clip(p):
    """Back shell with the roof that hangs on the temple."""
    d, s, m, xf, win = geo(p)
    t = d["thickness"]
    za, zb, ya, yb = _span(p)
    h = p.t_h / 2
    b = 2.0
    y0, y1 = min(ya - 1.0, -h - 1), max(yb + 0.6, h + 3.4)
    x_b = xf - t - 2.4
    sh = Polygon([(za - b + 2, y0), (zb + b - 2, y0), (zb + b, y0 + 2), (zb + b, y1 - 2), (zb + b - 2, y1), (za - b + 2, y1), (za - b, y1 - 2), (za - b, y0 + 2)])
    a = zy(sh, x_b, xf).faces("<X").edges().chamfer(1.0)
    roof = box(x_b + 1.0, p.t_w / 2 + 0.15, h + 0.15, h + 3.4, za + 1, zb - 1)
    a = a.union(roof)
    a = a.cut(zy(Polygon([m(*q) for q in d["outline"]]).buffer(0.15, join_style=2), xf - t - 0.03, xf + 1))
    pz0, pz1 = m(1.5, 0)[0], m(13.5, 0)[0]
    py = sorted((m(0, 0.7)[1], m(0, 14.6)[1]))
    qy = sorted((m(0, 19.0)[1], m(0, 24.2)[1]))
    a = a.cut(box(xf - t - 1.05, xf, py[0], py[1], min(pz0, pz1), max(pz0, pz1))).cut(box(xf - t - 1.05, xf, qy[0], qy[1], min(pz0, pz1), max(pz0, pz1)))
    ue = m(7.5, 0)
    a = a.cut(box(xf - 0.6, xf + 1, ue[1] - 3, ue[1] + 1, ue[0] - 6.4, ue[0] + 6.4))                    # room for the plug
    for n in d["notches"]:
        z, y = m(n["x"], n["y"])
        a = a.cut(rod((x_b + 0.6, y, z), (xf + 1, y, z), p.s_pilot))
    for z in latch_screws(p):
        a = a.cut(rod((p.t_w / 2 - 4.5, h + 1.9, z), (p.t_w / 2 + 1, h + 1.9, z), p.s_pilot))
    g = mark(10.0, (za + zb) / 2, (y0 + y1) / 2, flip=True)                        # the part is exported mirrored, then it reads right
    if s < 0:
        g = affinity.scale(g, 1, -1, origin=((za + zb) / 2, (y0 + y1) / 2))
    q = [q for q in (g.geoms if hasattr(g, "geoms") else [g])]
    for part in q:
        a = a.cut(zy(part, x_b - 1, x_b + 0.4))
    return one(_turn(p, a))


def latch_screws(p):
    za, zb, _, _ = _span(p)
    c = (za + zb) / 2
    return (c - 3.8, c + 3.8)


def cover(p):
    """Front plate: touches the inner lid, carries the nose around the contacts and the hood over the USB-C receptacle."""
    d, s, m, xf, (cz, cy, w, hh) = geo(p)
    za, zb, ya, yb = _span(p)
    h = p.t_h / 2
    b = 2.0
    x0, x1 = xf + 0.03, -p.t_w / 2 - 0.05
    lo, hi = min(ya - 1.0, -h - 1), h - 0.1
    pl = Polygon([(za - b + 2, lo), (zb + b - 2, lo), (zb + b, lo + 2), (zb + b, hi), (za - b, hi), (za - b, lo + 2)])
    a = zy(pl, x0, x1)
    u = d["usb_c"]
    y0, y1 = m(7.5, -1.0)[1], m(7.5, u["body_l"] + 0.5)[1]
    uz = m(7.5, 0)[0]
    ytop = min(-h - 0.25, y1 + 1.2)
    hood = box(x0, xf + u["body_h"] + 1.3, y0, ytop, za - b, zb + b).edges(">X and |Y").chamfer(2.0)
    if y1 + 1.2 < -h - 1.5:
        hood = hood.edges(">X and >Y").chamfer(1.5)
    a = a.union(hood)
    a = a.cut(box(xf - 0.1, xf + u["body_h"] + 0.15, y0 - 1, y1, uz - u["body_w"] / 2 - 0.15, uz + u["body_w"] / 2 + 0.15))
    a = a.cut(box(xf - 0.5, xf + u["body_h"] + 0.55, y0 - 1, m(7.5, 0)[1] + 0.05, uz - 6.4, uz + 6.4))                     # room for the plug
    nose = zy(Polygon(octo(cz, cy, w - 0.3, hh - 0.3, 0.8)), x0, x1 + 1.0)
    a = a.union(nose)
    a = a.cut(zy(Polygon(octo(cz, cy, w - 1.6, hh - 1.5, 0.5)), x0 - 1, x1 + 2))
    g = []
    for ref, bx, by, bw, bh, tall in small_parts():
        z, y = m(bx, by)
        g.append(sbox(z - bw / 2, y - bh / 2, z + bw / 2, y + bh / 2))
    g = unary_union(g).buffer(0.45, join_style=2).buffer(-0.45, join_style=2)                                                # no thin webs between the pockets
    for q in g.geoms if hasattr(g, "geoms") else [g]:
        a = a.cut(zy(q, x0 - 1, x1 + 1))
    z, y = m(d["led"]["x"], d["led"]["y"])                                                                                  # status LED: open hole
    a = a.cut(rod((x0 - 1, y, z), (xf + 20, y, z), 2.0)).cut(box(x0 - 1, xf + 1.35, y - 1.05, y + 1.05, z - 0.65, z + 0.65))
    for n in d["notches"]:
        z, y = m(n["x"], n["y"])
        a = a.cut(rod((x0 - 1, y, z), (x1 + 1, y, z), p.s_free))
        a = a.cut(cq.Workplane(obj=cq.Solid.makeCone(1.6, 0.8, 0.8, cq.Vector(x1 + 0.001, y, z), cq.Vector(-1, 0, 0))))
    return one(_turn(p, a))


def latch(p):
    """The orange part: a leaf that runs down the outside of the temple and hooks under its lower edge."""
    za, zb, _, _ = _span(p)
    h, W = p.t_h / 2, p.t_w / 2
    a, t = W + 0.15, 1.3
    q = [(a, h + 3.4), (a, -h - 0.15), (W - 1.7, -h - 0.15), (W - 1.7, -h - 0.55), (a + 0.4, -h - 2.85), (a + 2.6, -h - 5.05), (a + 3.5, -h - 4.15), (a + t, -h - 1.95), (a + t, h + 0.6), (a + 1.9, h + 1.2), (a + 1.9, h + 2.8), (a + 1.3, h + 3.4)]
    s = cq.Workplane("XY", origin=(0, 0, za + 1)).polyline(q).close().extrude(zb - za - 2)
    for z in latch_screws(p):
        s = s.cut(rod((a - 1, h + 1.9, z), (a + 3, h + 1.9, z), p.s_free))
        s = s.cut(cq.Workplane(obj=cq.Solid.makeCone(1.65, 0.85, 0.8, cq.Vector(a + 1.901, h + 1.9, z), cq.Vector(-1, 0, 0))))
    return one(_turn(p, s))
