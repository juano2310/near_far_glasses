#!/usr/bin/env python3
"""J1 of this flex against J1 of CORE Rev A, contact by contact, in the plane of the temple: s behind the fold as in Rev A, v up. check_j1.py core_geo.json geo.json"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import geom as G
c, f = (json.load(open(p)) for p in sys.argv[1:3]); J = lambda d: {p["num"]: p for p in d["pads"] if p["ref"] == "J1" and p["num"].isdigit()}; C, F = J(c), J(f); bad = 0; dev = 0; free = []
OPEN = {"HALL_R", "HALL_L", "MR_B1", "MR_B2", "ML_A1", "ML_A2", "ML_B1", "ML_B2"}; nm = lambda n: n.split("/")[-1].replace("VBAT_L", "VBAT")
for n in sorted(C, key=int):
    a, h = 17.1+C[n]["pos"][0], 5.2-C[n]["pos"][1]; x, y = -F[n]["pos"][0]-G.XT, -F[n]["pos"][1]-G.YT; s, v = x*G.CD-y*G.SD, x*G.SD+y*G.CD
    ok = abs(s-a) < 0.02 and abs(v-h) < 0.25 and C[n]["layers"][0] == F[n]["layers"][0] == "F.Cu"; dev = max(dev, abs(s-a)); p, q = nm(C[n]["net"]), nm(F[n]["net"])
    if q.startswith("unconnected"): free.append(p); ok &= p in OPEN
    else: ok &= p == q
    if not ok: bad += 1; print("contact", n, p, q, round(s-a, 3), round(v-h, 3))
print(f"J1: 50 contacts against CORE Rev A, along-row deviation {dev:.4f} mm, {bad} wrong. Open on purpose: {', '.join(sorted(free))}"); sys.exit(bad > 0)
