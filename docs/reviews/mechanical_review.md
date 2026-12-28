# Mechanical and optical review

## Status after fixes

Written by the mechanics agent, 2026-12-27, after one fix round. The review itself follows unchanged below. "Computed" means checked on the new solids with `check.py`, all values in `hardware/cad/reports/check.md`. Nothing has been printed.

| Finding | Status | What was done, and the evidence |
|---|---|---|
| B1 mounts missing from the 3MF | **fixed** | Nodes renamed. `build.py` now follows the build list, as a slicer does, and stops if a part is missing. All 7 plates place what is wanted, plate 2: 10 of 10. My earlier check counted stored objects and could not see this. |
| B2 adapter path | **fixed** | Steps 7 to 11 rewritten: adapter onto the tab on the bench, then slider and adapter into the tray, then the carriage. All three paths are in `check.py`: 0 overlap. |
| H1 rod ends | **fixed** | Walls of 0.8 mm at three ends. Free way along x 0.15 mm, 0.45 mm at the nose end of the lower rod (was more than 12). Rods are now cut to +0 / -0.2. |
| H2 spring and gearless slider | **fixed here** | Spring only with a geared slider: hardware.csv, SPEC, step 9. The analysis pages belong to the main session. |
| H3 thread of the temple screws | **fixed** | Heads 0.40 and 0.75 mm deeper: 1.78 and 1.77 mm of thread (were 1.34 and 0.98). Tongue glued, step 17. |
| H4 loose temple joint | **fixed, to be tested** | Pilot holes 0.15 mm further back, holes in the key 1.9 mm, slot 0.10 per side. The key still goes in (3.0 mm3 at one step, as before). Whether the joint is really stiff shows on the first print. |
| H5 nut position | **fixed** | 9.1 mm from the gearbox face, with the check of the stroke that is left, step 8. |
| M1 window ledge | **fixed in the settings** | Support for this ledge only, PRINT.md. A 45 degree ledge would need 1.0 mm of height, all of it inside the seat of the 1.0 mm window. Ledge made narrower to keep it at 1.0 mm. |
| M2 lid lip | **fixed differently in front** | Rear snap 0.40 mm deeper. In front the proposed 0.48 mm runs into the flex tail (its edge is at y = +-6.0, 0.8 mm under the lid): 0.58 mm3 of overlap. The groove is now a 45 degree V instead: lip 0.28 mm at its edge, about 0.5 mm at the nose. The nose pushes on a slope, so it should let go before the lip breaks: to be tried on the first print. |
| M3 button tongue | **fixed** | Three webs in the lower slot, and three in the upper one: the new check found a 12 mm bridge there. Longest way without support 1.7 mm (was 11.7). |
| M4 shrinkage | **fixed** | `bond` 0.20, `ln_fit` 0.20. At 99.5 % no overlap for either plate or the window. PRINT.md starts with one carriage to measure. |
| M5 height of the plates | **fixed** | Post gap 0.20. The front plate is bonded on the bench, the rear plate is lined up and cured last from the eye side. Test with lines at 45 and 135 degrees, step 11. |
| M6 lean | **fixed** | Confirmed with my own ray trace: 0.17 / 0.10 / 0.06 D for level gaze. The lean is now in `optics_check.py` and in optics.md. Left as it is: people look a few degrees down. |
| M7 wedge | **fixed** | 0.05 degree in y, or pair the plates. |
| M8 pressure on the nose | **improved, open** | Pads 15.2 mm long, 111 mm2. 4.0 kPa with friction 0.3 (2.7 with 0.6), text corrected. Still close to the limit: the weight is the cause. LED B stays clear. |
| M9 head widths | **fixed** | Keys with 6 and 7 degrees, same body and temples, 0 overlap. They also set the temple 0.11 and 0.16 mm back, or its front would dig into the body (up to 2.4 mm3). By my measure the width between the lids is 142.6 / 149.4 / 152.9 mm; the review has 144.6 for the first. |
| M10 bare PMMA | **fixed in the text** | Protection film in hardware.csv and step 7, "bench and seated use only" in assembly.md. |
| M11 plates too wide | **fixed** | Laid out inside 285 x 285 around (150, 150). Largest: 277 mm wide, 214 mm deep. |
| L1 to L7 | **fixed** | Stops, edge check of the plates, 1.3 mm drill, repair, cell size and silicone, field of view against the horizon (19.7 up, 24.2 down, confirmed), 5.7 mm for the motor. |
| L8 bench parts | **fixed here** | LEDs, resistors and wire in hardware.csv. |

