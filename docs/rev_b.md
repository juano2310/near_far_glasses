# Rev B: the thin frame

Status, December 27, 2026: **frame, flex board and firmware are designed and checked in software. Nothing is printed, ordered or tested.** CORE and DOCK stay Rev A. The liquid crystal cell is a placeholder until a supplier fixes its size and voltage.

Decision behind it: the wearer's distance prescription as a plain lens, plus one switched +1.00 D per eye (`two_state.md`). No sliding plates, no motors.

![Rev B](img/rev_b/hero_black.png)

## What changed against Rev A

| | Rev A | Rev B |
|---|---|---|
| Lens | two sliding plates per eye, 0 to 2.5 D | prescription lens in front, slot for a switched cell behind it |
| Distance prescription | no place for it | ordinary lens from any optician |
| Front, width x height x depth | 144.6 x 45.3 x 8.55 mm | 140.0 x 44.8 x 6.5 mm |
| Clear opening the eye looks through | 35.6 x 26.8 mm | 47.0 x 32.3 mm |
| Pupil distance | 60 to 66 mm | 59 mm (one parameter) |
| Temples | fixed | fold on two short pins, the flex passes between them |
| Eye cameras | lump under the outer lens corner | behind the outer rim, below the hinge |
| Printed parts and optics | | 42.2 g |
| Whole glasses | 62.6 g | about 55 g (boards and cells weighed as in Rev A, cells of glass assumed) |

The shape follows the direction in `frame_design.md`: flat top, one straight rake from each end piece down to the lower corner, 45 degree cuts, a 2 mm facet along the top front edge that catches the light, a sensor port in the outline of the Risso mark. The single glass face is gone: real prescription lenses sit in the frame, and the lens shape itself carries the 45 degree cuts.

![Worn](img/rev_b/worn_black.png)

## The stack in front of each eye

From the front, with the eye-side face of the frame at 12.0 mm from the cornea:

| Layer | Thickness | Note |
|---|---|---|
| Front lip | 1.05 to 1.92 mm | spherical seat, radius 265 mm, covers 0.9 mm of the lens edge |
| Prescription lens | 1.5 mm in the middle, 2.1 to 3.0 mm at the edge | polycarbonate, front base curve 2 |
| Foam | 0.5 mm | between lens edge and ring |
| Liquid crystal cell | up to 1.6 mm | lies on the rear lip of the ring, 0.29 mm clear of the lens at the closest point |
| Rear lip of the ring | 0.5 mm | flush with the eye side |

The ring is part of the rear plate. Without a cell the frame is a normal pair of glasses.

![Section](img/rev_b/section.png)

**The front is not half as deep as Rev A, as estimated before. It is 24 % thinner.** The depth is set by the curve of the prescription lens, because the flat cell has to clear its curved back:

| Front base curve of the lens | Depth the front needs |
|---|---|
| 0.5 (flat, special order) | 5.5 mm |
| 2 (flat; lens blanks come in steps such as 0.5, 2 and 4, and an order can name the curve) | 6.5 mm, as drawn |
| 4 (what a lab usually picks by itself for a mild minus lens) | 7.7 mm |

So there are **two fronts** to print: `1_frame_flat_lens` for a base 2 lens (6.5 mm deep) and `4_front_for_ordinary_lens` for a base 4 lens (7.8 mm deep, front and rear plate only, the rest is the same). Ask the optician which base curve you get, then print the matching front. Whether a given optician will put this prescription on a base 2 blank is not confirmed.

## Parts

![Exploded](img/rev_b/exploded_bone.png)

![Eye side](img/rev_b/rear_bone.png)

