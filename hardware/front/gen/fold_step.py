#!/usr/bin/env python3
"""FRONT as it sits in the glasses: temple tails folded 90 degrees back, camera flaps 53.4 degrees back, with bends of 1.2 mm inside radius, stiffeners
and parts. Head frame of SPEC section 3 (x = wearer's left, y up, z forward). -> hardware/front/NearFar_FRONT_folded.step"""
import json, math, pathlib, re, sys
import cadquery as cq, numpy as np
from shapely.geometry import Polygon; from shapely import affinity
HERE = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parents[1]/"core/gen")]
import geom as G, camgeom as K; from parts import P; import importlib.util
ROOT = HERE.parent; T = 0.116; ZM = 13.06; R = 1.2+T/2; d = json.load(open(ROOT/"build/geo_final.json")); ST = json.load(open(ROOT/"build/stiffeners.json"))["stiffeners"]
BLACK, FR4 = cq.Color(.15, .145, .14), cq.Color(.30, .36, .27)
O = Polygon(G.polygon())
class Bend:
    """fold line through p, unit direction along the line u, unit direction outwards f, angle a (rad) towards -z"""
    def __init__(s, p, u, f, a): s.p, s.u, s.f, s.a = np.array(p, float), np.array(u, float), np.array(f, float), a; s.h = R*a/2
    def k(s, q): return float((np.array(q[:2])-s.p)@s.f)
    def frame(s, q, z=0.0):
        """flat point (x, y) and height z above the mid plane -> 3D point and the turned axes"""
        v = np.array(q[:2])-s.p; k, l = float(v@s.f), float(v@s.u); th = min(max((k+s.h)/R, 0), s.a); rest = max(k-s.h, 0) if k > s.h else (k+s.h if k < -s.h else 0)
        c, n = math.cos(th), math.sin(th); a = -s.h+R*n+rest*c if k > -s.h else k; b = -(R*(1-c)+rest*n) if k > -s.h else 0
        F, U, Z = np.array([*s.f, 0]), np.array([*s.u, 0]), np.array([0, 0, 1.0]); nrm = Z*c+F*n; tan = F*c-Z*n
        return np.array([*s.p, ZM])+U*l+F*a+Z*b+nrm*z, tan, U, nrm
B = {}
for s in (1, -1):
    B[("temple", s)] = Bend((66*s, 0), (0, 1), (s, 0), math.pi/2); B[("camera", s)] = Bend((G.F[0]*s, G.F[1]), (G.U[0]*s, G.U[1]), (G.F0[0]*s, G.F0[1]), math.radians(K.tilt))
def side_of(q):
    s = 1 if q[0] > 0 else -1
    if abs(q[0]) > 60 and q[1] > 5: return ("temple", s)
    if q[1] < -2 and abs(q[0]) > 45: return ("camera", s)
    return None
def half(b, k0, k1):
    """strip k0..k1 of the flat pattern on the bend's own side"""
    L = 60; c = [b.p+b.f*k0-b.u*L, b.p+b.f*k1-b.u*L, b.p+b.f*k1+b.u*L, b.p+b.f*k0+b.u*L]; return Polygon(c)
def solid(poly, b, z0, z1):
    """plate of the flat pattern moved with bend b (None = stays flat)"""
    q = list(poly.exterior.coords)[:-1]; org = np.array(q[0]); 
    if b is None: pl = cq.Plane(origin=(0, 0, ZM+z0), xDir=(1, 0, 0), normal=(0, 0, 1)); pts = q
    else:
        ref = b.p+b.f*(b.h+1.0); o, tan, U, n = b.frame(ref, z0); pl = cq.Plane(origin=tuple(o), xDir=tuple(tan), normal=tuple(n)); yv = np.cross(n, tan); sg = 1 if yv@U > 0 else -1; pts = [(float((np.array(p)-ref)@b.f), sg*float((np.array(p)-ref)@b.u)) for p in q]
    return cq.Workplane(pl).polyline(pts).close().extrude(z1-z0)
A = cq.Assembly(name="NearFar_FRONT_folded"); flat = O; cent = O; tails = {}
for key, b in B.items():
    s = key[1]; zone = Polygon([(s*60, 5), (s*130, 5), (s*130, 30), (s*60, 30)]) if key[0] == "temple" else Polygon([(s*45, -2), (s*70, -2), (s*70, -30), (s*45, -30)])
    out = O.intersection(half(b, b.h, 80)).intersection(zone); bend = O.intersection(half(b, -b.h, b.h)).intersection(zone); big = lambda g: max(g.geoms, key=lambda t: t.area) if hasattr(g, "geoms") else g
    out, bend = big(out), big(bend); cent = cent.difference(out).difference(bend); A.add(solid(out.simplify(0.004), b, -T/2, T/2), name=f"flex_{key[0]}_{'L' if s == 1 else 'R'}", color=BLACK)
    # the bend: a sector of a tube, as wide as the flex is there
    ks = [np.dot(np.array(p)-b.p, b.u) for p in bend.exterior.coords]; l0, l1 = [], []
    for kk in np.linspace(-b.h*0.98, b.h*0.98, 7):
        from shapely.geometry import LineString
        g = bend.intersection(LineString([b.p+b.f*kk-b.u*60, b.p+b.f*kk+b.u*60])); c = [float((np.array(p)-b.p)@b.u) for p in g.coords]; l0.append(min(c)); l1.append(max(c))
    lo, hi = float(np.mean(l0)), float(np.mean(l1)); c0 = np.array([*(b.p-b.f*b.h), ZM-R]); F = np.array([*b.f, 0]); U = np.array([*b.u, 0]); pl = cq.Plane(origin=tuple(c0+U*lo), xDir=tuple(F), normal=tuple(U)); yv = np.cross(U, F); sg = 1 if yv[2] > 0 else -1
    pt = lambda r, t: (r*math.sin(t), sg*r*math.cos(t)); r0, r1 = R-T/2, R+T/2
    A.add(cq.Workplane(pl).moveTo(*pt(r0, 0)).lineTo(*pt(r1, 0)).threePointArc(pt(r1, b.a/2), pt(r1, b.a)).lineTo(*pt(r0, b.a)).threePointArc(pt(r0, b.a/2), pt(r0, 0)).close().extrude(hi-lo), name=f"bend_{key[0]}_{'L' if s == 1 else 'R'}", color=BLACK)
