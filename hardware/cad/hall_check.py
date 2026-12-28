"""Field of the 2 x 1 mm magnet at the Hall sensor over the travel, and where the output switches. Writes reports/hall.json"""
import json
import os

import numpy as np
from scipy.optimize import brentq

from params import DEFAULT as p

BR = 1.43                                      # N52, T
BOP, BRP = (1.5, 3.0, 4.8), (0.5, 1.5, 3.0)    # DRV5032FA, mT: operate and release, minimum / typical / maximum (TI SLVSDC7, magnetic characteristics)
Z_EL = p.z_skin + p.flex_t + 0.02 + 0.25       # sensing element, about 0.25 mm above the flex


def bz(rho, z, a=p.mag_d / 2, h=p.mag_h):
    """Axial field of a uniformly magnetised disc: surface-charge integral over both faces. z from the near face, T."""
    r, w = np.polynomial.legendre.leggauss(40)
    r, w = (r + 1) * a / 2, w * a / 2
    t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    R, T = np.meshgrid(r, t, indexing="ij")
    s = 0
    for zz, sg in ((z, 1), (z + h, -1)):
        d2 = (rho - R * np.cos(T)) ** 2 + (R * np.sin(T)) ** 2 + zz ** 2
        s += sg * np.sum(w[:, None] * R * zz / d2 ** 1.5) * (2 * np.pi / len(t))
    return BR / (4 * np.pi) * s


gap = p.mag_z - Z_EL
x = lambda tr: abs(p.E + p.mag_x - tr - p.hall_x)
B = lambda tr: abs(bz(np.hypot(x(tr), p.mag_y - p.hall[1]), gap)) * 1000
R = {"gap_mm": round(gap, 2), "field_mT": {"%.1f" % t: round(B(t), 2) for t in (-0.3, 0, 0.3, 0.6, 0.9, 1.2, 1.5, 2.0, 3.3)}}
at = lambda b: round(brentq(lambda t: B(t) - b, -0.3, 1.9), 2) if B(-0.3) > b > B(1.9) else None      # the field falls all the way to 1.9 mm
for nm, b in (("operate typ", BOP[1]), ("operate max", BOP[2]), ("operate min", BOP[0]), ("release typ", BRP[1]), ("release max", BRP[2]), ("release min", BRP[0])):
    R["switches at travel, " + nm] = at(b)
R["per 0.1 mm of extra gap"] = round(brentq(lambda t: abs(bz(np.hypot(x(t), 0), gap + 0.1)) * 1000 - BOP[1], -0.3, 1.9) - brentq(lambda t: B(t) - BOP[1], -0.3, 1.9), 3)
R["highest field beyond 1.9 mm, mT"] = round(max(B(t) for t in np.linspace(1.9, 3.3, 57)), 2)          # must stay under the lowest operate point
assert R["highest field beyond 1.9 mm, mT"] < BOP[0]
json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports", "hall.json"), "w"), indent=1)
print(R)
