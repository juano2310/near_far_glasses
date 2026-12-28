# Near Far CORE, Rev A: order notes

**Order this as "Advanced PCB" and ask the engineers first.** The instant quote does not know these classes: 0.10 mm track and gap on 6 layers at 0.8 mm, 0.10 mm via ring, some filled and capped vias.

Main board in the right temple: controller, two motor drivers, charger, supplies, antenna. Risso Design.

## Board
| Item | Value |
|---|---|
| Files | `gerbers/` (RS-274X, X2), drill in `core.drl` (Excellon, mm) |
| Size | 29.0 x 10.4 mm, corners 0.6 mm radius |
| Layers | **6** |
| Thickness | **0.80 mm** finished, +-10 % |
| Material | FR-4, Tg 150 or higher |
| Copper | Outer: **1/3 oz base, 25 to 30 um finished**. Inner: 0.5 oz |
| Solder mask | **Black**, both sides, expansion 0. Smallest web 0.22 mm |
| Legend | White, both sides |
| Finish | ENIG. The four square pads on the top side are contacts for spring pins: keep them flat and clean |
| Smallest track and gap | 0.10 / 0.10 mm |
| Vias | One drill: 0.20 mm hole through all layers. Pad 0.40 mm, ground vias 0.45 mm where there is room |
| **Via fill** | **Filled with resin and capped with copper (IPC-4761 type VII): only the @VII@ vias marked in `core-Vias_filled_and_capped*`.** They lie in or touch the land of a part. The other @REST@: plugged and covered with mask |
| Impedance | One line: 50 ohm, layer 6, 0.15 mm wide, over ground on layer 5. Please adjust the width to your stack |
| Castellations, gold fingers, blind vias | None |

## Stack
| Layer | Use | Thickness |
|---|---|---|
| L1 (F.Cu) | Medial face: J1, contacts, charger, signals | 25 to 30 um |
| prepreg | | 0.10 mm |
| L2 (In1) | Ground | 17 um |
| core | | 0.13 mm |
| L3 (In2) | Signals, ground fill | 17 um |
| prepreg | | 0.17 mm |
| L4 (In3) | V31 and VBAT areas, signals, ground fill | 17 um |
| core | | 0.13 mm |
| L5 (In4) | Ground, reference of the antenna line | 17 um |
| prepreg | | 0.10 mm |
| L6 (B.Cu) | Lateral face: controller, drivers, antenna, signals | 25 to 30 um |

The 0.10 mm from L5 to L6 matters. The rest may follow your standard 0.8 mm stack.

## Assembly
Parts on **both faces**. BOM `NearFar_CORE_RevA_BOM.xlsx`, centroid `NearFar_CORE_RevA_centroid.csv` (seen from the top, origin = lower left corner, mm). Drawing: `NearFar_CORE_RevA_assembly.pdf`, both faces, enlarged.
- The board is smaller than the assembly minimum: panel with rails, fiducials on the rails, **tabs with mouse bites only on the two short edges, front edge between y = 4 and 9 mm, rear edge between y = 7 and 9.5 mm. No V-cut**: small ceramics stand near the corners. The long edges slide in rails and must be smooth. The board has no fiducials of its own.
- First side: top (F). Second side: bottom (B) with U1.
- U1 (ESP32-S3-PICO-1) is a 7 x 7 mm LGA with 56 lands at 0.4 mm. X-ray after reflow, please. Moisture level 3: bake if the bag was open.
- C9 and C10 are **not fitted**. They tune the antenna later, together with L2 and L3 (series, shunt, series). L2 and L3 are 0 ohm for now.
- The arrow with FRONT next to J1 points to the front of the glasses, as on the flex: the two connectors have no key.
- Pin 1 is a white dot. D1, D2: the line is the cathode.
- Stencil 0.10 mm, laser cut, electropolished. Paste openings are in the paste layers.
- J2, BT1 and TP1..TP6 are bare pads: no paste, no part.

## What to check before you order
1. Compare our lands for J1 with the current Hirose drawing DF40C-50DS-0.4V(51), and those for U1 with the Espressif drawing.
2. Ask PCBWay to confirm the stack and the width of the 50 ohm line.
3. The antenna needs a measurement in the closed temple with a network analyser. First boards work with L2 = L3 = 0 ohm, range is not proven.
