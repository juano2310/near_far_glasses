"""Near Far Rev B: the parts as CadQuery solids, in the frame of the front (un-leaned). Left side unless said otherwise."""
import math

import cadquery as cq
import numpy as np
from shapely.geometry import Polygon, box as sbox

from nearfar import head
from nearfar import temples as T
from nearfar.geom import box, cyl, hull, lean_loc, mir, place, prism, pts_of, temple_loc, union
from params import P as PA
from . import outline as O

K = math.sqrt(0.5)


# ---- helpers -------------------------------------------------------------------------------------------------------------------
def yz(pts, x0, x1):
    """Polygon drawn in (y, z), extruded along x."""
    return cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close().extrude(x1 - x0)


def xz(pts, y0, y1):
    """Polygon drawn in (x, z), extruded along y."""
    pl = cq.Plane(origin=(0, y0, 0), xDir=(0, 0, 1), normal=(0, 1, 0))
    return cq.Workplane(pl).polyline([(z, x) for x, z in pts]).close().extrude(y1 - y0)


def ball(c, R):
    return cq.Workplane("XY").sphere(R).translate(tuple(float(v) for v in c))


def ycyl(x, z, y0, y1, d):
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0)))


def dcyl(o, d, L, dia):
    return cq.Workplane(obj=cq.Solid.makeCylinder(dia / 2, L, cq.Vector(*map(float, o)), cq.Vector(*map(float, d))))


def halfspace(o, n, size=80.0):
    """Solid on the side of the plane through o that n points to."""
    n = np.array(n, float) / np.linalg.norm(n)
    a = np.cross(n, [0, 0, 1.0] if abs(n[2]) < 0.9 else [1.0, 0, 0])
    a /= np.linalg.norm(a)
    pl = cq.Plane(origin=tuple(map(float, o)), xDir=tuple(a), normal=tuple(n))
    return cq.Workplane(pl).rect(size * 2, size * 2).extrude(size)


def both(s):
    return s.union(mir(s))


def block(p, F, z0, z1, d=0.0):
    """Extruded outline with the top facet and the two corner cuts. d moves the facets inwards (for the cavities)."""
    s = prism(F, z0, z1)
    k = p.y_top + p.z_front - p.top_ch - d * math.sqrt(2)
    zt, yt = z1 + 1, p.y_top + 1
    s = s.cut(yz([(k - zt, zt), (yt, zt), (yt, k - yt)], -90, 90))
    k = p.W2 + p.z_front - p.corner - d * math.sqrt(2)
    xt = p.W2 + 1
    c = xz([(k - zt, zt), (xt, zt), (xt, k - xt)], -40, 40)
    return s.cut(c).cut(mir(c))


def spheres(p):
    """Centres of the front and back surface of the prescription lens (left)."""
    return (p.cx, p.cy, p.z_apex - p.Rf), (p.cx, p.cy, p.z_bv - p.Rb_max), (p.cx, p.cy, p.z_bv - p.Rb_mean)


