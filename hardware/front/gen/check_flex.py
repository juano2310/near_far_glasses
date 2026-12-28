#!/usr/bin/env python3
"""Checks that only a flex needs. check_flex.py geo.json
 1  no camera, I2C, Hall or depth sensor signal runs along a motor line on the other copper layer (short crossings at a right angle are fine)
 2  no land lies across the edge of a stiffener: fully on it, or 0.5 mm off
 3  every mask opening lies in an area of photo-imageable mask, and no such area comes near a fold"""
import sys, json, math, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import geom as G
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
d = json.load(open(sys.argv[1])); st = json.load(open(pathlib.Path(sys.argv[1]).with_name("stiffeners.json"))); H = lambda p: (p[0], -p[1]); bad = 0
OTHER = {"F.Cu": "B.Cu", "B.Cu": "F.Cu"}; SENS = ("CAM", "SDA", "SCL", "HALL", "TOF"); MOTOR = ("ML_", "MR_"); CROSS = 1.5
def line(t):
    if "m" not in t: return LineString([t["a"], t["b"]])
    a, m, b = t["a"], t["m"], t["b"]; return LineString(G.arcpts(tuple(a), tuple(m), tuple(b), 12))
N = lambda n: n.split("/")[-1]; T = [(N(t["net"]), t["layer"], line(t), t["w"]) for t in d["tracks"]]
def cu(l, f): return unary_union([g.buffer(w/2, cap_style=2) for n, k, g, w in T if k == l and f(n)])
def zone(l): return unary_union([Polygon(o, h).buffer(0) for z in d["zones"] if z["layer"] == l and N(z["net"]) == "GND" for o, h in z["poly"]])
MOT = {l: cu(l, lambda n: n.startswith(MOTOR)) for l in OTHER}; GND = {l: unary_union([zone(l), cu(l, lambda n: n == "GND")]) for l in OTHER}
SUP = {l: cu(l, lambda n: n in ("V31", "V28", "V15", "VBAT_L", "CELL_L")) for l in OTHER}
print(f"1  signals over motor lines, crossings up to {CROSS} mm allowed"); print(f"   {'net':11s}{'length':>8s}{'ground':>8s}{'supply':>8s}{'motor':>8s}  longest piece over a motor line")
tot = 0
for n in sorted({t[0] for t in T if t[0].startswith(SENS)}):
    L = gnd = sup = mot = 0; pieces = []
    for l in OTHER:
        g = unary_union([q for m, k, q, w in T if m == n and k == l])
        if g.is_empty: continue
        o = OTHER[l]; L += g.length; gnd += g.intersection(GND[o]).length; sup += g.intersection(SUP[o]).length; x = g.intersection(MOT[o].buffer(0.05)); mot += x.length
        x = x.buffer(0.02); pieces += [p.intersection(g).length for p in (x.geoms if hasattr(x, "geoms") else [x]) if not p.is_empty]
    p = max(pieces, default=0); tot += mot; f = p > CROSS; bad += f
    print(f"   {n:11s}{L:8.1f}{gnd:8.1f}{sup:8.1f}{mot:8.2f}  {p:5.2f}{'  TOO LONG' if f else ''}")
print(f"   all together {tot:.2f} mm over motor lines: {'crossings only' if not bad else 'NOT GOOD'}")
print("2  lands against the stiffeners (0.5 mm)"); b2 = 0; n2 = 0; near = 9
FACE = {"rear": "F.Cu", "front": "B.Cu"}                       # a stiffener on the rear carries the parts of the front face
P = [(p["ref"]+"."+(p["num"] or "-"), p["layers"], Polygon([H(q) for q in p["poly"][0][0]])) for p in d["pads"]]
for nm, s in st["stiffeners"].items():
    q = Polygon(s["polygon"]); on = 0
    for r, l, g in P:
        if q.covers(g): on += 1; near = min(near, q.exterior.distance(g)); continue
        if q.distance(g) < 0.5: b2 += 1; print(f"   {r} at {nm}: {'across the edge' if q.intersects(g) else f'only {q.distance(g):.2f} mm off'}")
    print(f"   {nm:14s} {on:3d} lands on it")
print(f"   {b2} lands across an edge or closer than 0.5 mm to it; smallest distance from a land to the edge it stands inside: {near:.2f} mm")
print("3  photo-imageable mask"); A = unary_union([Polygon(p) for p in st["flex_mask"].values()]); O = Polygon(G.polygon()); b3 = 0; m = 9
E_ = A.boundary.difference(O.exterior.buffer(0.05))
for p in d["pads"]:
    if not any("Mask" in l for l in p["layers"]): continue
    g = Polygon([H(q) for q in p.get("mask", p["poly"])[0][0]]); r = p["ref"]+"."+(p["num"] or "-")
    if not A.covers(g): b3 += 1; print("   opening outside:", r)
    else:
        m = min(m, E_.distance(g))
        if E_.distance(g) < 0.25: print(f"   opening {r} only {E_.distance(g):.2f} mm from the border")
F = [LineString([(s*G.XF, 0), (s*G.XF, 30)]) for s in (1, -1)]+[LineString([G.fold(s, -5, 0), G.fold(s, 8, 0)]) for s in (1, -1)]; k = min(A.distance(f) for f in F)
print(f"   {len(st['flex_mask'])} areas, {A.area:.0f} of {O.area:.0f} mm2; {b3} openings outside; an opening keeps {m:.2f} mm to the border, an area {k:.2f} mm to a fold line (the bends reach 0.6 mm at the cameras and 1.0 mm at the temples)"); b3 += k < 1.5 or m < 0.25
sys.exit(1 if bad+b2+b3 else 0)
