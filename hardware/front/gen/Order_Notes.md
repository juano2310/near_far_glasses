# Near Far FRONT, Rev A: order notes

Two-layer flex, one piece from the right temple over both lenses to the left temple. Risso Design.

## Board
| Item | Value |
|---|---|
| Files | `gerbers/` (RS-274X), drill in `front.drl` (Excellon, mm) |
| Outline | `front-Edge_Cuts.gm1`, 207 x 42 mm overall, laser cut. Every inside corner has a radius of 1.0 mm or more |
| Type | Flexible, 2 layers, rolled annealed copper |
| Base | Polyimide 25 um, adhesiveless |
| Copper | 1/2 oz (18 um) finished on both sides |
| Cover over the folds and long runs | **Black** polyimide film coverlay, 12.5 um + 15 um adhesive, both sides |
| Cover at the parts | **Black photo-imageable flexible solder mask**, 20 to 25 um, both sides, inside the areas of `front-Flex_mask_areas*` |
| Total | 0.12 mm without stiffeners |
| Legend | White, both sides |
| Finish | ENIG |
| Smallest track and gap | 0.10 / 0.10 mm |
| Smallest via | 0.20 mm hole, 0.45 mm pad, covered |
| Mask openings | As drawn: land + 0.05 mm on every side. The two rows of J1 and of J2, J3 each share **one** opening (0.4 mm pitch, no web between the contacts). Everywhere else the lands are 0.22 mm or more apart, which leaves a web of 0.12 mm or more. Do not add webs |
| Film and mask | All openings lie inside the mask areas. The film overlaps the mask by 0.5 mm at the border of an area. No mask on the folds: the areas end 1.5 mm or more from every fold line |
| Impedance control | None |

## Stiffeners
| Where | Layer file | Side | Material |
|---|---|---|---|
| Under J1 (right tail) | `front-Stiffener_rear*` | Rear (B) | FR4 0.3 mm |
| Under the depth sensor U1, 8.0 x 5.0 mm | same | Rear (B) | FR4 0.3 mm |
| Under the cell pads and the fuse (left tail) | same | Rear (B) | FR4 0.3 mm |
| Behind J2 and J3 (camera flaps) | `front-Stiffener_front*` | Front (F) | FR4 0.2 mm |

Bond with thermosetting film (3M 9077 or equal) before assembly. Tolerance of position 0.2 mm.

## Folds
`front-Fold_lines*` shows four lines. They are for assembly, not for cutting. No vias and no parts lie in these areas, traces cross at a right angle.
- Temples (x = +-66 mm): 90 degrees to the rear, inside radius **1.2 mm or more** (10 times the thickness), bent **once**, over a 2.4 mm rod.
- Camera flaps: 53 degrees to the rear, inside radius 1.2 mm or more, bent once, over the same rod.

Do not bend the boards for shipping. Ship flat.

## Assembly
Parts on both faces. BOM `NearFar_FRONT_RevA_BOM.xlsx`, centroid `NearFar_FRONT_RevA_centroid.csv` (seen from the front, origin = middle of the frame, y up). Drawing: `NearFar_FRONT_RevA_assembly.pdf`, both faces, enlarged.
- Fix the flex in a carrier or a panel with FR4 rails and three fiducials on the rails. One board per panel is fine.
- Fiducials on the flex: FID1 and FID2 at J1, FID3 and FID4 on the camera flaps (rear face). 0.5 mm copper, 1.0 mm opening.
- J1 (DF40C-50DP): contact 1 is at the free end of the tail, marked with a dot. It must sit within 0.05 mm of its lands. The arrow with FRONT points to the frame, as the arrow on CORE does: the two connectors have no key.
- J2, J3 (Molex 505550-2420) on the rear face. The dot marks pin 1 of our numbering, which is pin 1 of the camera module.
- U1 (VL53L5CX): keep the protective film on until the glasses are closed. No cleaning after soldering. Moisture level 3.
- D1..D4: the line on the legend is the **cathode**. Reversed parts stay dark and are hard to find later.
- J4, J5, BT1, TP1..TP4 are bare pads: no paste, no part.

## What to check before you order
1. Compare our lands for J1 (Hirose drawing DF40C-50DP) and J2/J3 (Molex 505550-2420) with the current drawings. The lands are 0.18 mm wide on purpose.
2. Measure the first HM01B0 module: 10.0 mm from lens axis to connector centre, pin 1 position.
3. Buy one HM01B0-MNA-00FT870 and two loose 505550-2420 first. The module must have the plug, not a flat cable.
4. Ask PCBWay to confirm two things: black photo-imageable mask together with film coverlay on one board, and the 0.12 mm webs.
