# Clearance, tolerance and mass report

Made by `check.py` and `report.py` from the solids (mesh error 0.01 mm). The flex and CORE carry every part of the routed KiCad boards with its height (`board_parts.py`). Bought parts are placeholders with the outside size of their drawings; the slider is an assumption until it is measured. Nothing here has been printed yet.

## Size

|  | mm |
|---|---|
| front width | 144.6 |
| front height | 45.3 |
| front depth | 8.55 |
| front face to rear of the camera mounts | 17.95 |
| overall depth with ear tips | 134.4 |
| overall width at the ears | 159.88 |
| overall height | 45.95 |
| temple height | 14.4 |
| temple thickness | 7.8 |
| window | 47.5 x 33.2 x 1.0 |

## Interference

Boolean overlap between every pair of parts, at travel -0.3, 0, 0.8, 1.65, 2.5 and 3.3 mm, and with both camera trims. Limit 0.02 mm3.

**Unwanted overlaps: 0.**

Overlaps that are meant to be there:

| part | part | mm3 | reason |
|---|---|---|---|
| flex bend | flex tail left | 0.08 | one part |
| front bezel | screw bezel 0 | 2.27 | screw threads cut their own hole |
| front bezel | screw bezel 1 | 2.27 | screw threads cut their own hole |
| front bezel | screw camera | 2.47 | screw threads cut their own hole |
| temple left shell | screw key 0 | 1.03 | screw threads cut their own hole |
| temple left shell | screw key 1 | 1.03 | screw threads cut their own hole |
| temple left shell | screw lid | 2.26 | screw threads cut their own hole |

Smallest gaps between a moving and a fixed part, over the whole travel:

| gap, mm | part | part | at |
|---|---|---|---|
| 0.03 | carriage L | rod lower L | travel +3.30 |
| 0.03 | carriage L | rod upper L | travel +3.30 |
| 0.112 | slider adapter L | slider L | travel +3.30 |
| 0.177 | front body | carriage L | travel +2.50 |
| 0.25 | slider adapter L | slider tray L | travel -0.30 |
| 0.254 | carriage L | plate rear L | travel +1.65 |
| 0.271 | front bezel | carriage L | travel -0.30 |
| 0.308 | plate rear L | plate front L | travel +3.30 |
| 0.35 | slider adapter L | rod upper L | travel -0.30 |
| 0.38 | slider adapter L | flex flat L | travel -0.30 |
| 0.406 | front body | plate front L | travel +0.80 |
| 0.419 | carriage L | slider L | travel +0.00 |
| 0.5 | front body | slider adapter L | travel -0.30 |

Static fits under 0.15 mm (faces that rest on each other are left out):

| gap, mm | part | part |
|---|---|---|
| 0.009 | front body | flex flat L |
| 0.01 | flex camera flap L | flex camera stiffener L |
| 0.01 | flex camera flap L | flex flap parts left L |
| 0.01 | flex camera flap L | flex flap parts right on the left |
| 0.01 | flex flat L | flex parts left L |
| 0.01 | flex flat L | flex parts right on the left |
| 0.01 | flex tail left L | flex tail parts left L |
| 0.01 | flex tail right R | flex tail parts right R |
| 0.01 | tof stiffener | flex flat L |
| 0.02 | camera L | ir filter L |
| 0.02 | front body | rod lower L |
| 0.02 | front body | rod upper L |
| 0.02 | front body | tof stiffener |
| 0.02 | hall L | flex flat L |
| 0.02 | temple left shell L | temple left lid L |
| 0.02 | temple right shell R | temple right lid R |
| 0.02 | tof | flex flat L |
| 0.03 | carriage L | rod lower L |
| 0.03 | carriage L | rod upper L |
| 0.03 | temple right shell R | core R |
| 0.048 | slider tray L | slider L |
| 0.049 | carriage L | magnet L |
| 0.05 | carriage L | slider adapter L |
| 0.05 | front bezel | temple key L |

## Fields of view

| field | result |
|---|---|
| eye box 24 x 16 mm seen by the camera, trim +0 deg | clear |
| eye box 24 x 16 mm seen by the camera, trim -3 deg | clear |
| eye box 24 x 16 mm seen by the camera, trim +3 deg | clear |
| full 87 x 87 degree field of the camera (information) | touches front body 1.152, camera mount L 0.231, plate rear L 183.578, plate front L 42.099, cover window L 0.047 |
| VL53L5CX Rx exclusion zone, travel -0.3 | clear |
| VL53L5CX Tx exclusion zone, travel -0.3 | clear |
| optical opening, travel -0.3 | clear |
| VL53L5CX Rx exclusion zone, travel +3.3 | clear |
| VL53L5CX Tx exclusion zone, travel +3.3 | clear |
| optical opening, travel +3.3 | clear |
| gaze cone from the eye's centre of rotation through the optical opening | clear |
| LED A to the cornea (360 rays), 57 degrees off its axis | clear |
| LED B to the cornea (360 rays), 57 degrees off its axis | clear |