Last run against the final boards (boards.json v5, all 55 + 86 parts of both KiCad files): **0 unwanted overlaps** at six travel positions, both camera trims and both connector heights, PD 58 / 63 / 68. All fields of view clear. 62.6 g.

`check.py` now also covers what the review found uncovered: rods held along x, the adapter path, the build list of each 3MF, the fit at 99.7 and 99.5 %, thread lengths, the three keys, and overhangs by length.


Independent review, 2026-12-27, of `hardware/cad` as built at 06:37 (params.py 06:32, stl/ and 3mf/ 06:37 to 06:38). Own scripts on a copy: trimesh and manifold3d for meshes, sweeps and sections, shapely for layer slices, numpy for the ray trace. `check.py` was read, not used as evidence. No CAD, board or doc file was changed. Nothing has been printed, so every number is geometry or calculation.

Coordinates: frame of the front (x = wearer's left, y up, z forward), left side, mm. "Temple space" as in `nearfar/temples.py`. T = travel, + = nasal.

**2 Blocker, 5 High, 11 Medium, 8 Low.**

## Blocker

### B1. The 0.2 mm nozzle plate prints without camera mounts
- **Evidence.** `3mf/plate_2_fine_ASA_black_0.2_nozzle.3mf` holds 10 objects, but its `<build>` list has 4 items: carriage L, R and slider_adapter L, R. All six `camera_mount*` parts are missing from the build list. Cause: `trimesh.exchange.threemf.export_3MF` skips every scene node whose name starts with "camera". `build_plates()` counts geometries after reading back (10), so it does not notice.
- **Consequence.** A slicer shows four parts. No camera mount is printed.
- **Fix.** In `build_plates()` use `node_name="part_" + n`. Then compare the number of `<item` tags with `len(ms)` and stop if they differ. Until then add the STL files by hand.

### B2. Step 10 of assembly.md cannot be done: the adapter does not go in after the carriage
- **Evidence.** The adapter is a tunnel around the slider tab, open only along y, with a slot for the fin, open only to the front. Swept from its final place with slider, rear plate and carriage installed:

| Direction it would come from | First hit after | Hits |
|---|---|---|
| below (-y) | 0.3 mm | carriage; then rear plate, up to 20.7 mm3 |
| front (+z) | 0.2 mm | slider tab |
| +x or -x | 0.1 mm | fin |
| above (+y) | 0.3 mm | slider tray, slider |

  Without the carriage it still hits the glued rear plate after 1.3 mm. `check.py` has no path for this part.
- **Consequence.** The builder stops with the rear plate bonded and the carriage in place.
- **Fix (text only, both paths swept, 0 overlap).** Push the adapter onto the tab on the bench, then lower slider and adapter into the tray, then lower the carriage so that its fin enters the slot. Put the epoxy into the tunnel just before the carriage goes in. Use a 30 minute epoxy (5 minutes is shorter than the lens alignment of step 9) and grease the fin: its slot has 0.05 mm per side and draws epoxy in.

## High

### H1. Nothing stops the guide rods along x
- **Evidence.** `rod_seat()` cuts the groove through both ends. Moved along x with body, bezel, slider, tray, key and screws in place, the upper rod is free for more than 12 mm towards the temple and for 3.4 mm towards the nose. The lower rod is free for 3.7 mm towards the temple. The seats are 1.6 mm wide.
- **Consequence.** After 1.6 mm a rod end leaves its seat. The carriage then hangs on one end, tilts and jams. A drop is enough.
- **Fix.** Close the outer end of three seats: both of the upper rod and the temple-side one of the lower rod. In `rod_seat()` make them 0.8 mm longer and end the groove 0.05 mm beyond the rod. The nose end of the lower rod already meets a bezel boss after 0.4 mm, and has no room for a wall. First print: one dot of UV adhesive in each of the 8 seats.

### H2. The motor analysis leaves the spring out, and the recommended gearless slider then stalls
- **Evidence.** Spring 0.2 N/mm, free length 13. Length in place 11.7 - T, so 0.20 N at T = -0.3, 0.26 N at 0, **0.92 N at +3.3**. `docs/analysis/05_motor.md` and `sim/analysis/motor.py` use 90 mN in total and no spring. With its own efficiency (25 %) and motor (100 uN m):

| Slider | Torque needed at +3.3 mm | Margin | Margin in the document |
|---|---|---|---|
| 20:1, 0.5 mm pitch, gearbox 60 % (my assumption) | 27 uN m | 3.7 | 42 |
| no gearbox, 0.5 mm pitch | 321 uN m | **0.31** | 3 |
| no gearbox, 1 mm pitch | 643 uN m | 0.16 | not given |

  A 1 mm pitch on a screw of about 1.4 mm mean diameter (assumed) has a lead angle of 12.8 degrees and holds by itself only if friction is above 0.20. With the coils off the spring can push a gearless one back.
- **Consequence.** The slider that SPEC, BOM and design_review recommend for speed does not reach near.
- **Fix.** Correct page 05. Geared slider: keep the spring. Gearless slider: leave the spring out and use the backlash take-up that `nf_motion` already has (margin 3.5 again), 0.5 mm pitch only. A softer spring (0.035 N/mm, wire 0.15, free length 15: 0.11 to 0.23 N) still leaves a margin of only about 1.

### H3. The temples hang on 1.0 and 1.3 mm of thread
- **Evidence.** M1.6 x 4 through a tongue that is 2.58 and 2.94 mm thick at the screws (it is wedge shaped). Overlap of screw and shell 0.78 and 0.57 mm3 = **1.34 and 0.98 mm** of thread, point included. The other screws of the glasses have 3.9 to 4.3 mm. Load: 5 N sideways at 95 mm = 475 N mm; over arms of 4.4 and 9.6 mm the rear screw carries about 41 N. Strip strength of 0.6 to 0.9 mm of full thread in printed ASA: roughly 30 to 45 N (shear 15 to 23 MPa, estimated).
- **Consequence.** Pulling the glasses off with one hand can strip the rear screw.
- **Fix.** In `key()` sink the heads 0.40 mm deeper at screw 0 and 0.75 mm at screw 1. That gives 1.74 and 1.73 mm of thread, stops 0.1 mm before the end of the pilot, and leaves 1.2 mm of PA-CF under each head. Also glue the tongue to the shell with epoxy (135 mm2): the bezel comes off without removing a temple, so nothing is lost for repair.

### H4. The temple joint has no clamp and wobbles 3.3 mm at the ear
- **Evidence.** Key flange (z = 14) and shell block (z = 12) hold the 2 mm floor between them with zero nominal gap and nothing that pulls them together: both screws are sideways. The shell touches the front on a strip only 1.8 mm wide (x 69.8 to 71.6). With 0.05 mm of gap along z, less than one layer, the joint turns freely by +0.8 / -1.1 degrees about the vertical: **1.4 mm out and 1.9 mm in** at 97.5 mm. With exactly zero gap it is stiff.
- **Consequence.** Loose temples, lens height and tilt that change on the head, and all load on H3.
- **Fix.** Draw the joint together: move the two pilot holes in the shell 0.15 mm to the rear, open the holes in the tongue to 1.9 mm, and let the countersinks pull the shell forward. Slot clearance in `tail_slot()` 0.2 -> 0.1 per side; the path of the key must then be checked again. The glue of H3 also cures it for the first print; press the joint shut while it sets.

### H5. Step 8 puts the slider nut 6 mm away from where the adapter expects it
- **Evidence.** Text: "Run the nut to 0.5 mm before its end on the motor side: that is far." In the CAD slider that is a tab centre at x = 42.1. The adapter needs x = 36.0 (`sl_nut_e` = 4.5) and has 0.14 mm of play on the tab. The model's nut runs from 29 to 42.6, 13.6 mm, not the 8 mm of the sellers, so the real end positions are unknown.
- **Consequence.** Adapter and carriage cannot be joined, or the carriage is pushed against its stop.
- **Fix.** Text: "Run the nut until the middle of the tab is 9.1 mm from the gearbox face (21.5 mm from the wire end)." Check that at least 0.5 mm of stroke is left towards the motor and 3.8 mm towards the nose. If not, change `sl_nut_e` and reprint the adapter.

## Medium

### M1. The window ledge prints in the air
- **Evidence.** Slice of `front_bezel` at z = 1.02: a closed ring of 148 mm2 per eye, 1.0 mm wide, with nothing below. It is a cantilever along its whole length, not a bridge. The seat above it is only 1.0 mm deep.
- **Consequence.** It sags into the seat. The window stands proud or rocks, but must be flush.
- **Fix.** Support for this ledge only, "on build plate only", gap 0.2 mm. The seat is open to the bed, so it lifts out. Change "no supports" in PRINT.md.

### M2. The lids are held by a lip of one layer
- **Evidence.** The snap groove in both shells starts 0.22 mm below the edge: lip 0.22 mm, layer 0.16 mm. The only screw is at the rear end, 87 mm from the front snap.
- **Consequence.** The lip breaks at the first opening. The lid over the cell then gapes at the front, against the skin.
- **Fix.** In `shell()` start the groove at `t_lid + 0.70`, in `lid()` move the noses 0.48 mm deeper.

### M3. The button tongue of the right shell fuses to the wall
- **Evidence.** At z = 1.36 in print position a strip of 11.7 x 0.75 mm starts over the 0.45 mm slot, held at one end only.
- **Consequence.** It droops into the slot. The wake and boot button does not move until it is cut free. `check.py` reports 1.01 mm as the widest span because it measures the largest circle, not the length.
- **Fix.** Three webs, 0.5 mm wide, across the lower slot, to be cut with a knife. Say so in PRINT.md.

### M4. At 0.5 % shrinkage the lens plates and windows do not fit
- **Evidence.** ASA parts scaled by 0.995 against PMMA at full size: carriage and front plate overlap 0.55 mm3, bezel and window 0.09, body and rear plate 0.02. At 0.997: no overlap.
- **Consequence.** The fit depends on one slicer setting that PRINT.md only recommends.
- **Fix.** Print one carriage first, measure 45.2 mm, set the shrinkage, then print the rest. `bond` 0.10 -> 0.20, `ln_fit` 0.12 -> 0.20.

### M5. The height of the two plates cannot be adjusted far enough, and the test does not show it
- **Evidence.** Ray trace: 0.17 D of cylinder for each 0.1 mm of height between the plates, at any travel. Room of the front plate +-0.10 mm. Groove, posts, bore and pocket at +-0.1 mm each add up to about +-0.2 mm (rms). A height error gives cylinder at 45 degrees and almost no prism (0.03 prism dioptres), so the cross line does not double.
- **Consequence.** 0.2 to 0.3 D of blur that the wearer cannot place.
- **Fix.** `bond` 0.20, post gap in `lugs()` 0.08 -> 0.20, cure the rear plate last. Judge with lines at 45 and 135 degrees through a phone camera at full zoom: both must be sharp at the same focus.

### M6. The optics page leaves out the 8 degree lean
- **Evidence.** Straight-ahead gaze crosses the 0.70 mm gap at 8 degrees, which acts like 0.10 mm of height error. T = 0: **0.17 D of cylinder**, axis 135. T = 1.5: 0.10 D. T = 3: 0.06 D. optics.md says zero on the axis; that is true 8 degrees below the horizon.
- **Consequence.** Far vision straight ahead is a little worse than stated.
- **Fix.** State it. If level gaze matters more than slightly lowered gaze, set the front plate 0.05 mm higher in the carriage (halves it).

### M7. The wedge tolerance of the plates is too wide for vertical prism
- **Evidence.** Flat face to cubic axis 0.1 degree = 0.086 prism dioptres per plate. Four plates, worst case 0.34, rms 0.17. The limit used here is 0.25. Roll of 0.5 degree adds 0.05, height of 0.2 mm adds 0.05 at 2.5 D.
- **Fix.** Ask for 0.05 degree in the y direction, or measure the four plates and pair equal ones left and right.

### M8. Pressure on the nose is higher than stated
- **Evidence.** 53 g on the nose. check.md divides by the pad area as if the pads were level: 2.8 kPa. The pad normal has only 0.30 of its length upwards. Per pad 0.44 N and **4.7 kPa** with friction 0.3; 3.1 kPa with 0.6; 9.1 kPa without. Capillary pressure is about 4.3 kPa.
- **Consequence.** Red marks and slipping within the battery time.
- **Fix.** Correct the text. Half length of the pad 6.6 -> 7.6 mm: 111 mm2, 4.0 kPa. Check against LED B.

### M9. The fixed temples are narrow for many heads
- **Evidence.** Inner width 144.6 mm at the end of the shell. Mean head breadth in the CAD's own source: 150 mm, so 2.7 mm of spread per side and about 2 N. At 163 mm (large head, my figure): 9.2 mm, 6.7 N, 640 N mm at the joint, above the load in H3. check.md tests one mean head.
- **Fix.** Print keys with `splay` 6 and 7 as sizes and say who needs which.

### M10. Bare PMMA in front of the eye
- **Evidence.** Rear plate 13.9 mm from the cornea, 0.91 mm at its thinnest, brittle. The opening in the body (34.2 x 24.4) is smaller than the plate (43.0 x 29.6), so a whole plate stays in, but splinters do not.
- **Fix.** Clear 0.1 mm PET protection film on the flat rear face, and a line in the docs: bench and seated use only, not impact rated.

### M11. Two print plates are too wide for a 300 mm bed
- **Evidence.** Plate 1 is 295.2 mm wide: 298.2 with a 3 mm brim on the body only, 301.2 with a brim on body and bezel. Plate 7 is 300.0. The builder assumes 320 x 300, but both nozzles of the H2D share **300 x 320** ([Bambu Lab wiki](https://wiki.bambulab.com/en/h2/manual/printable-range-for-dual-nozzles)). One nozzle alone reaches 325.
- **Fix.** `W, H = 285, 285` and centre at (150, 150) in `build_plates()`.

## Low

- **L1. Stops.** The real far stop is at T = -1.3 (magnet arm on the end wall of the tray, x = 25.6), the near stop at +3.7 (carriage lip on the bezel, x = 7). "0.3 mm before the temple-side stop" in step 10 therefore means T = -1.0. Harmless, because homing refers to the magnet. Write: travel_gauge on 0.
- **L2. Plates have no mark.** Turned by 180 degrees they fit and give nonsense. Give the check: edge 2.10 mm at the thick end, 1.60 mm at the thin end; rear plate thick end to the temple, front plate thin end to the temple.
- **L3. Pilot holes.** 1.35 mm holes print smaller. Add a 1.3 mm drill to the tools and to "Prepare" step 2. The camera screw is the one that gets reused: fit it by hand, find the old thread first.
- **L4. Repair.** Bezel, carriage and slider come out again after five screws. The FRONT flex does not: both rear plates (x from 10) lie over its tongues and are glued, and the LED resin holds it too. Use an adhesive that can be released for the first unit.
- **L5. Cells.** 35.6 mm between the stops, and 5.8 mm of depth for a 5.0 mm cell. Measure the length with the protection board before printing the shells. There is no strain relief: add a dot of silicone on the leads at the solder joints to step 18.
- **L6. Field of view.** With the lean, the border leaves 19.7 degrees up and 24.3 down, not 22 both ways. Good for reading, but the page should say it. At 20 degrees down and 2.5 D the cylinder is 0.51 D.
- **L7. Numbers.** assembly.md gives 5.2 mm of depth for the motor. From the top of the tray floor to the bezel pocket it is 5.73 mm (13.82 to 19.55).
- **L8. Missing in BOM.md and hardware.csv.** The bench rig needs 2 loose VSMY1850X01, 2 resistors of 220 ohm and thin wire.

## Verified as correct

| Check | Result |
|---|---|
| 37 STL files | closed, one body each, z = 0 on the bed, volume within 0.21 % and size within 0.01 mm of the STEP |
| Other six 3MF plates | right parts and counts, millimetres |
| Slices in print position | 14 part types: nothing thinner than one line at the nozzle in PRINT.md except slivers under 0.5 mm3; nothing starts in the air except 0.2 mm2 in the nose pad |
| `alvarez_plate_A.step` | 471 points, largest error below 0.001 um against the formula; sag table right to its last digit |
| One part four times | the formula is even in y, so the half turn equals the mirror image |
| Power | -0.29 D at -0.3, -0.03 at 0, 2.50 at 3.0, 2.76 at 3.3 mm; 0.845 D/mm; nasal = plus |
| Sensitivity | gap 0.005 D and travel 0.085 D per 0.1 mm; tilt of 1 degree at most 0.07 D |
| Guidance | bearing length 23 mm against 1.9 mm offset of the push: no binding; both rods together do not over-constrain |
| Backlash and homing | spring keeps the fin on one side; 7 um = 0.006 D |
| Paths, 0 overlap | rear plate, slider, carriage with rods, compressed spring, camera flap (threaded), temple key (tilted), shell, bezel swing 0 to 15 degrees, camera mount |
| Screwdriver | 3 mm shaft reaches all five screws on the eye side with nose pads fitted |
| Camera view | pupil free of frame, mount and lens for all 13 gaze directions tried, among them 20 and 30 degrees down; within 12 x 18 degrees of the axis |
| Depth sensor | 45 x 45 degree field and 55.5 x 61 degree zone clear of the bezel |
| Distances | LEDs 22.6 and 23.9 mm, camera mount 18.9 mm from the cornea, mount 12.5 mm from the mean cheek |
| Mass | 61.3 g without flex, wires and foam; 85 % on the nose |
| Dock latch | 1.5 % strain in PETG |

## Not verified
The real slider (size, tab, stroke, pitch, torque), the real camera module, cell length, warping and strength of printed parts, thread strength in ASA (estimated), temperature on the skin, a real face, transmission and form of real plates, how Bambu Studio places the imported plates. The flex was checked as rigid pieces: whether both tails and both flaps can be threaded together needs a paper or film pattern first.