| Part | Count | Made of | Note |
|---|---|---|---|
| front | 1 | ASA, printed | lens seats, brow channel for the flex, sensor port, hinge tabs |
| rear_plate | 1 | ASA, printed | closes the channel; carries the two rings that hold lens and cell. 3 screws |
| nose_piece | 2 | ASA, printed | pad face and cover of the LED branch. 2 screws each. Second size `nose_piece_high` for a nose 3 mm further forward |
| camera_pod | 2 | ASA, printed | cover of the eye camera behind the outer rim. 2 screws each |
| temple_shell, temple_lid | 2 each | ASA, printed | Rev A shells (CORE board, 200 mAh cell) with a folding hinge |
| ear_tip | 2 | TPU, printed | as Rev A |
| lens_pattern | 2 | clear PETG, printed | pattern for the optician, and dummy lenses for the first fit |
| Prescription lens | 2 | polycarbonate or Trivex | `revb/out/lens/lens_order_sheet.pdf` |
| Liquid crystal cell | 2 | supplier | placeholder: lens shape less 1.55 mm all round, 1.6 mm thick, contacts on the top edge, active zone 30 mm |
| Hinge pin | 4 | 1.5 mm stainless rod, about 4.1 mm long | tight in the front, loose in the temple |
| Screw M1.6 x 5 countersunk, DIN 965 | 13 | steel | rear plate 3, nose pieces 4, camera covers 4, temple lids 2 |
| Foam tape 0.5 mm | | | behind the lens edge |
| Stick-on silicone nose pads, 7 x 16 x 1 mm | 2 | | on the nose pieces |

Electronics: `BOM_rev_b.md`.

## Connect the liquid crystal cell

Two thin wires per eye, nothing else. The flex has two solder pads above the middle of each lens, on the side facing the eye: 1.6 x 0.7 mm, 5 mm apart (J4 right, J5 left).

1. Lay the cell in the ring of the rear plate, contacts at the top. The ring and the brow have a 10 mm wide opening there for the wires.
2. One wire from each contact of the cell to each pad. Enamelled wire of 0.1 mm does it. Solder on the flex, 0.09 mm thin, with a fine tip and little heat.
3. Polarity does not matter: the drive swings both ways, 1 kHz. Both cells are in parallel. No signal means far.

Order the cell **with wires or a flex tail attached**. The bare contacts are a transparent coating on glass that takes no solder, only conductive epoxy. Ask the supplier for: contacts at the top edge, full switching at 3.3 to 4.2 V and 1 kHz, 1.6 mm thick at most.

## Where the eye cameras sit

The first plan put them inside the nose wings. The project's own simulator showed why that fails: when the wearer reads, the lower lid covers the pupil seen from there. The tracker saw the eye 0 to 40 % of the time and calibrated none of six simulated people. The cameras now sit behind the outer rim, just below the hinge, 30 mm from the iris and 65 degrees off its axis.

| Simulated, six people | Rev A place | Nose wing | Outer rim (now) |
|---|---|---|---|
| Calibrated | 6 of 6 | 0 of 6 | 6 of 6 |
| Eye seen | 99 to 100 % | 0 to 40 % | 99 to 100 %, 87 % with the frame 2 mm down the nose |
| Error of the distance | 0.07 D | | 0.14 D, 0.17 D with 1 mm of slip |

The camera lens must be focused at about 30 mm. Left at the factory focus the picture is too soft and the calibration fails in the simulation.

Whole chain, simulated: near or far right 99.9 % of the time indoors, no needless switching, sharp again after 0.28 s (median) with a cell that switches in 50 ms. With a slow cell (600 ms) 0.82 s. Never calibrated: right 93 % of the time.

## The flex board

`hardware/front_revb`. One piece from the right temple over the brow to the left temple, two copper layers, 0.09 mm, 206 x 27 mm.

![Flex](img/rev_b/flex_board.png)

- **Hinge.** All 37 traces for cameras, sensor, light and the left battery cross the axis at a right angle, no via and no part between x = 62.9 and 73 mm. Copper is 12 um on 12.5 um polyimide, thinner than Rev A, because this piece bends every time the glasses fold. Calculated life: roughly 800 to 2,400 folds for a bend radius of 1.5 to 2.5 mm. Not tested.
- **Cell driver.** No new CORE: bridge A of its right stepper driver makes a square wave of plus and minus the battery voltage (3.3 to 4.2 V), 1 kHz, through two 220 ohm resistors. A cell that needs more voltage needs another driver.
- **Left battery** hangs on 0.55 mm of thin copper: about 0.6 ohm there and back (calculated). It gives less than the right one under load and catches up when idle.
- Two small capacitors under each camera, everything else at the connector or in the corner of the brow.

## Firmware

`idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.revb" build`, or ready images in `firmware/release/revb`. Closer than 60 cm switches near on, beyond 80 cm off, in between nothing changes (`near.cm`, `far.cm`). A click flips by hand and holds until the wearer looks into another zone. Ran in an emulator with a pretend wearer only.