Room kept for a new routing of FRONT. Nothing may stand in it:

| room | result |
|---|---|
| camera flap, connector side, 0.40 mm high, 19.7 mm2 beside the receptacle; mated 0.70, trim +0 deg | free |
| camera flap, connector side, 0.40 mm high, 18.8 mm2 beside the receptacle; mated 0.70, trim -3 deg | free |
| camera flap, connector side, 0.40 mm high, 20.7 mm2 beside the receptacle; mated 0.70, trim +3 deg | free |
| camera flap, connector side, 0.40 mm high, 19.6 mm2 beside the receptacle; mated 0.80, trim +0 deg | free |
| camera flap, connector side, 0.40 mm high, 18.5 mm2 beside the receptacle; mated 0.80, trim -3 deg | free |
| camera flap, connector side, 0.40 mm high, 20.6 mm2 beside the receptacle; mated 0.80, trim +3 deg | free |
| around the depth sensor, 1.0 mm high, 58 mm2 per side, travel -0.3 | free |
| around the depth sensor, 1.0 mm high, 58 mm2 per side, travel +3.3 | free |

Numbers after a part name are mm3 of that part inside the field. The full 87 degree field of the camera is wider than the eye and is listed for information: it sees the lens plates and a corner of the body, not a fault.

Margin between the optical opening and the edge of the lens plates, mm: -0.30: 1.4, +0.00: 1.4, +0.80: 1.38, +1.65: 1.27, +2.50: 1.0, +3.30: 0.4

## Can it be put together

Each part is moved back along its assembly path in steps; the table gives the largest overlap on the way.

| path | largest overlap, mm3 | between |
|---|---|---|
| temple key, from the front along the temple | 3.023 | temple key L / front body |
| temple shell onto the key, from behind | 0.0 |  |
| camera mount along its slope | 0.0 |  |
| slider tray, from the front | 0.0 |  |
| slider adapter onto the tab of the slider, on the bench, from below | 0.0 |  |
| slider with its adapter into the tray, from the front | 0.0 |  |
| carriage with plate, magnet and both rods, from the front, over the adapter | 0.0 |  |
| bezel, swinging about the hooks under the brow (0 to 10 degrees) | 0.0 |  |
| bezel against the body, 0 to 10 degrees | 0.955 | front bezel / front body |
| lid onto the shell, from the nose side | 0.277 | temple left lid L / temple left shell L |

Overlaps up to a few mm3 at the hooks, the snaps of the lids and the TPU pegs are plastic that gives way.

## Rods, threads, shrinkage, print plates

Way of each guide rod along x before something stops it (rods cut to +0 / -0.2 mm):

| rod | free, mm | stopped by |
|---|---|---|
| rod_upper, to the temple | 0.15 | front body |
| rod_upper, to the nose | 0.15 | front body |
| rod_lower, to the temple | 0.15 | front body |
| rod_lower, to the nose | 0.45 | front bezel |

Thread in plastic, point included: screw bezel 0 3.9 mm, screw bezel 1 L 3.9 mm, screw camera L 4.3 mm, screw key 0 L 1.8 mm, screw key 1 L 1.8 mm, screw lid L 3.9 mm.

Bought optics in printed seats that shrink. Overlap, mm3:

| fit | overlap |
|---|---|
| plate_front in carriage, printed part at 100.0 % | 0.0 |
| plate_front in carriage, printed part at 99.7 % | 0.0 |
| plate_front in carriage, printed part at 99.5 % | 0.0 |
| plate_rear in front_body, printed part at 100.0 % | 0.0 |
| plate_rear in front_body, printed part at 99.7 % | 0.0 |
| plate_rear in front_body, printed part at 99.5 % | 0.0 |
| cover_window in front_bezel, printed part at 100.0 % | 0.0 |
| cover_window in front_bezel, printed part at 99.7 % | 0.0 |
| cover_window in front_bezel, printed part at 99.5 % | 0.0 |

Parts on the build list of each 3MF, which is what a slicer places:

