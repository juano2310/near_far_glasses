#!/usr/bin/env python3
"""Camera connectors: folds the flaps 53.4 degrees back and compares every land of J2, J3 with the pin of the HM01B0 module that will sit there.
Module: Himax HM01B0-MNA-00FT870 datasheet figure 2.1, seen on the connector side with the head to the right: pin 1 bottom right, 12 top right,
13 top left, 24 bottom left; 0.4 mm pitch; 10.0 mm from the lens axis. usage: check_cam.py geo.json"""
import sys, json, numpy as np
import camgeom as K, geom as G
PIN = "AGND AVDD TRIGGND TRIG FVLD LVLD SCL SDA INT DGND IOVDD DVDD DGND MCLK DGND PCLK D0 D1 D2 D3 D4 D5 D6 D7".split()
NET = {"AGND": "GND", "TRIGGND": "GND", "DGND": "GND", "AVDD": "V28", "IOVDD": "V28", "DVDD": "V15", "SCL": "SCL", "SDA": "SDA", "INT": None, "D4": None, "D5": None, "D6": None, "D7": None}
g = json.load(open(sys.argv[1])); n, tilt = K.n, np.radians(K.tilt); r = K.pose(33); bad = 0; worst = 0
for side, ref, cam, bus in ((1, "J3", "CAML", "1"), (-1, "J2", "CAMR", "0")):
    M = np.array([side, 1, 1]); C, t, nn = r["C"]*M, r["t"]*M, n*M; up = np.cross(t, nn)      # a real module: right-handed on both sides
    ex = lambda k: C+(up*(-2.2+0.4*(k-1))-t*1.0 if k <= 12 else up*(2.2-0.4*(k-13))+t*1.0)
    F = np.array([G.F[0]*side, G.F[1], K.ZF]); ud = np.array([G.U[0]*side, G.U[1], 0]); f0 = np.array([G.F0[0]*side, G.F0[1], 0]); zz = np.array([0, 0, 1.])
    face = None
    for p in g["pads"]:
        if p["ref"] != ref or not p["num"].isdigit(): continue
        q = np.array([p["pos"][0], -p["pos"][1], K.ZF])-F; a, c = q@ud, q@f0; P3 = F+ud*a+(f0*np.cos(tilt)-zz*np.sin(tilt))*c
        rear = -zz; rear3 = -(zz*np.cos(tilt)+f0*np.sin(tilt)); k = int(p["num"]); d = P3-ex(k); al = abs(d@up); ac = abs(abs(d@t)-0.175); face = rear3@nn; worst = max(worst, al)
        name = PIN[k-1]; want = NET.get(name, f"{cam}_{name}"); want = want+bus if want in ("SCL", "SDA") else want; have = p["net"].split("/")[-1]; have = None if have.startswith("unconnected") else have
        if al > 0.03 or ac > 0.03 or have != want or p["layers"][0] != "B.Cu": bad += 1; print("  ", ref, k, name, "want", want, "have", have, "along", round(al, 3), "across", round(d@t, 3), p["layers"][0])
    print(f"{ref}: 24 lands under the pins of the {'left' if side == 1 else 'right'} module, rear copper face looks along -n (towards the module's plug): {face:.3f} (must be -1)"); bad += face > -0.99
print(f"camera connectors: {bad} wrong, largest offset along the row {worst:.3f} mm"); sys.exit(int(bad > 0))
