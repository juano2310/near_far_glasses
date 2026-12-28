"""Front body, bezel and temple key. Body and bezel are one piece over both eyes: the left half is modelled and mirrored."""
import math

import cadquery as cq
import numpy as np
from shapely.geometry import LineString, Polygon, box as sbox
from shapely.ops import unary_union

from . import camera
from .geom import box, cyl, flare, mark, mir, octo, off, one, place, poly, prism, rod, spl, spl_flare, temple_loc, union


def rod_seat(p, x0, x1, top, stop=0):
    """Seat for a guide rod, open to the front. The upper one is a groove and leans over the flex. The lower one is an L: the
    carriage passes 0.2 mm above the rod, so the bezel presses the rod into the corner with a 45 degree rib. stop = +1 / -1: a wall
    closes the seat at x1 / x0, so that the rod cannot wander along x."""
    y, z = p.rod_y, p.rod_z
    if top:
        q = [(y - 1.9, p.z_skin - 0.2), (y + 0.1, p.z_skin - 0.2), (y + 0.1, p.z_skin + 0.5), (y + 1.1, p.z_skin + 1.5), (y + 1.1, 19.0), (y - 1.1, 19.0), (y - 1.9, 18.2)]
    else:
        q = [(-y + 1.2, p.z_skin - 0.2), (-y + 1.2, p.z_ring0 - 0.75), (-y + 0.45, p.z_ring0 - 0.0), (-y + 0.45, 19.0), (p.y_bot + p.wall - 0.1, 19.0), (p.y_bot + p.wall - 0.1, p.z_skin - 0.2)]
        y = -y
    b = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(q).close().extrude(x1 - x0)
    r = p.rod_d / 2 + 0.02
    e, h = p.rod_end, p.rod_stop + p.rod_end
    if stop:
        xe = x1 if stop > 0 else x0
        w = cq.Workplane("YZ", origin=(xe if stop > 0 else xe - h, 0, 0)).polyline(q).close().extrude(h)
        if top:                                                                          # grows out of the seat at 45 degrees: the flex lies below
            k = z - r - 0.15
            w = w.intersect(cq.Workplane("XZ", origin=(0, 99, 0)).polyline([(xe, k - h), (xe + stop * h, k), (xe + stop * h, 20), (xe, 20)]).close().extrude(198))
        b = b.union(w)
    a0, a1 = (x0 - e if stop < 0 else x0 - 1), (x1 + e if stop > 0 else x1 + 1)
    g = box(a0, a1, y - r, y + r, z, 20).union(rod((a0, y, z), (a1, y, z), 2 * r))
    return b.cut(g)


def tof_loc(p, lift=0.0):
    """ToF space: z along the optical axis, origin on the seat under the stiffener."""
    return cq.Location(cq.Vector(p.tof[0], p.tof[1], p.z_skin + 0.02)) * cq.Location(cq.Vector(), cq.Vector(1, 0, 0), p.tof_tilt) * cq.Location(cq.Vector(0, 0, lift))


def flex_region(p, grow=0.0):
    """Area of the skin that the left half of the flex covers."""
    from .bought import flex_outline
    return flex_outline(p).buffer(grow, join_style=2)


# temple key ---------------------------------------------------------------------------------------------------------------------

TONGUE = 5.2          # half height of the key's tongue


def key_box(p, c=0.0):
    """Tongue of the temple key in temple space, grown by c."""
    x1 = p.t_w / 2 - 2.4 - 0.08
    return (x1 - p.key_t - c, x1 + c, -TONGUE - c, TONGUE + c, -p.key_l - c, 7.0)


def flange_area(p, c=0.0):
    """Flange of the temple key: fills the end piece."""
    inn = off(poly(p.outline_full()), -p.wall - p.fit + c)
    return inn.intersection(sbox(p.x_out - 4.75 - c, p.y_end, p.x_out, p.y_top))


def key_screws(p):
    return ((3.2, -4.4), (-3.2, -9.6))


