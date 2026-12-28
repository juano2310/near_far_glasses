"""Near Far, all mechanical dimensions in one place. Units: mm, degrees, grams. Head frame of docs/SPEC.md section 3:
X = wearer's left, Y = up, Z = forward, origin midway between the corneas. Front parts are modelled in the un-leaned
frame plane. Everything is modelled for the LEFT eye (+X); the right side is the mirror image."""
import math

import numpy as np


class P:
    # ---- wearer ------------------------------------------------------------------------------------------------------
    pd = 63.0             # pupillary distance
    lean = 8.0            # pantoscopic lean of the front, about X through (0, 0, lean_z)
    lean_z = 14.0
    splay = 4.0           # temples open outward behind the front, per side
    droop = 5.0           # temples fall towards the ears, against the horizontal (13 degrees against the frame normal)
    eye_rot = 13.5        # corneal apex to centre of rotation

    # ---- Alvarez plate (one optic, four times) -------------------------------------------------------------------------
    pl_a, pl_b, pl_n = 21.5, 14.8, 2.4      # outline superellipse half axes and exponent
    pl_A = 8.493e-4       # cubic coefficient, 1/mm^2: 2.5 D at 3.0 mm
    pl_D = 0.1191         # linear term: smallest thickness spread over the outline
    pl_q = (0.0, 0.0, 0.0)                  # optional quintic terms x^5, x^3 y^2, x y^4 (surface B: see SURFACE_B)
    pl_t0 = 1.85          # centre thickness
    pl_nd = 1.4906        # PMMA, 589 nm
    pl_gap = 0.70         # gap between the cubic faces at zero travel
    tr_far, tr_near = -0.3, 3.3             # carriage travel, + = nasal = plus power

    # ---- optical opening: seat of the rear plate and the clear field of the printed border -------------------------------
    ap_a, ap_b, ap_n = 17.8, 13.4, 2.4      # superellipse, half axes: opening in the printed border, limits the field
    bo_a, bo_b = 17.1, 12.2                 # opening in the body: nearer to the eye, so it can be smaller without cutting the field

    # ---- visual lens: clear cover window, gloss black border printed on its inner face -------------------------------------
    ln_x0, ln_x1 = -22.0, 25.5              # nasal and temporal edge, from the eye centre (9.5 and 57 at PD 63)
    ln_y0, ln_y1 = -16.8, 16.4
    ln_cut = (2.2, 2.2, 6.6, 8.8)           # 45 degree cuts: upper nasal, upper temporal, lower temporal, lower nasal (1 : 1 : 3 : 4)
    ln_t = 1.0            # PMMA, cast
    ln_fit = 0.20         # gap to the bezel, per side: still fits when the ASA shrinks by 0.5 %
    ln_ledge = 0.8        # width of the bonding ledge behind the window (1.0 with the gap)
    ln_ledge_t = 0.45

    # ---- z stack of the front (frame plane) ------------------------------------------------------------------------------
    z_rear = 12.0         # eye-side face
    skin = 1.0            # rear skin of the body
    z_seat = 14.0         # flat face of the rear plate
    lip = 0.4             # carriage lip in front of the moving plate
    z_bz = 19.1           # rear face of the bezel
    flex_t = 0.12

    # ---- outline of the front -------------------------------------------------------------------------------------------
    y_top, y_bot = 25.0, -20.3
    x_out_e = 40.8        # outer face of the temple, measured from the eye centre (72.3 at PD 63)
    x_rim_e = 29.0        # outer edge of the rim beside the lens
    y_end = 10.2          # underside of the end piece, runs on into the underside of the temple
    c_low = 72.5          # lower temporal edge: x - y at PD 63, 3.6 mm outside the lens and just outside the camera mount
    y_apex = -4.3         # underside of the bridge
    wall = 1.1            # side wall of the body
    gap = 0.5             # shadow gap where parts meet
    ch_front = 0.7        # 45 degree chamfer, bezel edge
    ch_rear = 1.0         # 45 degree chamfer, body edge on the eye side
    fit = 0.15            # clearance per side between printed parts that locate each other

    # ---- carriage ------------------------------------------------------------------------------------------------------
    bond = 0.20           # adhesive gap around the plate edge, and the room to align the front plate
    ring = 0.9            # ring wall
    post_gap = 0.20       # the same for the rear plate between its four posts
    z_ring0 = 17.05       # rear face of the ring: clears the thick edge of the rear plate (16.79) by 0.25
    rod_d = 1.0           # guide rods, stainless or music wire
    rod_bore = 1.06       # finished bore (ream with a 1.05 drill)
    rod_y, rod_z = 16.4, 17.6               # upper rod axis; the lower rod is at -rod_y
    rod_top = (-21.3, 18.7)                 # ends of the upper rod, from the eye centre (40 mm)
    rod_bot = (-10.3, 3.7)                  # ends of the lower rod (14 mm)
    rod_stop, rod_end = 0.8, 0.10           # wall behind a rod end, and the gap to it: rods are cut by hand
    bush_n, bush_t, bush_w = -6.5, 13.5, 3.0     # bushings on the upper rod: nasal, temporal, width
    fork_x, fork_w = -3.0, 4.0              # fork on the lower rod
    fin_x, fin_w = 0.3, 1.6                 # drive fin that the slider adapter holds
    mag_x, mag_y, mag_z = -8.9, 18.4, 15.3  # magnet centre at far, from the eye centre; rear face at mag_z
    mag_d, mag_h = 2.0, 1.0
    spring = (0.2, 2.0, 13.0)               # wire, outer diameter, free length

    # ---- bought: 5 mm planetary slider (loose data, measure yours) ----------------------------------------------------------
    sl_d = 5.0            # motor diameter
    sl_motor = 12.4       # motor plus gearbox length (12.1..12.7)
    sl_len = 30.9         # overall length (30.4..30.9)
    sl_stroke = 8.0
    sl_tab_w, sl_tab_t = 4.0, 0.8           # slider tab: width along X and thickness (ASSUMED)
    sl_tab_z = 15.0       # tab plane, mounted on the eye side of the screw (ASSUMED)
    sl_y, sl_z = 20.5, 16.5
    sl_nut_e = 4.5        # slider tab centre at far, from the eye centre
    sl_x1_e = 26.0        # wire end of the motor, from the eye centre (57.5 at PD 63)
    sl_mass = 3.5
    tray_t = 0.6          # floor of the slider tray

    # ---- eye camera, HM01B0-MNA-00FT870 (Himax datasheet, figure 2.1), pose from hardware/front/gen/camgeom.py ----------------
    cam_ep = (14.0, -13.8, 11.0)            # entrance pupil, from the eye centre
    cam_aim = (0.0, 0.0, -3.6)              # iris
    cam_roll = 33.0       # extra roll about the optical axis: lets one fold of the flex reach the connector
    cam_head = 5.0        # square holder
    cam_ep_depth = 0.86   # entrance pupil below the lens top (datasheet: start of the optical field)
    cam_h = 3.27          # lens top to steel plate
    cam_conn = 10.0       # lens axis to connector centre
    cam_end = (4.5, 7.5)  # connector end of the module: along the tail, across it
    cam_flap = (4.8, 8.6) # flex flap with the receptacle: along the tail, across it
    cam_mate = 0.80       # mated height of the connector, nominal
    cam_mates = (0.70, 0.80)                # range that body and mount accept
    cam_wall = 0.8
    cam_fit = 0.12        # per side around the head
    filt = 0.8            # room for the 850 nm IR-pass filter, 5 x 5 mm
    cam_rim = 0.6
    cam_trim = 0.0        # tilt of the camera about the fold direction, degrees, + = looks higher. Other mounts, same body
    cam_trims = (-3.0, 3.0)                 # spare mounts
    cam_ear = (9.0, -17.3)                  # the one screw of the camera mount; it goes on into the bezel
    fold_c = 62.44        # fold line of the camera flap: x - y at PD 63

    # ---- LEDs, ToF, Hall ---------------------------------------------------------------------------------------------------
    led = ((11.1, 1.5), (13.5, -8.5))       # VSMY1850X01, X for the left eye at PD 63
    tof = (0.0, 12.5)
    tof_tilt = 5.0        # degrees down from the frame normal
    tof_size = (6.4, 3.0, 1.5)
    tof_port = (12.2, 7.2)                  # port in the bezel: width, lower edge y; the upper edge is the shadow line of the brow
    tof_cut = (0.8, 1.2)                    # corner cuts, upper and lower
    hall = (24.2, 18.4)

    # ---- temples ---------------------------------------------------------------------------------------------------------
    t_h, t_w = 14.4, 7.8  # outside height and thickness
    t_wall = 1.0
    t_lid = 1.0
    t_ch = 1.0            # long 45 degree chamfers, outer face; the front carries the same cut
    t_len = 97.5          # front plane to the end of the shell
    # CORE and flex tail, from boards.json: distance s from the fold line is z = 0.79 - s in temple space
    fold_r = 1.2          # inside radius of the fold (boards.json v5)
    fold_s0 = 0.79
    tail_x = -2.13        # middle of the flex tail: |x| = 66.27
    core = (10.4, 29.0, 0.8)
    core_s0 = 17.1        # front edge of CORE
    core_stack = 1.5      # flex to CORE medial face
    core_med, core_lat = 1.5, 1.4           # component height
    cell = (5.0, 12.0, 35.0)                # 501235
    cell_s0 = 52.1
    cell_mass = 4.0
    key_t = 2.3           # tongue of the temple key
    key_l = 12.5
    key_c = 0.10          # room of the tongue in the slot of the body, per side
    key_sink = (0.40, 0.75)                 # screw heads below the face of the key: more thread in the shell
    key_free = 1.9        # screw holes of the key: the pilot holes of the shell lie key_pull further back, so the screws
    key_pull = 0.15       # draw the joint together
    splay_sizes = (6.0, 7.0)                # further keys for wider heads
    tip_t = 5.3           # thickness of the ear tip and its stem
    tip_h = 11.0          # height at the end of the shell: the lower edge rises over the last 10 mm
    tip_e = 6.6           # height at the end of the ear tip
    stem = (0.2, 6.0)     # y range of the stem inside the shell
    lid_screw = (3.0, -92.6)                # y, z along the temple
    reset_d = 1.2         # pin hole to CHIP_PU and GND, in the middle of the lower 45 degree edge (1.41 wide)

    # ---- screws (one size: M1.6 countersunk) ------------------------------------------------------------------------------
    s_d, s_head, s_free, s_pilot = 1.6, 3.0, 1.75, 1.35
    boss = 3.8
    bz_screws = ((0.0, 2.5), (-12.3, -17.3), (9.0, -17.3))                   # centre line; then from the eye centre: nasal, and through the camera mount
    hooks = ((-16.5, 6.0), (31.0, 6.0))     # hooks of the bezel under the top wall: x from the eye centre, width
    nose_pegs = ((7.4, -6.6), (15.3, -14.5))                                 # left side, PD 63

    mark_front = 10.0     # filled Risso Design mark debossed 0.4 mm on the eye side of the bridge (0 = off)

    # ---- print ------------------------------------------------------------------------------------------------------------
    rho = {"ASA": 1.07, "PA-CF": 1.06, "TPU": 1.21, "PMMA": 1.18, "steel": 7.85, "flex": 1.9, "FR4": 1.9, "PLA": 1.24}

    def __init__(self, **kw):
        self.kw = kw
        for k, v in kw.items():
            if not hasattr(P, k):
                raise KeyError(k)
            setattr(self, k, v)
        self.derive()

    def derive(self):
        self.E = self.pd / 2
        dE = self.E - 31.5
        self.cam_stack = 2.36 + self.cam_mate                         # entrance pupil to the middle of the flap
        self.dE = dE                                                  # everything beside the bridge moves with the eye
        self.x_out = self.E + self.x_out_e
        self.x_t = self.x_out - self.t_w / 2                         # temple centre
        self.t_lean = self.lean + self.droop                         # temple axis against the frame normal
        self.key_back = 3.1 * math.tan(math.radians(max(0.0, self.splay - type(self).splay)))        # a wider key sets the same temple back, so that its front does not dig into the body
        self.y_t = self.y_top - self.t_h / 2 / math.cos(math.radians(self.t_lean))
        self.y_end = 2 * self.y_t - self.y_top                       # flush with the underside of the temple
        self.x_rim = self.E + self.x_rim_e
        self.fold_x = self.x_t + self.tail_x - self.flex_t / 2 - self.fold_r        # where the flat part of the flex ends
        self.y_brow = self.ln_y1 + self.ln_fit + self.gap / 2         # shadow line under the brow: lenses and sensor port hang from it
        self.z_ln = self.z_bz + self.ln_ledge_t                      # inner face of the cover window
        self.z_front = self.z_ln + self.ln_t
        self.z_skin = self.z_rear + self.skin
        self.z_flat2 = self.z_seat + 2 * self.pl_t0 + self.pl_gap    # flat face of the moving plate
        self.z_lip = self.z_flat2 + self.lip
        self.cam = np.array([self.E + self.cam_ep[0], self.cam_ep[1], self.cam_ep[2]])
        aim = np.array([self.E + self.cam_aim[0], self.cam_aim[1], self.cam_aim[2]])
        d = aim - self.cam
        d = d / np.linalg.norm(d)                                     # optical axis, towards the eye
        self.cam_tilt0 = math.acos(-d[2])
        u = np.array([d[1], -d[0], 0.0]) / math.hypot(d[0], d[1])
        a = math.radians(self.cam_trim)                               # trim: turn about the fold direction through the pupil
        d = d * math.cos(a) + np.cross(u, d) * math.sin(a) + u * u.dot(d) * (1 - math.cos(a))
        self.cam_d = d
        n = -self.cam_d
        u = np.array([-n[1], n[0], 0.0])
        self.cam_u = u / np.linalg.norm(u)                            # where the module plane meets the frame plane
        self.cam_tiltang = math.acos(n[2])
        f0 = np.array([self.cam_u[1], -self.cam_u[0], 0.0])
        self.cam_w = f0 * math.cos(self.cam_tiltang) - np.array([0, 0, 1.0]) * math.sin(self.cam_tiltang)   # steepest way down in the module plane
        a = math.radians(self.cam_roll)
        self.cam_t = math.cos(a) * self.cam_u + math.sin(a) * self.cam_w                                    # tail direction
        self.leds = [(x + dE, y) for x, y in self.led]
        self.pegs = [(x + dE, y) for x, y in self.nose_pegs]
        self.hall_x = self.hall[0] + dE
        self.notch_c = self._notch()
        self.screws = [self.bz_screws[0]] + [(self.E + x, y) for x, y in self.bz_screws[1:]]
        x, y = self.screws[1]                                         # keep the nasal boss clear of the 45 degree wall
        self.screws[1] = (max(x, -y - self.notch_c + (self.wall + self.fit + 1.7) * math.sqrt(2)), y)

    # outline helpers ------------------------------------------------------------------------------------------------------
    def se(self, off=0.0, n=96, cx=0.0, cy=0.0):
        """Points of the plate outline, moved outward by off along the normal."""
        th = np.linspace(0, 2 * math.pi, 7201)
        c, s = np.cos(th), np.sin(th)
        r = ((np.abs(c) / self.pl_a) ** self.pl_n + (np.abs(s) / self.pl_b) ** self.pl_n) ** (-1 / self.pl_n)
        x, y = r * c, r * s
        L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])       # equal steps along the edge
        th = np.interp(np.linspace(0, L[-1], n, endpoint=False), L, th)
        c, s = np.cos(th), np.sin(th)
        r = ((np.abs(c) / self.pl_a) ** self.pl_n + (np.abs(s) / self.pl_b) ** self.pl_n) ** (-1 / self.pl_n)
        x, y = r * c, r * s
        gx = np.sign(x) * (np.abs(x) / self.pl_a) ** (self.pl_n - 1) / self.pl_a
        gy = np.sign(y) * (np.abs(y) / self.pl_b) ** (self.pl_n - 1) / self.pl_b
        g = np.hypot(gx, gy)
        return np.column_stack([x + off * gx / g + cx, y + off * gy / g + cy])

    def _notch(self):
        """The 45 degree nose cut: |y| - x of the outer line, just outside the carriage at the end of its near travel."""
        q = self.se(self.bond + self.ring, 720, self.E - self.tr_near)
        lo = q[q[:, 1] < 0]
        return -(np.min(lo[:, 0] + lo[:, 1]) - (0.35 + self.wall) * math.sqrt(2))

    def outline(self):
        """Outer polygon of the front, left half (x >= 0), from the top centre clockwise."""
        X, R, c = self.x_out, self.x_rim, self.t_ch
        ye, yb, n = self.y_end, self.y_bot, self.notch_c
        k = self.c_low + self.dE
        j = R + 4.0                                                   # the end piece steps down to the rim with a 45 degree jog
        a = max(-self.y_apex - n, 0.6)
        ya = -(a + n)
        return [(0, self.y_top), (X - c, self.y_top), (X, self.y_top - c), (X, ye + c), (X - c, ye), (j, ye), (R, ye - (j - R)), (R, R - k), (yb + k, yb), (-yb - n, yb), (a, ya), (0, ya)]

    def outline_full(self):
        h = self.outline()
        return h + [(-x, y) for x, y in reversed(h) if x > 0]

    def lens(self, off=0.0, cx=None):
        """Visual lens, moved outward by off (corner cuts keep their angle)."""
        cx = self.E if cx is None else cx
        x0, x1, y0, y1 = cx + self.ln_x0 - off, cx + self.ln_x1 + off, self.ln_y0 - off, self.ln_y1 + off
        a, b, c, d = (q + off * (2 - math.sqrt(2)) for q in self.ln_cut)
        return [(x0 + a, y1), (x1 - b, y1), (x1, y1 - b), (x1, y0 + c), (x1 - c, y0), (x0 + d, y0), (x0, y0 + d), (x0, y1 - a)]

    def aperture(self, off=0.0, n=128, cx=None, body=False):
        """Optical opening (superellipse) of the printed border, or of the body."""
        cx = self.E if cx is None else cx
        keep = self.pl_a, self.pl_b, self.pl_n
        self.pl_a, self.pl_b, self.pl_n = (self.bo_a, self.bo_b, self.ap_n) if body else (self.ap_a, self.ap_b, self.ap_n)
        q = self.se(off, n, cx)
        self.pl_a, self.pl_b, self.pl_n = keep
        return q

    # plate thickness --------------------------------------------------------------------------------------------------------
    def t(self, x, y):
        a, b, c = self.pl_q
        return self.pl_t0 + self.pl_A * (x ** 3 / 3 + x * y * y) - self.pl_D * x + a * x ** 5 + b * x ** 3 * y ** 2 + c * x * y ** 4


