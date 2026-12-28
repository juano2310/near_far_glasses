#!/usr/bin/env python3
"""Checks that only this flex needs. check_flex.py geo.json
 1  the pins of both camera receptacles sit under the pins of the real module, net by net, folded in 3D (frame from hardware/cad/revb)
 2  the hinge: no via, no land; every trace crosses the axis at a right angle; the copper there
 3  no land lies across the edge of a stiffener: fully on it, or 0.5 mm off. No stiffener reaches a place that bends
 4  every mask opening lies in an area of photo-imageable mask
 5  signals beside or over the square wave of the liquid crystal"""
import sys, json, math, pathlib
HERE = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parents[1]/"cad")]
import numpy as np, geom as G
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
d = json.load(open(sys.argv[1])); st = json.load(open(pathlib.Path(sys.argv[1]).with_name("stiffeners.json"))); bad = 0; N = lambda n: n.split("/")[-1]; H = lambda p: (p[0], -p[1])
from revb import pb, model as M
p = pb.B(); C, ax, t, l = M.cam_frame(p); PIN = ["AGND", "AVDD", "DGND", "TRIG", "FVLD", "LVLD", "SCL", "SDA", "INT", "DGND", "IOVDD", "DVDD", "DGND", "MCLK", "DGND", "PCLK", "D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7"]
NET = {"AGND": "GND", "DGND": "GND", "AVDD": "V28", "IOVDD": "V28", "DVDD": "V15", "INT": None, "D4": None, "D5": None, "D6": None, "D7": None}; worst = 0; n = 0
for side, ref, cam, bus in ((1, "J3", "CAML", "1"), (-1, "J2", "CAMR", "0")):
    m = np.array([side, 1, 1]); c0 = (C+t*p.cam_conn-ax*p.cam_stack)*m; T, nn = t*m, -ax*m; up = np.cross(T, nn)            # a real module is right-handed on both sides
    ex = lambda k: c0+(up*(-2.2+0.4*(k-1))-T*1.0 if k <= 12 else up*(2.2-0.4*(k-13))+T*1.0)
    for q in d["pads"]:
        if q["ref"] != ref or not q["num"].isdigit(): continue
        k = int(q["num"]); P3, f = G.bend(H(q["pos"])); e = np.array(P3)-ex(k); al, ac = abs(e@up), abs(e@T); name = PIN[k-1]; want = NET.get(name, f"{cam}_{name}"); want = want+bus if want and want.endswith(("SCL", "SDA")) else want; want = want.replace("CAML_SCL", "SCL").replace("CAML_SDA", "SDA").replace("CAMR_SCL", "SCL").replace("CAMR_SDA", "SDA") if want else want
        have = N(q["net"]); have = None if have.startswith("unconnected") else have; worst = max(worst, al); n += 1
        if al > 0.03 or abs(ac-0.175) > 0.03 or have != want or q["layers"][0] != "B.Cu" or np.dot(f, nn) < 0.999: bad += 1; print("  ", ref, k, name, "want", want, "have", have, round(al, 3), round(ac, 3), q["layers"][0], np.dot(f, nn))
