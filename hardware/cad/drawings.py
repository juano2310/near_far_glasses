"""Hairline drawings from the CAD (OpenCascade hidden line removal). python3 drawings.py [front] [side] [top] [exploded]
Each SVG is in millimetres, true scale (exploded: true scale of the projected parts), with two groups:
  outline  the edge of the object against the ground (exploded view: the edge of each part)
  inner    every other visible line"""
import math
import os
import sys

import cadquery as cq
import numpy as np
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import linemerge, unary_union
from shapely.prepared import prep

import build
import check
from params import DEFAULT as p
from nearfar import front, optics, parts
from nearfar.geom import lean_loc, mir, place, prism, temple_loc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "drawings")
SMALL = ("screw_", "led_", "hall", "tof_stiff", "border", "flex_bend", "flex_camera", "flex_parts", "flex_tail_parts", "slider_nut", "magnet")


def solids(explode):
    TL, LL = lean_loc(p) * temple_loc(p), lean_loc(p)
    out = []

    def add(n, s, sp, sides):
        s = place(s, TL if sp == "T" else LL)
        for sd in {"LR": "LR", "L": "L", "R": "R", "C": "C"}[sides]:
            w = mir(s) if sd == "R" else s
            o = build.offset(n) * (np.array([-1, 1, 1]) if sd == "R" else 1) * explode
            out.append((n + "_" + sd, w.translate(tuple(map(float, o)))))

    for q in parts.printed(p):
        if q.group == "frame" and (explode or q.name in ("front_body", "front_bezel", "camera_mount", "temple_left_shell", "temple_left_lid", "temple_right_shell", "temple_right_lid", "ear_tip_short", "nose_pad_S")):
            add(q.name, q.make(), q.space, q.sides)
    B = parts.bought_parts(p)
    for n, (s, sp, m, mat, sides, g) in B.items():
        if explode and not n.startswith(SMALL) or (not explode and n == "cover_window"):
            add(n, s, sp, sides)
    from shapely.geometry import Polygon as Pg
    add("border", prism(Pg(p.lens(-0.02)).difference(Pg(p.aperture(0, 96))), p.z_front - 0.02, p.z_front + 0.001), "F", "LR")     # shows the clear opening
    return out


def project(shapes, view, up):
    """Visible edges as polylines in the picture plane, and the filled silhouette of every part."""
    v, u = np.array(view, float), np.array(up, float)
    v /= np.linalg.norm(v)
    x = np.cross(u, v)
    x /= np.linalg.norm(x)
    y = np.cross(v, x)
    al = HLRBRep_Algo()
    for n, s in shapes:
        for q in s.solids().vals():
            al.Add(q.wrapped)
    al.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*v), gp_Dir(*x))))
    al.Update()
    al.Hide()
    h = HLRBRep_HLRToShape(al)
    lines = []
    for c in (h.VCompound(), h.OutLineVCompound()):
        if c.IsNull():
            continue
        BRepLib.BuildCurves3d_s(c)
        for e in cq.Shape.cast(c).Edges():
            L = e.Length()
            n = 2 if e.geomType() == "LINE" else max(3, min(64, int(L / 0.6) + 2))
            q = [(a.x, a.y) for a in e.positions(np.linspace(0, 1, n))]
            if L > 0.05:
                lines.append(LineString(q))
    sil = {}
    for n, s in shapes:
        m = check.tess(s, 0.08, 0.4)
        pt = np.column_stack([m.vertices @ x, m.vertices @ y])
        fn = m.face_normals @ v
        tr = pt[m.faces[fn > 1e-4]]
        sil[n] = unary_union([Polygon(t).buffer(0.01) for t in tr]).buffer(-0.01)
    return lines, sil


def split(lines, regions):
    """Cut the visible lines into those on the edge of a region and the rest."""
    edge = unary_union([r.boundary for r in regions]).buffer(0.06)
    a, b = [], []
    for l in lines:
        i, o = l.intersection(edge), l.difference(edge)
        for g, dst in ((i, a), (o, b)):
            for q in getattr(g, "geoms", [g]):
                if q.geom_type == "LineString" and q.length > 0.12:
                    dst.append(q)
    return a, b


def join(ls):
    if not ls:
        return []
    r = linemerge(MultiLineString([[(round(x, 3), round(y, 3)) for x, y in l.coords] for l in ls]))
    return list(getattr(r, "geoms", [r]))


def svg(name, title, a, b, margin=8.0):
    a, b = join(a), join(b)
    bx = np.array([l.bounds for l in a + b])
    x0, y0, x1, y1 = bx[:, 0].min() - margin, bx[:, 1].min() - margin, bx[:, 2].max() + margin, bx[:, 3].max() + margin
    W, H = x1 - x0, y1 - y0

    def path(l):
        l = l.simplify(0.008)
        q = list(l.coords)
        z = " Z" if len(q) > 3 and math.dist(q[0], q[-1]) < 1e-3 else ""
        return "M" + " ".join("%.2f %.2f" % (x - x0, y1 - y) for x, y in (q[:-1] if z else q)) + z

    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f" fill="none" stroke-linecap="round" stroke-linejoin="round">' % (W, H, W, H), "<title>%s</title>" % title,
         '<g id="inner" stroke="#8c8a83" stroke-width="0.18">', '<path vector-effect="non-scaling-stroke" d="%s"/>' % " ".join(path(l) for l in b), "</g>",
         '<g id="outline" stroke="#0a0a09" stroke-width="0.25">', '<path vector-effect="non-scaling-stroke" d="%s"/>' % " ".join(path(l) for l in a), "</g>", "</svg>"]
    os.makedirs(OUT, exist_ok=True)
    f = os.path.join(OUT, name + ".svg")
    open(f, "w").write("\n".join(s))
    print(name, "%.0f x %.0f mm, %d outline and %d inner lines, %d kB" % (W, H, len(a), len(b), os.path.getsize(f) / 1000), flush=True)


VIEWS = {"front": ((0, 0, 1), (0, 1, 0), "Near Far, front"), "side": ((-1, 0, 0), (0, 1, 0), "Near Far, side (wearer's right)"), "top": ((0, 1, 0), (0, 0, -1), "Near Far, top")}

if __name__ == "__main__":
    todo = sys.argv[1:] or ["front", "side", "top", "exploded"]
    if set(todo) & set(VIEWS):
        S = solids(0.0)
        for k in todo:
            if k in VIEWS:
                v, u, t = VIEWS[k]
                L, sil = project(S, v, u)
                a, b = split(L, [unary_union([r.buffer(0.35) for r in sil.values()]).buffer(-0.35)])
                svg(k, t, a, b)
    if "exploded" in todo:
        S = solids(1.0)
        c, s = math.cos(math.radians(45)), math.sin(math.radians(35.264))
        L, sil = project(S, (-1, math.sqrt(2) * math.tan(math.radians(35.264)), 1), (0, 1, 0))
        a, b = split(L, list(sil.values()))
        svg("exploded", "Near Far, exploded, isometric at 30 degrees", a, b)
