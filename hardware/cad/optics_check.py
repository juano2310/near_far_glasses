"""Ray trace of the Alvarez pair: power, cylinder, prism and optical centre over aperture, gaze and travel.
Frame of the front, left eye, origin moved to the eye centre (x = temporal, y = up, z = forward). Rays are traced from the
eye outwards; by reversibility that is the light path. Writes reports/optics.json, docs/sag_table.csv and two charts."""
import csv
import json
import math
import os

import numpy as np

from params import DEFAULT as p, SURFACE_B

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "reports")
DOC = os.path.join(HERE, "..", "..", "docs")
n0 = p.pl_nd
A, D, T0 = p.pl_A, p.pl_D, p.pl_t0
Q = list(p.pl_q)


def f(x, y):
    return T0 + A * (x ** 3 / 3 + x * y * y) - D * x + Q[0] * x ** 5 + Q[1] * x ** 3 * y ** 2 + Q[2] * x * y ** 4


def grad(x, y):
    return A * (x * x + y * y) - D + 5 * Q[0] * x ** 4 + 3 * Q[1] * x * x * y * y + Q[2] * y ** 4, 2 * A * x * y + 2 * Q[1] * x ** 3 * y + 4 * Q[2] * x * y ** 3


def refract(d, n, r):
    """Snell for unit vectors d, normal n against d, r = n1 / n2."""
    c = -np.sum(d * n, -1, keepdims=True)
    k = 1 - r * r * (1 - c * c)
    return r * d + (r * c - np.sqrt(k)) * n


def to_plane(o, d, z):
    t = (z - o[..., 2:3]) / d[..., 2:3]
    return o + t * d


def to_cubic(o, d, z0, sg, cx):
    """Meet z = z0 + sg * f(sg' ...). Rear plate: z = z0 + f(x, y). Front plate: z = z0 - f(-(x - cx), y)."""
    t = (z0 + sg * T0 - o[..., 2]) / d[..., 2]
    for _ in range(12):
        q = o + t[..., None] * d
        u, w = (q[..., 0], q[..., 1]) if sg > 0 else (-(q[..., 0] - cx), q[..., 1])
        gx, gy = grad(u, w)
        F = q[..., 2] - z0 - sg * f(u, w)
        dzx, dzy = (gx, gy) if sg > 0 else (gx, -gy)       # d(surface z)/dx, /dy
        t = t - F / (d[..., 2] - dzx * d[..., 0] - dzy * d[..., 1])
    q = o + t[..., None] * d
    u, w = (q[..., 0], q[..., 1]) if sg > 0 else (-(q[..., 0] - cx), q[..., 1])
    gx, gy = grad(u, w)
    dzx, dzy = (gx, gy) if sg > 0 else (gx, -gy)
    n = np.stack([dzx, dzy, -np.ones_like(dzx)], -1)       # against +z
    return q, n / np.linalg.norm(n, axis=-1, keepdims=True), u, w


FLAT = np.array([0, 0, -1.0])
Z1, Z4 = p.z_seat, p.z_flat2


def trace(o, d, travel, n=n0):
    """Rays through both plates, from the eye outwards. Returns exit point, exit direction, footprint on both cubic faces."""
    q = to_plane(o, d, Z1)
    d1 = refract(d, FLAT, 1 / n)
    q, nn, u1, w1 = to_cubic(q, d1, Z1, +1, 0)
    d2 = refract(d1, nn, n)
    q, nn, u2, w2 = to_cubic(q, d2, Z4, -1, -travel)
    d3 = refract(d2, nn, 1 / n)
    q = to_plane(q, d3, Z4)
    return q, refract(d3, FLAT, n), (u1, w1, u2, w2)


