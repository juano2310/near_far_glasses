"""Near Far Rev B, mechanical dimensions in one place. Units: mm, degrees. Head frame as in Rev A: X = wearer's left,
Y = up, Z = forward, origin midway between the corneas. The front is modelled in the un-leaned frame plane, for the LEFT eye;
the right side is the mirror image. Rev B: fixed prescription lens in front, a slot for a switched liquid crystal cell behind it."""
import math


B4 = dict(bc=4.0, depth=7.8)               # the front for ordinary lenses: base curve 4, what a lab picks by itself


class B:
    # ---- wearer -----------------------------------------------------------------------------------------------------------
    pd = 59.0
    lean, lean_z = 8.0, 14.0     # pantoscopic lean of the front
    splay, droop = 5.0, 5.0      # temples: outward per side, and down against the horizontal
    oc_drop = 4.0                # optical centre below the pupil: 1 mm for every 2 degrees of lean

    # ---- lens shape: flat-top navigator, A 51, B 36, 18 between the lenses ----------------------------------------------------
    ln_x0, ln_A, ln_top, ln_B = 9.0, 51.0, 15.0, 36.0
    ln_cut = (2.5, 3.0, 6.5, 11.0)           # 45 degree cuts: upper nasal, upper temporal, lower temporal, lower nasal
    ln_slant = (4.0, 6.5)                    # nasal and temporal edge lean towards the middle, top to bottom
    ln_r = 1.5                               # corner radius

    # ---- prescription lens (ordered from an optician, see docs/rev_b.md) --------------------------------------------------------
    bc = 2.0              # front base curve, dioptres at index 1.530: the flatter, the thinner the front
    ct = 1.5              # centre thickness
    n_lens = 1.586        # polycarbonate
    rx_mean, rx_max = -1.5, -2.0            # design range: a typical lens (pictures, weights), and the strongest meridian the frame has room for
    apex_in = 0.25        # front vertex below the face of the frame
    lens_fit = 0.15       # pocket around the lens edge, per side
    lip = 0.9             # the front lip covers this much of the lens edge
    gasket = 0.5          # foam between the lens and the ring

    # ---- liquid crystal cell (placeholder until a supplier fixes it) --------------------------------------------------------------
    cell_t = 1.6          # the slot takes up to this
    cell_fit = 0.15
    cell_rmax = 25.5      # corners of the cell stay inside this radius about the lens middle: the lens comes close there
    lc_d, lc_off = 30.0, (-2.0, -5.0)        # active zone: diameter, centre from the pupil (in and down, for reading)

    # ---- outline of the front ------------------------------------------------------------------------------------------------
    W2 = 70.0             # half width
    y_top = 21.0
    rim = 2.8             # rim beside and under the lens
    rim_n = 1.0           # more rim on the nose side: room for screws and the camera
    y_apex, nose_w = 6.5, 4.0                # underside of the bridge, half width of its flat
    out_r = 0.5

    # ---- depth -----------------------------------------------------------------------------------------------------------------
    z_rear = 12.0         # eye-side face
    depth = 6.5
    skin = 1.2            # front skin over the cavities
    plate_t = 1.0         # rear plate
    plate_in = 0.9        # the plate sits this far inside the outline
    wall = 1.2            # outline to cavity
    wall_ln = 0.9         # lens pocket to cavity
    top_ch = 2.0          # 45 degree facet along the top front edge: the line of light
    corner = 4.0          # 45 degree cut where the front meets a temple (plan view)
    ring_w, ring_lip, ring_lip_w = 1.2, 0.5, 0.7     # ring behind the lens: wall, rear lip thickness, lip overlap on the cell

    # ---- depth sensor port: the outline of the Risso mark, a square with one cut corner ---------------------------------------------
    port = (8.4, 7.0, 2.4, 14.3)             # width, height, cut, centre y
    tof = (6.4, 3.0, 1.5)
    tof_tilt = 5.0

    # ---- hinge -----------------------------------------------------------------------------------------------------------------
    kn_d, pin_d = 4.0, 1.5
    tab = 1.95            # height of each hinge tab. Two short pins, so that the flex passes through the axis between them
    kn_gap = 0.2
    shadow = 0.5          # gap between the front and the temple

    # ---- screws: M1.6 countersunk, as Rev A --------------------------------------------------------------------------------------
    s_head, s_free, s_pilot, boss = 3.0, 1.75, 1.35, 3.4
    snaps = (30.0, 41.0)                     # snaps of the ring on the lower lens edge, x
    
    # ---- eye camera (HM01B0 module) behind the outer rim, below the end piece. The nose wing was tried first: from there the lower
    # lid covers the pupil when the wearer reads, and the tracker loses it (docs/rev_b.md, "Where the eye cameras sit")
    cam_ep = (26.5, -8.3, 9.3)               # entrance pupil, from the cornea of the left eye
    cam_aim = (0.0, 0.0, -3.6)               # iris
    cam_psi = 4.0                            # tail: this far from "straight up" towards the back, in the plane of the module
    cam_head, cam_h, cam_ep_depth = 5.0, 3.27, 0.86
    cam_conn, cam_end, cam_stack = 10.0, (4.5, 7.5), 3.16                  # lens axis to connector, connector end of the tail, pupil to the middle of the flex
    flap = ((5.5, -4.0), (5.45, -0.4), (3.7, 4.05), (-3.05, 4.05), (-3.05, -3.6), (-2.5, -4.0))      # corners of the flap of the flex round the middle of the receptacle: along the tail, along the rows
    cam_fit, cam_wall, cam_rim, filt = 0.12, 0.8, 0.6, 0.8
    pod_screws = ((66.2, 4.0), (55.2, -14.7))
    root_t = 1.9          # thickness of the roots of the hinge tabs
    led = ((-18.6, 4.0), (-17.2, -5.0))      # the two IR LEDs on the nasal rim, from the pupil of the left eye (x outwards)
    z_led = 11.2
    z_flex = 14.0                            # middle of the flex in the front: just ahead of the roots of the hinge tabs

    pad_t = 1.0           # stick-on silicone pad on the nose face of the wing: the common 7 x 16 x 1 mm size
    pad_y = -10.5         # height of the pad middle
    nose_L = 1.8          # nose piece L: pad faces this much further from the average nose, for a nose 3 mm further forward
    pad_a, pad_b = 8.2, 3.7                  # half length and half width of the pad face
    base_t = 0.6          # base of the wing
    arm_t = 1.2           # cover of the flex branch along the nasal rim
    arm_top = 9.0         # the arm of the nose piece ends here, below the bridge
    br_w = 2.0            # width of the LED branch of the flex

    def __init__(self, **kw):
        for k, v in kw.items():
            if not hasattr(B, k):
                raise KeyError(k)
            setattr(self, k, v)
        self.E = self.pd / 2
        self.z_front = self.z_rear + self.depth
        self.z_plate = self.z_rear + self.plate_t
        self.z_skin = self.z_front - self.skin
        self.z_gus = 15.6                                 # floor of the camera bay
        # lens: box centre, spheres
        self.cx = self.ln_x0 + self.ln_A / 2
        self.cy = self.ln_top - self.ln_B / 2
        self.Rf = 530.0 / self.bc
        f_front = (self.n_lens - 1) * 1000 / self.Rf
        self.Rb_mean = (self.n_lens - 1) * 1000 / (f_front - self.rx_mean)
        self.Rb_max = (self.n_lens - 1) * 1000 / (f_front - self.rx_max)
        self.z_apex = self.z_front - self.apex_in
        self.z_bv = self.z_apex - self.ct                 # back vertex
        self.oc = (self.E, -self.oc_drop)                 # optical centre of the prescription lens
        self.z_cell0 = self.z_rear + self.ring_lip
        self.z_cell1 = self.z_cell0 + self.cell_t
        # temples (Rev A shell, see model.temple_params)
        self.t_h, self.t_w = 14.4, 7.8
        self.t_lean = self.lean + self.droop
        self.x_t = self.W2 - self.t_w / 2
        self.y_t = self.y_top - self.t_h / 2 / math.cos(math.radians(self.t_lean))
        self.end_h = self.t_h / math.cos(math.radians(self.t_lean))
        self.y_end = self.y_top - self.end_h
        # the rake runs from the underside of the end piece to the rim corner where the lower temporal cut begins
        st, H = self.ln_slant[1], self.ln_B - self.ln_cut[1] - self.ln_cut[2]
        n1 = (H / math.hypot(H, st), -st / math.hypot(H, st))
        n2 = (math.sqrt(0.5), -math.sqrt(0.5))
        m = 1 + n1[0] * n2[0] + n1[1] * n2[1]
        tx, ty = self.ln_x0 + self.ln_A - st, self.ln_top - self.ln_B + self.ln_cut[2]
        self.rake_end = (tx + self.rim * (n1[0] + n2[0]) / m, ty + self.rim * (n1[1] + n2[1]) / m)
        self.rake_k = (self.y_end - self.rake_end[1]) / (self.W2 - self.rake_end[0])
        # hinge axis: vertical in the frame plane, at the inner face of the temple
        self.x_h = self.W2 - self.t_w + self.kn_d / 2
        self.z_h = self.z_rear - self.shadow - self.kn_d / 2
        y0, y1 = self.y_end + 0.4, self.y_top - 0.4
        t, g = self.tab, self.kn_gap
        self.kn_front = ((y0, y0 + t), (y1 - t, y1))                          # tabs of the front
        self.kn_temple = ((y0 + t + g, y0 + 2 * t + g), (y1 - 2 * t - g, y1 - t - g))     # tabs of the temple, inside them
        self.pass_y = (self.kn_temple[0][1] + 0.15, self.kn_temple[1][0] - 0.15)          # free for the flex
        self.bay = (60.2, self.kn_front[0][1] + 0.7, self.W2 - self.wall, self.kn_front[1][0] - 0.7)   # cavity of the end piece: x0, y0, x1, y1
        # screws of the rear plate: bridge (beside the port), end pieces
        self.plate_screws = [(0.0, 7.95), (67.1, 18.6), (-67.1, 18.6)]
        # lower nasal land: between the lens cut (x + y = k_cut) and the nose flank of the frame (x + y = k_flank)
        sn, l4, un = self.ln_slant[0], self.ln_cut[3], self.ln_cut[0]
        T = (self.ln_x0 + sn, self.ln_top - self.ln_B + l4)                    # lens corner between nasal edge and lower nasal cut
        self.k_cut = T[0] + T[1]
        self.k_flank = self.k_cut - (self.rim + self.rim_n) * math.sqrt(2)
        Hn = self.ln_B - un - l4
        a1, b1 = -Hn / math.hypot(Hn, sn), -sn / math.hypot(Hn, sn)            # outward normal of the nasal edge
        self.n_nasal = (a1, b1)
        c1 = a1 * T[0] + b1 * T[1] + self.rim + self.rim_n
        y0 = (c1 - a1 * self.k_flank) / (b1 - a1)
        self.land0 = (self.k_flank - y0, y0)                                   # upper corner of the land, on the frame edge
        self.land_len = (self.ln_top - self.ln_B - self.rim - y0) * -math.sqrt(2)
        self.cam_c = (self.E + self.cam_ep[0], self.cam_ep[1], self.cam_ep[2])
        self.wing_screws = [(9.35, 0.0), (11.0, -9.6)]                          # nose side of the nasal rim; the branch with the LEDs runs beside them, along the lens
        self.leds = [(self.E + x, y) for x, y in self.led]

    def land(self, t, r):
        """Point on the lower nasal land: t along the nose flank, down and out from its upper corner; r from the frame edge towards the lens."""
        k = math.sqrt(0.5)
        return (self.land0[0] + t * k + r * k, self.land0[1] - t * k + r * k)
