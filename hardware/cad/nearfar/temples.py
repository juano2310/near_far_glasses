"""Temples in their own space: x = lateral (outside), y = up, z = forward, origin in the middle of the joint.
Modelled for the left side. side = 1: cell only. side = -1: the CORE variant, exported mirrored for the right side."""
import math

import cadquery as cq
import numpy as np
from shapely.geometry import Polygon, box as sbox

from .bought import boards, button, core_x, tz, usb_pads
from .geom import _clean, box, octo, off, one, rod, temple_loc, union


def zy(g, x0, x1):
    """Extrude a shape drawn in (z, y) along x."""
    ext = _clean(g.exterior) if hasattr(g, "exterior") else g
    w = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline([(y, z) for z, y in ext]).close()
    if hasattr(g, "interiors"):
        for h in g.interiors:
            w = w.polyline([(y, z) for z, y in _clean(h)]).close()
    return w.extrude(x1 - x0)


TAPER = 10.0                 # the lower edge rises over this length before the ear tip


def profile(p, front=4.0):
    """Side view (z, y): level top edge, lower edge rising towards the ear tip."""
    h, L = p.t_h / 2, p.t_len
    return Polygon([(front, h), (front, -h), (-(L - TAPER), -h), (-L, h - p.tip_h), (-L, h)])


def joint(p, w, block=None):
    """Cut the front end along the joint plane. The outer shell stops 0.5 mm short: a shadow line. Only the block touches."""
    f = box(0, 140, -60, 80, p.z_rear - p.gap, p.z_rear + 40)
    g = box(0, 140, -60, 80, p.z_rear, p.z_rear + 40)
    inv = temple_loc(p).inverse
    f, g = (cq.Workplane(obj=q.val().moved(inv)) for q in (f, g))
    r = w.cut(f)
    return r.union(block.cut(g)) if block is not None else r


def stem_y(p):
    """The stem of the ear tip: (y0, y1) inside the shell."""
    return p.stem


def key_bosses(p):
    from .front import key_screws
    return key_screws(p)


def snaps(p):
    """(z, width, depth of the nose below the lid). In front the flex tail lies 0.8 mm below the lid and as wide as the shell: the
    nose has to stay above it. Behind, it can go deeper."""
    return ((-6.0, 4.0, 0.56), (tz(p, p.cell_s0) + 1.9, 2.6, 0.96))


def reset_axis(p):
    """Pin hole for a reset with the temple closed: from the middle of the lower 45 degree edge to the gap between TP5 (CHIP_PU)
    and TP6 (GND) on the lateral face of CORE. A pin with its end cut at 45 degrees lies on both. Returns (mouth, target) in
    temple space."""
    q = {t[2]: t[:2] for t in boards().get("CORE", {}).get("test_pads", []) if t[3] == "lateral"}
    (x5, y5), (x6, y6) = q.get("CHIP_PU", (23.4, 9.45)), q.get("GND", (23.155, 8.51))
    x, y = (x5 + x6) / 2, ((y5 - 0.4) + (y6 + 0.3)) / 2                                      # pads of 0.8 and 0.6 mm
    z = tz(p, p.core_s0 + x)
    return (p.t_w / 2 - p.t_ch / 2, -p.t_h / 2 + p.t_ch / 2, z), (core_x(p)[1], 5.2 - y, z)