| plate | wanted | placed |
|---|---|---|
| plate_1_front_ASA_black | 8 | 8 |
| plate_2_fine_ASA_black_0.2_nozzle | 10 | 10 |
| plate_3_keys_PA-CF | 6 | 6 |
| plate_4_soft_TPU | 8 | 8 |
| plate_5_dock_ASA_black | 2 | 2 |
| plate_6_latch_PETG_orange | 1 | 1 |
| plate_7_fixtures_PLA | 10 | 10 |

## Fit on the head

Keys in three sizes. Same body, same temples. The width between the temples is taken at the rear end of the lids; the head should be 4 to 8 mm wider, so that they press lightly.

| key, degrees of splay | between the temples, mm | head breadth above the ears, mm | overlaps |
|---|---|---|---|
| 4 | 142.6 | up to 150 | none |
| 6 | 149.4 | 150 to 157 | none |
| 7 | 152.9 | over 157 | none |

Head surface from the means of the NIOSH survey (nearfar/head.py). The sellion is assumed 7 mm in front of the cornea.

| part | average head: gap, mm | overlap, mm3 | nose +4 mm: gap, mm | overlap, mm3 |
|---|---|---|---|---|
| front body | 1.54 | 0.0 | 0.0 | 46.48 |
| front bezel | 5.62 | 0.0 | 2.11 | 0.0 |
| carriage L | 8.25 | 0.0 | 6.03 | 0.0 |
| slider tray L | 10.68 | 0.0 | 10.68 | 0.0 |
| temple left shell L | 0.95 | 0.0 | 0.95 | 0.0 |
| temple left lid L | 0.05 | 0.0 | 0.05 | 0.0 |
| temple right shell R | 0.95 | 0.0 | 0.95 | 0.0 |
| temple right lid R | 0.08 | 0.0 | 0.08 | 0.0 |
| ear tip short L | 0.0 | 48.36 | 0.0 | 63.34 |
| nose pad S L | 0.0 | 0.67 | 0.0 | 230.36 |

A gap of 12 means 12 mm or more. The lids and ear tips are meant to touch: they press lightly above the ears. With a bridge 4 mm higher than average the body would touch the nose, so the glasses then sit 2 to 3 mm further out on the pads: use pad L, or move `y_apex` and `pd`.

## Printed parts

| part | material | size, mm | cm3 | closed, one body | wall, 1st percentile | share under 0.8 mm | overhang over 45 deg, mm2 | has to carry itself for, mm (at height) |
|---|---|---|---|---|---|---|---|---|
| front body | ASA | 144.6 x 45.3 x 7.1 | 6.563 | yes | 0.58 | 6 % | 157.3 | 1.6 (0.4) |
| front bezel | ASA | 144.6 x 45.3 x 6.5 | 3.704 | yes | 0.45 | 14 % | 380.9 | 1.4 (1.0) |
| temple key | PA-CF | 20.5 x 14.2 x 3.5 | 0.582 | yes | 1.09 | 0 % | 9.3 | - |
| carriage | ASA | 45.2 x 37.1 x 4.1 | 0.312 | yes | 0.4 | 20 % | 16.3 | 2.0 (2.1) |
| slider adapter | ASA | 8.8 x 2.1 x 3.2 | 0.042 | yes | 0.78 | 3 % | 8.9 | 2.1 (2.0) |
| slider tray | ASA | 32.9 x 6.0 x 3.2 | 0.131 | yes | 0.6 | 54 % | 0.0 | - |
| camera mount | ASA | 24.0 x 16.1 x 12.0 | 0.946 | yes | 0.6 | 7 % | 3.7 | 1.4 (8.7) |
| temple left shell | ASA | 98.9 x 14.4 x 6.8 | 2.739 | yes | 0.8 | 0 % | 6.4 | 0.6 (0.9) |
| temple left lid | ASA | 98.9 x 14.4 x 2.0 | 1.322 | yes | 0.98 | 0 % | 1.6 | - |
| temple right shell | ASA | 98.9 x 14.4 x 6.8 | 2.812 | yes | 0.75 | 2 % | 27.0 | 1.7 (1.4) |
| temple right lid | ASA | 98.9 x 14.4 x 3.3 | 1.323 | yes | 0.6 | 3 % | 20.3 | 2.0 (1.0) |
| ear tip short | TPU | 39.2 x 26.1 x 5.3 | 1.796 | yes | 0.83 | 1 % | 0.0 | - |
| nose pad S | TPU | 13.1 x 15.8 x 8.7 | 0.468 | yes | 1.0 | 0 % | 7.5 | 0.5 (2.0) |
| ear tip long | TPU | 46.1 x 26.0 x 5.3 | 1.894 | yes | 0.84 | 1 % | 0.0 | - |
| nose pad L | TPU | 13.1 x 15.9 x 10.3 | 0.596 | yes | 1.0 | 0 % | 8.5 | 1.4 (2.0) |
| dock clip | ASA | 19.0 x 30.3 x 12.5 | 1.61 | yes | 0.83 | 0 % | 71.5 | 1.6 (0.6) |
| dock cover | ASA | 19.0 x 26.8 x 4.5 | 0.737 | yes | 0.6 | 8 % | 85.8 | 4.6 (3.4) |
| dock latch | PETG | 5.3 x 22.9 x 13.0 | 0.431 | yes | 1.27 | 1 % | 3.1 | 0.4 (3.6) |
| plate dummy | PETG | 43.0 x 29.6 x 1.9 | 1.966 | yes | 1.85 | 0 % | 0.0 | - |
| phantom base | PLA | 162.6 x 104.0 x 59.5 | 76.788 | yes | 2.2 | 0 % | 0.0 | - |
| phantom eye | PLA | 17.0 x 56.2 x 54.7 | 17.026 | yes | 3.0 | 0 % | 95.4 | 3.6 (13.7) |
| rig face | PLA | 70.1 x 75.0 x 7.1 | 6.301 | yes | 0.59 | 5 % | 106.9 | 1.6 (0.4) |
| rig base | PLA | 68.0 x 104.0 x 16.0 | 29.504 | yes | 2.38 | 0 % | 0.0 | - |
| travel gauge | PLA | 40.0 x 5.0 x 2.0 | 0.234 | yes | 2.0 | 0 % | 0.0 | - |
| temple key splay 6 | PA-CF | 20.7 x 14.2 x 3.6 | 0.612 | yes | 1.08 | 0 % | 9.3 | - |
| temple key splay 7 | PA-CF | 20.8 x 14.2 x 3.8 | 0.627 | yes | 1.09 | 0 % | 9.1 | - |
| camera mount trim m3 | ASA | 24.2 x 16.1 x 12.0 | 0.924 | yes | 0.6 | 8 % | 3.8 | 1.2 (8.7) |
| camera mount trim p3 | ASA | 23.9 x 16.1 x 12.0 | 0.963 | yes | 0.6 | 7 % | 3.6 | 1.5 (8.7) |