def inside(fp):
    e = lambda x, y: (np.abs(x) / p.pl_a) ** p.pl_n + (np.abs(y) / p.pl_b) ** p.pl_n <= 1
    return e(fp[0], fp[1]) & e(fp[2], fp[3])


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def local_power(px, py, travel, target_D=0.0, n=n0, parallel=False, h=0.4, ray=None):
    """Power that the eye receives in the direction through (px, py) of the plane z = 14 (gaze ray through the centre of
    rotation, or a ray parallel to the axis). A small pencil is sent from the object at 1 / target_D metres; the vergence at the
    lens gives the power. Returns mean sphere, cylinder, axis, prism (x, y) in prism dioptres."""
    c = np.array([0, 0, -p.eye_rot])
    o = np.array([px, py, 0.0]) if parallel else c
    d = np.array([0, 0, 1.0]) if parallel else unit(np.array([px, py, Z1]) - c)
    if ray:
        o, d = ray
    q, e, _ = trace(o[None], d[None], travel, n)
    q, e = q[0], e[0]
    prism = 100 * (e[:2] / e[2] - d[:2] / d[2])
    # pencil on the eye side: rays parallel displaced, or converging to the far point, and the vergence they leave with
    a = unit(np.cross([0, 1.0, 0], d))
    b = np.cross(d, a)
    s = np.array([a * h, -a * h, b * h, -b * h])
    Q, E, _ = trace(o + s + d * (Z1 - o[2]) / d[2] * 0.98, np.repeat(d[None], 4, 0), travel, n)
    # exit side frame
    a2 = unit(np.cross([0, 1.0, 0], e))
    b2 = np.cross(e, a2)
    t = np.sum((q - Q) * e, -1) / np.sum(E * e, -1)
    Q = Q + t[:, None] * E
    pos = np.stack([(Q - q) @ a2, (Q - q) @ b2], -1)
    ang = np.stack([(E @ a2) / (E @ e), (E @ b2) / (E @ e)], -1)
    P = np.stack([pos[0] - pos[1], pos[2] - pos[3]], -1)
    G = np.stack([ang[0] - ang[1], ang[2] - ang[3]], -1)
    M = -G @ np.linalg.inv(P) * 1000                          # power matrix of the pair in dioptres (parallel light at the eye)
    M = (M + M.T) / 2
    sph = np.trace(M) / 2
    cyl = math.hypot(M[0, 0] - M[1, 1], 2 * M[0, 1])
    ax = math.degrees(0.5 * math.atan2(2 * M[0, 1], M[0, 0] - M[1, 1])) % 180
    return sph, cyl, ax, prism


def level_ray(up, side=0.0):
    """Gaze of the wearer, up degrees above the horizon and side degrees outward, in the frame of the front. The front leans, so
    the lens axis points p.lean degrees below the horizon and passes above the centre of rotation of the eye."""
    a = math.radians(p.lean)
    R = np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, -math.sin(a), math.cos(a)]])          # head to frame
    e, s = math.radians(up), math.radians(side)
    c = R @ np.array([0, 0, -p.eye_rot - p.lean_z]) + np.array([0, 0, p.lean_z])
    return c, R @ np.array([math.cos(e) * math.sin(s), math.sin(e), math.cos(e) * math.cos(s)])


def lean():
    """What the lean changes: cylinder for gazes above and below the horizon, and how far the border lets the eye look."""
    R = {"gaze": []}
    for up in (20, 10, 5, 0, -5, -8, -10, -15, -20):
        r = {"up": up}
        for nm, tr in POSES:
            s, c, a, pr = local_power(0, 0, tr, ray=level_ray(up))
            r[nm] = [round(float(s), 2), round(float(c), 2), round(float(a))]
        R["gaze"].append(r)

    def free(up):
        o, d = level_ray(up)
        y = lambda z: o[1] + d[1] * (z - o[2]) / d[2]
        return abs(y(p.z_rear)) < p.bo_b and abs(y(p.z_seat)) < p.bo_b and abs(y(p.z_ln)) < p.ap_b
    R["up_limit"] = max(u for u in np.arange(0, 40, 0.1) if free(u))
    R["down_limit"] = max(u for u in np.arange(0, 40, 0.1) if free(-u))
    R = {k: round(float(v), 1) if k.endswith("limit") else v for k, v in R.items()}
    return R


def through(x, y, tr):
    """The gaze ray passes both windows (inner and outer) and stays 0.5 mm inside both plates."""
    c = np.array([0, 0, -p.eye_rot])
    d = unit(np.array([x, y, Z1]) - c)
    q, e, fp = trace(c[None], d[None], tr)
    ok = True
    for o, v, z in ((c, d, p.z_rear), (q[0], e[0], p.z_ln)):
        u = o + v * (z - o[2]) / v[2]
        a, b = (p.bo_a, p.bo_b) if z < p.z_ln else (p.ap_a, p.ap_b)
        ok &= (abs(u[0]) / a) ** p.ap_n + (abs(u[1]) / b) ** p.ap_n < 1
    k = 1 - 0.5 / p.pl_b
    r = [(abs(a[0]) / p.pl_a) ** p.pl_n + (abs(b[0]) / p.pl_b) ** p.pl_n for a, b in ((fp[0], fp[1]), (fp[2], fp[3]))]
    return bool(ok and max(r) < k)