def shell(p, side=1):
    W, t = p.t_w / 2, p.t_wall
    block = None
    prof = profile(p)
    s = zy(prof, -W + p.t_lid, W).faces(">X").edges().chamfer(p.t_ch)
    cav = off(prof, -t).union(sbox(0, -p.t_h / 2 + t, 9, p.t_h / 2 - t))
    s = s.cut(zy(cav, -W, W - t))
    add, cut = [], []
    hi = p.t_h / 2 - t                                                                  # inner half height
    x_in = W - t                                                                        # inside of the outer wall
    # thick wall under the tongue of the temple key
    zb = -p.key_l - 0.7
    add.append(zy(Polygon([(4, hi + 0.1), (4, -hi - 0.1), (zb, -hi - 0.1), (zb, hi + 0.1)]), W - 2.4, x_in + 0.1))
    for y, z in key_bosses(p):
        cut.append(rod((W - 2.5, y, z - p.key_pull), (W - 0.55, y, z - p.key_pull), p.s_pilot))
    block = box(W - 2.4, W - 0.8, -hi, hi, -3, 4)
    # stops of the cell, with a gap for the wires
    z1 = tz(p, p.cell_s0)
    z2 = z1 - p.cell[2]
    for z in (z1 + 0.3, z2 - 1.1):
        for y0, y1 in ((2.6, hi + 0.1), (-hi - 0.1, -2.6)):
            add.append(box(-0.6, x_in + 0.1, y0, y1, z, z + 0.8))
    # post for the lid screw, also locks the ear tip
    y, z = p.lid_screw
    add.append(rod((-W + p.t_lid + 0.12, y, z), (x_in + 0.1, y, z), 3.8))
    cut.append(rod((-W, y, z), (W - 1.0, y, z), p.s_pilot))
    # way out for the ear tip
    y0, y1 = stem_y(p)
    cut.append(box(-W, x_in - 0.1, y0 - 0.1, y1 + 0.1, -p.t_len - 1, -p.t_len + t + 0.2))
    for z, w, dn in snaps(p):                                                            # the lip over the groove grows at 45 degrees: 0.28 mm at its edge, 0.56 mm at the nose
        xa = -W + p.t_lid - 0.02 + dn                                                    # tip of the nose
        for sg in (1, -1):
            q = [(sg * (hi - 0.1), xa - 0.18 - 0.08 - 0.1), (sg * (hi + 0.32), xa - 0.18 - 0.08 + 0.32), (sg * (hi + 0.32), xa + 0.25), (sg * (hi - 0.1), xa + 0.25)]
            cut.append(cq.Workplane("XY", origin=(0, 0, z - w / 2 - 0.2)).polyline([(x, y) for y, x in q]).close().extrude(w + 0.4))
    if side < 0:
        a, b = core_x(p)
        h, l, _ = p.core
        zf = tz(p, p.core_s0)
        lip = h / 2 + 0.12
        for za, zc, sg in ((zf - 3.6, zf - 0.4, -1), (zf - l + 0.6, zf - l + 4.0, -1), (zf - 20.0, zf - 16.6, 1), (zf - l + 0.6, zf - l + 4.0, 1)):
            r0, r1 = sorted((sg * (h / 2 - 0.45), sg * (hi + 0.1)))
            l0, l1 = sorted((sg * lip, sg * (hi + 0.1)))
            add += [box(b + 0.03, x_in + 0.1, r0, r1, za, zc), box(a - 0.1, x_in + 0.1, l0, l1, za, zc)]
        for z in (zf + 0.12, zf - l - 0.92):                                              # stops along the temple
            for sg in (1, -1):
                r0, r1 = sorted((sg * 3.4, sg * (hi + 0.1)))
                add.append(box(b - 0.2, x_in + 0.1, r0, r1, z, z + 0.8))
        # button: a tongue in the roof, cut free on three sides
        zs, ys = button(p)
        xc = b + 0.75
        wd, g, tip, root = 3.2, 0.45, zs + 2.4, zs - 9.5
        u = box(xc - wd / 2 - g, xc - wd / 2, hi - 0.5, hi + 2, root, tip + g).union(box(xc + wd / 2, xc + wd / 2 + g, hi - 0.5, hi + 2, root, tip + g)).union(box(xc - wd / 2 - g, xc + wd / 2 + g, hi - 0.5, hi + 2, tip, tip + g))
        cut.append(u)
        cut.append(box(xc - wd / 2 - g, xc + wd / 2 + g, hi - 0.5, hi + 0.25, root, tip + g))
        m, q = (cq.Vector(*v) for v in reset_axis(p))                                     # reset: a gusset in the corner guides the pin
        d = (q - m).normalized()
        c = 2.4                                                                           # 0.25 mm away from the room for parts on CORE
        add.append(cq.Workplane("XY", origin=(0, 0, m.z - 1.6)).polyline([(x_in + 0.1, -hi - 0.1), (x_in + 0.1, -hi + c), (x_in - c, -hi - 0.1)]).close().extrude(3.2))
        cut.append(cq.Workplane(obj=cq.Solid.makeCylinder(p.reset_d / 2, 4.0, m - d * 1.0, d)))
        g_in = m + d * (((x_in - c - 0.1) + (-hi - 0.1) * -1 - (m.x - m.y)) / (d.x - d.y))      # where the axis leaves the gusset, 45 degree lead-in there
        cut.append(cq.Workplane(obj=cq.Solid.makeCone(p.reset_d / 2, p.reset_d / 2 + 0.6, 0.6, g_in - d * 0.25, d)))
        nub = [(zs - 1.3, hi + 0.5), (zs + 1.3, hi + 0.5), (zs + 0.9, h / 2 + 0.75), (zs - 0.9, h / 2 + 0.75)]                  # 0.1 mm above the plunger (0.65 over the board edge)
        late = zy(Polygon(nub), xc - 0.9, xc + 0.9)
        for k in (0.35, 4.2, 8.0):                                                        # webs carry the tongue while it prints; cut them with a knife
            late = late.union(box(xc + wd / 2 - 0.1, xc + wd / 2 + g + 0.1, hi + 0.24, hi + 0.85, tip - k - 0.5, tip - k))
            late = late.union(box(xc - wd / 2 - g - 0.1, xc - wd / 2 + 0.1, hi + 0.24, hi + 0.85, tip - k - 0.5, tip - k))
    s = s.union(union(*add)).cut(union(*cut))
    if side < 0:
        s = s.union(late)
    return one(joint(p, s, block))