Walls under 0.8 mm are deliberate: carriage lip 0.4, tray floor 0.6, bezel ledge 0.45, skin behind the mark and the pilot holes 0.5 to 0.6. The last column is the longest way, inside one layer, from a point with nothing below it to the next supported point: the width of a ledge, the length of a tongue, half the span of a bridge. **The ledge for the windows in front_bezel needs a support** (PRINT.md); the others are bridges of a few layers: the filled mark, the drive fin, the window of the camera mount, the hood over the USB-C shell. The button of the right temple prints on six webs that are cut afterwards.

## Mass and balance

| part | count | g, all | material | source |
|---|---|---|---|---|
| cell | 2 | 8.0 | cell | data sheet, listing or volume |
| front body | 1 | 7.02 | ASA | volume x density |
| slider | 2 | 6.4 | steel | data sheet, listing or volume |
| plate rear | 2 | 4.64 | PMMA | data sheet, listing or volume |
| plate front | 2 | 4.64 | PMMA | data sheet, listing or volume |
| front bezel | 1 | 3.96 | ASA | volume x density |
| cover window | 2 | 3.39 | PMMA | data sheet, listing or volume |
| ear tip short | 2 | 3.26 | TPU | volume x density |
| temple right shell | 1 | 3.01 | ASA | volume x density |
| temple left shell | 1 | 2.93 | ASA | volume x density |
| camera mount | 2 | 2.02 | ASA | volume x density |
| core | 1 | 1.6 | board | data sheet, listing or volume |
| wires, solder, adhesive, foam | 1 | 1.5 |  | allowance |
| temple left lid | 1 | 1.42 | ASA | volume x density |
| temple right lid | 1 | 1.42 | ASA | volume x density |
| temple key | 2 | 1.23 | PA-CF | volume x density |
| nose pad S | 2 | 0.85 | TPU | volume x density |
| carriage | 2 | 0.67 | ASA | volume x density |
| slider nut | 2 | 0.6 | steel | data sheet, listing or volume |
| camera | 2 | 0.6 | module | data sheet, listing or volume |
| rod upper | 2 | 0.49 | steel | data sheet, listing or volume |
| flex flat | 2 | 0.33 | flex | data sheet, listing or volume |
| slider tray | 2 | 0.28 | ASA | volume x density |
| screw camera | 2 | 0.28 | steel | data sheet, listing or volume |
| screw bezel 1 | 2 | 0.22 | steel | data sheet, listing or volume |
| screw lid | 2 | 0.19 | steel | data sheet, listing or volume |
| rod lower | 2 | 0.17 | steel | data sheet, listing or volume |
| screw key 0 | 2 | 0.15 | steel | data sheet, listing or volume |
| screw key 1 | 2 | 0.15 | steel | data sheet, listing or volume |
| flex camera flap | 2 | 0.12 | flex | data sheet, listing or volume |
| flex tail left | 1 | 0.12 | flex | data sheet, listing or volume |
| screw bezel 0 | 1 | 0.11 | steel | data sheet, listing or volume |
| flex tail parts left | 1 | 0.1 | ic | data sheet, listing or volume |
| flex tail parts right | 1 | 0.1 | ic | data sheet, listing or volume |
| slider adapter | 2 | 0.09 | ASA | volume x density |
| flex tail right | 1 | 0.08 | flex | data sheet, listing or volume |
| flex parts left | 1 | 0.08 | ic | data sheet, listing or volume |
| flex parts right | 1 | 0.08 | ic | data sheet, listing or volume |
| tof | 1 | 0.07 | ic | data sheet, listing or volume |
| spring | 2 | 0.06 | steel | data sheet, listing or volume |
| magnet | 2 | 0.05 | steel | data sheet, listing or volume |
| ir filter | 2 | 0.04 | acrylic | data sheet, listing or volume |
| flex camera stiffener | 2 | 0.03 | FR4 | data sheet, listing or volume |
| tof stiffener | 1 | 0.02 | FR4 | data sheet, listing or volume |
| led a | 2 | 0.01 | led | data sheet, listing or volume |
| led b | 2 | 0.01 | led | data sheet, listing or volume |
| flex bend | 2 | 0.01 | flex | data sheet, listing or volume |
| flex flap parts left | 1 | 0.01 | ic | data sheet, listing or volume |
| flex flap parts right | 1 | 0.01 | ic | data sheet, listing or volume |
| hall | 2 | 0.0 | ic | data sheet, listing or volume |

