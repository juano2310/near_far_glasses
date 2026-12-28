"""Register of all parts: how each one is made, where it sits, how it prints, what it weighs."""
import math

import cadquery as cq

from . import bought, camera, carriage, dock, fixtures, front, optics, temples, wear
from .geom import lean_loc, mir, place, temple_loc

X180 = cq.Location(cq.Vector(), cq.Vector(1, 0, 0), 180)
XM90 = cq.Location(cq.Vector(), cq.Vector(1, 0, 0), 90)            # y up in the model -> z up on the bed
YP = cq.Location(cq.Vector(), cq.Vector(0, 1, 0), 90)              # +x face down
YM = cq.Location(cq.Vector(), cq.Vector(0, 1, 0), -90)             # -x face down


def _face_down(n):
    """Turn a part so that the direction n points to the bed."""
    n = cq.Vector(*n).normalized()
    d = cq.Vector(0, 0, -1)
    ax = n.cross(d)
    if ax.Length < 1e-9:
        return cq.Location() if n.z < 0 else X180
    return cq.Location(cq.Vector(), ax, math.degrees(math.acos(max(-1, min(1, n.dot(d))))))


class Part:
    """space: F = frame of the front, T = temple space, H = head frame. sides: L, R, LR (mirrored pair) or C (one)."""

    def __init__(self, name, make, space, sides, mat, bed, note="", group="frame"):
        self.name, self.make, self.space, self.sides, self.mat, self.bed, self.note, self.group = name, make, space, sides, mat, bed, note, group


def printed(p):
    from .geom import pts_of
    inv = lean_loc(p).inverse
    c, n = wear.contact(p, 0)
    a, b = pts_of(inv, [(0, 0, 0), tuple(n)])
    pad_n = tuple(-(v - u) for u, v in zip(a, b))
    I = cq.Location()
    out = [
        Part("front_body", lambda: front.body(p), "F", "C", "ASA", I, "eye side on the bed"),
        Part("front_bezel", lambda: front.bezel(p), "F", "C", "ASA", X180, "visible face on the bed"),
        Part("temple_key", lambda: front.key(p), "F", "LR", "PA-CF", YM, "inner face on the bed, layers run along the tongue"),
        Part("carriage", lambda: carriage.carriage(p), "F", "LR", "ASA", X180, "front lip on the bed"),
        Part("slider_adapter", lambda: carriage.adapter(p), "F", "LR", "ASA", I, ""),
        Part("slider_tray", lambda: carriage.tray(p), "F", "LR", "ASA", I, ""),
        Part("camera_mount", lambda: camera.mount(p), "F", "LR", "ASA", I, "flat rear face on the bed"),
        Part("temple_left_shell", lambda: temples.shell(p, 1), "T", "L", "ASA", YP, "outer face on the bed"),
        Part("temple_left_lid", lambda: temples.lid(p, 1), "T", "L", "ASA", YM, "outer face on the bed"),
        Part("temple_right_shell", lambda: temples.shell(p, -1), "T", "R", "ASA", YP, "outer face on the bed"),
        Part("temple_right_lid", lambda: temples.lid(p, -1), "T", "R", "ASA", YM, "outer face on the bed"),
        Part("ear_tip_short", lambda: temples.tip(p, 4.0), "T", "LR", "TPU", YP, "flat on its side"),
        Part("nose_pad_S", lambda: wear.nose_pad(p, 0.0), "F", "LR", "TPU", _face_down(pad_n), "skin side on the bed"),
        Part("ear_tip_long", lambda: temples.tip(p, 12.0), "T", "LR", "TPU", YP, "flat on its side", "spare"),
        Part("nose_pad_L", lambda: wear.nose_pad(p, -1.6), "F", "LR", "TPU", _face_down(pad_n), "skin side on the bed", "spare"),
        Part("dock_clip", lambda: dock.clip(p), "T", "R", "ASA", YM, "back on the bed", "dock"),
        Part("dock_cover", lambda: dock.cover(p), "T", "R", "ASA", YM, "board side on the bed", "dock"),
        Part("dock_latch", lambda: dock.latch(p), "T", "R", "PETG", I, "on its side; the one orange part", "dock"),
        Part("plate_dummy", lambda: optics.blank(p), "P", "C", "PETG", I, "flat stand-in for the optic", "test"),
        Part("phantom_base", lambda: fixtures.phantom_base(p), "H", "C", "PLA", XM90, "", "test"),
        Part("phantom_eye", lambda: fixtures.eye_turret(p), "E", "C", "PLA", XM90, "print two", "test"),
        Part("rig_face", lambda: fixtures.rig_face(p), "F", "C", "PLA", I, "eye side on the bed", "test"),
        Part("rig_base", lambda: fixtures.rig_base(p), "F", "C", "PLA", XM90, "", "test"),
        Part("travel_gauge", lambda: fixtures.travel_gauge(p)[0], "P", "C", "PLA", I, "", "test"),
    ]
    for d in p.splay_sizes:                                                                # wider heads
        out.append(Part("temple_key_splay_%g" % d, (lambda d: lambda: front.key(type(p)(**{**p.kw, "splay": d})))(d), "F", "LR", "PA-CF", YM, "temples open %g degrees to each side" % d, "spare"))
    for d in p.cam_trims:
        nm = "camera_mount_trim_%s%g" % ("p" if d > 0 else "m", abs(d))
        out.append(Part(nm, (lambda d: lambda: camera.mount(type(p)(**{**p.kw, "cam_trim": d})))(d), "F", "LR", "ASA", I, "turns the camera by %+g degrees" % d, "spare"))
    return out