def key(p):
    """Joins a temple to the front. Its angles set lean, droop and splay: print another key for another fit."""
    x0, x1, y0, y1, z0, _ = key_box(p)
    xm = p.x_out - 4.75                                                    # inner face, flat over flange and tongue: the print bed
    t = place(box(x0 - 2, x1, y0, y1, z0, 9), temple_loc(p)).intersect(box(xm, 90, -30, 40, -20, p.z_seat + 2))
    k = math.tan(math.radians(p.splay))
    for (y, z), sink in zip(key_screws(p), p.key_sink):
        xs = xm - p.x_t + z * k                                             # that face in temple space at the screw
        xh = xs + sink
        c = rod((xs - 2, y, z), (x1 + 1, y, z), p.key_free).union(rod((xs - 2, y, z), (xh - 0.1, y, z), 3.5)).union(cq.Workplane(obj=cq.Solid.makeCone(1.75, 0.8, 0.95, cq.Vector(xh - 0.1, y, z), cq.Vector(1, 0, 0))))
        t = t.cut(place(c, temple_loc(p)))
    if p.splay != type(p).splay:                                                 # a size for another head: the slot of the body stays the same
        q = type(p)(**{k: v for k, v in p.kw.items() if k != "splay"})
        t = t.cut(box(xm - 1, 90, -30, 40, 11, p.z_seat).cut(tail_slot(q, p.key_c - 0.02)))
    f = prism(flange_area(p), p.z_seat, p.z_bz - 0.05)
    a = math.tan(math.radians(p.t_lean))                                    # the key goes in along the temple: its upper rear edge must pass the top wall
    y = p.y_top - p.wall - 0.1
    f = f.cut(cq.Workplane("YZ", origin=(40, 0, 0)).polyline([(y, p.z_bz), (y - a * (p.z_bz - p.z_seat + 1), p.z_seat - 1), (y + 9, p.z_seat - 1), (y + 9, p.z_bz)]).close().extrude(60))
    return one(f.union(t))


# body ----------------------------------------------------------------------------------------------------------------------------------

def lugs(p):
    """Four posts that centre the rear plate."""
    o = p.se(p.post_gap, 720, p.E)
    out = []
    for ax, ay, w in ((-15.0, 11.3, 2.2), (15.0, 11.3, 2.2), (-15.0, -11.3, 1.8), (4.6, -14.8, 2.0)):
        q = o[np.argmin(np.hypot(o[:, 0] - p.E - ax, o[:, 1] - ay))]
        i = int(np.argmin(np.hypot(o[:, 0] - q[0], o[:, 1] - q[1])))
        t = o[(i + 3) % 720] - o[i - 3]
        t /= np.linalg.norm(t)
        n = np.array([t[1], -t[0]])
        c = [q - t * w / 2, q + t * w / 2, q + t * w / 2 + n * 1.0, q - t * w / 2 + n * 1.0]
        out.append(prism([tuple(v) for v in c], p.z_skin - 0.2, 15.2))
    return out


def hook_boxes(p):
    """(x0, x1) of the bezel hooks under the top wall, left side."""
    return [(p.E + x - w / 2, p.E + x + w / 2) for x, w in p.hooks]


def tail_slot(p, c=None):
    """Way out for the folded flex tail and the key tongue."""
    x0, x1, y0, y1, z0, z1 = key_box(p, p.key_c if c is None else c)
    fl = box(p.tail_x - 1.95, x0 + 0.3, -6.15, 6.15, -8, 9)                  # the flex folds here
    s = place(box(x0, x1, y0, y1, -8, 9).union(fl), temple_loc(p))
    return s.intersect(box(50, 90, -30, 40, 11, p.z_seat + 1))


