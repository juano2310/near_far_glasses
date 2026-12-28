"""Near Far Rev B: checks. python -m revb.check   (run in hardware/cad). Writes revb/out/check.json."""
import json
import math
import os
import sys

import manifold3d as mf
import numpy as np
import trimesh

from nearfar import head
from nearfar.geom import lean_loc, mir
from . import model as M
from . import outline as O
from .build import OUT, parts
from .pb import B, B4

OK_VOL = 0.02          # mm3: below this an overlap is tessellation noise
RHO = {"body": 1.07, "soft": 1.21, "lens": 1.20, "cell": 2.3, "window": 1.18, "metal": 7.85}


def tess(s, tol=0.01, ang=0.15):
    v, f = [], []
    for q in s.solids().vals():
        a, b = q.tessellate(tol, ang)
        n = len(v)
        v += [(c.x, c.y, c.z) for c in a]
        f += [(i + n, j + n, k + n) for i, j, k in b]
    m = trimesh.Trimesh(np.array(v), np.array(f), process=True)
    m.merge_vertices(digits_vertex=5)
    return m


def man(m):
    return mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))


def Tm(loc):
    w = loc.wrapped.Transformation()
    return np.array([[w.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])


def main(p=None, tag=""):
    p = p or B()
    R = {}
    d = parts(p)
    ms = {k: tess(v[0]) for k, v in d.items()}
    mm = {k: man(m) for k, m in ms.items()}
    # 1. every part is one closed body ---------------------------------------------------------------------------------------
    R["closed"] = {k: bool(m.is_watertight) for k, m in ms.items() if d[k][2]}
    R["bodies"] = {k: int(m.body_count) for k, m in ms.items() if m.body_count != 1}
    # 2. no two parts share space ---------------------------------------------------------------------------------------------
    names = list(mm)
    bad = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if {a.split("_")[0], b.split("_")[0]} == {"camera", "flap"} and "pod" not in a + b:
                continue                                             # soldered
            ba, bb = ms[a].bounds, ms[b].bounds
            if (ba[0] > bb[1]).any() or (bb[0] > ba[1]).any():
                continue
            v = (mm[a] ^ mm[b]).volume()
            touch = {a.split('_')[0], b.split('_')[0]} in ({'front', 'lens'}, {'front', 'pin'})      # the lens lies on its seat; the pin is pressed into the lower lug
            if v > (0.5 if touch else OK_VOL):
                bad["%s / %s" % (a, b)] = round(float(v), 3)
    R["overlaps_mm3"] = bad
    # 3. the prescription lens: seat, room to the cell, edge thickness ------------------------------------------------------------
    L = O.lens(p)
    xy = np.array(L.exterior.coords)
    r = np.hypot(xy[:, 0] - p.cx, xy[:, 1] - p.cy)
    sag = lambda R_, r_: R_ - np.sqrt(R_ ** 2 - r_ ** 2)
    edge = p.ct + sag(p.Rb_max, r) - sag(p.Rf, r)
    edge_mean = p.ct + sag(p.Rb_mean, r) - sag(p.Rf, r)
    lipz = p.z_front - (p.z_apex - sag(p.Rf, r))
    cxy = np.array(O.cell(p).exterior.coords)
    rc = np.hypot(cxy[:, 0] - p.cx, cxy[:, 1] - p.cy)
    gap_cell = (p.z_bv - sag(p.Rb_max, rc)) - p.z_cell1
    ring_top = p.z_bv - sag(p.Rb_max, r) - p.gasket
    bx = L.bounds
    R["lens"] = {"box_A_B": [round(bx[2] - bx[0], 1), round(bx[3] - bx[1], 1)], "between_lenses": round(2 * bx[0], 1), "area_mm2": round(L.area), "radius_from_middle": [round(float(r.min()), 1), round(float(r.max()), 1)],
                 "edge_thickness_strongest_meridian": [round(float(edge.min()), 2), round(float(edge.max()), 2)], "edge_thickness_mean": [round(float(edge_mean.min()), 2), round(float(edge_mean.max()), 2)],
                 "front_lip_thickness": [round(float(lipz.min()), 2), round(float(lipz.max()), 2)], "cell_to_lens_gap_min": round(float(gap_cell.min()), 2),
                 "ring_wall_above_lip": [round(float((ring_top - p.z_cell0).min()), 2), round(float((ring_top - p.z_cell0).max()), 2)],
                 "optical_centre_from_lens_bottom": round(p.oc[1] - (p.ln_top - p.ln_B), 1), "decentration_in": round(p.cx - p.E, 1), "front_radius": p.Rf}
    # 4. reading zone inside the lens and inside the active zone of the cell ---------------------------------------------------------
    from shapely.geometry import Point
    zl = p.z_bv + 13.5                                      # lens plane from the centre of rotation of the eye
    near = {}
    for name, (down_, dist) in {"phone 35 cm, 20 deg down": (20, 350), "laptop 60 cm, 10 deg down": (10, 600), "book 30 cm, 30 deg down": (30, 300)}.items():
        y = -zl * math.tan(math.radians(down_))
        x = p.E - zl * (p.E / dist)
        pt = Point(x, y)
        clear = O.ring(p)[2]                                 # what the eye sees through: the opening of the ring
        near[name] = {"point": [round(x, 1), round(y, 1)], "to_edge_of_clear_opening": round(float(clear.exterior.distance(pt)) * (1 if clear.contains(pt) else -1), 1),
                      "to_active_zone_edge": round(p.lc_d / 2 - math.hypot(x - p.E - p.lc_off[0], y - p.lc_off[1]), 1)}
    R["near_points"] = near
    cb = O.ring(p)[2].bounds
    R["clear_opening"] = [round(cb[2] - cb[0], 1), round(cb[3] - cb[1], 1)]
    # 5. fit on the head: nothing but the pads may touch ----------------------------------------------------------------------------
    Lm = Tm(lean_loc(p))
    fit = {}
    for k, size in ((0.0, 0.0), (3.0, p.nose_L)):
        h = man(head.surface(k))
        row = {}
        big = {"nose_%s_%s" % (n, sd): man(tess(f(q))) for n, q in (("piece", M.nose_piece(p, size)), ("pad", M.nose_pad(p, size))) for sd, f in (("L", lambda s: s), ("R", mir))} if size else {}
        for nme in names:
            if not nme.startswith(("front", "rear_plate", "nose", "camera")):
                continue
            q = big.get(nme, mm[nme]).transform(Lm)
            v = (q ^ h).volume()
            row[nme] = {"overlap": round(float(v), 2), "gap": 0.0 if v > OK_VOL else round(float(q.min_gap(h, 12.0)), 2)}
        fit["average head" if not k else "nose %g mm further forward, nose piece L" % k] = row
    R["fit"] = fit
    # 6. camera: free view of the eye ----------------------------------------------------------------------------------------------
    C, dd, t, w = M.cam_frame(p)
    R["camera"] = {"entrance_pupil": [round(float(v), 2) for v in C], "angle_off_eye_axis_deg": round(math.degrees(math.acos(-dd[2])), 1), "distance_to_iris": None}
    from nearfar.geom import pts_of
    aim = np.array(pts_of(lean_loc(p).inverse, [(p.E + p.cam_aim[0], p.cam_aim[1], p.cam_aim[2])])[0])
    R["camera"]["distance_to_iris"] = round(float(np.linalg.norm(aim - C)), 1)
    blocked = []
    o = C + dd * (p.cam_ep_depth + p.filt + p.cam_rim + 0.3)
    for ang in (0, 15, 25):
        for az in range(0, 360, 45):
            a, z = math.radians(ang), math.radians(az)
            v = dd * math.cos(a) + (t * math.cos(z) + w * math.sin(z)) * math.sin(a)
            for nme in names:
                if nme.endswith("_R") or nme.startswith(("nose_pad", "camera_L", "flap")):
                    continue
                hit = ms[nme].ray.intersects_location([o], [v])[0]
                if len(hit) and np.linalg.norm(hit - o, axis=1).min() < 22:
                    blocked.append((ang, az, nme))
            if ang == 0:
                break
    R["camera"]["rays_blocked"] = blocked
    import re
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../sim/eye_render.h")).read()
    src = src[src.index("inline Geometry revB()"):]
    v3 = lambda k: [float(v) for v in re.search(k + r" = \{([^}]*)\}", src).group(1).split(",")]
    want = {"cam": list(p.cam_ep), "led_a": [*p.led[0], p.z_led], "led_b": [*p.led[1], p.z_led]}
    R["same_as_simulator"] = bool(all(np.allclose(v3("g\\." + k), v, atol=0.01) for k, v in want.items()) and abs(float(re.search(r"g\.roll_deg = ([\d.]+)", src).group(1)) - M.cam_roll(p)) < 0.2)
    # 7. sizes and masses -------------------------------------------------------------------------------------------------------------
    allv = np.vstack([m.vertices for k, m in ms.items()])
    fr = ms["front"].bounds
    R["size"] = {"front_w_h_d": [round(float(v), 2) for v in (fr[1] - fr[0])], "front_depth_without_lugs": p.depth, "overall": [round(float(v), 1) for v in np.ptp(allv, axis=0)]}
    mass = {}
    for k, m in ms.items():
        g = d[k][1]
        if g in RHO:
            mass[k] = round(abs(m.volume) / 1000 * RHO[g], 2)
    R["mass_g"] = mass
    R["mass_printed_and_optics_g"] = round(sum(mass.values()), 1)
    json.dump(R, open(os.path.join(OUT, "check%s.json" % tag), "w"), indent=1)
    for k in ("bodies", "overlaps_mm3", "lens", "near_points", "clear_opening", "fit", "camera", "same_as_simulator", "size", "mass_printed_and_optics_g"):
        print(k + ":", json.dumps(R[k]))
    print("open meshes:", [k for k, v in R["closed"].items() if not v])


if __name__ == "__main__":
    main()
    print("---- the same with base curve 4")
    main(B(**B4), "_base4")


def fold():
    """Turn the left temple about its pin and look for collisions with the front, the rear plate and the wings."""
    p = B()
    d = parts(p)
    fixed = {k: man(tess(d[k][0])) for k in ("front", "rear_plate", "nose_piece_L", "nose_piece_R", "nose_pad_L", "nose_pad_R", "camera_pod_L", "camera_pod_R")}
    moving = {k: man(tess(d[k][0])) for k in ("temple_shell_L", "temple_lid_L", "ear_tip_L")}
    out = {}
    for deg in range(0, 95, 5):
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        Tm_ = np.array([[c, 0, s, p.x_h - c * p.x_h - s * p.z_h], [0, 1, 0, 0], [-s, 0, c, p.z_h + s * p.x_h - c * p.z_h]])
        hit = {}
        for km, m in moving.items():
            q = m.transform(Tm_)
            for kf, f in fixed.items():
                v = (q ^ f).volume()
                if v > OK_VOL:
                    hit[km + " / " + kf] = round(float(v), 2)
        out[deg] = hit
    free = [k for k, v in out.items() if not v]
    print("fold: free up to", max(free) if free else None, "degrees;", {k: v for k, v in out.items() if v})
    return out