Known limit: with one eye camera dead, a phone in front of a far wall can read as far.

## Order the lenses

1. Get a current prescription before ordering.
2. Print the two `lens_pattern` parts and `lens_order_sheet.pdf` at 100 % (the sheet has a 100 mm check line).
3. Take both to an optician who makes rimless glasses. They edge lenses to a pattern every day. The sheet says the rest: flat edge, base curve 2, 1.5 mm centre, optical centres 29.5 mm from the middle and 17 mm above the lowest point of the lens.

The optical centre is 4 mm below the pupil because the front leans 8 degrees (1 mm for every 2 degrees).

## Print

Bambu Lab H2D, Bambu Studio. Plates in `hardware/cad/revb/out/3mf`, single parts in `out/stl`, already in print orientation. No supports.

| Plate | Material | Layer | Note |
|---|---|---|---|
| `1_frame_flat_lens` (10 parts) | ASA black or bone | 0.12 mm | visible faces on the textured plate |
| `2_ear_tips_tpu` | TPU 95A | 0.16 mm | |
| `3_lens_patterns_clear` | PETG clear | 0.12 mm | cross up |
| `4_front_for_ordinary_lens` | ASA | 0.12 mm | instead of front and rear plate of plate 1, for a base 4 lens |
| `5_nose_piece_L_high_bridge` | ASA | 0.12 mm | only if the front sits too low or too close |

First fit check in PLA is fine. Run a 1.3 mm drill through the screw holes and a 1.6 mm drill through the holes in the temple tabs by hand.

## Put it together as plain glasses first

1. Foam tape on the top face of both rings of the rear plate.
2. Front face down. Lenses (or patterns) into their seats, cross and dot towards you: the dot is top nasal.
3. Rear plate on, hook the two snaps on the lower lens edge first, then three screws.
4. Nose pieces and camera covers, two screws each. Pads on.
5. Temples: slide their tabs between the tabs of the front, push the two short pins in, one from above and one from below. A dot of glue in the front tab only.

That is the test of look and fit. Cameras, sensor, flex and cell go in later through the same joints.

## Open points

| | |
|---|---|
| Width and nose | 140 mm wide, 124 mm clear between the temples in front, pads placed on the average head of the NIOSH survey. A real face needs measuring first. `W2`, `splay`, `pad_y` in `pb.py` |
| Higher nose bridge | The second nose piece fits a nose 3 mm further forward than the average |
| Liquid crystal cell | Outline, thickness, where the contacts are, drive voltage: all open until a supplier answers |
| Boards | Drawn and checked, never built. Order after one camera module has been tried in a loose socket |
| Hinge | Printed knuckles on a steel pin. Strength is untested, and the tabs of the front stand across the print layers, the weak direction. If one breaks: print the front in PA-CF, or fit metal hinges. Folds 85 degrees |
| Lens base curve | Base 2 is an assumption about what the optician can supply |

## Checks run (`python -m revb.check`, results in `revb/out/check.json`)

- All printed parts are closed single bodies. The five plates fit the bed.
- No two parts share space. Two contacts are wanted: lens on its seat, pin pressed into the lower lug.
- On the average head only the nose pads touch. Nearest other part: nose piece, 0.76 mm.
- The temple turns 85 degrees on its pins without touching anything.
- The flex, folded in 3D, touches no printed part, lens, cell or pin, with both fronts. The camera sockets land under the camera plugs, J1 on J1 of CORE.
- The camera sees the eye: 17 rays inside a 25 degree cone, none blocked.
- Reading through the lens: a phone at 35 cm lands 7 mm inside the clear opening and 9 mm inside the active zone. A book at 30 cm with the eyes 30 degrees down lands 1.7 mm from the edge of the opening: for that the head has to tip as well.

These are checks on the model. None of this has met a printer, a face or a lens.

## Files

`hardware/front_revb`: schematic, board, `fab/` with the order package, `gen/` with the scripts and checks.

`hardware/cad/revb`: `pb.py` (all dimensions), `outline.py`, `model.py`, `build.py`, `export.py`, `check.py`, `render.py`. Build: `python -m revb.build mesh export` in `hardware/cad`.

## Sources

- [Base curve selection, 20/20 Magazine](https://2020mag.com/article/base-curve-selection): blanks come in a series of base curves, and a prescription can ask for a particular one.
