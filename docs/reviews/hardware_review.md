# Hardware review: CORE, FRONT, DOCK (Rev A)

## Status after fixes (2026-12-27, PCB agent)

The review below is unchanged and describes the first version. This table describes the boards after the fix round. Both boards were changed; no board of the first version was ordered. "Checked" means by a script on the final files: `hardware/core/gen/check_all.sh`, results in `hardware/core/fab/checks.txt` and `hardware/front/fab/checks.txt`. Nothing was built or measured.

| # | State | Evidence and remarks |
|---|---|---|
| B1 | **Fixed** | Rear copper of the brow re-ordered: V28, V15, left motor, V31, left cell, ground. `check_flex.py`: signals over motor lines **25.5 mm in total, all of it crossings, longest piece 1.38 mm**. The same script on the first version finds 973 mm and SCL1 with 148 mm in one piece. PCLK and D0..D3 of the left camera lie over ground for 94 to 96 % of their length, SCL1 for 93 %. CAML_TRIG, a slow line, follows the edge of the ground area for 84 mm. 1 uF + 100 nF from VBAT_L to ground at J1 (C16, C17) and at the left fold (C18, C19). Remaining: SDA0, SCL0, TOF_INT, TOF_LPN and HALL_L run mostly over the V31 and left cell lines, which are quiet supplies with capacitors. J1 changed its lower row for this, on both boards |
| H1 | **Fixed in the files, fab must confirm** | Openings are land + 0.05 mm. Black photo-imageable mask in seven areas, own gerber layer `Flex_mask_areas`, film coverlay elsewhere. Checked: 0 openings outside the areas, areas end 1.55 mm or more from every fold line, lands 0.22 mm or more apart (web 0.12 mm), shared openings for the 0.4 mm rows. PCBWay has not been asked yet whether it combines both on one flex |
| H2 | **Fixed** | All parts around the depth sensor stand fully on its stiffener, C11 0.5 mm or more off it. Checked for all five stiffeners: 0 lands across an edge or closer than 0.5 mm outside it. This is also R12 of the CAD agent |
| H3 | **Fixed** | U6 TPS7A2028DQNR and U5 TLV75801PDRVT, same packages and pinouts (TI datasheets). Q1 stays DMG1024UV-7 with alternates in the Notes. The pin numbers of the alternates are **not** confirmed: compare the drawings first |
| H4 | **Fixed in the notes, fab must confirm** | 1/3 oz base, 25 to 30 um finished. Only 58 of 185 vias are filled and capped, marked in a layer of their own. Order_Notes says "Advanced PCB, ask the engineers first". Vias of 0.45 mm: only 15 of 55 ground vias had the room. The 0.10 mm ring of the others stays |
| H5 | **Open, needs a purchase** | Buy one HM01B0-MNA-00FT870 and two 505550-2420 before FRONT is ordered. Mated height set to 0.80 mm in `camgeom.py` and boards.json |
| M1 | **Improved** | R7 46.4 k, R8 10.0 k, both 0.1 %, 0402 (Yageo, 25,538 and 167,069 in stock on DigiKey pages). V31 = 3.10 V, 3.07 V at the LDO in the worst case, about 3.0 V at the RF pins by calculation. The values of the review (51.1 k / 11.0 k) were not used: 11.0 k in 0.1 % had no stock. There is still little margin: keep the brown-out level below 3.0 V |
| M2 | **Fixed** | C2 0.80 mm and C3 1.34 mm from pins 2 and 3, all on L6, no via. C31, 10 uF, on the V31 side of L1 |
| M3 | **Fixed** | 100 nF at each supply pin on both camera flaps (C20..C25), 0.83 to 1.04 mm from the pin, over the stiffener |
| M4 | **Prepared, tuning open** | L2, C10, L3 form the tee of the antenna maker, C9 is a spare. L2 and L3 are 0 ohm. Tuning needs a network analyser and the closed temple. The feed still runs without ground under it |
| M5 | **Fixed** | C28 moved to x = 2.45..3.05, y = 2.87. Order_Notes: no V-cut, tabs only at y 4..9 on the front edge and y 7..9.5 on the rear edge |
| M6 | **Fixed outside the boards, helped on CORE** | Procedure in docs/bringup.md. CORE now has TP6 (GND) 0.97 mm from TP5: one bent wire resets the chip. Rev B: load switch with long-press reset |
| M7 | **Fixed as far as the part allows** | Arrow with FRONT beside J1 on both boards, both point the same way when mated. A turned plug still fits: the first power-up stays at 0.1 A |
| L1 | **Fixed** | 1.2 mm or more, bent once over a 2.4 mm rod. In Order_Notes, schematic, boards.json and the folded STEP |
| L2 | **Open** | 0.1 mm polyimide stiffeners behind the capacitor columns, U2, U3 and the LEDs need a pocket in the body. Question to the CAD agent |
| L3 | **Accepted** | Rev B: 100 ohm in TRIG |
| L4 | **Fixed** | U7 takes its enable from V28: DVDD comes after IOVDD |
| L5 | **Accepted** | Harmless, Rev B: MCP73832 |
| L6 | **Accepted** | Left motor leads: 1.4 ohm for one winding by calculation (0.22 V at 150 mA). The firmware's derating stays |
| L7 | **Partly fixed** | FRONT: two fiducials at J1, one on each camera flap. A second one per flap found no room. CORE: no room, rails only |
| L8 | **Fixed** | Same BOM header as DOCK, block "supplied by customer" in the workbooks, job file of FRONT without impedance control |
| L9 | **Fixed / accepted** | The dead VBUS area belongs to V31 now. The bulk capacitors stay where they are |

