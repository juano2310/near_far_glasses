# DOCK: order notes

USB-C charging and flashing dock for the right temple. 15 x 25 x 1.2 mm, 2 layers. Rev A.

## Board
| Item | Value |
|---|---|
| File | `fab/near_far_dock_gerbers.zip` (gerbers, plated and unplated drill, job file) |
| Size, layers | 15.0 x 25.0 mm, 2 layers, 1 design |
| Material, thickness | FR-4, **1.2 mm**. Not 1.6: the spring contact tails are 1.75 mm long |
| Copper | 1 oz (35 um) both sides |
| Solder mask, legend | Black, white |
| Finish | ENIG |
| Smallest track and gap | 0.20 / 0.15 mm |
| Smallest hole | 0.30 mm via, 0.60 mm finished for the spring contacts |
| Smallest mask web | 0.22 mm, between the USB-C leads |
| Outline | Two half-round notches, radius 1.1 mm, for M2 screws. Routed |

## Assembly
`fab/dock_bom.xlsx` (or `.csv`) in PCBWay columns, `fab/dock_centroid.csv`. All parts on one side, 12 parts, 8 lines. The four spring contacts go through the board and need hand or selective solder. Fit them square: hold them in the printed cradle or in a drilled block while the tails are soldered.

## What was checked
| Check | Result | How |
|---|---|---|
| Design rules | 0 errors, 0 warnings | KiCad 7.0.11, `fab/drc.txt` |
| Unrouted | 0 | same |
| Schematic against board | 39 of 39 pins agree | script, `fab/netlist_check.txt` |
| 3D | board and parts in `dock.step` | exported, looked at |
| Built and powered | **not yet** | |

## Contact order
Seen from the parts side with the USB opening down: **GND, D+, D-, VBUS**, 2.54 mm apart. Face to face with CORE that puts VBUS on the pad nearest the lens, and the cable hangs down.

The two supply pins are at the ends on purpose. A row that lands one or two pitches off always leaves one of them open, so no supply current can flow through a data line. A temple put in upside down would swap VBUS and GND: the pad row sits 3.7 mm above the middle of the temple, so the pins then meet plastic. Keep that key in the clip.

## First power-up
1. No glasses in the cradle. Plug in USB. The LED lights. Measure 4.75 to 5.25 V between the outer contacts, VBUS on the side marked 5V.
2. Short the outer contacts with 10 ohm, 5 W for a few seconds. The LED must stay lit (0.5 A is the hold rating). With a dead short it goes out and comes back a few seconds after the short is gone.
3. Then the glasses. Charging draws about 200 mA. The computer must list "USB JTAG/serial debug unit".

## Without this board
The same job with a cut USB cable:
1. Take a USB 2.0 cable with a USB-A plug and cut off the other end. USB-A needs no CC resistors. A cut USB-C cable does: without 5.1 k from CC to GND the source stays off.
2. Check the wires with a meter. Do not trust the colours, but they are usually red VBUS, white D-, green D+, black GND.
3. Put a 0.5 A resettable fuse (Bel 0ZCJ0050FF2G or any leaded 0.5 A type) in the red wire. This is not optional: there is a lithium cell on the other side.
4. Solder four spring contacts into a piece of 2.54 mm perfboard, tips level. On the glasses the row reads VBUS, D-, D+, GND from the lens to the ear. Wire the perfboard while it lies against the temple, so that nothing gets mirrored.
5. Keep the cable under 1 m and the untwisted part of D+ and D- under 30 mm. At 12 Mbit/s that is enough.
6. Hold the perfboard against the pads with the cradle or a clothes peg. VBUS is the pad nearest the lens. Look twice.

There is no ESD part in this version. Touch the computer case before the contacts.

## Rebuild
`gen/export.sh` makes every file here again from the scripts in `gen/`.