SURFACE_B = (-6.232e-08, -3.930e-07, -3.458e-07)      # found by optics_check.py --optimise: halves the error away from the centre

DEFAULT = P()

# Two more fits that check.py --fits builds and tests: a wide face, and a narrow face with a smaller lens plate
WIDE = dict(pd=68.0)
NARROW = dict(pd=58.0, pl_a=19.6, pl_b=14.2, ap_a=15.8, ap_b=12.8, bo_a=15.2, bo_b=11.8, tof_port=(11.4, 7.2), ln_x0=-20.0, ln_x1=25.0, rod_top=(-19.7, 18.7), rod_bot=(-9.1, 4.9), fork_x=-1.7)

if __name__ == "__main__":
    p = DEFAULT
    print("notch_c", p.notch_c, "\noutline", [tuple(round(float(v), 2) for v in q) for q in p.outline()])
    print("cam d,u,w,t", p.cam_d.round(3), p.cam_u.round(3), p.cam_w.round(3), p.cam_t.round(3))
    # height of the rear plate where the ring passes over it
    m = 0
    for tr in np.linspace(p.tr_far, p.tr_near, 13):
        for off in (p.bond, p.bond + p.ring / 2, p.bond + p.ring):
            q = p.se(off, 360, -tr)
            ins = (np.abs(q[:, 0]) / p.pl_a) ** p.pl_n + (np.abs(q[:, 1]) / p.pl_b) ** p.pl_n <= 1
            m = max(m, np.max(p.t(q[ins, 0], q[ins, 1]), initial=0))
    print("rear plate under the ring, max z", p.z_seat + m, "ring at", p.z_ring0)
    e = p.se(0, 360)
    te = p.t(e[:, 0], e[:, 1])
    print("edge thickness", te.min(), te.max(), "front plate edge rear z", p.z_flat2 - te.max(), p.z_flat2 - te.min(), "z_lip", p.z_lip)
    # coverage of the optical opening by both plates
    from shapely.geometry import Polygon
    w = Polygon(p.aperture(0, 720, 0))
    for tr in (p.tr_far, 0, p.tr_near):
        q = Polygon(p.se(0, 720, -tr))
        print("aperture margin at", tr, round(w.exterior.distance(q.exterior), 2), q.contains(w))
    print("temple centre y", p.y_t, "y_end", p.y_end, "z_front", p.z_front, "x_rim", p.x_rim)