New voltage drops on FRONT, calculated from the copper: V31 to the depth sensor 32 mV, left cell 75 mV at 0.3 A.

Final checks: KiCad 7.0.11 and 9.0.8 design rules 0 errors and 0 open connections on both boards, electrical rules 0. Schematic = board: 327 pins (CORE) and 218 pins (FRONT). J1 50 of 50, cameras 24 of 24 on each side. KiCad 9 lists two notes on CORE: C9 and C10 are marked "do not fit" in the schematic, which the KiCad 7 board format cannot store.

---

Independent review, 2026-12-27. Nobody here designed these boards. No board file was edited.

- Files reviewed: `core.kicad_pcb` md5 `d6a61852`, `front.kicad_pcb` md5 `3f4b4b5b` (re-routed at 06:10 during the review; all FRONT results below are from the new file), `dock.kicad_pcb` md5 `66a2cc88`.
- Method: netlists exported again with kicad-cli; board data read with pcbnew; mating, overlap, voltage drop and clearances computed with separate scripts; datasheets fetched. "Computed" means from the board file. Nothing was built or measured.
- FRONT coordinates: head frame seen from the front, mm. CORE coordinates: medial face, x rearwards from the front edge, y down from the top edge, mm.

**Verdict: do not order FRONT yet. CORE can go after H3 and H4. DOCK can be ordered.**

| Severity | Count |
|---|---|
| Blocker | 1 |
| High | 5 |
| Medium | 7 |
| Low | 9 |

---

## Blocker

### B1. FRONT: the left camera's clock and sync lines run on top of the chopped motor lines for 14 cm
**Evidence (computed).** On the brow, rear-copper order from the top is VBAT_L (y 21.35..22.35), ML_A1 (21.05), ML_A2 (20.65), ML_B1 (20.25), ML_B2 (19.85), V31. The front-copper bus lies directly above, 25 um of polyimide away:

| Signal (F.Cu) | Total length | Length directly over | Length over GND |
|---|---|---|---|
| SCL1 (y 21.13) | 187 mm | **ML_A1, 146 mm** | 30 mm |
| CAML_LVLD (20.93) | 185 mm | **ML_A1, 141 mm** | 29 mm |
| CAML_FVLD (20.72) | 184 mm | **ML_A2, 145 mm** | 21 mm |
| HALL_L (20.32) | 115 mm | **ML_B1, 112 mm** | 1 mm |
| TOF_LPN (19.91) | 110 mm | **ML_B2, 92 mm** | 13 mm |
| CAML_PCLK, D0..D3 | 187..194 mm | VBAT_L, 147..150 mm | 25..31 mm |

