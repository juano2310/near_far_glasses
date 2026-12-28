# Assembly

![Exploded view](../hardware/cad/drawings/exploded.svg)

Fig. 01  Near Far, exploded. Names in this text are the file names in `hardware/cad/stl`.

Tools: 0.9 mm or PH00 driver for M1.6 countersunk, drills of 1.05, 1.2 and 1.3 mm in a pin vice, sharp knife, tweezers, UV torch (385 to 405 nm), soldering iron with a fine tip, multimeter, caliper.

## Before you print: measure the slider

The 5 mm planetary slider is a commodity part without a reliable drawing. Measure one, then set the values in `hardware/cad/params.py`.

| Measure | Expected | Parameter |
|---|---|---|
| Motor diameter | 5.0 | `sl_d` |
| Motor with gearbox, length | 12.1 to 12.7 | `sl_motor` |
| Overall length, without wires | 30.4 to 30.9 | `sl_len` |
| Tab: width along the screw, thickness | 4.0, 0.8 (assumed) | `sl_tab_w`, `sl_tab_t` |
| Tab: distance of its middle plane behind the screw axis | 1.5 (assumed) | `sl_tab_z` = 16.5 minus this |
| Clear stroke of the nut, and where it starts from the motor face | 8 | keep the drive at far at least 0.5 mm away from the motor-side end |
| Steps per millimetre of travel | not published | firmware setting, bench test first |

Only `slider_tray` and `slider_adapter` depend on these: two small parts to reprint. Tight limits: 5.7 mm of depth between the floor of the tray and the pocket in the bezel, 31.2 mm of length. A gearless 5 mm slider fits; a 6 mm motor does not.

Measure also: the camera module (lens axis to connector 10.0, lens top to steel plate 3.27), the cells **before printing the temples** (with their protection board: 35.6 x 12.4 x 5.8 mm is the room), and the glass cabochons.

Measure the head above the ears with a caliper. Up to 150 mm: `temple_key`. 150 to 157 mm: `temple_key_splay_6`. Wider: `temple_key_splay_7`. Everything else stays the same.

## Prepare

1. Run the 1.05 mm drill through both bores of each `carriage` and through its fork. A 1.0 mm rod must fall through under its own weight.
2. Run the 1.3 mm drill by hand into every blind hole, printed holes come out small. Then turn an M1.6 screw in once: bosses of `front_bezel` (5), thick wall and post of both temple shells (3 each), `dock_clip` (4). The screw cuts its thread.
3. Glue a magnet into each carriage arm from the back, flush. Either pole. Cut the six small webs beside the button tongue in the roof of `temple_right_shell`: the tongue must then move by 0.3 mm.
4. Bond the cover windows into `front_bezel`, printed face inwards: thin line of UV adhesive on the ledge, press flat against a glass plate, cure. The outer face must be flush. The support of the ledge has to be gone completely.

## Front

5. Lay the FRONT flex into `front_body` from the open side. First the two camera flaps down through the lower outer openings, then the temple tails through the side slots, then the bridge. The tilted seat takes the stiffener of the depth sensor. Fix it with thin double-sided tape on the brow and at the bridge, one that comes off again: the flex cannot leave later without freeing both rear plates. The LEDs now look through their windows on the eye side.
6. Fill the four LED windows from the eye side with a drop of clear UV resin, level with the surface.
7. Rear plates, loose for now. Stick the 0.1 mm protection film on the middle of the flat face: it holds splinters. Check the edge with a caliper: 2.10 mm at the thick end, 1.60 mm at the thin end. Flat face down on the raised seat, between the four posts, **thick end towards the temple**. Five dots of UV adhesive on the edge, **do not cure**, keep daylight away. A strip of tape across the opening on the eye side holds the plate.
8. Slider, on the bench. Cut its tab to 2.4 mm. Run the nut until the middle of the tab is **9.1 mm from the gearbox face** (21.5 mm from the wire end): that is far. At least 0.5 mm of stroke must be left towards the motor and 3.8 mm towards the other end. If not, change `sl_nut_e` in params.py and print the adapter again. Push `slider_adapter` onto the tab from below, dry. Solder the four motor wires to the pads beside the end piece. Tape `slider_tray` onto the flex, then lower slider and adapter into it together, tab on the eye side.
9. Carriage. On the bench, put the front plate in from behind: flat face against the lip, **thin end towards the temple**, the same gap of 0.2 mm all round (two layers of paper), five dots of UV adhesive, cure. Thread the 40 mm rod through both bushings. **Spring only with a geared slider**: on the rod, at the nose side. With a gearless slider leave it out. Lay the 14 mm rod into the fork. Now 30 minute epoxy into the tunnel of the adapter from below, a trace of grease on the fin of the carriage, and lower everything from the front: rods into their seats, fin into the slot of the adapter. Put `travel_gauge`, step 0, between the outer bushing and its rod seat, push the carriage against it and let the epoxy set. One dot of UV adhesive in each rod seat (first print).
10. Move the slider over its travel, by hand or with the driver. The gauge reads 0, 1, 2 and 3 mm. The hard stops are at -1.3 mm (magnet arm on the tray) and +3.7 mm (carriage on the bezel).
11. Line up the lenses, carriage at 0. Look through both plates at thin lines at **45 and 135 degrees**, 2 m away, with a phone camera at full zoom. Push the rear plate up or down from the eye side, it has 0.2 mm of room, until both directions are sharp at the same focus. Then cure it. Lines that run level and upright do not show this error, and neither does a double picture: 0.1 mm of height is 0.17 D of blur.
12. `temple_key`: push it from the front through the side slot, tongue outside the flex tail. It goes in along the temple, so start with the tongue tilted down a little. The flange ends flat on the floor. The bezel will hold it down.
13. `front_bezel`: hook the four noses under the top wall, swing it down, screw it with three M1.6 x 6 from the eye side: bridge, and one beside each nose pad.

