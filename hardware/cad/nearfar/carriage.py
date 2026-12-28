"""Moving parts: carriage for the front plate, slider tray, slider adapter. Left side, at travel 0 (far)."""
import cadquery as cq

from .geom import box, cyl, octo, one, prism, rod, spl, union


def carriage(p):
    E = p.E
    z0, z1 = p.z_ring0, p.z_lip
    yr = p.pl_b + 0.9
    ring = spl(p.se(p.bond + p.ring, cx=E), z0, z1).intersect(box(E - 40, E + 40, -yr, yr, 0, 40))       # 0.7 mm where the rods pass
    y, z, r = p.rod_y, p.rod_z, p.rod_bore / 2
    yb = p.pl_b + 0.27                                                 # everything that reaches behind z0 stays outside the rear plate
    top = y + r + 0.68
    parts = [ring]
    # bushings on the upper rod; the nasal one carries the magnet arm
    for x in (p.bush_n, p.bush_t):
        x0, x1 = E + x - p.bush_w / 2, E + x + p.bush_w / 2
        q = [(yb, 16.4), (top - 0.5, 16.4), (top, 16.9), (top, z1 - 0.5), (top - 0.5, z1), (10.5, z1), (10.5, z0), (yb, z0)]
        parts.append(cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(q).close().extrude(x1 - x0))
    # fork on the lower rod, open downwards
    x0, x1 = E + p.fork_x - p.fork_w / 2, E + p.fork_x + p.fork_w / 2
    q = [(-yb, z - r - 0.66), (-y - 0.65, z - r - 0.66), (-y - 0.65, z1), (-13.0, z1), (-13.0, z0), (-yb, z0)]
    parts.append(cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(q).close().extrude(x1 - x0))
    # drive fin: the slider adapter holds it along x only
    xf = E + p.fin_x
    parts.append(box(xf - 2.2, xf + 2.2, yb, yb + 0.8, 14.7, z1 - 0.6))
    parts.append(box(xf - p.fin_w / 2, xf + p.fin_w / 2, yb + 0.5, 17.9, 14.7, 16.75))
    # magnet arm: passes behind the spring
    xm = E + p.mag_x
    arm = [(xm - 1.75, 17.45), (xm - 1.75, 19.4), (xm - 1.05, 20.1), (xm + 1.05, 20.1), (xm + 1.75, 19.4), (xm + 1.75, 17.45)]
    parts.append(prism(arm, p.mag_z, z1))
    parts.append(box(xm - 0.6, E + p.bush_n + p.bush_w / 2, yb + 0.3, 18.0, 15.4, 16.45).intersect(prism([(xm - 0.6, 18.0), (xm + 1.75, 18.0), (E + p.bush_n + 1.5, 17.5), (E + p.bush_n + 1.5, yb), (E + p.bush_n - 1.5, yb), (xm - 0.6, 17.2)], 15, 17)))
    parts.append(box(E + p.bush_n - 1.5, E + p.bush_n + 1.5, yb, 17.2, 15.4, 16.6))
    c = union(*parts)
    # plate pocket: the flat face of the plate rests on the lip, the edge is bonded
    c = c.cut(spl(p.se(p.bond, cx=E), z0 - 3, p.z_flat2))
    lip = spl(p.se(-0.75, cx=E), z0 - 3, z1 + 1)
    c = c.cut(lip).cut(spl(p.se(p.bond, cx=E), z0 - 3, z1 + 1).intersect(box(E + 5.5, E + 40, -30, 30, z0 - 3, z1 + 1)))
    # bores
    c = c.cut(rod((E - 12, y, z), (E + 18, y, z), 2 * r))
    c = c.cut(box(x0 - 1, x1 + 1, -y - 3, -y, z - r, z + r)).cut(rod((x0 - 1, -y, z), (x1 + 1, -y, z), 2 * r))
    c = c.cut(cyl(xm, p.mag_y, p.mag_z - 1, p.mag_z + p.mag_h + 0.1, p.mag_d + 0.1))
    return one(c)


def adapter(p):
    """Glued to the trimmed slider tab, holds the drive fin with 0.05 mm of play per side along x."""
    E = p.E
    xf, xt = E + p.fin_x, E + p.sl_nut_e
    z0, z1 = 13.5, 16.75
    s = prism([(xf - 1.75, 16.0), (xf - 1.75, 17.7), (xf - 1.35, 18.1), (xt + 2.9, 18.1), (xt + 2.9, 16.4), (xt + 2.5, 16.0)], z0, z1)
    w = p.fin_w / 2 + 0.05
    s = s.cut(box(xf - w, xf + w, 10, 30, 14.3, z1 + 1))
    a, t = p.sl_tab_w / 2 + 0.12, p.sl_tab_t / 2 + 0.12
    return one(s.cut(box(xt - a, xt + a, 10, 30, p.sl_tab_z - t, p.sl_tab_z + t)))


def tray(p):
    """Carries the slider on top of the flex. Reprint this part when the slider measures differently."""
    x1 = p.E + p.sl_x1_e
    x0 = x1 - p.sl_len
    a, b = p.z_skin + p.flex_t + 0.1, p.z_skin + p.flex_t + 0.1 + p.tray_t
    y0, y1 = 17.75, p.y_top - p.wall - 0.15
    t = 0.85
    s = box(x0 - 0.15 - t, x1 + 0.15 + t, y0, y1, a, b)
    s = s.cut(box(x0 - 3, x1 - p.sl_motor - 0.5, y0 - 1, 18.35, a - 1, b + 1))                       # room for the adapter
    s = s.cut(box(x0 + 2.5, x1 - p.sl_motor - 1.5, 19.8, y1 - 1.4, a - 1, b + 1))
    s = s.union(box(x0 - 0.15 - t, x0 - 0.15, y0 + 0.7, y1, a, b + 2.6))
    s = s.union(box(x1 + 0.15, x1 + 0.15 + t, y0, y0 + 1.7, a, b + 2.4)).union(box(x1 + 0.15, x1 + 0.15 + t, y1 - 1.9, y1, a, b + 2.4))
    r = p.sl_d / 2 + 0.05
    for u, w in ((x1 - p.sl_motor + 1.0, 2.0), (x1 - 3.0, 2.0)):
        s = s.union(box(u, u + w, y0, y1, a, 15.6).cut(rod((u - 1, p.sl_y, p.sl_z), (u + w + 1, p.sl_y, p.sl_z), 2 * r)))
    s = s.union(box(x0 + 0.1, x0 + 1.4, y0 + 0.7, y1, a, p.sl_z - 2.35))
    return one(s)