A 0.1 mm line over 25 um of polyimide has about 160 pF/m, so SCL1 has about 23 pF to the motor and 17 pF to everything else. The STSPIN220 output edge is 10 ns (ST datasheet, unloaded) and swings the full cell voltage at every chopper cycle.

ngspice, 4.2 V edge, 2.2 k pull-up: **SCL1 falls from 2.8 V to 0.49 V.** It stays below the camera's VIL (0.84 V) for 16 ns and below its VIH for 95 ns. LVLD with an assumed 150 ohm driver dips to 1.65 V, under the ESP32-S3's VIH (2.33 V).

The load of the flex will slow the edge, so I varied it:

| Motor edge | SCL1 lowest | Below VIL | Below VIH | LVLD lowest |
|---|---|---|---|---|
| 10 ns | 0.49 V | 16 ns | 95 ns | 1.65 V |
| 30 ns | 0.72 V | 7 ns | 98 ns | 2.33 V |
| 60 ns | 1.03 V | never | 102 ns | 2.56 V |

So SCL1 leaves its valid high level in every case; LVLD only with fast edges. This is a likely fault, not a certain one. It is ranked Blocker because the change costs nothing before the order and a new flex after it.

**Consequence.** False I2C clocks on the left camera and broken lines in the left picture are likely whenever the left motor is energised, which is when the picture is needed. How often depends on the camera's input filter and drive strength, which Himax does not publish. The right camera is fine: its bus lies over GND for 86 to 94 % of its length (CAMR_LVLD 63 %, it crosses SDA0 for 14 mm). No design-rule check reports this. Afterwards it can only be fixed with a new flex.

There is also no capacitor from VBAT_L to GND anywhere on FRONT, so the return current of PCLK and D0..D3 has no way from VBAT_L to GND at the camera end.

**Fix (rear copper of the brow, |x| < 52; the widths add up on paper).** From the bottom edge upwards:

| Net | y from | y to |
|---|---|---|
| V28 0.45 | 16.80 | 17.25 |
| V15 0.40 | 17.37 | 17.77 |
| ML_A1, A2, B1, B2, 0.25 each, 0.12 gaps | 17.89 | 19.25 |
| V31 0.50 | 19.37 | 19.87 |
| **GND** | 20.0 | 21.2 |
| VBAT_L 1.0 | 21.33 | 22.33 |

- Move the row of GND vias at y = 18.6. Widths and gaps were added up, not routed.
- Add 1 uF + 100 nF from VBAT_L to GND near x = +50 and near J1.
- Then nothing on the front copper lies over a motor line. The motors pass under the Hall sensors: about 0.1 mT against a 3 mT threshold, harmless.
- Repeat the overlap check after routing. Rule: no CAM*, SDA*, SCL*, HALL* or TOF* track over ML_* or MR_*.

---

## High

### H1. FRONT: coverlay openings are drawn 1:1 with the pads. A film coverlay cannot be made that way
**Evidence.** Order_Notes: "Coverlay: black polyimide, 12.5 um + 15 um adhesive", "expansion 0", webs of 0.22 mm. The pads include 0201 at 0.35 x 0.36, X2SON at 0.25 x 0.55 (U2, U3) and 16 pads around U1 with 0.22 mm webs.
- JLCPCB asks for 0.1 mm of opening per side. Epec asks for at least 0.003 in more than the pad, and about 0.020 in between mechanically cut openings.
- PCBWay lists 8 mil as the smallest coverlay bridge. With 0.1 mm per side, 0.22 mm of web becomes 0.02 mm.

**Consequence.** Either the order is held for questions, or adhesive and misregistration cover part of the small pads and the 0201 and Hall parts do not solder.

**Fix.** Decide now instead of leaving it open in "what to check":
1. Black **photo-imageable flexible solder mask** in every component area (J1, J2, J3, U1 with its passives, U2, U3, the capacitor columns, R1..R4, D1..D4), opening = pad + 0.05 mm per side.
2. Film coverlay only from there on, above all in the four fold zones, overlapping the mask by 0.5 mm and at least 1 mm away from any fold.
3. Put this in Order_Notes and in a separate gerber layer.