# ---- front shell ---------------------------------------------------------------------------------------------------------------
def front(p):
    s = block(p, O.front(p), p.z_rear, p.z_front)
    cf, cb, cm = spheres(p)
    pk = prism(O.pocket(p), p.z_rear - 1, p.z_front + 1).intersect(ball(cf, p.Rf))      # pocket up to the spherical seat
    pk = pk.union(prism(O.sight(p), p.z_front - 4, p.z_front + 1))
    s = s.cut(pk).cut(mir(pk))
    s = s.cut(prism(O.plate(p).buffer(0.08, join_style=2), p.z_rear - 1, p.z_plate))         # recess of the rear plate
    lim = block(p, O.front(p, 0).buffer(-p.wall, join_style=2), p.z_rear - 1, p.z_skin, d=p.skin)
    bay = prism(O.cavity(p), p.z_plate - 0.01, p.z_skin).union(both(prism(O.gusset(p), p.z_rear - 0.5, p.z_gus)))
    root = both(union(*[prism(r.buffer(0.01), p.z_rear, p.z_rear + p.root_t) for r in O.roots(p)]))       # the flex passes in front of the roots of the hinge tabs
    s = s.cut(bay.intersect(lim).cut(root))
    s = s.cut(prism(O.port(p), p.z_skin - 1, p.z_front + 1))
    s = s.cut(prism(O.port(p).buffer(1.0, join_style=2), p.z_skin - 0.1, p.z_skin + 0.6))    # ledge of the port window
    h = p.kn_d / 2
    add, cut = [], []
    for y0, y1 in p.kn_front:                                                               # pins: tight in the front, loose in the temple
        add.append(ycyl(p.x_h, p.z_h, y0, y1, p.kn_d).union(box(p.x_h - h, p.x_h + h, y0, y1, p.z_h, p.z_rear + 0.3)))
        cut.append(ycyl(p.x_h, p.z_h, y0 - 3, y1 + 3, p.pin_d - 0.05))
    for x, y in p.plate_screws[:2] + p.wing_screws + list(p.pod_screws):
        cut.append(cyl(x, y, p.z_rear - 1, p.z_skin - 0.2, p.s_pilot))
    yb = p.ln_top - p.ln_B - p.lens_fit
    for gx in p.snaps:                                                                      # grooves for the snaps of the ring
        cut.append(box(gx - 1.9, gx + 1.9, yb - 0.40, yb + 0.05, p.z_rear + 0.9, p.z_rear + 1.85))
    b, hd = -(p.cam_h - p.cam_ep_depth), p.cam_head / 2 + 0.2
    cut.append(hull(cam_pts(p, -hd, hd, -hd, hd, b - 0.3, p.cam_ep_depth)).cut(prism(O.pocket(p).buffer(0.35), p.z_rear, 30)))      # corner of the camera
    y_lo = p.ln_top + p.lens_fit + p.wall_ln
    cut.append(box(p.cx - 5, p.cx + 5, p.ln_top - 0.2, y_lo + 0.2, p.z_plate - 0.01, p.z_cell1 + 0.6))   # way out for the contacts of the cell
    cut.append(box(5.65, 8.85, 8.7, 11.7, p.z_rear - 1, p.z_plate + 0.01).union(yz([(8.7, p.z_rear), (9.3, p.z_rear), (9.5, p.z_plate + 0.1), (9.4, p.z_plate + 0.1)], 5.65, 8.3)))      # the LED branch steps back through here
    s = s.union(both(union(*add))).cut(both(union(*cut)))
    return s


# ---- rear plate with the two rings -----------------------------------------------------------------------------------------------
def plate(p):
    s = prism(O.plate(p).buffer(-0.08, join_style=2), p.z_rear, p.z_plate)
    a, b, c = O.ring(p)
    cf, cb, cm = spheres(p)
    r = prism(a, p.z_rear, p.z_front).cut(prism(b, p.z_cell0, p.z_front + 1)).cut(prism(c, p.z_rear - 1, p.z_front + 1))
    r = r.intersect(ball(cb, p.Rb_max - p.gasket))
    yf = p.ln_top - p.ln_B - 0.05
    for gx in p.snaps:
        r = r.union(yz([(yf + 0.1, p.z_rear + 1.0), (yf - 0.3, p.z_rear + 1.3), (yf - 0.3, p.z_rear + 1.5), (yf + 0.1, p.z_rear + 1.9)], gx - 1.5, gx + 1.5))
    r = r.cut(box(p.cx - 5, p.cx + 5, p.ln_top - 1.6, p.ln_top + 1.5, p.z_cell0, p.z_front))
    s = s.union(r).union(mir(r))
    cut = []
    for x, y in p.plate_screws:
        cut.append(cyl(x, y, p.z_rear - 1, p.z_plate + 1, p.s_free))
        cut.append(cq.Workplane(obj=cq.Solid.makeCone(p.s_head / 2 + 0.1, p.s_free / 2, 0.75, cq.Vector(x, y, p.z_rear - 0.01), cq.Vector(0, 0, 1))))
    for sg in (1, -1):
        x0, x1 = sorted((sg * (p.x_h - 2.6), sg * (p.x_h + 2.4)))                                # the flex leaves for the temple here, between the hinge tabs
        cut.append(box(x0, x1, *p.pass_y, p.z_rear - 1, p.z_plate + 1))
    return s.cut(union(*cut))


