"""Near Far Rev B, 2D outlines of the front (shapely). Head frame: X = wearer's left, Y = up, origin between the pupils.
Everything is drawn for the LEFT eye (+X) and mirrored."""
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

Q = 8                    # segments per quarter circle


def rnd(g, r, convex=True, concave=True):
    """Round the corners of a polygon."""
    if convex:
        g = g.buffer(-r, join_style=2).buffer(r, join_style=1, quad_segs=Q)
    if concave:
        g = g.buffer(r, join_style=2).buffer(-r, join_style=1, quad_segs=Q)
    return g


def flip(g):
    return affinity.scale(g, -1, 1, origin=(0, 0))


def both(g):
    return unary_union([g, flip(g)])


def lens_pts(p, ln=None):
    x0, x1, yt, yb = p.ln_x0, p.ln_x0 + p.ln_A, p.ln_top, p.ln_top - p.ln_B
    un, ut, lt, l4 = p.ln_cut
    if ln is not None:
        l4 = ln
    sn, st = p.ln_slant
    # the nasal edge keeps its line when the lower nasal cut changes
    k = sn / (p.ln_B - un - p.ln_cut[3])
    xn = x0 + k * (p.ln_B - un - l4)
    return [(x0 + un, yt), (x1 - ut, yt), (x1, yt - ut), (x1 - st, yb + lt), (x1 - st - lt, yb),
            (xn + l4, yb), (xn, yb + l4), (x0, yt - un)]


def lens(p):
    """Lens shape, left eye: flat-top navigator with 45 degree cuts. All corners are convex, so any edger can cut it."""
    return rnd(Polygon(lens_pts(p)), p.ln_r, concave=False)


def off(g, d):
    return g.buffer(d, join_style=1, quad_segs=Q)


def pocket(p):
    return off(lens(p), p.lens_fit)


def sight(p):
    """Opening in the front lip."""
    return off(lens(p), -p.lip)


def ring(p):
    """(outside, inside, opening) of the ring behind the lens."""
    a = off(lens(p), p.lens_fit - 0.10)
    b = off(a, -p.ring_w)
    return a, b, off(b, -p.ring_lip_w)


def cell(p):
    a, b, c = ring(p)
    return off(b, -p.cell_fit).intersection(Point(p.cx, p.cy).buffer(p.cell_rmax, quad_segs=32))


def front_half(p):
    """Outline of the front with the lens areas filled, x >= 0, sharp corners."""
    L = Polygon(lens_pts(p))
    # on the nose side the rim is wider (screws, camera): offset a lens with a smaller cut
    L2 = Polygon(lens_pts(p, p.ln_cut[3] - p.rim_n * 2 ** 0.5))
    L3 = affinity.translate(L, p.rim_n * p.n_nasal[0], p.rim_n * p.n_nasal[1])               # and along the nasal edge
    rim = unary_union([L, L2, L3]).buffer(p.rim, join_style=2, mitre_limit=3).intersection(box(-99, p.ln_top - p.ln_B - p.rim, 99, 99))
    W, yt, ye = p.W2, p.y_top, p.y_end
    x1 = p.ln_x0 + p.ln_A
    brow = box(0, p.ln_top - 1, x1, yt)
    lug = Polygon([(x1 - 8, yt), (W, yt), (W, ye), p.rake_end, (x1 - 8, p.rake_end[1])])        # one rake from the end piece to the lower corner
    bridge = Polygon([(0, yt), (p.ln_x0 + 3, yt), (p.ln_x0 + 3, p.y_apex - 8), (p.nose_w + 8, p.y_apex - 8), (p.nose_w, p.y_apex), (0, p.y_apex)])
    return unary_union([rim, brow, lug, bridge]).intersection(box(0, -99, W, yt))


def front(p, r=None):
    g = both(front_half(p).buffer(0.001, join_style=2)).buffer(-0.001, join_style=2)
    r = p.out_r if r is None else r
    return rnd(g, r) if r else g


def lug_roots(p, grow=0.0):
    """Where the hinge lugs grow out of the rear face of the end pieces (left side)."""
    h = p.kn_d / 2
    return [box(p.x_h - h - grow, y0 - grow, p.x_h + h + grow, y1 + grow) for y0, y1 in p.kn_front]


def roots(p, grow=0.0):
    """Roots of the hinge tabs inside the front: from the tab to the outer wall (left side)."""
    h = p.kn_d / 2
    return [box(p.x_h - h - grow, y0 - grow, p.W2, y1 + grow) for y0, y1 in p.kn_front]


def branch_line(p):
    """Middle of the LED branch: out of the bridge, then down the nasal rim along the lens."""
    from shapely.geometry import LineString
    (x0, y0), (x1, y1) = p.leds
    k = (x1 - x0) / (y1 - y0)
    return LineString([(6.9, 14.5), (6.9, 9.6), (x0 - k * -2.2, y0 + 2.2), (x0, y0), (x1, y1), (x1 + k * -1.8, y1 - 1.8)])


def branch(p, d=0.0):
    return branch_line(p).buffer(p.br_w / 2 + d, cap_style=2, join_style=2)


def plate(p):
    """Rear plate without the rings: brow, bridge and end pieces. It overlaps the ring walls, which makes them one part."""
    F = front(p, 0)
    inner = F.buffer(-p.plate_in, join_style=2)
    W = p.W2
    brow = box(-W, p.ln_top - 0.5, W, p.y_top)
    bridge = box(-(p.ln_x0 + 4), p.y_apex, p.ln_x0 + 4, p.y_top)
    end = both(box(p.bay[0] - 1.6, p.bay[1] - 0.6, W, p.y_top))
    g = inner.intersection(unary_union([brow, bridge, end]))
    g = g.difference(both(unary_union(lug_roots(p, 0.35))))
    g = g.difference(both(box(5.6, 8.9, 8.2, 11.6)))                                     # way out for the LED branch
    return g.difference(both(ring(p)[1]))


def cavity(p):
    """Cavities of the front shell behind the skin: brow channel, bridge, end bays."""
    F = front(p, 0)
    inner = F.buffer(-p.wall, join_style=2)
    y_lo = p.ln_top + p.lens_fit + p.wall_ln
    brow = box(-61.6, y_lo, 61.6, p.y_top)
    ph, py = p.port[1], p.port[3]
    bridge = box(-8.3, py - ph / 2 - 1.4, 8.3, p.y_top)
    x0, y0, x1, y1 = p.bay
    g = inner.intersection(unary_union([brow, bridge, both(box(x0, y0, x1, y1))]))
    end = inner.intersection(box(57.0, y0, x1, y_lo + 0.1)).difference(off(pocket(p), p.wall_ln - 0.25))      # the flex turns the corner of the lens here
    return unary_union([g.difference(both(off(pocket(p), p.wall_ln))), both(end)])


def gusset(p):
    """Bay of the eye camera in the end piece, open to the back (left side): neck of the flex, fold, front end of the camera."""
    F = front(p, 0)
    inner = F.buffer(-p.wall, join_style=2).difference(off(pocket(p), p.wall_ln - 0.25))
    return inner.intersection(box(52, -13.6, 70, p.bay[1] + 0.1)).difference(Point(*p.pod_screws[0]).buffer(1.75, quad_segs=6))


def port(p):
    """Sensor port, seen from the front: the cut corner is at the upper left for the viewer (the wearer's right)."""
    w, h, c, y = p.port
    return Polygon([(-w / 2, y - h / 2), (w / 2, y - h / 2), (w / 2, y + h / 2), (-w / 2 + c, y + h / 2), (-w / 2, y + h / 2 - c)])