### H2. FRONT: seven joints sit across the edge of the depth sensor's stiffener (R12 is still open)
**Evidence (computed, share of each pad on the FR4).** R6 1.0 / 0.0, R7 0.0 / 1.0, R8 1.0 / 0.0, C15 0.93 / 0.0, C14 0.5 / 0.5, R5 0.0 / 0.56, C11 0.0 / 0.2. The flex leaves that edge at 5 degrees and drops 0.3 mm to the skin. The re-route of 06:10 did not move these parts.

**Consequence.** One pad is held, the other bends. 0201 joints and ceramics crack during assembly. R7 and R8 are the mandatory pull-up of RSVD6 and pull-down of I2C_RST: the depth sensor fails intermittently.

**Fix.** Move each part fully onto the FR4 (inside |x| < 3.7, y 10.3..14.7) or at least 0.5 mm outside it. They fit without a larger stiffener: U1's body covers |x| < 3.2, y 11.0..14.0. C14 and R5 (turned) at y = 10.5, R7 (turned) at y = 14.5, R6, R8 and C15 upright at |x| = 3.6. C11 goes 0.7 mm up, clear of the edge. Routing not tried.

### H3. BOM: three ICs have no stock at DigiKey
| Line | Status found | Fix, same footprint |
|---|---|---|
| U6 TPS7A2028PDQNR | 0, lead time 26 weeks (two listings) | **TPS7A2028DQNR**: 2.8 V, X2SON-4 1x1, 6,760 in stock, active. No output discharge: V28 falls more slowly after CAM_EN goes low |
| U5 TLV75801PDRVR | 0, 3,000 due 29 Dec 2026 | **TLV75801PDRVT** (same part, small reel): 3,470 |
| Q1 DMG1024UV-7 | 0, lead time 40 weeks | Same part at LCSC, C2759893: 3,420 on 17 Nov, check again. Substitutes DigiKey offers: SI1034CX-T1-GE3, SSM6N36FE. Compare Vth max (1.0 V) and pinout first |

**Consequence.** A turnkey assembly order stops at the purchasing step.
**Fix.** Put the alternates in the Notes column and buy these three before the boards.

### H4. CORE: the order is outside PCBWay's normal process on four points and may be held or refused
| Item | On the board | PCBWay capability table | Class |
|---|---|---|---|
| Outer track and gap | 0.10 / 0.10 mm (320 mm of it) on 35 um | 35 um: normal 5/6 mil, medium 5/5. 18 um: medium 4/4 | past medium |
| Via ring | 0.10 mm = 3.94 mil | normal 5 mil, medium 4 mil | just past medium |
| Hole to copper, inner | 0.20 mm = 7.9 mil | normal 8 mil, medium 6.5 mil | medium |
| 6 layers | 0.80 mm | 0.9 mm normal, 0.70 mm next column | medium |
| All 183 vias filled and capped | type VII | 70 % fill normal, 100 % fill high difficulty | high |

Capping adds more plated copper on the outer layers, which makes 0.10 mm etching there harder still.

**Fix.**
1. Change "0.5 oz base, plated to 35 um" to "**1/3 oz base, 25 to 30 um finished is fine**". Voltage drop allows it: the worst V31 path loses 24 mV at 35 um.
2. Give vias a 0.45 mm pad wherever the 0.10 mm gap survives (most GND vias).
3. Type VII only where a via is in or touches a land: 49 vias in lands and 17 at the edge of one. The rest: plugged and covered.
4. Order as "Advanced PCB" with an engineering question first. The instant quote will be wrong.

### H5. Camera: buy one HM01B0-MNA-00FT870 and plug it into a 505550-2420 before FRONT is ordered
The pin map in the design is right for the documented module, but the sources disagree on what is in the box.