def usb_window(p):
    q = usb_pads(p)
    z0, z1 = min(v[0] for v in q), max(v[0] for v in q)
    y = q[0][1]
    return (z0 + z1) / 2, y, z1 - z0 + 3.7, 3.5


def dock_dir(p):
    """+1: face to face with CORE the USB-C opening of the DOCK points down, -1: it points up. Follows from the order of the
    contacts on both boards: with the opening down, the right-hand contact of the DOCK (seen from its parts side) is in front."""
    front_pad = sorted(usb_pads(p))[-1][2]
    q = sorted((x, n) for x, y, n in boards().get("DOCK", {}).get("pogo", [[3.69, 0, "GND"], [11.31, 0, "VBUS"]]))
    return 1 if q[-1][1] == front_pad else -1


def lid(p, side=1):
    W = p.t_w / 2
    x0, x1 = -W, -W + p.t_lid - 0.02
    s = zy(profile(p), x0, x1).faces("<X").edges().chamfer(0.6)
    hi = p.t_h / 2 - p.t_wall
    add, cut = [], []
    for z, w, dn in snaps(p):                                                                # snap tabs
        for sg in (1, -1):
            q = [(sg * (hi - 0.1), x1 - 0.1), (sg * (hi - 0.1), x1 + dn - 0.28), (sg * (hi + 0.18), x1 + dn), (sg * (hi - 0.02), x1 + dn + 0.10), (sg * (hi - 0.8), x1 + dn + 0.10), (sg * (hi - 0.8), x1 - 0.1)]
            add.append(cq.Workplane("XY", origin=(0, 0, z - w / 2)).polyline([(x, y) for y, x in q]).close().extrude(w))
    y, z = p.lid_screw
    if side < 0:
        a, b = core_x(p)
        h, l, _ = p.core
        zf = tz(p, p.core_s0)
        # rests for the board and a pad behind J1
        for za, zc, sg in ((zf - l + 0.6, zf - l + 3.2, 1), (zf - 19.6, zf - 17.0, -1)):
            r0, r1 = sorted((sg * (h / 2 - 0.45), sg * (h / 2 + 0.05)))
            add.append(box(x1 - 0.1, a - 0.05, r0, r1, za, zc))
        jz = zf - 6.9
        add.append(box(x1 - 0.1, p.tail_x - 0.36 - 0.05, -3.5, 3.5, jz - 5, jz + 5))
        cz, cy, w, hh = usb_window(p)
        fr = Polygon(octo(cz, cy, w + 1.4, hh + 1.2, 1.2))
        add.append(zy(fr, x1 - 0.1, x1 + 0.35))                                          # stays under the stiffener of J1
        cut.append(zy(Polygon(octo(cz, cy, w, hh, 0.9)), x0 - 1, x1 + 2))
        if dock_dir(p) > 0:                        # USB-C down: the tallest part of the DOCK board (ESD array) lies behind the lid
            ey = cy - 5.6
            add.append(zy(Polygon(octo(cz, ey, 5.4, 6.2, 0.9)), x1 - 0.1, x1 + 0.6))
            cut.append(zy(Polygon(octo(cz, ey, 4.0, 4.8, 0.5)), x0 - 1, x0 + 0.95))
    s = s.union(union(*add))
    cut.append(rod((x0 - 1, y, z), (x1 + 1, y, z), p.s_free))
    cut.append(cq.Workplane(obj=cq.Solid.makeCone(1.65, 0.85, 0.8, cq.Vector(x0 - 0.001, y, z), cq.Vector(1, 0, 0))))
    if side < 0:
        cz, cy, w, hh = usb_window(p)
        big = [(z_, y_) for z_, y_ in octo(cz, cy, w + 0.9, hh + 0.9, 1.15)]
        lead = cq.Workplane(obj=cq.Solid.makeLoft([cq.Wire.makePolygon([cq.Vector(x0 - 0.05, y_, z_) for z_, y_ in big], close=True), cq.Wire.makePolygon([cq.Vector(x0 + 0.45, y_, z_) for z_, y_ in octo(cz, cy, w - 0.02, hh - 0.02, 0.9)], close=True)], True))
        cut.append(lead)
    s = s.cut(union(*cut))
    return one(joint(p, s))