def body(p):
    out = poly(p.outline_full())
    inn = off(out, -p.wall)
    b = prism(out, p.z_rear, p.z_bz).faces("<Z").edges().chamfer(p.ch_rear)
    # the temples butt here: outer faces run straight on, so no chamfer
    e = out.intersection(sbox(p.x_t - p.t_w / 2 - 0.05, p.y_end - 1, 99, p.y_top + 1))
    b = b.union(prism(e, p.z_rear, p.z_rear + p.ch_rear + 0.1)).union(mir(prism(e, p.z_rear, p.z_rear + p.ch_rear + 0.1)))
    b = b.cut(prism(inn, p.z_skin, p.z_bz + 1))
    b = b.cut(prism(out.difference(off(out, -p.gap)), p.z_bz - p.gap, p.z_bz + 1))                                               # shadow line under the bezel
    fx = flex_region(p, 0.25)
    ap = poly(p.aperture(-0.6, 64, body=True))                                                                                    # the smooth cut below trims it: no two almost equal faces
    seat = poly(p.aperture(1.2, 96, body=True)).difference(ap).difference(fx).buffer(-0.24, join_style=2).buffer(0.24, join_style=2)            # seat of the rear plate
    add = [prism(seat, p.z_skin - 0.2, p.z_seat)]
    add += lugs(p)
    a, c = p.rod_top
    add += [rod_seat(p, p.E + a, p.E + a + 1.6, True, -1), rod_seat(p, p.E + c - 1.6, p.E + c, True, +1)]
    a, c = p.rod_bot
    add += [rod_seat(p, p.E + a, p.E + a + 1.6, False), rod_seat(p, p.E + c - 1.6, p.E + c, False, +1)]                 # the nose end meets a boss of the bezel
    for x, y in p.screws:
        add.append(prism(octo(x, y, 5.0, 5.0, 1.45), p.z_skin - 0.2, p.z_seat).intersect(prism(inn, 12, 20)))
    add.append(camera.tongue_bed(p).intersect(prism(off(out, -0.5), 12, 20)))
    # floor of the end piece: carries the flange of the temple key
    add.append(prism(inn.intersection(sbox(p.x_out - 6.9, p.y_end, 99, p.y_top)).difference(fx), p.z_skin - 0.2, p.z_seat))
    b = b.union(union(*add)).union(mir(union(*add)))
    b = b.union(place(box(-4.4, 4.4, -2.9, 2.9, -1.6, 0), tof_loc(p)).intersect(box(-6, 6, 0, 20, p.z_skin - 0.2, 16)))
    b = b.cut(place(box(-4.25, 4.25, -2.75, 2.75, 0, 4), tof_loc(p)))                       # the stiffener sits in the seat, tilted
    r = prism(flex_region(p, 0.12).intersection(off(out, -0.75)).intersection(sbox(p.x_rim - 3, p.y_end - 7, p.x_out - 6, p.y_end + 3)), p.z_skin + 0.001, p.z_skin + 0.35)
    b = b.cut(r).cut(mir(r))                                                                 # the flex may touch the wall at the jog of the end piece
    # cuts, left half
    cut = []
    for x, y in p.leds:
        cut += [prism(octo(x, y, 2.7, 2.0, 0.3), 11, 15), flare(octo(x, y, 2.7, 2.0, 0.3), p.z_rear + 0.5, p.z_rear - 0.5, 1.0)]
    cut += [cyl(x, y, 11, 15, 2.4) for x, y in p.pegs]
    cut += [camera.opening(p), tail_slot(p)]
    yt = p.y_top - p.wall
    for x0, x1 in hook_boxes(p):                                                # pockets for the bezel hooks
        cut.append(box(x0 - 0.2, x1 + 0.2, yt - 0.1, yt + 0.55, p.z_bz - 2.3, p.z_bz - 1.05))
    cc = union(*cut)
    b = b.cut(cc).cut(mir(cc))
    n = 48                                                                       # lens opening, then its chamfer: the cone crosses the wall, no shared edges
    for w in (spl(p.aperture(0, n, body=True), p.z_rear - 1, p.z_seat + 1), spl_flare(p.aperture(-0.1, n, body=True), p.aperture(0.9, n, body=True), p.z_rear + 0.8, p.z_rear - 0.2)):
        b = b.cut(w).cut(mir(w))
    for i, (x, y) in enumerate(p.screws):
        for sx in ((1,) if i == 0 else (1, -1)):
            b = b.cut(cyl(sx * x, y, 11, 16, p.s_free + 0.1))
            if i != 2:                                                          # number 2 has its head in the camera mount
                b = b.cut(cyl(sx * x, y, p.z_rear - 0.01, p.z_rear + 0.95, 3.3, 1.7))
    if p.mark_front:                                                            # filled mark, read from the eye side, hidden in use
        b = b.cut(prism(mark(p.mark_front, 0, 16.2, flip=True), p.z_rear - 1, p.z_rear + 0.4))
    return one(b)


# bezel ------------------------------------------------------------------------------------------------------------------------------------

def tof_port(p, off=0.0, top=0.0):
    """Port of the depth sensor in the face, moved outward by off (the upper edge by top)."""
    w, y0 = p.tof_port[0] / 2 + off, p.tof_port[1] - off
    y1 = p.y_brow - p.gap / 2 + 0.05 + top
    k = off * (2 - math.sqrt(2))
    a, b = p.tof_cut[0] + k, p.tof_cut[1] + k
    return [(w, y1 - a), (w - a, y1), (-w + a, y1), (-w, y1 - a), (-w, y0 + b), (-w + b, y0), (w - b, y0), (w, y0 + b)]