| Speaks for the design | Speaks against |
|---|---|
| Himax datasheet for -00FT870, table 2.1 (p. 14) and figure 2.1 (p. 15): same 24 pins, Molex 503776-2410 | From p. 14 on, that datasheet calls the part -**01**FT870 |
| Vendor STEP file `HM01B0-MNA-00FT870.STEP`: 7.50 x 14.75 x 5.32 mm, exactly the Molex version | DigiKey states 20.0 x 12.5 x 3.39 mm. 12.5 mm is the width of a 24-way 0.5 mm FFC tail |
| Open board "Pinto2" uses a 505550-2420 with the sister module HM01B0-ANA-00FT870. Its pin list matches ours pin for pin after conversion, IOVDD at 2.8 V included | SparkFun's boards use a 24-way 0.5 mm FFC socket and a completely different pin order for their HM01B0 |
| | Molex pairs 505550 with **505551** (B8, mated height **0.80 mm**). 503776 is not named anywhere as a mate |

**Consequence.** With the FFC version, FRONT, both camera flaps and both mounts are scrap.
**Fix.** One module (USD 12.33, 832 in stock) and two receptacles. Check: plug present, clicks, 24 contacts, pin 1 = AGND and pin 2 = AVDD by meter, lens axis to connector 10.0 mm. The mated height in `camgeom.py` should be 0.80, not 0.70 (0.1 mm: the CAD can take it).

---

## Medium

### M1. V31 has no margin above the ESP32-S3's 3.0 V minimum
0.55 V x (1 + 510/110) = 3.10 V. Reference +-1 % and two 1 % resistors (+-1.65 %) give 3.02 V. Copper to L1 loses 24 mV at 0.34 A (computed) and L1 about 34 mV (0.1 ohm assumed): **2.96 V at the RF pins, worst case**. Upwards the camera inputs are the limit (IOVDD + 0.3 V = 3.1 V), so the value cannot simply be raised.
**Fix:** R7 = 51.1 k, R8 = 11.0 k, both **0.1 %** (3.105 V; check that 0.1 % exists in 0201, otherwise 0402). Set the ESP32 brown-out level for a 3.0 V rail. V31 leaves regulation below about 3.24 V of cell voltage at 500 mA.

### M2. CORE: decoupling of the RF supply is far from the pins
VDD3P3 (U1 pins 2, 3): C2 is 3.3 to 3.7 mm away and C3 3.8 to 4.2 mm, both through two vias and a piece of L4. Espressif asks for 10 uF on this rail plus 1 uF; there is only 1 uF + 100 nF behind L1. All other U1 supply pins have a capacitor at 0.8 to 1.5 mm.
**Fix:** swap L1 (23.4 / 5.0) with C2 and C3 (23.6 / 6.3 and 7.0), so that both capacitors sit on L6 between L1 and the pins, without a via. Add 10 uF on the V31 side of L1.

### M3. FRONT: camera capacitors are 18 to 29 mm from the camera connectors
J2: V28 22 to 29 mm, V15 18 to 19 mm. J3: 20 to 24 mm. Himax (section 2.3.2) asks for 0.1 uF + 10 uF on AVDD, DVDD and IOVDD close to the connector. AVDD and IOVDD also share one 0.10 to 0.15 mm trace. Expect noise in dark pictures.
**Fix:** three 100 nF 0201 (pins 2, 11, 12) on the flap beside each connector, over the 0.2 mm stiffener. The 10 uF parts may stay.

### M4. CORE: the antenna will not be matched, and the footprints cannot hold Johanson's network
- Johanson's own board needs three parts (1.0 pF, 2.7 nH, 3.9 nH) in a **tee** (series, shunt, series). CORE has a **pi** (C9, L2, C10): there is no second series position.
- The feed runs 3.7 mm without ground under it (x 24.2..27.9), about 3 nH in series.
- The wires of the right cell pass the antenna zone at y >= 9, about 3.5 mm from the antenna.

**Fix:** add a 0201 series position on the feed at x of about 25 (0 ohm for now). Tune in the closed temple with cell and wires in place. Until then, promise BLE at arm's length only.
Correct as drawn: 0.15 mm over 0.10 mm gives 53 ohm; no copper on any layer in x > 24.2; the flex tail ends at CORE x = 13.5.