# ---- optics --------------------------------------------------------------------------------------------------------------------
def lens(p):
    """Prescription lens as ordered: base curve p.bc in front, mean back curve. For pictures, weights and clearances."""
    cf, cb, cm = spheres(p)
    return prism(O.lens(p), p.z_rear - 6, p.z_front + 2).intersect(ball(cf, p.Rf)).cut(ball(cm, p.Rb_mean))


def lens_worst(p):
    cf, cb, cm = spheres(p)
    return prism(O.lens(p), p.z_rear - 6, p.z_front + 2).intersect(ball(cf, p.Rf)).cut(ball(cb, p.Rb_max))


def cell(p):
    return prism(O.cell(p), p.z_cell0, p.z_cell1)


def pattern(p, t=2.0):
    """Flat pattern of the lens for the optician: outline, cross at the optical centre, notch-free. Print two, mark L and R."""
    s = prism(O.lens(p), 0, t)
    ox, oy = p.oc
    s = s.cut(box(ox - 4, ox + 4, oy - 0.2, oy + 0.2, t - 0.4, t + 1)).cut(box(ox - 0.2, ox + 0.2, oy - 4, oy + 4, t - 0.4, t + 1))
    return s.cut(cyl(p.ln_x0 + 3.2, p.ln_top - 5.0, t - 0.4, t + 1, 1.6))          # dot: nasal, top


def window(p):
    return prism(O.port(p).buffer(0.9, join_style=2), p.z_skin, p.z_skin + 0.5)


def tof(p):
    w, h, t = p.tof
    s = box(-w / 2, w / 2, -h / 2, h / 2, -t, 0)
    return s.rotate((0, 0, 0), (1, 0, 0), p.tof_tilt).translate((0, p.port[3], p.z_skin - 0.35))


# ---- temples: the Rev A shells (CORE, cell, lid, ear tip) with a folding hinge in front ---------------------------------------------
T.key_bosses = lambda p: []          # no temple key in Rev B


def temple_params(p):
    tp = PA(pd=p.pd)
    tp.splay, tp.x_t, tp.y_t, tp.y_top, tp.z_rear, tp.t_lean = p.splay, p.x_t, p.y_t, p.y_top, p.z_rear, p.t_lean
    tp.key_back, tp.gap = 0.0, p.shadow
    return tp


def temple(p, side=1):
    """(shell, lid, tip) in the frame of the front, as left parts. side = 1: cell only. side = -1: the CORE variant, mirror it for the right."""
    tp = temple_params(p)
    loc = temple_loc(tp)
    sh, ld, tip = (place(q, loc) for q in (T.shell(tp, side), T.lid(tp, side), T.tip(tp)))
    env = place(T.zy(T.profile(tp), -tp.t_w / 2, tp.t_w / 2), loc)
    h, g = p.kn_d / 2, p.kn_gap
    lo, hi = -20, 45
    corner = box(p.x_h - h - 3, p.x_h, lo, hi, p.z_h, p.z_rear + 2).cut(ycyl(p.x_h, p.z_h, lo, hi, p.kn_d))      # the inner front corner turns about the pin
    notch = union(*[box(p.x_h - h - 3, p.x_h + h + 0.3, y0 - g - (9 if i == 0 else 0), y1 + g + (9 if i else 0), p.z_h - h - 0.3, p.z_rear + 2) for i, (y0, y1) in enumerate(p.kn_front)])
    add = None
    for i, (y0, y1) in enumerate(p.kn_temple):                                        # two tabs, each carried by its own bulkhead: the flex passes between them
        ya, yb = (lo, y1) if i == 0 else (y0, hi)
        slab = box(p.x_h - h, p.x_h + h, ya, yb, p.z_h - h - 2.2, p.z_h - h - 0.3).intersect(env)
        kn = ycyl(p.x_h, p.z_h, y0, y1, p.kn_d).union(box(p.x_h - h, p.x_h + h, y0, y1, p.z_h - h - 0.4, p.z_h))
        add = slab.union(kn) if add is None else add.union(slab).union(kn)
    pin = ycyl(p.x_h, p.z_h, lo, hi, p.pin_d + 0.1)
    sh = sh.cut(corner).cut(notch).union(add).cut(pin)
    ld = ld.cut(box(p.x_h - h - 3, p.x_h + h + 0.1, lo, hi, p.z_h - h - 2.3, p.z_rear + 2))
    return sh, ld, tip


