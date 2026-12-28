#!/usr/bin/env python3
"""C2: is the default of hall.r and hall.l where the CAD puts the switch? Field of the magnet at the sensor over the travel,
against TI's DRV5032FA table (operate 1.5 / 3 / 4.8 mT, release 0.5 / 1.5 / 3 mT, minimum / typical / maximum)."""
import math
import os
import re
import sys

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
sys.path.insert(0, os.path.join(root, "hardware/cad"))
sys.dont_write_bytecode = True
from params import DEFAULT as p  # noqa: E402

BR = 1430.0                                            # N52, mT
gap = p.mag_z - (p.z_skin + p.flex_t + 0.02 + 0.25)    # to the sensing element, as in hardware/cad/hall_check.py


def field(rho, z, n=40, m=72):
    """Axial field of a uniformly magnetised disc, from the charge on its two faces."""
    a, h, s = p.mag_d / 2, p.mag_h, 0.0
    for i in range(n):
        r = (i + .5) * a / n
        for k in range(m):
            t = 2 * math.pi * (k + .5) / m
            q = (rho - r * math.cos(t)) ** 2 + (r * math.sin(t)) ** 2
            s += (z / (q + z * z) ** 1.5 - (z + h) / (q + (z + h) ** 2) ** 1.5) * r
    return BR / (4 * math.pi) * s * (a / n) * (2 * math.pi / m)


def where(mt):
    """Travel at which the field falls to mt."""
    x = lambda t: abs(p.E + p.mag_x - t - p.hall_x)
    lo, hi = 0.0, 2.2
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if field(math.hypot(x(mid), p.mag_y - p.hall[1]), gap) > mt else (lo, mid)
    return lo


src = open(os.path.join(root, "firmware/main/settings.cpp"), encoding="utf-8").read()
have = [float(re.search(rf'"hall\.{s}", [-\d.]+, [-\d.]+, ([-\d.]+)f', src)[1]) for s in "rl"]
on, off = [where(b) for b in (4.8, 3.0, 1.5)], where(1.5)
good = all(abs(h - on[1]) < 0.1 for h in have)
print(f"{'ok  ' if good else 'FAIL'}  C2 hall.r {have[0]}, hall.l {have[1]} mm: the CAD puts the switch at {on[1]:.2f} ({on[0]:.2f} to {on[2]:.2f}), release at {off:.2f}")
sys.exit(not good)