print(f"1  camera receptacles: {n} lands, largest offset along the row {worst:.3f} mm, {bad} wrong")
def line(q): return LineString([H(q["a"]), H(q["b"])]) if "m" not in q else LineString(G.arcpts(H(q["a"]), H(q["m"]), H(q["b"]), 12))
TR = [(N(q["net"]), q["layer"], line(q), q["w"]) for q in d["tracks"]]; b2 = 0
for s in (1, -1):
    z = box(*sorted((s*(G.XB-.3), s*(G.XB+9.4)))[:1], 10.5, sorted((s*(G.XB-.3), s*(G.XB+9.4)))[1], 17); v = [q for q in d["vias"] if z.contains(Point(H(q["pos"])))]; pd = [q["ref"] for q in d["pads"] if z.intersects(Polygon([H(a) for a in q["poly"][0][0]]))]; b2 += len(v)+len(pd)
    flat = box(*sorted((s*(G.XB), s*(G.XS-1.0)))[:1], 10.5, sorted((s*(G.XB), s*(G.XS-1.0)))[1], 17); sl = 0; cu = {"F.Cu": 0, "B.Cu": 0}; cnt = 0
    for nm, L, g, w in TR:
        x = g.intersection(flat)
        if x.is_empty or x.length < .3 or nm == "GND" and w < .19: continue
        for y in getattr(x, "geoms", [x]):
            c = list(y.coords); sl = max(sl, abs(math.degrees(math.atan2(c[-1][1]-c[0][1], abs(c[-1][0]-c[0][0]))))); 
        cu[L] += w*(x.length > 4); cnt += x.length > 4
    b2 += sl > 0.5; print(f"2  hinge {'left' if s == 1 else 'right'}: {len(v)} vias, {len(pd)} lands, {cnt} traces, steepest {sl:.2f} deg to the right angle, traces cover {cu['F.Cu']:.2f} mm on the front and {cu['B.Cu']:.2f} mm on the rear of {G.PY[1]-G.PY[0]:.2f}")
bad += b2; b3 = 0; near = 9; P = [(q["ref"]+"."+(q["num"] or "-"), Polygon([H(a) for a in q["poly"][0][0]])) for q in d["pads"]]
bends = [box(*sorted((s*62.9, s*73.0))[:1], 10, sorted((s*62.9, s*73.0))[1], 18) for s in (1, -1)]+[Polygon([G.fold(s, u, k) for u, k in ((-4, G.KA), (6, G.KA), (6, G.KB), (-4, G.KB))]) for s in (1, -1)]+[box(*sorted((s*5.6, s*9.0))[:1], 8.6, sorted((s*5.6, s*9.0))[1], 13.0) for s in (1, -1)]
for nm, s in st["stiffeners"].items():
    q = Polygon(s["polygon"]); on = 0; bd = min(q.distance(x) for x in bends); b3 += bd < .3
    for r, g in P:
        if q.covers(g): on += 1; near = min(near, q.exterior.distance(g)); continue
        if q.distance(g) < 0.5: b3 += 1; print(f"   {r} at {nm}: {'across the edge' if q.intersects(g) else f'only {q.distance(g):.2f} mm off'}")
    print(f"3  {nm:14s} {on:3d} lands on it, {bd:.2f} mm to the nearest bend")
print(f"   {b3} problems; smallest distance from a land to the edge it stands inside: {near:.2f} mm"); bad += b3; b4 = 0
A = unary_union([Polygon(q) for q in st["flex_mask"].values()])
for q in d["pads"]:
    if any("Mask" in x for x in q["layers"]):
        g = Polygon([H(a) for a in q.get("mask", q["poly"])[0][0]])
        if not A.covers(g): b4 += 1; print("   opening outside the mask areas:", q["ref"]+"."+(q["num"] or "-"))
print(f"4  {len(st['flex_mask'])} mask areas, {A.area:.0f} of {Polygon(G.polygon()).area:.0f} mm2, {b4} openings outside; nearest to a bend {min((Polygon(q).distance(x), k) for k, q in st['flex_mask'].items() for x in bends)}"); bad += b4
LC = {k: unary_union([g.buffer(w/2) for n_, L, g, w in TR if L == k and n_.startswith(("LC_", "MR_"))]) for k in ("F.Cu", "B.Cu")}; tot = 0
for nm in sorted({q[0] for q in TR if q[0].startswith(("CAM", "SDA", "SCL", "TOF"))}):
    x = unary_union([g for n_, L, g, w in TR if n_ == nm and L == "F.Cu"]).intersection(LC["B.Cu"].buffer(.05)).length; tot += x
    if x > 5: print(f"5  {nm} runs over the square wave for {x:.0f} mm")
print(f"5  all together {tot:.0f} mm of front traces over the square wave (1 kHz, a few volts, edges slowed by 440 ohm and the cells)")
print("FLEX CHECK", "ok" if not bad else f"{bad} problems"); sys.exit(bool(bad))