def pin(p):
    """The two short hinge pins of one side."""
    (a0, a1), (b0, b1) = p.kn_front
    (c0, c1), (d0, d1) = p.kn_temple
    return ycyl(p.x_h, p.z_h, a0, c1, p.pin_d).union(ycyl(p.x_h, p.z_h, d0, b1, p.pin_d))


# ---- eye camera behind the outer rim --------------------------------------------------------------------------------------------------
def cam_frame(p):
    """Entrance pupil C, optical axis d (towards the eye), tail direction t (up), l = d x t. Frame of the front."""
    C = np.array(p.cam_c, float)
    d = np.array([p.E + p.cam_aim[0], p.cam_aim[1], p.cam_aim[2]]) - C            # aimed in the un-leaned frame, as in sim/eye_render.h
    d /= np.linalg.norm(d)
    n = -d
    u = np.array([-n[1], n[0], 0.0])
    u /= np.linalg.norm(u)
    u *= np.sign(u[1])
    f0 = np.array([n[0], n[1], 0.0]) / math.hypot(n[0], n[1])
    tilt = math.acos(n[2])
    w = f0 * math.cos(tilt) - np.array([0, 0, 1.0]) * math.sin(tilt)                 # steepest way: outwards and to the back
    a = math.radians(p.cam_psi)
    t = math.cos(a) * u + math.sin(a) * w
    return C, d, t, np.cross(d, t)


def cam_roll(p):
    """Roll of the picture as sim/eye_render.h counts it."""
    C, d, t, l = cam_frame(p)
    r = np.cross([0, 1.0, 0], d)
    r /= np.linalg.norm(r)
    dn = np.cross(r, d)
    dn = -dn if dn[1] > 0 else dn
    r = -r if r[0] < 0 else r
    return math.degrees(math.atan2(t @ r, t @ dn))


def cam_pts(p, u0, u1, v0, v1, n0, n1):
    C, d, t, l = cam_frame(p)
    return [C + t * u + l * v + d * n for u in (u0, u1) for v in (v0, v1) for n in (n0, n1)]


def down(pts, z):
    return [np.array([q[0], q[1], z]) for q in pts]


def camera(p):
    """HM01B0 module: holder, tail, connector end, and the receptacle on the flap of the flex."""
    b = -(p.cam_h - p.cam_ep_depth)                      # steel plate, along the axis
    hd, cx, (el, ew) = p.cam_head / 2, p.cam_conn, p.cam_end
    s = union(hull(cam_pts(p, -hd, hd, -hd, hd, b, b + 1.6)), hull(cam_pts(p, -2.0, 2.0, -2.0, 2.0, b + 1.5, p.cam_ep_depth)), hull(cam_pts(p, hd - 0.1, cx, -2.5, 2.5, b + 0.05, b + 0.25)),
              hull(cam_pts(p, cx - el / 2, cx + el / 2, -ew / 2, ew / 2, b + 0.0, b + 0.41)), hull(cam_pts(p, cx - 1.75, cx + 1.75, -3.85, 3.85, -p.cam_stack + 0.06, b + 0.05)))
    return s


