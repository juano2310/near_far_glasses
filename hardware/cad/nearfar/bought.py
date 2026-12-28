"""Bought parts and boards as placeholders: outside shapes that the clearance checks can trust, not detailed models."""
import json
import math
import os

import cadquery as cq
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

from .geom import box, cyl, place, prism, rod, temple_loc, union

BOARDS = os.path.join(os.path.dirname(__file__), "..", "..", "boards.json")


def boards():
    return json.load(open(BOARDS)) if os.path.exists(BOARDS) else {}


# FRONT flex -------------------------------------------------------------------------------------------------------------------

def flex_outline(p):
    """Left half of the flat part of the flex: up to the temple fold and up to the camera fold. Taken from boards.json as soon
    as FRONT.outline_left is there, else from SPEC section 2 with REQUESTS R10 and R11."""
    e = p.dE
    fc = p.fold_c + e                                                    # camera fold: x - y = fc
    clip = Polygon([(0, 40), (0, -40), (fc - 40, -40), (fc + 40, 40)]).intersection(sbox(0, -40, p.fold_x, 40))
    o = boards().get("FRONT", {}).get("outline_left")
    if o:
        g = affinity.translate(Polygon(o), e, 0) if e else Polygon(o)
        return g.intersection(clip).buffer(0)
    cx, cy = 53.03 + e, -9.41
    k = 4.6 / math.sqrt(2)
    neck = Polygon([(cx - k - 0.6, cy - k), (cx + k, cy + k + 0.6), (58.7 + e, cy + k + 3), (58.7 + e, 6.2), (63.95 + e, 11.45), (66 + e, 11.45), (66 + e, 23.6), (50.9 + e, 23.6), (50.9 + e, -8)])
    (ax, ay), (bx, by) = p.leds
    d = np.array([bx - ax, by - ay])
    d /= np.linalg.norm(d)
    n = np.array([d[1], -d[0]]) * 1.6
    a0, b1 = np.array([ax, ay]) - d * 3, np.array([bx, by]) + d * 2.0
    tong = Polygon([tuple(a0 + n), tuple(b1 + n), tuple(b1 - n), tuple(a0 - n)])
    root = Polygon([(4, 12), (9, 12), tuple(a0 - n), tuple(a0 + n), (4, 8)]).convex_hull
    return unary_union([sbox(0, 16.6, 58 + e, 23.6), sbox(0, 8, 9, 16.7), tong, root, neck]).intersection(clip).buffer(0)


def flex(p, side=1):
    """Flat part, 90 degree bend and temple tail. side 1 = left, -1 = right (tail with J1)."""
    z = p.z_skin
    e = p.dE
    g = flex_outline(p)
    f = prism(g.difference(sbox(-4.6, p.tof[1] - 3.1, 4.6, p.tof[1] + 3.1)), z + 0.01, z + p.flex_t)
    from .front import tof_loc                                                      # over the stiffener the flex lies tilted
    f = f.union(place(box(0, 4.6, -3.1, 3.1, 0.31, 0.42), tof_loc(p)))
    r = p.fold_r
    xc, zc = p.fold_x, z + 0.01 - r
    ring = cq.Workplane("XZ", origin=(0, p.y_t + 6.0, 0)).center(xc, zc).circle(r + p.flex_t).circle(r).extrude(12.0)
    bend = ring.intersect(box(xc, xc + 3, 0, 30, zc, zc + 3))
    L = boards().get("FRONT", {}).get("tails", {}).get("right_length" if side < 0 else "left_length", 30.6 if side < 0 else 44.0)
    tail = box(p.tail_x - p.flex_t / 2, p.tail_x + p.flex_t / 2, -6.0, 6.0, p.fold_s0 - L, p.z_skin - p.z_rear + 0.01 - r - 0.05)
    return f, bend, place(tail, temple_loc(p))


# parts on the flex ----------------------------------------------------------------------------------------------------------------

PARTS = os.path.join(os.path.dirname(__file__), "board_parts.json")           # made by ../board_parts.py from the KiCad boards
SHOWN = {"FRONT": ("J1", "J2", "J3", "U1", "U2", "U3", "D1", "D2", "D3", "D4"), "CORE": ("J1",)}            # modelled on their own below


def board_parts():
    return json.load(open(PARTS)) if os.path.exists(PARTS) else {"FRONT": [], "CORE": [], "stiffeners": {}}


