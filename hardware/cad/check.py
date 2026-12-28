"""Interference, clearance, fields of view, wall thickness, overhangs, mass and balance. Writes reports/check.json and .md.
Everything is measured on meshes made from the solids (0.01 mm chord error) with the manifold library."""
import itertools
import json
import math
import os
import sys

import cadquery as cq
import manifold3d as mf
import numpy as np
import trimesh
from shapely import affinity

from params import DEFAULT, P
from nearfar import bought, camera, front, head, optics, parts
from nearfar.geom import box, lean_loc, mir, place, prism, temple_loc, union

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
TRAVEL = (-0.3, 0.0, 0.8, 1.65, 2.5, 3.3)
OK_VOL = 0.02            # mm^3: below this an overlap is the chord error of two touching round faces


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


def T(loc):
    w = loc.wrapped.Transformation()
    return np.array([[w.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])


class Body:
    """name, mesh in the frame of the front, group: 0 fixed, 1 moves with the carriage, 2 spring."""

    def __init__(self, name, mesh, group=0, mass=None, mat=None, kind="printed"):
        self.name, self.mesh, self.group, self.mass, self.mat, self.kind = name, mesh, group, mass, mat, kind
        self.man = man(mesh)
        if self.man.status() != mf.Error.NoError:
            raise ValueError(name + " is not a manifold: " + str(self.man.status()))


_cache = {}


def _bodies(p, both):
    """Meshes at travel 0 without camera trim, once per parameter set."""
    k = (id(p), both)
    if k not in _cache:
        TL = temple_loc(p)
        out = []

        def add(name, m, space, sides, group, mass, mat, kind):
            for sd in {"C": "C", "L": "L", "R": "R", "LR": "LR"}[sides]:
                if sd == "R" and not both and sides != "R":
                    continue
                mm = m.copy()
                if sd == "R":
                    mm.vertices[:, 0] *= -1
                    mm.invert()
                out.append(Body(name + ("" if sd == "C" else "_" + sd), mm, group, mass, mat, kind))
                if sides == "R" and space == "F" and not both:                       # the two halves of FRONT carry different parts: try both on the left
                    out.append(Body(name + "_on_the_left", m.copy(), group, mass, mat, kind))

        for q in parts.printed(p):
            if q.group == "frame":
                s = q.make()
                add(q.name, tess(place(s, TL) if q.space == "T" else s), q.space, q.sides, 1 if q.name in ("carriage", "slider_adapter") else 0, None, q.mat, "printed")
        fine = optics.mesh(p, 0.4)
        for n, (s, sp, mass, mat, sides, g) in parts.bought_parts(p).items():
            if n.startswith("plate_"):
                m = fine.copy()
                m.apply_transform(np.vstack([T(optics.rear_loc(p) if n == "plate_rear" else optics.front_loc(p)), [0, 0, 0, 1]]))
            else:
                m = tess(place(s, TL) if sp == "T" else s)
            add(n, m, sp, sides, g, mass, mat, "bought")
        _cache[k] = out
    return _cache[k]


def flap_room(p):
    """Room asked for by the board review: 100 nF 0201 parts (0.35 mm, 0.40 with solder) anywhere on the connector side of the
    camera flap beside the receptacle."""
    from shapely.geometry import box as sbox
    zf = -p.cam_stack
    g = camera.flap_outline(p).intersection(sbox(-50, camera._fold_w(p) + 1.0, 50, 50)).buffer(-0.25, join_style=2)
    g = g.difference(camera._uw(p, sbox(p.cam_conn - 1.75, -3.85, p.cam_conn + 1.75, 3.85)).buffer(0.2, join_style=2))
    q = [v for v in getattr(g, "geoms", [g]) if v.area > 0.1]
    return cq.Workplane(obj=cq.Compound.makeCompound([place(prism(v, zf + 0.07, zf + 0.07 + 0.40), camera.uw_loc(p)).val() for v in q])), sum(v.area for v in q)


def tof_room(p):
    """Room for small parts that may move around the depth sensor: 1.0 mm high on the flex, tilted where it lies on the seat."""
    from shapely.geometry import box as sbox
    g = front.flex_region(p, -0.3).intersection(sbox(0, 8.2, 9.2, 16.4)).difference(sbox(-3.5, p.tof[1] - 1.9, 3.5, p.tof[1] + 1.9))
    seat = sbox(-4.6, p.tof[1] - 3.1, 4.6, p.tof[1] + 3.1)
    a, b = g.intersection(seat), g.difference(seat)
    return prism(b, p.z_skin + 0.13, p.z_skin + 1.13).union(place(prism(affinity.translate(a, 0, -p.tof[1]), 0.44, 1.44), front.tof_loc(p))), g.area


def assembly(p, travel=0.0, trim=0.0, both=False, mate=None):
    """All bodies of the glasses in the frame of the front. Left side (and the right temple) unless both."""
    out = []
    pt = P(**{**p.kw, "cam_trim": trim}) if trim else None
    if mate:
        pt = P(**{**p.kw, "cam_mate": mate})
    swap = {}
    if trim:
        swap = {"camera_mount": camera.mount(pt), "camera": camera.module(pt), "ir_filter": camera.filt(pt), "flex_camera_flap": camera.flap(pt)}
    if mate:                                                                          # body and mount stay, module and flap come closer
        swap = {"camera": camera.module(pt), "flex_camera_flap": camera.flap(pt)}
    if swap:
        for n, q in (("flex_camera_stiffener", bought.flex_parts(pt, 1)[2]), ("flex_flap_parts_left", bought.flex_parts(pt, 1)[3]), ("flex_flap_parts_right_on_the_left", bought.flex_parts(pt, -1)[3])):
            if q:
                swap[n] = q
    for b in _bodies(p, both):
        n = b.name[:-2] if b.name.endswith(("_L", "_R")) else b.name
        sx = -1 if b.name.endswith("_R") else 1
        if b.group == 1 and travel:
            m = b.mesh.copy()
            m.apply_translation([-sx * travel, 0, 0])
            b = Body(b.name, m, 1, b.mass, b.mat, b.kind)
        elif b.group == 2 and travel:
            m = tess(bought.spring(p, travel))
            if sx < 0:
                m.vertices[:, 0] *= -1
                m.invert()
            b = Body(b.name, m, 2, b.mass, b.mat, b.kind)
        elif n in swap:
            b = Body(b.name, tess(swap[n]), b.group, b.mass, b.mat, b.kind)
        out.append(b)
    return out


# Pairs that touch or bite on purpose, with the reason
WANTED = {
    ("nose_pad_S", "front_body"): "TPU pegs, 0.2 mm wider than the hole behind the skin (push-in)",
    ("screw", "*"): "screw threads cut their own hole",
    ("flex_bend", "flex_flat"): "one part", ("flex_bend", "flex_tail"): "one part", ("flex_camera_flap", "flex_flat"): "one part",
    ("camera", "flex_camera_flap"): "mated connector",
    ("slider", "slider_nut"): "one bought part", ("core", "flex_tail"): "mated connector", ("rod", "front_bezel"): "bezel ribs hold the rods",
    ("ear_tip", "temple"): "TPU stem in its pocket", ("cover_window", "front_bezel"): "bonded in its seat",
}


def wanted(a, b):
    for (x, y), why in WANTED.items():
        for u, v in ((a, b), (b, a)):
            if u.startswith(x) and (y == "*" or v.startswith(y)):
                return why
    return None


def clash(bodies, search=1.0, only=None):
    """All pairs whose boxes come closer than search: overlap volume and gap."""
    rows = []
    bx = {b.name: b.mesh.bounds for b in bodies}
    for a, b in itertools.combinations(bodies, 2):
        if only and not only(a, b):
            continue
        if all("_parts_" in q.name for q in (a, b)):                                      # both halves shown on one side
            continue
        lo = np.maximum(bx[a.name][0], bx[b.name][0]) - np.minimum(bx[a.name][1], bx[b.name][1])
        if np.max(lo) > search:
            continue
        v = (a.man ^ b.man).volume()
        gap = 0.0 if v > OK_VOL else a.man.min_gap(b.man, search)
        rows.append((a.name, b.name, v, gap))
    return rows


def where(a, b):
    """Boxes of the overlaps of two bodies, for debugging."""
    return [[round(float(v), 2) for v in q.bounding_box()] + [round(q.volume(), 3)] for q in (a.man ^ b.man).decompose()]


def nearest(a, b, n=3000):
    """Where two bodies come closest (sampled), for debugging."""
    pa = trimesh.sample.sample_surface(a.mesh, n, seed=1)[0]
    lo, hi = b.mesh.bounds
    pa = pa[np.all((pa > lo - 1.5) & (pa < hi + 1.5), axis=1)]
    pa = pa[:1500]
    q, d, _ = trimesh.proximity.closest_point(b.mesh, pa)
    i = int(np.argmin(d))
    return np.round(pa[i], 2), np.round(q[i], 2), round(float(d[i]), 3)


def sweep(p, verbose=True):
    """Interference over the travel and over the camera trims."""
    res = {}
    base = None
    for tr in TRAVEL:
        A = assembly(p, tr)
        if base is None:
            base = A
            rows = clash(A)
        else:
            rows = clash(A, only=lambda a, b: a.group or b.group)
        res["travel %+.2f" % tr] = rows
        if verbose:
            print("travel", tr, len(rows), "pairs,", sum(r[2] > OK_VOL and not wanted(r[0], r[1]) for r in rows), "unwanted overlaps", flush=True)
    for tl in p.cam_trims:
        A = assembly(p, 0.0, tl)
        rows = clash(A, only=lambda a, b: any(k in a.name + b.name for k in ("camera", "ir_filter")))
        res["camera trim %+g deg" % tl] = rows
        if verbose:
            print("tilt", tl, len(rows), "pairs,", sum(r[2] > OK_VOL and not wanted(r[0], r[1]) for r in rows), "unwanted overlaps", flush=True)
    for h in p.cam_mates:
        if abs(h - p.cam_mate) > 1e-6:
            rows = clash(assembly(p, 0.0, mate=h), only=lambda a, b: any(k in a.name + b.name for k in ("camera", "ir_filter")))
            res["camera connector %.2f mm" % h] = rows
            if verbose:
                print("mated height", h, len(rows), "pairs,", sum(r[2] > OK_VOL and not wanted(r[0], r[1]) for r in rows), "unwanted overlaps", flush=True)
    return res


def rooms(p):
    """Free room for parts that a new routing of FRONT may bring or move. What stands in it, mm3."""
    out = {}
    for h in p.cam_mates:
        for t in (0.0,) + tuple(p.cam_trims):
            q = P(**{**p.kw, "cam_mate": h, "cam_trim": t})
            r, a = flap_room(q)
            m = man(tess(r, 0.02))
            S = assembly(p, 0.0, t) if t else assembly(p, 0.0, mate=h if h != p.cam_mate else None)
            out["camera flap, connector side, 0.40 mm high, %.1f mm2 beside the receptacle; mated %.2f, trim %+g deg" % (a, h, t)] = {b.name: round(v, 3) for b in S if not b.name.startswith("flex_") for v in [(m ^ b.man).volume()] if v > OK_VOL}
    r, a = tof_room(p)
    m = man(tess(r, 0.02))
    for tr in (p.tr_far, p.tr_near):
        out["around the depth sensor, 1.0 mm high, %.0f mm2 per side, travel %+.1f" % (a, tr)] = {b.name: round(v, 3) for b in assembly(p, tr) if not b.name.startswith(("flex_", "tof")) for v in [(m ^ b.man).volume()] if v > OK_VOL}
    return out


def views(p):
    """Fields that must stay clear."""
    out = {}
    A = [b for b in assembly(p, 0.0)]
    see = [b for b in A if b.name not in ("ir_filter_L", "camera_L", "tof", "led_a_L", "led_b_L")]
    vol = lambda s, S: {b.name: round(v, 3) for b in S for v in [(man(tess(s, 0.02)) ^ b.man).volume()] if v > OK_VOL}
    for t in (0.0,) + tuple(p.cam_trims):
        S = see if not t else [b for b in assembly(p, 0.0, t) if b.name not in ("ir_filter_L", "camera_L", "led_a_L", "led_b_L")]
        out["eye box 24 x 16 mm seen by the camera, trim %+g deg" % t] = vol(camera.view_cone(P(**{**p.kw, 'cam_trim': t})), S)
    out["full 87 x 87 degree field of the camera (information)"] = vol(camera.view_cone(p, (43.5, 43.5), 20.0), see)
    for tr in (p.tr_far, p.tr_near):
        S = [b for b in assembly(p, tr) if b.name != "tof"]
        for n, c in zip(("Rx", "Tx"), bought.tof_cones(p)):
            out["VL53L5CX %s exclusion zone, travel %+.1f" % (n, tr)] = vol(c, S)
        win = prism(p.aperture(-0.05, body=True), 11.0, p.z_seat).union(prism(p.aperture(-0.05), p.z_seat, p.z_ln))
        out["optical opening, travel %+.1f" % tr] = {k: v for k, v in vol(win, S).items() if not k.startswith(("plate_", "cover_"))}
    # sight lines from the centre of rotation of the eye through the printed border: nothing else may cut the cone
    w = p.aperture(-0.08)
    a = 0.02
    zc, z1 = -p.eye_rot, p.z_ln
    from nearfar.geom import spl_flare
    q = [(p.E + (x - p.E) * a, y * a) for x, y in w]
    pyr = spl_flare(q, w, zc + (z1 - zc) * a, z1)
    out["gaze cone from the eye's centre of rotation through the optical opening"] = {k: v for k, v in vol(pyr, A).items() if not k.startswith(("plate_", "cover_"))}
    # LEDs to the eye: straight lines from each LED to a grid on the cornea and the iris plane
    for i in (0, 1):
        x, y = p.leds[i]
        o = np.array([[x + dx, y + dy, p.z_skin - 0.86] for dx in (-0.4, 0, 0.4) for dy in (-0.3, 0, 0.3)])
        g = np.array([[p.E + u, v, -1.0] for u in np.linspace(-7, 7, 8) for v in np.linspace(-6, 6, 7) if u * u + v * v < 50])
        bad = 0
        for b in A:
            if b.name.startswith("led"):
                continue
            O = np.repeat(o, len(g), 0)
            D = np.tile(g, (len(o), 1)) - O
            hit = b.mesh.ray.intersects_location(O, D, multiple_hits=True)
            if len(hit[0]):
                t = np.linalg.norm(hit[0] - O[hit[1]], axis=1) / np.linalg.norm(D[hit[1]], axis=1)
                bad += int(((t > 1e-3) & (t < 1)).sum())
        a = np.degrees(np.arccos(np.clip((p.z_skin - 0.86 + 1) / np.linalg.norm(np.array([p.E - x, -y, p.z_skin + 0.14])), -1, 1)))
        out["LED %s to the cornea (%d rays), %.0f degrees off its axis" % ("AB"[i], len(o) * len(g), a)] = {"blocked rays": bad} if bad else {}
    return out


def coverage(p):
    """Margin between the optical opening and the edge of the plates over the travel."""
    from shapely.geometry import Polygon
    w = Polygon(p.aperture(0, 720, 0))
    r = {}
    for tr in TRAVEL:
        q = Polygon(p.se(0, 720, -tr))
        r["%+.2f" % tr] = round(w.exterior.distance(q.exterior) * (1 if q.contains(w) else -1), 2)
    return r


def walls(m, n=6000, seed=1):
    """Wall thickness: rays from the surface straight inwards. Returns percentiles and the share of area under 0.8 mm."""
    np.random.seed(seed)
    pts, fi = trimesh.sample.sample_surface(m, n, seed=seed)
    nr = -m.face_normals[fi]
    o = pts + nr * 1e-4
    loc, ri, ti = m.ray.intersects_location(o, nr, multiple_hits=False)
    d = np.full(len(pts), np.nan)
    d[ri] = np.linalg.norm(loc - o[ri], axis=1)
    # only opposite faces count as a wall; wedges at chamfers are not walls
    par = np.zeros(len(pts), bool)
    par[ri] = np.einsum("ij,ij->i", m.face_normals[ti], nr[ri]) > 0.94
    w = d[par & (d > 0.02)]
    return {"p01": round(float(np.percentile(w, 1)), 2), "min": round(float(w.min()), 2), "share_below_0.8": round(float((w < 0.79).mean()), 3), "share_below_0.55": round(float((w < 0.55).mean()), 4)}


def overhangs(m, limit=45.0):
    """Area that faces down more steeply than the limit and does not lie on the bed, print orientation (z up)."""
    n = m.face_normals
    c = m.triangles_center
    z0 = m.bounds[0][2]
    k = (n[:, 2] < -math.cos(math.radians(90 - limit)) - 1e-3) & (c[:, 2] > z0 + 0.05)
    flat = k & (n[:, 2] < -0.98)
    # widest flat patch: twice the largest circle that fits inside
    worst = 0.0
    if flat.any():
        import shapely
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        for z in np.unique(np.round(c[flat][:, 2], 2)):
            t = flat & (np.abs(c[:, 2] - z) < 0.006)
            g = unary_union([Polygon(m.vertices[f][:, :2]).buffer(0.004) for f in m.faces[t]])
            for q in getattr(g, "geoms", [g]):
                if q.area > 0.05:
                    worst = max(worst, 2 * shapely.maximum_inscribed_circle(q, tolerance=0.02).length)
    return {"area": round(float(m.area_faces[k].sum()), 1), "flat_area": round(float(m.area_faces[flat].sum()), 1), "widest_flat_span": round(worst, 2)}


def reach(m, layer=0.16, px=0.1):
    """How far the print has to carry itself: for every layer the longest way, inside the layer, from a point with nothing below it to
    the next supported point. A ledge gives its width, a tongue its length, a bridge half its span. Print position, z up."""
    import cv2
    q = man(m)
    lo, hi = m.bounds
    W, H = (int(math.ceil((hi[i] - lo[i]) / px)) + 12 for i in (0, 1))
    k3, kx = np.ones((3, 3), np.uint8), cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    prev, best, air = None, (0.0, 0.0, 0.0), 0.0
    for i in range(int((hi[2] - lo[2]) / layer)):
        z = lo[2] + (i + 0.5) * layer
        a = np.zeros((H, W), np.uint8)
        c = [np.round((np.asarray(v)[:, :2] - lo[:2]) / px * 16 + 6 * 16).astype(np.int32) for v in q.slice(float(z)).to_polygons()]
        if c:
            cv2.fillPoly(a, c, 1, lineType=cv2.LINE_8, shift=4)
        if prev is not None:
            free = a & (1 - cv2.dilate(prev, k3))
            n, lab, st, _ = cv2.connectedComponentsWithStats(free, connectivity=8)
            for j in range(1, n):
                if st[j, 4] * px * px < 0.15:
                    continue
                x, y, w, h = st[j, :4]
                r = max(w, h) + 4
                s = np.s_[max(0, y - 4):y + h + 4, max(0, x - 4):x + w + 4]
                A, U = a[s], (lab[s] == j).astype(np.uint8)
                F, t = A & (1 - U) & cv2.dilate(prev, k3)[s], 0
                while True:
                    G = cv2.dilate(F, kx if t % 2 else k3) & A
                    if (G == F).all():
                        break
                    F, t = G, t + 1
                    if not (U & (1 - F)).any():
                        break
                if (U & (1 - F)).any():
                    air = max(air, float((U & (1 - F)).sum() * px * px))
                elif (t + 1) * px > best[0]:
                    best = ((t + 1) * px, z - lo[2], st[j, 4] * px * px)
        prev = a
    return {"mm": round(best[0], 1), "at_height": round(float(best[1]), 1), "area": round(float(best[2]), 1), "starts_in_air_mm2": round(air, 2)}


def held(p):
    """Way that each guide rod can move along x before something stops it, everything assembled, carriage at far."""
    D = {b.name: b for b in assembly(p, 0.0)}
    stop = [b for n, b in D.items() if b.group == 0 and not n.startswith("rod_")]
    out = {}
    for n in ("rod_upper_L", "rod_lower_L"):
        for nm, s in (("to the temple", 1), ("to the nose", -1)):
            way = None
            for t in np.arange(0.05, 3.01, 0.05):
                q = D[n].man.translate((s * float(t), 0, 0))
                hit = [b.name for b in stop if (q ^ b.man).volume() > D[n].mesh.volume * 1e-4 + 0.004 and not wanted(n, b.name)] or [b.name for b in stop if b.name == "front_bezel" and (q ^ b.man).volume() > 0.03]
                if hit:
                    way = (round(float(t), 2), hit[0])
                    break
            out["%s, %s" % (n[:-2], nm)] = {"free_mm": way[0] if way else None, "stopped_by": way[1] if way else None}
    return out


def shrink(p, k=0.995):
    """Do the bought optics still go in when the printed parts come out smaller by 0.5 %? Each seat is scaled about its own middle."""
    D = {b.name: b for b in assembly(p, 0.0)}
    out = {}
    lx, ly = p.E + (p.ln_x0 + p.ln_x1) / 2, (p.ln_y0 + p.ln_y1) / 2
    for a, b, x, y in (("carriage_L", "plate_front_L", p.E, 0.0), ("front_body", "plate_rear_L", p.E, 0.0), ("front_bezel", "cover_window_L", lx, ly)):
        for s in (1.0, 0.997, k):
            q = D[a].man.translate((-x, -y, 0)).scale((s, s, 1)).translate((x, y, 0))
            out["%s in %s, printed part at %.1f %%" % (b[:-2], a.replace("_L", ""), 100 * s)] = {"overlap_mm3": round((q ^ D[b].man).volume(), 3)}
    return out


def threads(p):
    """Length of thread of every screw in plastic, point included: volume of the overlap over the ring between pilot and thread."""
    ring = math.pi * ((p.s_d / 2) ** 2 - (p.s_pilot / 2) ** 2)
    A = assembly(p, 0.0)
    S = [b for b in A if b.name.startswith("screw_")]
    return {b.name: round(sum((b.man ^ q.man).volume() for q in A if q.kind == "printed") / ring, 2) for b in S}


def heads(p):
    """Keys for wider heads in the same body, with the same temples."""
    from nearfar import temples
    out = {}
    A = {b.name: b for b in assembly(p, 0.0)}
    for sp in (p.splay,) + tuple(p.splay_sizes):
        q = P(**{**p.kw, "splay": sp})
        L = temple_loc(q)
        k = man(tess(front.key(q)))
        sh, ld = (man(tess(place(s, L))) for s in (temples.shell(p, 1), temples.lid(p, 1)))
        v = {"key / " + n: (k ^ A[n].man).volume() for n in ("front_body", "front_bezel", "flex_flat_L", "plate_rear_L", "carriage_L")}
        v |= {"shell / key": (sh ^ k).volume(), "shell / front_body": (sh ^ A["front_body"].man).volume(), "lid / front_body": (ld ^ A["front_body"].man).volume()}
        f = T(L)[:, :3] @ np.array([0, 0, 1.0])
        way = max((k.translate(tuple(f * float(s))) ^ A["front_body"].man).volume() for s in np.arange(0, 24.1, 1.0))
        x = (lean_loc(p) * L * cq.Location(cq.Vector(-p.t_w / 2, 0, -p.t_len))).toTuple()[0][0]
        out["%g" % sp] = {"inner_width": round(2 * x, 1), "overlaps": {a: round(b, 3) for a, b in v.items() if b > OK_VOL}, "worst_on_the_way_in_mm3": round(way, 2)}
    return out


def plates3mf():
    """What a slicer places from each 3MF, against the wanted list."""
    import build
    out = {}
    for n, want in build.PLATES.items():
        f = os.path.join(os.path.dirname(OUT), "3mf", n + ".3mf")
        got = build.plate_items(f) if os.path.exists(f) else []
        out[n] = {"wanted": len(want), "placed": len(got)}
    return out


def masses(p):
    """Mass, centre of gravity (head frame) and the split between nose and ears."""
    A = assembly(p, 0.0, both=True)
    L = np.vstack([T(lean_loc(p)), [0, 0, 0, 1]])
    rows, M, S = [], 0.0, np.zeros(3)
    plate = optics.mesh(p).volume * p.rho["PMMA"] / 1000
    for b in A:
        v = abs(b.mesh.volume) / 1000
        c = b.mesh.center_mass
        m = b.mass if b.mass is not None else plate if b.name.startswith("plate_") else v * p.rho.get(b.mat, 1.1)
        if b.kind == "printed" and b.mat == "TPU":
            m *= 0.75                                                     # 60 % infill inside solid walls
        c = L[:3, :3] @ c + L[:3, 3]
        rows.append((b.name, b.kind, b.mat, m, c))
        M += m
        S += m * c
    extra = [("wires, solder, adhesive, foam", 1.5, np.array([0, 8.0, 0.0]))]
    for n, m, c in extra:
        rows.append((n, "allowance", "", m, c))
        M += m
        S += m * c
    cg = S / M
    from nearfar import wear
    zn = float(wear.contact(p, 0)[0][2])
    ze = (lean_loc(p) * temple_loc(p) * cq.Location(cq.Vector(0, p.t_h / 2 - p.tip_h, -p.t_len - 3))).toTuple()[0][2]
    nose = M * (cg[2] - ze) / (zn - ze)
    return rows, M, cg, nose, zn, ze


def pressure(nose):
    """The pads lean: only part of their normal points upwards. Force on each pad and its pressure for some friction values."""
    from nearfar import wear
    n = wear.contact(DEFAULT, 0)[1]
    up, area = float(n[1]), 4 * wear.PAD_A * wear.PAD_B - 8.0
    F = {mu: nose / 1000 * 9.81 / 2 / (up + mu * math.sqrt(1 - up * up)) for mu in (0.0, 0.3, 0.6)}
    return {"area_mm2": round(area, 1), "normal_up": round(up, 2), "force_N": {"%g" % k: round(v, 2) for k, v in F.items()}, "kPa": {"%g" % k: round(v / area * 1000, 1) for k, v in F.items()}}


def fits():
    """The model must survive another pupillary distance and another plate outline."""
    from params import NARROW, WIDE
    keep = bought.boards
    bought.boards = lambda: {**keep(), "FRONT": {}}                       # generic flex outline that moves with the eyes
    R = {}
    for nm, kw in (("wide", WIDE), ("narrow", NARROW)):
        p = P(**kw)
        bad = []
        for tr in (p.tr_far, p.tr_near):
            for a, b, v, g in clash(assembly(p, tr), only=None if tr < 0 else lambda a, b: a.group or b.group):
                if v > OK_VOL and not wanted(a, b):
                    bad.append((tr, a, b, round(v, 2)))
        R[nm] = {"parameters": kw, "width": round(2 * p.x_out, 1), "unwanted_overlaps": bad, "margin of the optical opening": coverage(p)}
        print(nm, R[nm], flush=True)
        _cache.clear()
    bought.boards = keep
    json.dump(R, open(os.path.join(OUT, "check_fits.json"), "w"), indent=1)


def paths(p):
    """Can the parts be put together? Moves each part back along its assembly path and looks for overlaps on the way."""
    D = {b.name: b for b in assembly(p, 0.0)}
    TL = T(temple_loc(p))
    fwd = TL[:, :3] @ np.array([0, 0, 1.0])
    out = {}

    def run(name, moving, fixed, pose, steps):
        worst = (0.0, None, None)
        for s in steps:
            M = pose(s)
            for m in moving:
                q = D[m].man.transform(M)
                for f in fixed:
                    v = (q ^ D[f].man).volume()
                    if v > worst[0]:
                        worst = (v, s, m + " / " + f)
        out[name] = {"worst_overlap_mm3": round(float(worst[0]), 3), "at": worst[1], "pair": worst[2]}

    slide = lambda d: lambda s: np.hstack([np.eye(3), (np.array(d) * s)[:, None]])

    def swing(s):                                                              # bezel turns about its upper hooks
        a = -math.radians(s)                                                   # the lower edge comes from the front
        c, k = math.cos(a), math.sin(a)
        o = np.array([0, p.y_top - p.wall, p.z_bz - 1.3])
        R = np.array([[1, 0, 0], [0, c, -k], [0, k, c]])
        return np.hstack([R, (o - R @ o + [0, 0, min(0.15, 0.05 * s)])[:, None]])          # the hooks have 0.15 mm of play

    run("temple key, from the front along the temple", ["temple_key_L"], ["front_body"], slide(fwd), np.arange(0, 24.1, 1.0))
    run("temple shell onto the key, from behind", ["temple_left_shell_L"], ["temple_key_L", "front_body"], slide(-fwd), np.arange(0, 16.1, 1.0))
    run("camera mount along its slope", ["camera_mount_L", "ir_filter_L"], ["front_body", "camera_L", "flex_camera_flap_L"], slide(p.cam_w), np.arange(0, 14.1, 1.0))
    run("slider tray, from the front", ["slider_tray_L"], ["front_body", "plate_rear_L"], slide((0, 0, 1)), np.arange(0, 7.1, 0.5))
    run("slider adapter onto the tab of the slider, on the bench, from below", ["slider_adapter_L"], ["slider_L", "slider_nut_L"], slide((0, -1, 0)), np.arange(0, 6.1, 0.25))
    run("slider with its adapter into the tray, from the front", ["slider_L", "slider_nut_L", "slider_adapter_L"], ["front_body", "slider_tray_L", "plate_rear_L", "flex_flat_L", "hall_L"], slide((0, 0, 1)), np.arange(0, 7.1, 0.25))
    run("carriage with plate, magnet and both rods, from the front, over the adapter", ["carriage_L", "plate_front_L", "rod_upper_L", "rod_lower_L", "magnet_L"], ["front_body", "plate_rear_L", "slider_tray_L", "slider_L", "slider_nut_L", "slider_adapter_L"], slide((0, 0, 1)), np.arange(0, 6.1, 0.25))
    run("bezel, swinging about the hooks under the brow (0 to 10 degrees)", ["front_bezel", "cover_window_L"], [n for n in D if n.startswith(("carriage", "plate_front", "slider", "tof", "temple_key", "rod_", "flex_flat"))], swing, np.arange(0, 10.1, 1.0))
    run("bezel against the body, 0 to 10 degrees", ["front_bezel"], ["front_body"], swing, np.arange(0, 10.1, 1.0))
    run("lid onto the shell, from the nose side", ["temple_left_lid_L"], ["temple_left_shell_L", "cell_L", "ear_tip_short_L"], slide(TL[:, :3] @ np.array([-1.0, 0, 0])), np.arange(0, 5.1, 0.25))
    return out


def sizes(p):
    """Overall sizes in the frame of the front and in the head frame."""
    A = assembly(p, 0.0, both=True)
    bb = lambda names, M=None: (lambda v: (v.min(0), v.max(0)))(np.vstack([(b.mesh.vertices if M is None else b.mesh.vertices @ M[:, :3].T + M[:, 3]) for b in A if b.name.startswith(names)]))
    f0, f1 = bb(("front_body", "front_bezel", "cover_window"))
    c0, c1 = bb(("camera_mount",))
    h0, h1 = bb(("front_", "cover_", "camera_mount", "temple_", "ear_tip", "nose_pad"), T(lean_loc(p)))
    return {"front width": f1[0] - f0[0], "front height": f1[1] - f0[1], "front depth": f1[2] - f0[2], "front face to rear of the camera mounts": f1[2] - c0[2], "overall depth with ear tips": h1[2] - h0[2], "overall width at the ears": h1[0] - h0[0], "overall height": h1[1] - h0[1], "temple height": p.t_h, "temple thickness": p.t_w, "window": [p.ln_x1 - p.ln_x0, p.ln_y1 - p.ln_y0, p.ln_t]}


def main(p=DEFAULT, tag="", quick=False):
    os.makedirs(OUT, exist_ok=True)
    R = {"params": {"pd": p.pd, "plate": [p.pl_a, p.pl_b, p.pl_n]}}
    sw = sweep(p)
    bad, near, touch = [], {}, []
    for st, rows in sw.items():
        for a, b, v, g in rows:
            w = wanted(a, b)
            if v > OK_VOL and not w:
                bad.append((st, a, b, round(v, 3)))
            if not w and v <= OK_VOL:
                k = (a, b)
                if k not in near or g < near[k][0]:
                    near[k] = (round(float(g), 3), st)
    R["interference"] = bad
    R["wanted"] = sorted({(a, b, round(v, 2), wanted(a, b)) for rows in sw.values() for a, b, v, g in rows if v > OK_VOL and wanted(a, b)})
    R["gaps"] = sorted([(g, a, b, st) for (a, b), (g, st) in near.items()])
    mv = {}
    fixed = {b.name: b.group for b in assembly(p)}
    R["moving_gaps"] = [r for r in R["gaps"] if fixed.get(r[1], 0) != fixed.get(r[2], 0)]
    R["views"] = views(p)
    R["rooms"] = rooms(p)
    print("rooms:", {k: v for k, v in R["rooms"].items() if v} or "all free", flush=True)
    R["window_margin"] = coverage(p)
    R["paths"] = paths(p)
    R["rods"], R["shrink"], R["threads"], R["heads"], R["plates3mf"] = held(p), shrink(p), threads(p), heads(p), plates3mf()
    for k in ("rods", "shrink", "threads", "heads", "plates3mf"):
        print(k + ":", R[k], flush=True)
    if not quick:
        hm = {k: man(head.surface(k)) for k in (0.0, 4.0)}
        L = T(lean_loc(p))
        fit = {}
        for k, h in hm.items():
            for b in assembly(p, 0.0):
                if b.kind != "printed":
                    continue
                q = b.man.transform(L)
                v = (q ^ h).volume()
                g = 0.0 if v > OK_VOL else q.min_gap(h, 12.0)
                fit.setdefault("nose +%g mm" % k if k else "average head", {})[b.name] = {"overlap": round(v, 2), "gap": round(float(g), 2)}
        R["fit"] = fit
        pr = {}
        for q in parts.printed(p):
            s = parts.on_bed(q.make(), q.bed)
            m = tess(s, 0.02)
            pr[q.name] = {"material": q.mat, "volume_cm3": round(m.volume / 1000, 3), "size": [round(float(v), 1) for v in np.ptp(m.bounds, axis=0)], "watertight": bool(m.is_watertight), "bodies": int(m.body_count), "walls": walls(m), "overhang": overhangs(m), "reach": reach(m, 0.08 if q.name.startswith(("carriage", "camera", "slider_ad")) else 0.16)}
        R["printed"] = pr
        rows, M, cg, nose, zn, ze = masses(p)
        R["size"] = {k: [round(float(a), 1) for a in v] if isinstance(v, list) else round(float(v), 2) for k, v in sizes(p).items()}
        R["mass"] = {"rows": [(a, k, mt, round(float(m), 3)) for a, k, mt, m, c in rows], "total": round(float(M), 2), "cg": [round(float(v), 2) for v in cg], "nose": round(float(nose), 1), "ears": round(float(M - nose), 1), "nose_z": zn, "ear_z": round(float(ze), 1), "pads": pressure(nose)}
    json.dump(R, open(os.path.join(OUT, "check%s.json" % tag), "w"), indent=1)
    print("unwanted overlaps:", bad)
    print("smallest gaps of moving parts:", R["moving_gaps"][:12])
    print("views blocked:", {k: v for k, v in R["views"].items() if v})
    print("window margin:", R["window_margin"])
    print("assembly paths:", {k: v for k, v in R["paths"].items() if v["worst_overlap_mm3"] > OK_VOL})
    if not quick:
        print("mass", R["mass"]["total"], "cg", R["mass"]["cg"], "nose", R["mass"]["nose"], "ears", R["mass"]["ears"])
    return R


if __name__ == "__main__":
    fits() if "--fits" in sys.argv else main(quick="quick" in sys.argv)