def tip(p, bend=4.0, drop=31.0):
    """Ear tip: constant thickness, goes on with the taper of the shell, then bends down 45 degrees. bend = straight part."""
    y0, y1 = stem_y(p)
    L, top = p.t_len, p.t_h / 2
    m = (p.t_h - p.tip_h) / TAPER                                                                # slope of the lower edge
    k = math.sqrt(0.5)
    zb = -L - bend
    low0, low1 = top - p.tip_h, top - p.tip_h + m * bend
    w0, e = p.tip_h - m * bend, p.tip_e                                                           # width at the bend and at the end
    a = (zb - w0 * math.tan(math.radians(22.5)), top)
    q1 = (a[0] - drop * k, a[1] - drop * k)
    q0 = (q1[0] + e * k, q1[1] - e * k)
    body = Polygon([(-L - p.gap, top), a, q1, q0, (zb, low1), (-L - p.gap, low0 + m * p.gap)])
    s = zy(body, -p.tip_t / 2 + 0.05, p.tip_t / 2 + 0.05).edges("not(#X)").chamfer(0.8)
    z2 = tz(p, p.cell_s0) - p.cell[2] - 1.35
    st = zy(Polygon([(-L - 1.6, y0), (-L - 1.6, y1), (z2 - 0.6, y1), (z2, y1 - 0.6), (z2, y0 + 0.6), (z2 - 0.6, y0)]), -p.tip_t / 2 + 0.05, p.tip_t / 2 + 0.05)
    s = s.union(st)
    y, z = p.lid_screw
    return one(s.cut(rod((-9, y, z), (9, y, z), 4.1)))
