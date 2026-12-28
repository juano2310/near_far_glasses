# Requests from mechanics (CAD) to the board owner

Head frame coordinates as in SPEC section 2 and 3 (seen from the front, +x = wearer's left, +y = up). Everything is mirrored left and right unless a side is named. "front" = away from the face.

Status words: MUST = the body does not close without it. WANT = I can live with another answer, tell me through boards.json.

## R1. FRONT flex: temple tails droop 8 degrees (MUST)
The front leans 8 deg, the temples are level. Folded 90 deg back at x = +-66, a tail drawn along x would climb 6 mm over its length and hit the temple roof.
Draw the tails outward **and down**: direction (+-cos 8 deg, -sin 8 deg) from the fold line. The tail centreline passes y = +9.5 at x = +-66. The fold line itself stays vertical. Tail width stays 12 mm. Everything on the tail (J1 plug, battery pads, PTC) turns with it.

## R2. FRONT flex: keep these places empty (MUST)
Two bezel screws pass beside the flex: keep the flex outside x 61.0..66 for y > 16.8 (screw boss at (+-63.4, 20.0), radius 2.1) and outside a 2.6 mm radius around (0, +2.5).
Nothing taller than the bare flex on the **front face** in x 26..59, y 16.6..23.6: the slider tray lies there. Solder joints from vias are fine, components are not.

## R3. Motor orientation, motor pads and Hall sensors (MUST, this settles an open point in the SPEC)
- The motors sit at the **temporal** end, screw and nut towards the nose. Motor body x 45..57.5, wires leave at x = 57.5.
- Motor pads, 4 per side, front face: a column at x = +-59.6, from y = 13.0 to y = 17.5 (1.5 mm pitch), pads 1.0 x 1.6 mm (long side along x).
- Hall sensors go **nasal** of the slider, away from the motor magnets: DRV5032 centred at (+-24.2, +18.4), front face. The magnet passes over it 2 mm in front. Keep parts taller than 1.2 mm out of x 17.5..26, y 16.6..20.5. With this position the output is ON in the whole far part of the travel and OFF in the near part, so the firmware always knows which way home is.

## R4. Tongues (WANT)
The rear face of the flex lies flat on the inner skin of the front (z = 13.0). Parts on the rear face need a pocket, so please: only the LEDs on the rear face. The 220 ohm resistors and any other parts of the tongues and of the bridge tab on the **front** face, 0.6 mm high or less (the rear lens plate starts 0.85 mm in front of the flex).

## R5. ToF (WANT)
FR4 stiffener behind the VL53L5CX, 8.0 x 5.0 mm, 0.3 mm thick or less. Optical port in the bezel: 10.6 x 7.6 mm centred on the module. Capacitors outside it or under 0.6 mm.

## R6. CORE (WANT)
- J1 on the **lateral** face of CORE, plug on the rear face of the flex tail (after folding, the rear face looks at the nose side). USB pads on the medial face. The other way round also fits, tell me in boards.json: `"J1": {"face": "lateral" | "medial"}`.
- Leave 0.5 mm along both long edges free of parts on both faces: the board sits in rails.
- Button: a **side-press** switch at the top long edge, in the front half, gives a flush button on the roof of the temple. If it has to be a top-press switch, put it on the medial face (it then works through the inner lid).
- USB pads at least 1.6 mm off the temple centreline (systems agent's rule). I read the exact place from boards.json.

## boards.json fields I read
`CORE.outline`, `CORE.thickness`, `CORE.J1 {x, y, face, rot}`, `CORE.BTN {x, y, face, dir}`, `CORE.USB [[x, y, net]...]`, `CORE.max_h_lateral`, `CORE.max_h_medial`, `FRONT.outline`, `FRONT.camera_pads`, `FRONT.leds`, `FRONT.tof`, `FRONT.hall`, `FRONT.motor_pads`, `DOCK.outline`, `DOCK.thickness`, `DOCK.pogo`, `DOCK.usb_c`, `DOCK.notches`. Any other names are fine too, I will adapt.

# Round 2 (after boards.json v2)

- **Camera pose with 33 deg extra roll: accepted as is.** No S-bend, no pose change, flex stays flat at z = 13.0..13.12. The body gets a pocket and a camera mount behind the lower temporal corner; its lower 45 deg edge moves out from x - y = 70.0 to 72.5. The camera plugs in from the eye side after the mount is off (two M1.6 screws, front stays closed).
- **J1 on the medial face, tail plane at |x| = 66.34 (T-space -2.06), CORE x = 0 at 17.1 mm from the fold: taken over.** The cell starts 52.1 mm from the fold (CORE x = 35).
- **R7 (MUST, small): flex-free zone in the end piece.** Two more posts stand beside the flex: circles of 2.1 mm radius at (+-59.2, -6.8) and (+-63.8, -2.2). A straight flex edge along x - y = 62.5 between the camera fold and the temple tail is enough.
- **R8 (WANT): turn the order of the four USB pads on CORE round: GND at x = 15.4, D+ 17.94, D- 20.48, VBUS 23.02.** Reason: CORE and DOCK meet face to face. With today's order the USB-C opening of the DOCK points **up** from the temple; turned round it points **down**, which is where a cable should hang when the glasses are worn while flashing or streaming eye images. If routing says no, leave it: the dock clip is parametric and reads the order from boards.json.
- **R9 (WANT): `FRONT.outline_left`** (polygon of the flat pattern) in boards.json, so that the clearance check runs against the real flex.

# Round 3 (industrial design pass)

- R8 is solved on DOCK, thank you. Nothing to do on CORE.
- **R10 (MUST, FRONT only): the temple tails leave higher and steeper.** The temples now run straight out of the brow, so the tail centreline passes **y = +17.6 at x = +-66** (was +9.5; the tail covers y 11.6..23.6 there and is simply the brow strip running on), and the droop is **13 deg** from the fold (was 8): direction (+-cos 13, -sin 13). Fold line, bend, J1 at 24.0 mm from the fold, tail lengths (30.6 right, 44.0 left), tail width 12: unchanged. CORE is not affected.
- **R11 (MUST, FRONT): new outer limit in the end piece.** Below y = 11 the front gets narrower: keep the flex inside x = 58.9 for y between -6 and 6, and inside the 45 deg line x - y = 52.5 from there up to y = 11.45, then along y = 11.45 out to the fold. The camera bus runs up between the fold of the camera flap and the brow strip in x 50.9..58.9 (it may lie behind the edge of the lens plate, which starts 0.85 mm in front of the flex). At x < 50.9 the plate seat stands on the skin.
- **R7 is withdrawn** (no posts at (59.2, -6.8) and (63.8, -2.2) any more), and so is the keep-out x 61..66 above y 16.8 of R2: no screw there any more. The 2.6 mm circle at (0, 2.5) stays.
- Motor pads may stay at x = 59.6, y 13.0..17.5.

# Round 4: after the comparison with the routed boards

Compared with `front.kicad_pcb` and `core.kicad_pcb` by `board_parts.py`: outlines, connectors, LEDs, sensors, pads and part heights all fit. No change of the housing.

- **R12 (SHOULD, FRONT): keep the small parts off the edge of the depth sensor's stiffener.** The FR4 ends at x = +-4.0 and y = 10.0 / 15.0. The edge runs under C14 (50 % of the body on the FR4), C15 (25 %), R6, R7 and R8 (58 % each), and C11 has one pad on it and one beside it. In the glasses the flex leaves that edge at 5 degrees and steps down 0.3 mm to the skin, so these joints would carry the bend. Ask: bodies and pads either fully on the stiffener or at least 0.5 mm outside it. The seat in the body is 8.5 x 5.5 mm. A larger stiffener needs a larger seat (`body()` in nearfar/front.py): tell me first. R5 only just touches the edge (3 %).

**R12 is solved** (boards.json v5): no part and no land sits across a stiffener edge any more. Thank you.

# Rev B, not for this version

- **0.1 mm polyimide stiffeners (L2 of the hardware review)** behind the capacitor columns at x = +-55, U2, U3, R1 to R4 and the LEDs. The flex lies flat on the skin of the body there, so each one needs a pocket of 0.12 mm in the skin (1.0 mm thick) and, at the LEDs, a new depth for their windows. Not in Rev A: no pockets are modelled.
- **HM01B0 aimed 2.5 mm lower**, wish of the algorithms agent. Moves the camera flaps.