def bezel(p):
    """Brow bar and rims in one part, printed with the visible face on the bed. The cover windows sit flush in it."""
    out = poly(p.outline_full())
    inn = off(out, -p.wall - p.fit)
    b = prism(out, p.z_bz, p.z_front).faces(">Z").edges().chamfer(p.ch_front)
    rib = inn.difference(off(inn, -0.7))
    keep = [sbox(p.x_out - 6.2, p.y_end - 2, 99, p.y_top - 1.0)]                   # the locating rib gives way to its neighbours
    for a, wd in ((p.rod_bot[0], 2.0), (p.rod_bot[1] - 1.6, 2.0 + p.rod_stop + p.rod_end)):
        keep.append(sbox(p.E + a - 0.4, -19.5, p.E + a + wd, -15))
    keep.append(sbox(p.E + p.fork_x - p.fork_w / 2 - p.tr_near - 0.4, -18.2, p.E + p.fork_x + p.fork_w / 2 + 0.7, -15))   # fork of the carriage
    keep.append(unary_union([Polygon(p.se(p.bond + p.ring + 0.3, 180, p.E - t)) for t in (p.tr_far, 0, 1, 2, p.tr_near)]))   # sweep of the carriage
    for k in keep:
        rib = rib.difference(k)
    rib = rib.intersection(sbox(0, -40, 120, 40)).buffer(-0.2, join_style=2).buffer(0.2, join_style=2)
    add = [prism(rib, p.z_bz - 0.6, p.z_bz + 0.2)]
    yt = p.y_top - p.wall
    for x0, x1 in hook_boxes(p):                                                    # hooks under the top wall, 45 degree nose
        q = [(yt - p.fit, p.z_bz + 0.1), (yt - p.fit, p.z_bz - 1.2), (yt + 0.4, p.z_bz - 1.2), (yt + 0.4, p.z_bz - 1.4), (yt - p.fit, p.z_bz - 1.95), (yt - 0.95, p.z_bz - 1.95), (yt - 0.95, p.z_bz + 0.1)]
        add.append(cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(q).close().extrude(x1 - x0))
    for x, y in p.screws[1:]:
        add.append(prism(octo(x, y, 3.4, 3.4, 1.0), p.z_seat + 0.1, p.z_bz + 0.2))
    z = p.rod_z
    for a in (p.rod_top[0], p.rod_top[1] - 1.6):
        add.append(box(p.E + a + 0.2, p.E + a + 1.4, p.rod_y - 0.4, p.rod_y + 0.4, z + p.rod_d / 2 + 0.03, p.z_bz + 0.2))
    k = p.rod_d / 2 / math.sqrt(2) + 0.02                                             # 45 degree contact with the lower rod
    for a in (p.rod_bot[0], p.rod_bot[1] - 1.6):
        y = -p.rod_y
        q = [(y + 0.46, z + 2 * k - 0.46), (y + 0.46, p.z_bz + 0.2), (y - 0.4, p.z_bz + 0.2), (y - 0.4, z + 2 * k + 0.4)]
        add.append(cq.Workplane("YZ", origin=(p.E + a + 0.2, 0, 0)).polyline(q).close().extrude(1.2))
    b = b.union(union(*add)).union(mir(union(*add)))
    x, y = p.screws[0]
    b = b.union(prism(octo(x, y, p.boss, p.boss, 1.1), p.z_seat + 0.1, p.z_bz + 0.2))
    b = b.union(prism(tof_port(p, 0.8, 0.8), p.z_skin + 2.45, p.z_bz + 0.2).cut(place(box(-9, 9, -9, 9, -3, 2.05), tof_loc(p))))    # shroud around the depth sensor
    b = b.cut(prism(tof_port(p), 12, 23)).cut(flare(tof_port(p), p.z_front - 0.4, p.z_front + 0.3, 0.7).cut(box(-20, 20, p.y_brow, 40, 0, 40)))
    # windows: flush seat with a bonding ledge
    L = p.lens(p.ln_fit)
    c = prism(L, p.z_ln, 23).union(prism(p.lens(-p.ln_ledge), 17.5, 23))
    # light: the brow is hollowed behind the slider, 1.0 mm of face stays
    c = c.union(prism(sbox(p.E - 5.0, 18.6, p.E + 25.8, p.y_top - p.wall - 1.3), p.z_bz - 0.01, p.z_front - 1.0))
    c = c.cut(prism(unary_union([Polygon(octo(x, y, 3.4, 3.4, 1.0)) for x, y in p.screws[1:]]), 13, p.z_ln))                       # bosses stay under the edge of the window
    b = b.cut(c).cut(mir(c))
    # shadow line between brow and rims. It runs like a trace: along the brow, down beside the lens, out at the jog of the end piece
    xg = (p.E + p.ln_x1 + p.x_rim) / 2 - 0.1
    line = LineString([(-1, p.y_brow), (xg, p.y_brow), (xg, p.y_end - 4 + (p.x_rim - xg)), (p.x_rim + 3, p.y_end - 4 - 3)])
    g = prism(line.buffer(p.gap / 2, cap_style=2, join_style=2), p.z_front - p.gap, p.z_front + 1)
    b = b.cut(g).cut(mir(g))
    for i, (x, y) in enumerate(p.screws):
        for sx in ((1,) if i == 0 else (1, -1)):
            b = b.cut(cyl(sx * x, y, p.z_seat - 1, p.z_bz - 0.1, p.s_pilot))
    return one(b)


def cover_window(p):
    """Clear 1.0 mm window, left."""
    return prism(p.lens(0.0), p.z_ln + 0.05, p.z_front)