def optical_centre(travel, n=n0):
    """Point of the lens where a ray parallel to the axis leaves undeviated."""
    x, y = -travel / 2, 0.0
    if abs(travel) < 1e-6:
        return 0.0, 0.0
    for _ in range(20):
        pr = local_power(x, y, travel, n=n, parallel=True)[3]
        px = local_power(x + 0.1, y, travel, n=n, parallel=True)[3]
        x -= pr[0] * 0.1 / (px[0] - pr[0])
    return x, y


TRAVELS = (-0.3, 0.0, 0.5, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 3.3)
POSES = (("far, 0 D", 0.0), ("mid, 1.25 D", 1.5), ("near, 2.5 D", 3.0))


def gaze_xy(ex, ey):
    L = Z1 + p.eye_rot
    return L * math.tan(math.radians(ex)), L * math.tan(math.radians(ey)) / math.cos(math.radians(ex))


def analyse():
    """Everything for the surface that is set at the moment."""
    R = {}
    rows = []
    for tr in TRAVELS:
        x, y = optical_centre(tr)
        s, c, a, pr = local_power(x, y, tr, parallel=True)
        pr0 = local_power(0, 0, tr, parallel=True)[3]
        rows.append({"travel": tr, "D_nominal": round(2 * A * tr * (n0 - 1) * 1000, 3), "D": round(float(s), 3), "cyl": round(float(c), 3), "centre_x": round(float(x), 3), "prism_at_pd": round(float(pr0[0]), 3), "min_gap": round(min_gap(tr), 3)})
    R["travel"] = rows
    R["maps"] = {}
    for nm, tr in POSES:
        g = []
        for ex in range(-30, 31, 3):
            for ey in range(-21, 22, 3):
                x, y = gaze_xy(ex, ey)
                if through(x, y, tr):
                    s, c, a, pr = local_power(x, y, tr)
                    g.append((ex, ey, x, y, s, c, a, float(pr[0]), float(pr[1])))
        q = np.array(g, float)
        r = np.hypot(q[:, 0], q[:, 1])
        R["maps"][nm] = [[round(float(v), 4) for v in u] for u in g]
        R[nm] = {}
        for lim in (6, 12, 18, 24):
            k = r <= lim + 0.01
            R[nm]["gaze<=%d" % lim] = {"sphere_min": round(float(q[k, 4].min()), 2), "sphere_max": round(float(q[k, 4].max()), 2), "cyl_max": round(float(q[k, 5].max()), 2), "cyl_mean": round(float(q[k, 5].mean()), 2)}
        # reading: looking down and in
        k = (q[:, 1] <= -6) & (q[:, 1] >= -18) & (q[:, 0] <= 0) & (q[:, 0] >= -9)
        R[nm]["down and in"] = {"sphere_min": round(float(q[k, 4].min()), 2), "sphere_max": round(float(q[k, 4].max()), 2), "cyl_max": round(float(q[k, 5].max()), 2)}
    th = np.linspace(-p.pl_a, p.pl_a, 173)
    X, Y = np.meshgrid(th, np.linspace(-p.pl_b, p.pl_b, 121))
    m = (np.abs(X) / p.pl_a) ** p.pl_n + (np.abs(Y) / p.pl_b) ** p.pl_n <= 1
    T = f(X, Y)
    i, j = np.unravel_index(np.argmin(np.where(m, T, 9)), T.shape), np.unravel_index(np.argmax(np.where(m, T, -9)), T.shape)
    sl = np.degrees(np.arctan(np.hypot(*grad(X, Y))))
    R["thickness"] = {"min": round(float(T[m].min()), 3), "at_min": [round(abs(float(X[i])), 1), round(abs(float(Y[i])), 1)], "max": round(float(T[m].max()), 3), "at_max": [round(-abs(float(X[j])), 1), round(abs(float(Y[j])), 1)], "max_slope_deg": round(float(sl[m].max()), 2)}
    return R


def sensitivity():
    global Z4
    base = local_power(-1.5, 0, 3.0, parallel=True)
    sens = {"travel +0.05 mm, D": local_power(-1.5, 0, 3.05, parallel=True)[0] - base[0], "index +0.001, D": local_power(-1.5, 0, 3.0, n=n0 + 0.001, parallel=True)[0] - base[0]}
    z = Z4
    Z4 = z + 0.1
    sens["gap +0.1 mm, D"] = local_power(-1.5, 0, 3.0, parallel=True)[0] - base[0]
    Z4 = z
    sens["vertical offset 0.1 mm between the plates, cylinder D"] = thin_cyl(3.0, 0.1, 0.0)
    sens["moving plate turned 0.5 deg about z, cylinder D"] = thin_cyl(3.0, 0.0, 0.5)
    sens["PMMA Abbe 57.4: focus F to C at 2.5 D, D"] = 2.5 / 57.4
    return {k: round(float(v), 4) for k, v in sens.items()}