cent = max(cent.geoms, key=lambda t: t.area) if hasattr(cent, "geoms") else cent; A.add(solid(cent.simplify(0.004), None, -T/2, T/2), name="flex_front", color=BLACK)
for n, q in ST.items():
    p = Polygon(q["polygon"]); k = side_of((p.centroid.x, p.centroid.y)); t = 0.2 if q["face"] == "front" else 0.3; A.add(solid(p.simplify(0.01), B.get(k), T/2 if q["face"] == "front" else -T/2-t, T/2+t if q["face"] == "front" else -T/2), name="stiffener_"+n.replace(" ", "_"), color=FR4)
FPM = {}
for f in (ROOT/"nf.pretty").glob("*.kicad_mod"):
    t = f.read_text(); i = t.find('3d/'); FPM[f.stem] = t[i+3:t.index('"', i)] if i > 0 else None
cache = {}; n = 0; worst = 0
for fp in d["fps"]:
    if fp["ref"] not in P: continue
    m = FPM.get(P[fp["ref"]]["fp"])
    if not m: continue
    if m not in cache: cache[m] = cq.Assembly.importStep(str(HERE.parents[1]/"3d"/m))
    q = (fp["pos"][0], -fp["pos"][1]); b = B.get(side_of(q)); a = math.radians(fp["rot"]); up = fp["side"] == "F"
    if b is not None and b.k(q) > b.h: o, tan, U, nn = b.frame(q, T/2 if up else -T/2); ex = lambda v: tan*float(np.dot(v, b.f))+U*float(np.dot(v, b.u))
    else: o = np.array([*q, ZM+(T/2 if up else -T/2)]); nn = np.array([0, 0, 1.0]); ex = lambda v: np.array([v[0], v[1], 0.0])
    x = ex((math.cos(a), math.sin(a))); z = nn if up else -nn
    pd = [p for p in d["pads"] if p["ref"] == fp["ref"] and p["num"] in ("1", "A1")][0]; mm_ = re.search(r'\(pad "%s" smd \w+ \(at (\S+) ([^ )]+)' % pd["num"], (ROOT/"nf.pretty"/(P[fp["ref"]]["fp"]+".kicad_mod")).read_text()); lx, ly = float(mm_[1]), -float(mm_[2])
    y = np.cross(z, x); got = o+x*lx+y*ly; pq = (pd["pos"][0], -pd["pos"][1]); want = b.frame(pq, T/2 if up else -T/2)[0] if b is not None and b.k(q) > b.h else np.array([*pq, ZM+(T/2 if up else -T/2)]); dev = float(np.linalg.norm(got-want)); worst = max(worst, dev)
    if dev > 0.02: print("  turned wrong:", fp["ref"], fp["side"], round(dev, 2))
    A.add(cache[m], name=fp["ref"], loc=cq.Location(cq.Plane(origin=tuple(o), xDir=tuple(x), normal=tuple(z)))); n += 1
GOLD = cq.Color(.83, .62, .22)
for i, p in enumerate(q for q in d["pads"] if q["ref"][:2] in ("J4", "J5", "BT", "TP", "FI")):        # bare lands
    w = Polygon([(x, -y) for x, y in p["poly"][0][0]]).simplify(0.01); q = (w.centroid.x, w.centroid.y); b = B.get(side_of(q)); b = b if b is not None and b.k(q) > b.h else None; up = "F.Cu" in p["layers"]
    A.add(solid(w, b, T/2 if up else -T/2-0.01, T/2+0.01 if up else -T/2), name=f"land_{p['ref']}_{p['num'] or i}", color=GOLD)
A.save(str(ROOT/"NearFar_FRONT_folded.step"), "STEP")
c = {k: B[k].frame((G.CC[0]*k[1], G.CC[1]), 0)[0] for k in B if k[0] == "camera"}; print("parts", n, "pin 1 within", round(worst, 3), "mm;", "camera connector centres", {k[1]: [round(float(v), 2) for v in p] for k, p in c.items()}, "sharp-fold model", K.pose(33)["C"].round(2), "J1", [round(float(v), 2) for v in B[("temple", -1)].frame(G.tail(-1, G.SJ1, 0))[0]])