### M5. CORE: the light watchdog's capacitor sits 0.24 mm from the edge where the board is broken out
C28 (C_P, 1 nF) covers x 0.24..0.60 at y 2.45. Order_Notes puts mouse bites or V-cuts on the short edges only. A cracked, shorted C28 is one of the three faults that hide: the LEDs still work, but the stuck-pin protection is gone (docs/analysis/01).
**Fix:** move C28 to x >= 1.5. Or say in Order_Notes: "no V-cut; tabs only at y 5..9 on the front edge". Keep the boot self-test either way.

### M6. Bring-up: CORE can be started alone, but the way is not written down, and there is no reset from outside
- **USB alone, without a cell, is not reliable.** The charger is limited to 196 mA. Processor plus BLE transmission needs about 250 mA (docs/analysis/03: 71 + 176).
- The LDO enable is tied to VBAT: with soldered cells the board can never be switched off.
- CHIP_PU is only on TP5 (lateral face, 23.4 / 9.5), out of reach in the closed temple. Firmware that stops the USB block cannot be recovered without opening it.

**Procedure to add to the documents:**
1. Bench supply on BT1: 3.8 V, limit 0.5 A. + is at 21.5 / 9.0, - at 23.2 / 9.0. Never at the same time as a cell.
2. Without FRONT: TP1 = 3.10 V, then with CAM_EN high TP2 = 2.80 V and TP3 = 1.50 V. Current under 0.1 A.
3. DOCK or four wires on the USB pads. Together with the bench supply this is safe: the charger limits itself to 4.20 V. Set the supply to 4.1 V for this step, so that the charger does not push current into it.
4. Bad firmware: hold the button, connect TP5 to ground for a moment (wire from the USB pad G), let go of TP5, then of the button. The chip waits in the USB loader.

**Fix for the case:** a 1.5 mm hole with a plug over TP5. Rev B: a load switch with long-press reset.

### M7. J1 can be plugged in turned by 180 degrees
Hirose: "This connector is NOT polarized." Computed for the turned position: V28 lands on GND, V31 on IR_K and TOF_LPN, V15 on the HALL_L output, **both VBAT_L contacts on driver outputs MR_A1 and MR_A2**. In the housing the tail prevents it, on the bench nothing does.
**Fix:** an arrow and "FRONT EDGE" on both legends, a line in assembly.md, and a first power-up from the bench supply with the limit at 0.1 A.

---

## Low

| # | Finding | Fix |
|---|---|---|
| L1 | Fold radius 1.0 mm at 0.12 mm thickness is 8.3 x. PCBWay says 7 to 10 x for two layers, JLCPCB 10 x | State 1.2 mm or more, bend once over a rod |
| L2 | U2, U3 (X2SON), the capacitor columns at x = +-55 and R1..R4 / D1..D4 have no stiffener | 0.1 mm polyimide stiffeners on the opposite face where the pocket allows |
| L3 | ESP32 outputs (3.1 V) into the cameras (2.8 V, VIH max = IOVDD + 0.3 V): no margin | M1 helps. Rev B: 100 ohm in TRIG |
| L4 | V28 and V15 start together. Himax wants DVDD after IOVDD (t2 >= 0) | Rev B: take the enable of U7 from V28 |
| L5 | MCP73831 STAT drives 5 V through 10 k into GPIO43. Firmware sinks it, but not in the boot ROM. About 0.2 mA, harmless | Rev B: MCP73832 (open-drain STAT) with a pull-up to V31 |
| L6 | The left motor's leads add 1.5 ohm (0.23 V at 150 mA). With a hot coil and a 3.3 V cell the current limit is just reached | Keep the firmware's derating below 3.5 V |
| L7 | No fiducials on either board, only on future rails. 0.4 mm parts on a flex | Two 0.5 mm fiducials at J1 and at each camera flap |
| L8 | CORE and FRONT use a different BOM header from DOCK. The camera modules, cells and slider are not on any BOM. FRONT's job file says "ImpedanceControlled": true, the notes say none | One header (the DOCK one), a "supplied by customer" block, clear the flag |
| L9 | Dead VBUS area on L4 (x 13.6..14.3, one via). 22 uF bulk capacitors 5.4 to 11 mm from the drivers' VS pins | Give the area to V31. Bulk: acceptable, 2.2 uF sits at 1.1 mm |

---

## Checked and correct