def flap(p):
    """Flap of the flex under the connector: from the fold in the plane of the flex down to the end of the receptacle."""
    C, d, t, l = cam_frame(p)
    q = [C + t * (p.cam_conn + u) + l * v - d * (p.cam_stack + k) for u, v in p.flap for k in (-0.06, 0.06)]
    return hull(q)


def fold_line(p):
    """Where the plane of the flap meets the flex: point nearest to the connector and direction, frame of the front."""
    C, d, t, l = cam_frame(p)
    c = C + t * p.cam_conn - d * p.cam_stack
    n = -d
    u = np.array([-n[1], n[0], 0.0])
    u /= np.linalg.norm(u)
    u *= np.sign(u[1])
    w = np.cross(u, n)
    w = -w if w[2] > 0 else w
    s = (c[2] - p.z_flex) / w[2]
    return c - w * s, u, s


def pod(p):
    """Cover of the camera: a wedge behind the outer rim, screwed to the front from behind. The camera is glued into it."""
    b = -(p.cam_h - p.cam_ep_depth)
    w, hd = p.cam_wall, p.cam_head / 2 + p.cam_fit
    cx, (el, ew) = p.cam_conn, p.cam_end
    head = cam_pts(p, -hd, hd, -hd, hd, b - 0.3, p.cam_ep_depth + p.filt)
    conn = cam_pts(p, cx - 2.9, cx + 2.9, -4.35, 4.35, -p.cam_stack - 0.5, b + 0.75)
    tail = cam_pts(p, hd - 0.5, cx, -2.8, 2.8, b - 0.6, b + 0.6)
    grow = cam_pts(p, -hd - w, hd + w, -hd - w, hd + w, b - 0.3 - w, p.cam_ep_depth + p.filt + p.cam_rim) + cam_pts(p, cx - 2.9 - w, cx + 2.9 + w, -4.35 - w, 4.35 + w, -p.cam_stack - 0.5 - w, b + 0.75 + w)
    foot = [np.array([x + dx, y + dy, z]) for (x, y) in p.pod_screws for dx in (-1.7, 1.7) for dy in (-1.7, 1.7) for z in (p.z_rear, p.z_rear - 1.3)]
    out = hull(grow + down(grow, p.z_rear) + foot)
    lim = O.front(p, 0).buffer(-0.3, join_style=2).difference(O.ring(p)[2].buffer(-0.6))                # hidden behind the rim; may stand 0.6 mm into the edge of the clear opening
    out = out.intersect(prism(lim, p.z_rear - 20, p.z_rear))
    out = out.cut(box(p.x_h - p.kn_d / 2 - 0.5, 75, p.kn_front[0][0] - 0.5, 30, -5, p.z_rear + 1)).cut(yz([(5.0, p.z_rear - 0.6), (3.8, p.z_rear - 9), (12, p.z_rear - 9), (12, p.z_rear - 0.6)], 40, 75))   # room for the folded temple
    C, d, t, l = cam_frame(p)
    fl = [C + t * (cx + u) + l * v - d * (p.cam_stack + k) for u, v in p.flap for k in (-0.35, 0.5)]
    cav = union(*[hull(q + down(q, p.z_rear + 0.5)) for q in (head, conn, tail, fl)])
    cav = cav.union(hull([C + d * (p.cam_ep_depth + p.filt - 0.05) + t * a * 1.6 + l * c * 1.6 for a in (-1, 1) for c in (-1, 1)] + [C + d * 5.0 + t * a * 3.4 + l * c * 3.4 for a in (-1, 1) for c in (-1, 1)]))
    s = out.cut(cav)
    for x, y in p.pod_screws:
        s = s.cut(cyl(x, y, p.z_rear - 9, p.z_rear + 1, p.s_free)).cut(cyl(x, y, p.z_rear - 20, p.z_rear - 1.05, p.s_head + 0.3)).cut(cq.Workplane(obj=cq.Solid.makeCone(p.s_head / 2 + 0.1, p.s_free / 2, 0.75, cq.Vector(x, y, p.z_rear - 1.06), cq.Vector(0, 0, 1))))
    k = max(s.solids().vals(), key=lambda q: q.Volume())
    return cq.Workplane(obj=k)