**Total 62.6 g.** Centre of gravity in the head frame: x -1.9, y 7.5, z -6.9 mm (z = 0 is the cornea).

Nose 54 g, ears 9 g together (level head, support at the pads and at the bend of the ear tips). The pads lean on the flanks of the nose, only 0.30 of their normal points upwards, so each presses with more than half the weight: 0.45 N and **4.0 kPa** on 111 mm2 with a friction of 0.3 (2.7 kPa with 0.6, 7.8 kPa without friction). About 4.3 kPa closes the small vessels of the skin, so expect marks after an hour. Glasses under 30 g feel light; this prototype is about twice that and front-heavy.

## Homing magnet

Field at the Hall sensor (2 x 1 mm N52, 1.91 mm away): -0.3 mm: 22.54 mT, 0.0 mm: 16.36 mT, 0.3 mm: 11.21 mT, 0.6 mm: 7.26 mT, 0.9 mm: 4.39 mT, 1.2 mm: 2.41 mT, 1.5 mm: 1.09 mT, 2.0 mm: 0.14 mT, 3.3 mm: 0.88 mT.
Coming from near, the output of a typical DRV5032FA (operates at 3 mT) switches ON at **1.10 mm** of travel, over the spread of the part (4.8 to 1.5 mT) between 0.85 and 1.39 mm. Going to near it lets go at 1.39 mm (1.10 to 1.69). Beyond 1.9 mm the field reaches 0.88 mT at most, too little to switch on again (1.5 mT). 0.1 mm more air moves the point by 0.04 mm. Stray field of the motor is not included; the point is measured on every unit.

## Other faces

| fit | changed parameters | width, mm | unwanted overlaps |
|---|---|---|---|
| wide | pd 68.0 | 149.6 | 0 |
| narrow | pd 58.0, pl_a 19.6, pl_b 14.2, ap_a 15.8, ap_b 12.8, bo_a 15.2, bo_b 11.8, tof_port [11.4, 7.2], ln_x0 -20.0, ln_x1 25.0, rod_top [-19.7, 18.7], rod_bot [-9.1, 4.9], fork_x -1.7 | 139.6 | 0 |

The flex is a rigid pattern for PD 63. Within PD 60 to 66 the standard size works: the lens centres are then off by 1.5 mm at most, 0.4 prism dioptres per eye at 2.5 D. Outside that the FRONT flex needs a new outline too.