## Cameras (can be changed at any time without opening the front)

14. Peel the foam pad off the back of the HM01B0. Put a strip of 0.5 mm foam there. It also takes up the height of the plugged connector: body and mount accept 0.70 to 0.80 mm. Plug the module onto the flap from the eye side: support the flap with a finger, the connector clicks.
15. IR-pass filter into `camera_mount`, against the window. Slide the mount along its slope over camera and flap until its tongue sits in the slot, then one M1.6 x 8 through mount and body into the bezel. This screw is used again and again: turn it back until it drops into the old thread, then tighten by hand. If the eye is not in the middle of the picture, use the mounts with 3 degrees of trim (`_trim_p3` looks higher, `_trim_m3` lower).

To change a camera: one screw, slide the mount off, unplug.

16. Nose pads: press the pegs through the skin. S for a normal bridge, L where the glasses sit too low.

## Temples

17. Bend the flex tail aside. Thin coat of 30 minute epoxy on the outer face of the tongue. Slide the shell over it until 0.5 mm of gap is left all round. Two M1.6 x 4 from the inside: they pull the joint shut, because the holes in the shell lie 0.15 mm further back. Press the temple forward while the epoxy sets. Lay the tail back over the screws. The front can still be opened later, the key stays with the temple.
18. Left: solder the cell to the pads of the tail. Right: lay CORE on its rails, press J1 together, solder the cell to CORE. **Both cells must be within 20 mV of each other before the second one is connected.** Foam beside the cells, wires in the gap at the stops, a dot of silicone on the leads at each solder joint.
19. Hang the ear tip on the post, snap the lid on, one M1.6 x 5. The screw holds lid and ear tip.

## Reset with the temple closed

The lower 45 degree edge of the right temple has a 1.2 mm hole, 40 mm behind the joint. It leads to the gap between two test pads on CORE: TP5 (`CHIP_PU`) and TP6 (ground). Bridging the two for a moment resets the chip.

1. Take an offcut of the guide rod, **1.0 mm steel, 30 mm long**, and file its end off at 45 degrees. Thinner wire can miss a pad, a square end touches only one.
2. Push it in until it meets the board, turn it until the slope lies flat, press for a second, pull it out.
3. For the download mode keep the button pressed meanwhile.

Computed: the slope covers part of both pads for every tilt that the hole allows. It may also touch TP4 (`U0TXD`), which does no harm. If the hole prints too tight, run a 1.2 mm drill through it by hand and stop when it gives way.

## Dock clip

20. DOCK board into `dock_clip`, `dock_cover` over it, two M1.6 x 6 through the notches. Orange latch with two more. Hang the clip over the right temple from above: the nose finds the window of the lid, the latch snaps under the edge. The cable leaves downwards. Upside down or on the other temple it does not close.

## Repair

Bezel, carriage and slider come out again: camera screws and bezel screws, five in all. The flex does not, unless both rear plates are freed first (use an adhesive that lets go at 80 degrees C or in isopropanol for the first unit).

**Bench and seated use only.** The lens plates are bare PMMA, 0.91 mm at the thinnest place, 14 mm from the eye. Nothing here is impact rated.

## Checks

- Shake it: nothing may rattle except the carriages, 0.05 mm. The temples must not swing at the joint.
- Look through at far and near at a page with lines. Lines may curve only outside about 10 degrees.
- Hall output: ON at the far end. Moving to near it goes OFF at about 1.4 mm, coming back it goes ON at about 1.1 mm (0.85 to 1.4 over the spread of the part, computed). Write the measured value into `hall.r` and `hall.l`.
- Camera pictures: pupil near the middle, both glints visible.
- Vergence: put the glasses on `phantom_base`, step both eyes through the four pin positions.

# Test fixtures

**Bench rig (phase 1).** `rig_face` is the left half of the real front: same camera mount, same LED windows, same seat for a plate. It stands in `rig_base`. Glue two VSMY1850X01 into their windows with thin wires and 220 ohm each. The eye is `phantom_eye` with a cabochon.

**Vergence phantom.** Two dummy eyes at PD 63. Each turns about the real centre of rotation, 13.5 mm behind the cornea. A 1.0 mm pin through arm and base fixes the angle; each distance has its own hole.

| Pin | Target | Toe-in of each eye |
|---|---|---|
| inner hole | infinity, 0 D | 0.00 degrees |
| second | 1.0 m, 1 D | 1.78 |
| third | 0.6 m, 1.67 D | 2.94 |
| outer hole | 0.4 m, 2.5 D | 4.36 |

Eye: a clear glass cabochon, 14 mm, flat back, 4.9 mm high, so the dome has a radius of 7.45 mm (a cornea has about 7.8). Behind it a paper disc, dark grey, with a 4 mm black pupil. The pupil appears 4.0 mm behind the front of the glass, in a real eye 3.0 mm, so the gain differs by some percent: the phantom checks linearity, sign, noise and repeatability, not the absolute calibration. Print accuracy of the pin holes gives about 0.15 degrees per eye, which is 0.09 D at each step.
