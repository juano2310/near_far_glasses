#!/usr/bin/env python3
"""Folds the outline of the flex and looks for places where it runs into a printed part, the lens, the cell or the hinge pins. Also: does the receptacle
land where the camera is, and does J1 land where CORE has it. Run in hardware/cad: python3 ../front_revb/gen/fold_check.py [base4]"""
import sys, pathlib, math
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent; CAD = HERE.parents[1]/"cad"; sys.path[:0] = [str(HERE), str(CAD)]
import geom as G
from shapely.geometry import Polygon, Point
from shapely import contains_xy
import trimesh, cadquery as cq
from revb import pb, model as M
from nearfar import bought as Bt
from nearfar.geom import temple_loc, pts_of, mir
p = pb.B(**pb.B4) if "base4" in sys.argv else pb.B()
def mesh(w):
    v, f = [], []
    for s in w.solids().vals():
        a, b = s.tessellate(0.02, 0.2); f += [[i+len(v) for i in t] for t in b]; v += [(q.x, q.y, q.z) for q in a]
    m = trimesh.Trimesh(v, f, process=True); return m
L = M.temple(p, 1); R = M.temple(p, -1)
B = {"front": M.front(p), "rear plate": M.plate(p), "lens": M.lens_worst(p), "cell": M.cell(p), "nose piece": M.nose_piece(p), "nose piece high": M.nose_piece(p, p.nose_L), "camera cover": M.pod(p), "camera": M.camera(p), "pins": M.pin(p), "temple left": L[0], "lid left": L[1], "temple right": R[0], "lid right": R[1]}
Ms = {k: mesh(v) for k, v in B.items()}
bad = 0
P = Polygon(G.polygon()); ed = 0.12
xs, ys = np.meshgrid(np.arange(0.05, 111, ed), np.arange(-8, 20.5, ed)); ok = contains_xy(P, xs, ys); pts = list(zip(xs[ok], ys[ok])); xs2 = -xs; okr = contains_xy(P, xs2, ys); ptr = list(zip(xs2[okr], ys[okr]))
def run(points, side, names):
    global bad
    Q = [G.bend(q) for q in points]; mid = np.array([q[0] for q in Q]); n = np.array([q[1] for q in Q]); mid[:, 0] *= side; n[:, 0] *= side
    for k in names:
        hit = np.zeros(len(mid), bool)
        for h in (-0.045, 0.0, 0.045): hit |= Ms[k].contains(mid+n*h)
        if hit.any():
            f = np.array(points)[hit]; bad += 1
            from shapely.ops import unary_union; from shapely.geometry import box as sb
            u = unary_union([sb(a-ed*.51, b-ed*.51, a+ed*.51, b+ed*.51) for a, b in f])
            for g in getattr(u, "geoms", [u]): print("      piece", np.round(g.bounds, 1), round(g.area, 2))
            print(f"  {'left' if side == 1 else 'right'} flex in {k}: {hit.sum()*ed*ed:.2f} mm2, flat x {f[:,0].min():.1f} to {f[:,0].max():.1f}, y {f[:,1].min():.1f} to {f[:,1].max():.1f}; folded {np.round(mid[hit].min(0), 1)} to {np.round(mid[hit].max(0), 1)}")
common = ["front", "rear plate", "lens", "cell", "nose piece", "nose piece high", "camera cover", "pins"]
run(pts, 1, common+["temple left", "lid left"]); run(ptr, -1, common+["temple right", "lid right"])
C, d, t, l = M.cam_frame(p); c = C+t*p.cam_conn-d*p.cam_stack
q, n = G.bend(G.flap(1, 0, 0)); print("receptacle off by", np.round(np.array(q)-c, 3), "axis", round(float(np.dot(n, -d)), 5)); bad += np.linalg.norm(np.array(q)-c) > 0.03
a = np.array(G.bend(G.flap(1, 1, 0))[0])-np.array(q); print("tail direction", round(float(a@t), 5)); bad += a@t < 0.9999
tp = M.temple_params(p); loc = temple_loc(tp)
for s, v in ((G.SJ1, 0), (G.SJ1, 1.355), (30, -5)):
    w = np.array(pts_of(loc, [(tp.tail_x, v, Bt.tz(tp, s))])[0]); q = np.array(G.bend(G.tail(1, s, v))[0]); print(f"tail s {s} v {v}: off by", np.round(q-w, 3)); bad += np.linalg.norm(q-w) > 0.15
for i, (x, y) in enumerate(p.leds): q = np.array(G.bend(G.LEDS[i])[0]); print("LED", i, "off by", np.round(q[:2]-[x, y], 3), "z", round(q[2], 2)); bad += np.linalg.norm(q[:2]-[x, y]) > 0.06
print("FOLD CHECK", "ok" if not bad else f"{bad} problems"); sys.exit(bool(bad))