def flex_parts(p, side=1):
    """Everything else that is soldered to one half of FRONT, and its stiffeners. (on the flat part, on the temple tail, stiffener
    of the camera flap, parts on the camera flap); all as a left half, side -1 = the right half mirrored."""
    D = board_parts()
    a = math.radians(13)
    flat, tail, flap, small = [], [], [], []
    z = p.z_skin + p.flex_t + 0.01
    if p.dE or not D["FRONT"]:                                                       # the real board exists for PD 63 only
        return None, None, None, None
    solder = [q for q in D["FRONT"] if q["ref"] not in SHOWN["FRONT"] and not q["fp"].startswith("FID_")]
    stiff = [{"poly": q["polygon"], "face": "B" if q["face"] == "rear" else "F", "h": 0.2 if n.startswith("camera") else 0.3, "stiff": n} for n, q in D["stiffeners"].items() if n not in ("depth sensor", "J1")]
    for q in solder + stiff:
        g = [(x * side, y) for x, y in q["poly"]]
        cx = sum(x for x, _ in g) / len(g)
        if cx < 0 or (abs(cx) < 1e-6 and side < 0):
            continue
        if q.get("stiff", "").startswith("camera"):
            flap.append(q | {"poly": g})
        elif cx - sum(y for _, y in g) / len(g) > p.fold_c + 0.5 and cx < 66:                  # on the camera flap, behind the fold
            small.append(q | {"poly": g})
        elif cx > 66:                                                                 # temple tail: s behind the fold, t across
            st = [((x - 66) * math.cos(a) - (y - 17.6) * math.sin(a), (x - 66) * math.sin(a) + (y - 17.6) * math.cos(a)) for x, y in g]
            x0 = p.tail_x + p.flex_t / 2 + 0.01 if q["face"] == "F" else p.tail_x - p.flex_t / 2 - 0.01 - q["h"]
            tail.append(cq.Workplane("XY", origin=(0, 0, 0)).add(prism([(tz(p, s), t) for s, t in st], 0, q["h"]).val().transformGeometry(cq.Matrix([[0, 0, 1, x0], [0, 1, 0, 0], [1, 0, 0, 0]]))))
        elif max(abs(x) for x, _ in g) < 4.6 and max(abs(y - p.tof[1]) for _, y in g) < 4.1:      # around the depth sensor the flex lies tilted
            from .front import tof_loc
            flat.append(place(prism([(x, y - p.tof[1]) for x, y in g], 0.43, 0.43 + q["h"]), tof_loc(p)))
        else:
            flat.append(prism(g, z, z + q["h"]) if q["face"] == "F" else prism(g, p.z_skin - q["h"], p.z_skin))
    if flap:
        from . import camera
        zf = -p.cam_stack
        small = [place(prism(camera.to_slope(p, Polygon(q["poly"])), *((zf + 0.07, zf + 0.07 + q["h"]) if q["face"] == "B" else (zf - 0.07 - q["h"], zf - 0.07))), camera.uw_loc(p)) for q in small]
        g = camera.to_slope(p, Polygon(flap[0]["poly"]))
        flap = [place(prism(g, zf - 0.07 - flap[0]["h"], zf - 0.07), camera.uw_loc(p))]
    return tuple(union(*v) if v else None for v in (flat, tail, flap, small))


def core_parts(p):
    """The parts of CORE in temple space, from the board."""
    a, b = core_x(p)
    out = []
    for q in board_parts()["CORE"]:
        if q["ref"] in SHOWN["CORE"]:
            continue
        zy = [(tz(p, p.core_s0 + x), 5.2 - y) for x, y in q["poly"]]
        z0, z1, y0, y1 = min(v[0] for v in zy), max(v[0] for v in zy), min(v[1] for v in zy), max(v[1] for v in zy)
        x0 = a - q["h"] if q["face"] == "F" else b
        if q["fp"].startswith(("TP_", "USB_PADS")):                                      # bare copper, nothing stands on it in use
            continue
        out.append(box(x0, x0 + q["h"], y0, y1, z0, z1))
    return out


def tof(p):
    from .front import tof_loc
    w, h, t = p.tof_size
    return place(box(-w / 2, w / 2, -h / 2, h / 2, 0.44, 0.44 + t), tof_loc(p)), place(box(-4, 4, -2.5, 2.5, 0.02, 0.3), tof_loc(p))


def tof_cones(p, z=26.0):
    """Exclusion zones of ST DS13754 figure 24: 55.5 x 61 degrees, apex 0.45 (Rx) and 0.63 (Tx) below the cap."""
    from .front import tof_loc
    top = 0.44 + p.tof_size[2]
    out = []
    for x, a in ((-2.0, 0.45), (2.0, 0.63)):
        L = z - p.z_skin
        hx, hy = L * math.tan(math.radians(55.5 / 2)), L * math.tan(math.radians(61 / 2))
        w0 = cq.Wire.makePolygon([cq.Vector(x + sx * 0.01, sy * 0.01, top - a) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))], close=True)
        w1 = cq.Wire.makePolygon([cq.Vector(x + sx * hx, sy * hy, top - a + L) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))], close=True)
        s = cq.Workplane(obj=cq.Solid.makeLoft([w0, w1], True)).cut(box(-99, 99, -99, 99, -9, top + 0.02))
        out.append(place(s, tof_loc(p)))
    return out


def led(p, i):
    x, y = p.leds[i]
    return box(x - 1.0, x + 1.0, y - 0.625, y + 0.625, p.z_skin + 0.01 - 0.85, p.z_skin + 0.01)


def hall(p):
    return box(p.hall_x - 0.7, p.hall_x + 0.7, p.hall[1] - 0.55, p.hall[1] + 0.55, p.z_skin + 0.14, p.z_skin + 0.6)