| Check | Result |
|---|---|
| ESP32-S3-PICO-1, 57 pads against the datasheet | All match. GPIO26 (pad 28) free, 30..35, 53, 54 open. N8R2 leaves GPIO33..37 free. pinmap.json: 38 of 38 agree with the netlist |
| Straps | GPIO0 10 k up + button; GPIO3 to LDO enables (500 k pull-down inside); GPIO45, 46 to DIR inputs (no pull-up): VDD_SPI 3.3 V, normal boot |
| CHIP_PU, VDD_SPI | 10 k + 1 uF; 1 uF at 1.5 mm |
| STSPIN220, both | 17 pads match. TOFF 47 k + 1 k / 22 nF = 37 us, EN 10 k / 10 nF, STBY 1 nF (36 k pull-down inside: off in reset). MODE1 = MODE2 = high gives the four step modes in the SPEC. 150 mV / 1 ohm = 150 mA |
| TLV75801P, TPS7A20 | Pinouts, enable high, output capacitance in range. Dropout 140 mV max at 500 mA. Load peak about 480 mA by adding the maxima in docs/analysis/03 (Wi-Fi off) against a 530 mA minimum limit |
| MCP73831-2 | Pinout, 5.1 k = 196 mA, 4.7 uF in and out |
| IR driver | Every value and direction as in docs/analysis/01, R_COM 15 ohm included. D1, D2, Q1 the right way round |
| USBLC6 (both), DRV5032FA, VL53L5CX | Pinouts right. VL53L5CX: LPn, INT, RSVD6 47 k up, I2C_RST 47 k down, RSVD5 open, A1 corner as in ST figures 4 and 32 |
| J1 mating | Own computation, matched by position only: 50 of 50 nets, 0.185 mm row offset (contact style) |
| Camera mating | Own computation: 24 of 24 on both sides, faces opposed, 0.000 mm along the row |
| DOCK to CORE | VBUS, D-, D+, GND meet, 0.00 mm. CC1 and CC2 have separate 5.1 k. USB-C lands match KiCad's library |
| Numbering on the bottom side | U1, U2, U3, U5 counter-clockwise seen from their own side |
| Lands | ESP32, QFN, DFN, WSON, X2SON, SOT-563/666, DF40, 505550, EVQ-P7 against KiCad and Espressif libraries: centres within 0.08 mm |
| Voltage drop (solved on the copper) | V31 to L1 24 mV, VBAT to LDO 15 mV at 0.9 A, FRONT V31 to the depth sensor 33 mV, VBAT_L 76 mV at 0.3 A |
| J1 current | 0.3 A per contact: VBAT_L 2, V31 2, GND 9, motors 1 each: enough |
| Folds | No via within 1.6 mm, no pad within 2.3 mm, traces cross the temple folds at 90 degrees, inside corners 1.0 mm or more |
| Rules | KiCad DRC run again: 0 / 0 / 0 on all three, no exclusions, limits not loosened. Schematic = board: 322 + 198 pins |
| Mask webs | 0.22 mm or more everywhere (black mask rule). PCBWay asks 4 to 4.5 mil |
| Fab files | Gerbers plotted again from the board: identical to the packages, both boards |

## BOM: stock and status
DigiKey, stored pages from October to December 2026. All active.

| Part | Stock | Second source |
|---|---|---|
| ESP32-S3-PICO-1-N8R2 | 1,004 | none. Not N8R8. Buy spares |
| STSPIN220 | 16,763 | |
| MCP73831T-2ACI/MC | 10,986 | |
| TPS7A2015PDQNR | 552 | buy early |
| USBLC6-2P6 | 211,719 | |
| BAT54LP-7B | 204,407 | |
| EVQ-P7A01P | 110,942 | |
| DF40C-50DS / -50DP | 23,740 / 38,845 | |
| 505550-2420 | 19,756 | Molex marks sister parts of this series "not recommended for new design" |
| VL53L5CXV0GC/1 | 10,440 | |
| DRV5032FADMRR | 8,479 | |
| VSMY1850X01 | 4,379 | |
| HM01B0-MNA-00FT870 | 832 | none |
| USB4105-GF-A, Mill-Max 0906-2 | 86,010 / 55,145 | |