def optimise():
    """Three quintic terms that flatten power and cylinder over the gaze field at far, mid and near together."""
    from scipy.optimize import least_squares
    pts = [(tr, *gaze_xy(ex, ey), math.hypot(ex, ey)) for _, tr in POSES for ex in range(-24, 25, 6) for ey in (0, -6, -12, -18) if math.hypot(ex, ey) <= 22 and through(*gaze_xy(ex, ey), tr)]
    k = 1e-7

    def res(q):
        Q[:] = [v * k for v in q]
        r = []
        for tr, x, y, g in pts:
            s, c, a, pr = local_power(x, y, tr)
            w = 1 / (1 + (g / 14) ** 2)
            r += [np.nan_to_num((s - 2.5 * tr / 3) * w, nan=5.0), np.nan_to_num(c * 0.7 * w, nan=5.0)]
        return np.array(r)

    a = res([0, 0, 0])
    s = least_squares(res, [0, 0, 0], diff_step=1e-2, max_nfev=12)
    print("weighted rms error %.3f D -> %.3f D, terms" % (np.sqrt((a ** 2).mean()), np.sqrt((s.fun ** 2).mean())), [v * k for v in s.x])


def table(path):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["x_mm", "y_mm", "thickness_mm", "slope_x", "slope_y", "inside_outline"])
        for y in np.arange(-15, 15.01, 1.0):
            for x in np.arange(-22, 22.01, 1.0):
                gx, gy = grad(x, y)
                w.writerow(["%g" % x, "%g" % y, "%.5f" % f(x, y), "%.5f" % gx, "%.5f" % gy, int((abs(x) / p.pl_a) ** p.pl_n + (abs(y) / p.pl_b) ** p.pl_n <= 1)])


def main():
    os.makedirs(OUT, exist_ok=True)
    R = {"field_deg": {"horizontal": round(math.degrees(math.atan(p.ap_a / (p.z_ln + p.eye_rot))), 1), "vertical": round(math.degrees(math.atan(p.ap_b / (p.z_ln + p.eye_rot))), 1)}, "sensitivity": sensitivity(), "lean": lean()}
    for nm, q in (("A", (0, 0, 0)), ("B", SURFACE_B)):
        Q[:] = q
        R[nm] = analyse()
        table(os.path.join(DOC, "sag_table_%s.csv" % nm))
        print("surface", nm)
        for r in R[nm]["travel"]:
            print("  ", r)
        for k, _ in POSES:
            print("  ", k, R[nm][k])
        print("  ", R[nm]["thickness"])
    print(R["field_deg"], R["sensitivity"])
    json.dump(R, open(os.path.join(OUT, "optics.json"), "w"), indent=1)


def min_gap(tr):
    x, y = np.meshgrid(np.linspace(-p.pl_a, p.pl_a, 431), np.linspace(-p.pl_b, p.pl_b, 297))
    e = lambda a, b: (np.abs(a) / p.pl_a) ** p.pl_n + (np.abs(b) / p.pl_b) ** p.pl_n <= 1
    X = -(x + tr)
    m = e(x, y) & e(X, y)
    return float((Z4 - Z1 - f(x, y) - f(X, y))[m].min())


def thin_cyl(tr, dy, rot):
    """Cylinder at the optical centre from the second derivatives of the summed thickness."""
    a = math.radians(rot)
    g = lambda x, y: f(x, y) + f(-((x + tr) * math.cos(a) + (y - dy) * math.sin(a)), -(x + tr) * math.sin(a) + (y - dy) * math.cos(a))
    h, x, y = 0.5, -tr / 2, 0.0
    xx = (g(x + h, y) - 2 * g(x, y) + g(x - h, y)) / h ** 2
    yy = (g(x, y + h) - 2 * g(x, y) + g(x, y - h)) / h ** 2
    xy = (g(x + h, y + h) - g(x + h, y - h) - g(x - h, y + h) + g(x - h, y - h)) / (4 * h * h)
    return (n0 - 1) * math.hypot(xx - yy, 2 * xy) * 1000


if __name__ == "__main__":
    import sys
    optimise() if "--optimise" in sys.argv else main()
