# Near Far FRONT, Rev B: order notes

Two-layer flex for the thin frame, one piece from the right temple over the brow to the left temple. Risso Design.

**State: drawn and checked in software. Never built. Order it only after one camera module has been tried in a loose 505550-2420.**

## Board
| Item | Value |
|---|---|
| Quantity | Five bare (usual minimum), **one assembled** |
| Files | `gerbers/` (RS-274X), drill in `front.drl` (Excellon, mm) |
| Outline | `front-Edge_Cuts.gm1`, 206 x 27 mm overall, laser cut |
| Type | Flexible, 2 layers, **rolled annealed** copper |
| Base | Polyimide 12.5 um, adhesiveless |
| Copper | 12 um (1/3 oz) finished on both sides. Thin on purpose: the hinge bends it |
| Cover over everything that bends | **Black** polyimide film coverlay, 12.5 um + about 14 um adhesive, both sides |
| Cover at the parts | **Black photo-imageable flexible solder mask**, 20 to 25 um, inside the areas of `front-Flex_mask_areas*` |
| Total | 0.09 mm without stiffeners |
| Finish | ENIG on the lands. No nickel under the film: it would crack in the hinge |
| Smallest track and gap | 0.10 / 0.10 mm |
| Smallest via | 0.20 mm hole, 0.45 mm pad, covered |
| Mask openings | As drawn: land + 0.05 mm on every side. The rows of J1 and of J2, J3 share one opening each. Do not add webs there |

If 12 um copper on 12.5 um polyimide is not available: 18 um on 25 um works too, but the hinge then lasts about half as long. Tell us first.

## Stiffeners
| Where | Layer file | Side | Material |
|---|---|---|---|
| J1 (right tail), depth sensor U1, left cell and fuse | `front-Stiffener_rear*` | Rear (B) | FR4 0.3 mm |
| Behind J2 and J3 (camera flaps) | `front-Stiffener_front*` | Front (F) | FR4 0.2 mm |

## Folds and the hinge
`front-Fold_lines*`. For assembly, not for cutting. Ship flat.
- **Hinges** (between x = 62.9 and 73.0 mm on both sides): this piece moves every time the glasses are folded. No vias, no parts, no stiffener, no mask, traces at a right angle.
- Camera flaps: 65 degrees to the rear, inside radius 0.95 mm, once.
- LED branches: a step of 2 mm to the rear, once.

## Assembly
Parts on both faces. BOM `NearFar_FRONT_RevB_BOM.xlsx`, centroid `NearFar_FRONT_RevB_centroid.csv` (origin = middle of the frame, y up), drawing `NearFar_FRONT_RevB_assembly.pdf`.
- J1 (DF40C-50DP) must sit within 0.05 mm of its lands. Contact 1 is at the free end of the tail.
- J2, J3 (Molex 505550-2420) on the rear face. The dot marks pin 1 of our numbering, which is pin 1 of the camera module.
- D1..D4 and R1..R4 on the rear face. The line on the legend is the **cathode**.
- U1 (VL53L5CX): keep the protective film on. No cleaning after soldering. Moisture level 3.
- J4, J5, BT1 are bare pads: no paste, no part.