0ZCJ0050FF2G and LTW-C191TS5: active, stock not seen. 2450AT18A0100001E: datasheet current, stock not seen. LQG15HS2N0S02D and ERJ-PA2F15R0X: distributor listings found, stock not read.

## What it costs
**My estimate. No quote was obtained and no published price was found for these exact classes.** Five sets, without shipping and duty:

| Item | USD |
|---|---|
| CORE bare, 6 layers, advanced class | 200 to 450 |
| FRONT bare, 2-layer flex 207 x 42 mm, stiffeners on both faces | 150 to 400 |
| DOCK bare | 10 to 40 |
| Assembly of CORE (two faces, LGA, X-ray) and FRONT (carrier, two faces) | 400 to 900 |
| Parts, five sets, cameras included | 350 to 550 |
| **Total** | **about 1,100 to 2,300** |

FRONT fits PCBWay's flex limit (8.668 x 27.5 in). Ask for it one-up with FR4 rails: the outline leaves more than half the panel empty.

## Not verified
- J1 lands against the Hirose drawing itself (compared with KiCad's library, which cites it).
- Pin numbers in the DMG1024UV figure. Sources differ on which half is "1", but both readings give the same circuit.
- DOCK hole size for the Mill-Max pin.
- Johanson's ground clearance (only in a drawing the reader could not open).
- L1's resistance, the HM01B0's output drive strength (150 ohm assumed in B1), and everything about the slider.
- Stock figures are from stored pages. Look again on the day of the order.

## Sources
[ESP32-S3-PICO-1](https://documentation.espressif.com/esp32-s3-pico-1_datasheet_en.pdf), [Espressif schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html), [STSPIN220](https://www.pololu.com/file/0J1624/STSPIN220.pdf), [TLV758P](https://www.ti.com/lit/ds/symlink/tlv758p.pdf), [TPS7A20](https://www.ti.com/lit/gpn/TPS7A20), [MCP73831](https://ece4873y202008.ece.gatech.edu/sd20f27/MCP73831.pdf), [DRV5032](https://www.ti.com/lit/gpn/drv5032), [BAT54LP](https://diodes.com/datasheet/download/BAT54LP.pdf), VL53L5CX DS13754 (local copy), [HM01B0-MNA-00FT870](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/4886/HM01B0-MNA-00FT870.pdf), [SparkFun's HM01B0 copy](https://cdn.sparkfun.com/assets/b/3/e/8/e/HM01B0-MNA-Datasheet.pdf), [Pinto2](https://github.com/antimatter15/Pinto), [DigiKey, camera](https://www.digikey.com/en/products/detail/himax/HM01B0-MNA-00FT870/14109821), [Molex B8 series](https://www.tti.com/content/dam/ttiinc/manufacturers/molex/Products/PDF/B8%20Series%20Datasheet.PDF), [Molex 505550-2420](https://www.molex.com/en-us/products/part-detail/5055502420), [Hirose DF40](https://cdn-shop.adafruit.com/product-files/2227/ed_DF40_20140305-337786.pdf), [Johanson antenna](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf), [PCBWay capabilities](https://www.pcbway.com/capabilities.html), [PCBWay flex](https://pcbway.com/FPC-Rigid-Flex-PCB/Flex-PCB.html), [JLCPCB flex](https://jlcpcb.com/capabilities/flex-pcb-capabilities), [Epec on coverlay](https://www.epectec.com/articles/feature-sizes-for-coverlay-and-soldermask-in-high-density-flex-pcbs.html), [TPS7A2028DQNR](https://www.digikey.ca/en/products/detail/texas-instruments/TPS7A2028DQNR/26655806), [TLV75801PDRVT](https://www.digikey.in/en/products/detail/texas-instruments/TLV75801PDRVT/10434633), [DMG1024UV-7](https://www.digikey.ca/en/products/detail/diodes-incorporated/DMG1024UV-7/2270821), [DMG1024UV-7 at LCSC](https://lcsc.com/product-detail/MOSFETs_Diodes-Incorporated-DMG1024UV-7_C2759893.html).