def on_bed(s, bed, right=False):
    """Print orientation, lowest point at z = 0, centred."""
    if right:
        s = mir(s)
        # a mirrored part needs the mirrored turn
        w = bed.wrapped.Transformation()
        q = w.GetRotation()
        from OCP.gp import gp_Quaternion, gp_Trsf
        t = gp_Trsf()
        t.SetRotation(gp_Quaternion(q.X(), -q.Y(), -q.Z(), q.W()))
        bed = cq.Location(t)
    s = place(s, bed)
    b = s.val().BoundingBox(0.001)
    return s.translate((-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))


def bought_parts(p, travel=0.0):
    """name -> (solid in the frame or temple space, space, mass in g or None for density, material). Left side; R mirrored."""
    P = optics.plate(p)
    fix, nut = bought.slider(p, travel)
    r0, r1 = bought.rods(p)
    tb, ts = bought.tof(p)
    out = {
        "plate_rear": (place(P, optics.rear_loc(p)), "F", None, "PMMA", "LR", 0),
        "plate_front": (place(P, optics.front_loc(p, travel)), "F", None, "PMMA", "LR", 1),
        "slider": (fix, "F", 3.2, "steel", "LR", 0),
        "slider_nut": (nut, "F", 0.3, "steel", "LR", 1),
        "rod_upper": (r0, "F", None, "steel", "LR", 0),
        "rod_lower": (r1, "F", None, "steel", "LR", 0),
        "spring": (bought.spring(p, travel), "F", 0.03, "steel", "LR", 2),
        "magnet": (bought.magnet(p, travel), "F", None, "steel", "LR", 1),
        "camera": (camera.module(p), "F", 0.30, "module", "LR", 0),
        "ir_filter": (camera.filt(p), "F", 0.02, "acrylic", "LR", 0),
        "led_a": (bought.led(p, 0), "F", 0.005, "led", "LR", 0),
        "led_b": (bought.led(p, 1), "F", 0.005, "led", "LR", 0),
        "hall": (bought.hall(p), "F", 0.002, "ic", "LR", 0),
        "tof": (tb, "F", 0.07, "ic", "C", 0),
        "tof_stiffener": (ts, "F", None, "FR4", "C", 0),
        "cell": (bought.cell(p), "T", p.cell_mass, "cell", "LR", 0),
        "core": (bought.core(p), "T", 1.6, "board", "R", 0),
    }
    f, b, t = bought.flex(p, 1)
    out["flex_flat"] = (f, "F", None, "flex", "LR", 0)
    out["flex_camera_flap"] = (camera.flap(p), "F", 0.06, "flex", "LR", 0)
    out["flex_bend"] = (b, "F", None, "flex", "LR", 0)
    ti = temple_loc(p).inverse
    out["flex_tail_left"] = (place(t, ti), "T", None, "flex", "L", 0)
    out["flex_tail_right"] = (place(bought.flex(p, -1)[2], ti), "T", None, "flex", "R", 0)
    for s, n in ((1, "left"), (-1, "right")):                                        # small parts and stiffeners of the routed board
        a, t, c, u = bought.flex_parts(p, s)
        if a:
            out["flex_parts_" + n] = (a, "F", 0.08, "ic", n[0].upper(), 0)
        if t:
            out["flex_tail_parts_" + n] = (t, "T", 0.1, "ic", n[0].upper(), 0)
        if u:
            out["flex_flap_parts_" + n] = (u, "F", 0.01, "ic", n[0].upper(), 0)
        if c and s > 0:
            out["flex_camera_stiffener"] = (c, "F", None, "FR4", "LR", 0)
    for i, (x, y) in enumerate(p.screws[:2]):
        out["screw_bezel_%d" % i] = (bought.screw(x, y, p.z_rear + 0.02, 6.0), "F", None, "steel", "C" if i == 0 else "LR", 0)
    out["screw_camera"] = (bought.screw(p.screws[2][0], p.screws[2][1], p.z_rear - 1.63, 8.0), "F", None, "steel", "LR", 0)
    out["cover_window"] = (front.cover_window(p), "F", None, "PMMA", "LR", 0)
    k = math.tan(math.radians(p.splay))
    for i, (y, z) in enumerate(front.key_screws(p)):
        xs = p.x_out - 4.75 - p.x_t + z * k + p.key_sink[i]
        out["screw_key_%d" % i] = (bought.screw(xs, y, z, 4.0, (1, 0, 0)), "T", None, "steel", "LR", 0)
    y, z = p.lid_screw
    out["screw_lid"] = (bought.screw(-p.t_w / 2 + 0.02, y, z, 5.0, (1, 0, 0)), "T", None, "steel", "LR", 0)
    return out


def to_head(p, s, space):
    if space == "F":
        return place(s, lean_loc(p))
    if space == "T":
        return place(s, lean_loc(p) * temple_loc(p))
    return s
