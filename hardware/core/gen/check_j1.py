#!/usr/bin/env python3
"""Proof of the J1 mating map from geometry. Takes the pads of J1 from both boards, folds the right tail of FRONT 90 degrees back about x = -66,
puts CORE into the temple (medial face towards the head) and compares contact by contact. usage: check_j1.py core_geo.json front_geo.json"""
import sys, json, math
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]/"front/gen")); import geom as G
c, f = (json.load(open(p)) for p in sys.argv[1:3]); JC = {p["num"]: p for p in c["pads"] if p["ref"] == "J1" and p["num"].isdigit()}; JF = {p["num"]: p for p in f["pads"] if p["ref"] == "J1" and p["num"].isdigit()}
ZP, FOLD, X0, STACK = 13.06, 66.0, 17.1, 1.5       # flex plane, fold, CORE x = 0 behind the fold, connector stack
def front3d(p):
    """flat pattern -> head frame after the fold; also the way the front copper face looks"""
    x, y = p["pos"][0], -p["pos"][1]; s = -FOLD-x; return (-FOLD, y, ZP-s), (-1, 0, 0)    # rotation -90 deg about the vertical line: -x -> -z, +z -> -x
def core3d(p):
    """CORE lies outside the flex, medial face (F.Cu) towards +x. Along the temple the board turns by the droop"""
    a, h = X0+p["pos"][0], 5.2-p["pos"][1]; y = G.YF-a*G.SD+h*G.CD; z = ZP-(a*G.CD+h*G.SD); return (-FOLD-STACK, y, z), (1, 0, 0)
bad = 0; dev = 0; name = lambda n: n.split("/")[-1].replace("VBAT_L", "VBAT"); side = {p["layers"][0] for p in list(JC.values())+list(JF.values())}
for n in sorted(JC, key=int):
    (xa, ya, za), na = core3d(JC[n]); (xb, yb, zb), nb = front3d(JF[n]); along = (za-zb)*G.CD+(ya-yb)*G.SD; across = (ya-yb)*G.CD-(za-zb)*G.SD
    d = abs(along); dev = max(dev, d); v = 5.2-JC[n]["pos"][1]; ok = d < 0.02 and abs(across) < 0.25 and name(JC[n]["net"]) == name(JF[n]["net"]) and na[0]*nb[0] < 0
    if not ok: bad += 1; print("contact", n, JC[n]["net"], JF[n]["net"], round(along, 3), round(across, 3))
print(f"J1: 50 contacts, both on {sorted(side)}, faces look at each other, along-row deviation {dev:.4f} mm, row offset {abs(across):.3f} mm (receptacle lands lie 0.185 mm further out than header lands), {bad} wrong")
sys.exit(bad > 0)