# slider ------------------------------------------------------------------------------------------------------------------------------

def slider(p, travel=0.0):
    """(fixed part, nut with trimmed tab)."""
    x1 = p.E + p.sl_x1_e
    y, z = p.sl_y, p.sl_z
    x0, xm = x1 - p.sl_len, x1 - p.sl_motor
    m = rod((xm, y, z), (x1, y, z), p.sl_d)
    fr = union(box(x0, x0 + 0.5, y - 2.3, y + 2.3, z - 2.3, z + 2.3), box(xm - 0.5, xm, y - 2.3, y + 2.3, z - 2.3, z + 2.3), box(x0, xm, y + 1.9, y + 2.3, z - 2.3, z + 2.3))
    sc = rod((x0, y, z), (xm, y, z), 1.6)
    xn = p.E + p.sl_nut_e - travel
    nut = box(xn - 2, xn + 2, y - 2.1, y + 1.7, z - 1.9, z + 1.9)
    tab = box(xn - p.sl_tab_w / 2, xn + p.sl_tab_w / 2, y - 4.4, y - 2.0, p.sl_tab_z - p.sl_tab_t / 2, p.sl_tab_z + p.sl_tab_t / 2)
    return union(m, fr, sc), union(nut, tab).cut(rod((x0, y, z), (xm, y, z), 1.7))


def rods(p):
    y, z = p.rod_y, p.rod_z
    return rod((p.E + p.rod_top[0], y, z), (p.E + p.rod_top[1], y, z), p.rod_d), rod((p.E + p.rod_bot[0], -y, z), (p.E + p.rod_bot[1], -y, z), p.rod_d)


def spring(p, travel=0.0):
    x0 = p.E + p.rod_top[0] + 1.6
    x1 = p.E + p.bush_n - p.bush_w / 2 - travel - 0.02
    return rod((x0, p.rod_y, p.rod_z), (x1, p.rod_y, p.rod_z), p.spring[1]).cut(rod((x0 - 1, p.rod_y, p.rod_z), (x1 + 1, p.rod_y, p.rod_z), p.spring[1] - 2 * p.spring[0]))


def magnet(p, travel=0.0):
    x = p.E + p.mag_x - travel
    return cyl(x, p.mag_y, p.mag_z, p.mag_z + p.mag_h, p.mag_d)


# temple contents, temple space -------------------------------------------------------------------------------------------------------------

def tz(p, s):
    """z in temple space at the distance s behind the fold line of the flex tail."""
    return p.fold_s0 - s


def core_x(p):
    """Medial and lateral face of the CORE board."""
    m = p.tail_x + p.flex_t / 2 + p.core_stack
    return m, m + p.core[2]


def core(p):
    """CORE board with component envelopes and the J1 pair (left-hand model, lateral = +x)."""
    h, l, t = p.core
    a, b = core_x(p)
    z1 = tz(p, p.core_s0)
    j = boards().get("CORE", {}).get("J1", {"x": 6.9, "body": [12.6, 3.38]})
    jx, (jl, jw) = j["x"], j["body"]
    pcb = box(a, b, -h / 2, h / 2, z1 - l, z1)
    j1 = box(p.tail_x + 0.06, a, -jw / 2, jw / 2, z1 - jx - jl / 2, z1 - jx + jl / 2)
    stiff = box(p.tail_x - 0.36, p.tail_x - 0.06, -5.6, 5.6, tz(p, 30.3), tz(p, 17.4))
    lat = box(b, b + p.core_lat, -h / 2 + 0.5, h / 2 - 0.5, z1 - 24.4, z1 - 0.8)
    med = box(a - 1.3, a, -h / 2 + 0.5, h / 2 - 2.9, z1 - 24.4, z1 - 15.0)
    return union(pcb, j1, stiff, lat, med, *core_parts(p))                                # free room for parts, and the real ones


def usb_pads(p):
    """(z, y) of the four pads, with their nets."""
    q = boards().get("CORE", {}).get("USB", [[15.4, 1.5, "VBUS"], [17.94, 1.5, "USB_DM"], [20.48, 1.5, "USB_DP"], [23.02, 1.5, "GND"]])
    return [(tz(p, p.core_s0 + x), 5.2 - y, n) for x, y, n in q]


def button(p):
    """(z, y) of the switch."""
    b = boards().get("CORE", {}).get("BTN", {"x": 4.6, "y": 0.0})
    return tz(p, p.core_s0 + b["x"]), 5.2 - b["y"]


def cell(p):
    t, h, l = p.cell
    x0 = -p.t_w / 2 + p.t_lid + 0.3
    z = tz(p, p.cell_s0)
    return box(x0, x0 + t, -h / 2, h / 2, z - l, z)


def screw(x, y, z, L, axis=(0, 0, 1)):
    """M1.6 countersunk: head face at the point, pointing along axis."""
    a = cq.Vector(*axis)
    o = cq.Vector(x, y, z)
    return cq.Workplane(obj=cq.Solid.makeCone(1.5, 0.8, 0.8, o, a).fuse(cq.Solid.makeCylinder(0.8, L, o, a)))