# ---- nose piece: arm along the nasal rim, wedge, pad face. One per side, and the size that fits the nose -----------------------------------
def pad_plane(p, size=0.0):
    """Point on the pad face and its unit normal (away from the nose), long axis and cross axis. Frame of the front.
    size: how much further from the average nose the face stands (higher or wider nose: more)."""
    y, z = p.pad_y, 6.3
    x = float(head.half_width(head.ridge(y) - z))
    n = np.array([1.0, 0.715 * head.SLOPE, 0.715])
    n /= np.linalg.norm(n)
    inv = lean_loc(p).inverse
    o = np.array(pts_of(inv, [(0, 0, 0)])[0])
    c = np.array(pts_of(inv, [np.array([x, y, z]) + n * (p.pad_t + size)])[0])
    n = np.array(pts_of(inv, [n])[0]) - o
    dl = np.array([0.30, -0.95, 0.0])
    dl -= dl.dot(n) * n
    dl /= np.linalg.norm(dl)
    return c, n, dl, np.cross(n, dl)


def arm2d(p):
    a, b, c = O.ring(p)
    g = O.front(p, 0).buffer(-0.25, join_style=2).difference(c.buffer(-0.35)).intersection(sbox(4.6, -12.5, 17, p.arm_top))
    return max(getattr(g, "geoms", [g]), key=lambda q: q.area)


def nose_piece(p, size=0.0):
    c, n, dl, e = pad_plane(p, size)
    z = p.z_rear
    face = [c + dl * u + e * v for u in (-p.pad_a, p.pad_a) for v in (-p.pad_b, p.pad_b)]
    back = [q + n * 1.4 for q in face]
    foot = [np.array([x, y, zz]) for x, y in (p.land(-4.2, 0.35), p.land(-4.2, 4.6), p.land(6.5, 0.35), p.land(6.5, 4.6)) for zz in (z, z - 1.6)]
    w = hull(face + back + foot).intersect(halfspace(c, n)).intersect(halfspace((0, 0, z), (0, 0, -1)))
    o = np.array([*p.land(0, 5.4), z])                                                        # stay clear of the lens opening
    w = w.intersect(halfspace(o, (-K, -K, -0.35)))
    s = w.union(prism(arm2d(p), z - p.arm_t - 0.6, z))
    slot = prism(O.branch(p, 0.2), z - 0.95, z + 1)                                             # LED branch of the flex and its parts
    for x, y in p.leds:                                                                        # windows of the LEDs, open towards the lens
        slot = slot.union(box(x - 0.95, x + 4, y - 1.4, y + 1.4, z - 9, z + 1))
    s = s.cut(slot)
    for x, y in p.wing_screws:
        z0 = z - p.arm_t - 0.6 + 0.75
        s = s.cut(cyl(x, y, z - 9, z + 1, p.s_free)).cut(cyl(x, y, z - 20, z0 - 0.75, p.s_head + 0.3)).cut(cq.Workplane(obj=cq.Solid.makeCone(p.s_head / 2 + 0.1, p.s_free / 2, 0.75, cq.Vector(x, y, z0 - 0.76), cq.Vector(0, 0, 1))))
    k = max(s.solids().vals(), key=lambda q: q.Volume())
    return cq.Workplane(obj=k)


def nose_pad(p, size=0.0):
    """Stick-on silicone pad, for the pictures and the fit check."""
    c, n, dl, e = pad_plane(p, size)
    f = [c + dl * u + e * v for u in (-p.pad_a + 0.2, p.pad_a - 0.2) for v in (-p.pad_b + 0.2, p.pad_b - 0.2)]
    return hull(f + [q - n * p.pad_t for q in f]).intersect(halfspace((0, 0, p.z_rear), (0, 0, -1)))
