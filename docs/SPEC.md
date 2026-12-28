# Near Far: shared design contract

Working name: **Near Far** (gaze-aware autofocus glasses). Boards: **CORE**, **FRONT**, **DOCK**.
Everything here is binding for every work stream. If you must change a number, change it here, say why in the log at the end, and keep the others consistent.

## 0. What the user asked for
1. The attached V2 list (gaze-aware autofocus: two inner-rim IR eye cameras, VL53L5CX 8x8 depth map at the bridge, Alvarez plates moved by 5 mm planetary stepper sliders, STSPIN220 drivers, DRV5032 Hall homing, PCCR, vergence plus gaze-indexed depth fusion, 5-point calibration, BLE).
2. "Micro small. Super custom PCB. Use more than 2 layers if needed. Very thin PCB, maybe even flexible."
3. "Everything on Risso design style."
4. "Impress a professional working in this field." Honest limits beat big claims: say what was simulated, what was compiled, and what nobody has tested.

## 1. Architecture
- **One MCU**: ESP32-S3-PICO-1-**N8R2** (7 x 7 mm LGA56, 0.4 mm pitch, flash + 2 MB quad PSRAM + crystal + RF match inside). N8R2 and not N8R8, because we need GPIO33..37.
  The list uses two S3s because an S3 has one DVP port. We keep one S3: both cameras are wired to it in 4-bit mode on separate GPIOs, and firmware re-points the LCD_CAM inputs through the GPIO matrix between frames (L, R, L, R). No UART link, no second radio, no clock skew to estimate.
- **Eye cameras**: 2x Himax HM01B0-MNA-00FT870 (mono, 324x324, 3.6 um, 60 fps QVGA, <4 mW, 87 deg lens f/2.4 EFL 0.66 mm, head 5.0 x 5.0 mm, module 20.0 x 12.5 x 3.39 mm including its 24-contact 0.5 mm tail). DigiKey 3367-HM01B0-MNA-00FT870-ND, in stock. The OV2640 on the list is discontinued on the XIAO Sense and its head is 8 x 8 mm.
  I2C address 0x24 on both, so each camera has its own I2C bus. Registers: see /opt/ref/omv/drivers/sensors/hm01b0.c (MIT) and /opt/ref/picocam/rp2040_hm01b0/arducam/hm01b0_init.h. 0x3059: 0x02 = 8-bit, 0x22 = 1-bit, 0x42 = 4-bit.
  Module pads: 1 AGND, 2 AVDD28, 3 DGND, 4 TRIG, 5 FVLD, 6 LVLD, 7 SCL, 8 SDA, 9 INT, 10 DGND, 11 IOVDD, 12 DVDD15, 13 DGND, 14 MCLK, 15 DGND, 16 PCLK, 17..24 D0..D7.
  Tail is **hot-bar soldered** to 24 pads (0.5 mm pitch) on the FRONT flex. Pads on both faces of the flex, joined by vias, because the datasheet text does not say which face of the tail carries the contacts.
- **Depth**: VL53L5CX on the bridge of the FRONT flex.
- **Motion**: 2x 5 mm planetary stepper slider (12.1..12.7 mm motor, 30.4..30.9 mm overall, ~14 ohm/phase, 8 mm stroke, ~15 mm overall width before trimming the slider tab), 2x STSPIN220 on CORE.
- **Homing**: 2x DRV5032FA (push-pull, 20 Hz) on FRONT, 2 x 1 mm disc magnet on each carriage.
- **IR**: 4x VSMY1850X01 (0805, 850 nm, +-60 deg, 5/10/15 mW/sr at 100 mA) on FRONT, each with its own 220 ohm resistor beside it.
- **Batteries**: 2x 501235 class LiPo (5.0 x 12 x 35 mm, ~200 mAh, protection board fitted), one per temple, in parallel through the FRONT flex and a PTC.
- **USB**: no connector on the glasses. Four gold pads on CORE, exposed through the inner face of the right temple, meet pogo pins on DOCK (USB-C). Charging and flashing both go through DOCK.

## 2. Boards
House style: black solder mask, white silkscreen, ENIG. Fab limit from the user: **black mask cannot bridge pads closer than 0.22 mm**, so 0.4 mm pitch pads are 0.18 mm wide (0.22 mm gap).
Silkscreen: Risso Design outline mark at 4 mm or larger, pin-1 corner cut top left, never rotated relative to the reading direction; legend line in capitals, 1 mm text or larger: `RISSO DESIGN  ·  NEAR FAR CORE  ·  REV A` (split over lines where it must).
Mark path (48-unit box): frame `M12 3H45V45H3V12Z` stroke 2.5; R `M17 37V13H27L32 18V22L27 27H17M23 27L30 34V37` stroke 3.5.

### CORE (rigid, right temple)
- Envelope: **10.4 x 32.0 mm max**, smaller is better. 6 layers allowed, 0.8 mm thick (0.6 if the fab stack allows). Parts on both faces; max height 1.2 mm on the lateral face, 1.2 mm medial. Long axis = temple axis. Front end (towards the lens) carries the board-to-board connector, rear end the antenna.
- Rails: `VBAT` (3.0..4.2) -> LDO `V31` **3.1 V** 500 mA (TLV758P adjustable or a fixed 3.1 V part). 3.1 V, because it sits inside every part's range, runs the cells down to ~3.3 V, and keeps MCLK within 0.3 V of the camera I/O rail. `V28` 2.8 V (camera AVDD and IOVDD) and `V15` 1.5 V (camera DVDD) from small LDOs enabled by `CAM_EN`.
- Charger: linear, 1-cell, ~200 mA, from `VBUS` (MCP73831 DFN or smaller).
- 2x STSPIN220 from VBAT. Sense 1.0 ohm, VREF ~0.15 V -> 150 mA peak. MODE1 = MODE2 = high, so the levels of DIR and STCK at the rising edge of STBY choose 1/8 (0,1), 1/16 (1,1), 1/64 (1,0) or 1/256 (0,0) (DIR, STCK).
- IR safety driver: dual N-FET in series on the LED return. One PWM pin drives FET 1 directly and FET 2 through an AC-coupled charge pump. PWM stuck high or low -> LEDs dark in <10 ms. Gate pull-downs hold both off at boot.
- Button: one tactile switch on GPIO0 (wake, sleep, boot mode).
- USB pads: VBUS, D-, D+, GND, 1.6 mm round or square, 2.54 mm pitch, medial face, ESD part beside them. Keep them clear of other parts for the pogo pins.
- J1: Molex SlimStack 0.4 mm pitch, 50 way (502430-5010 receptacle on CORE, 502426-5010 plug on FRONT), long axis along the temple.

### FRONT (2-layer polyimide flex, ~0.12 mm)
Flat pattern in the head frame as seen **from the front** (+x = wearer's left, +y = up):
- Brow strip: x -58..58, y 16.6..23.6.
- Bridge tab: x -9..9, y 8..16.6. VL53L5CX centred at (0, 12.5), front face, FR4 stiffener behind, seated on a 5 deg downward wedge.
- Nasal tongues: from the bridge tab down each nasal rim, 3.2 mm wide, to y = -10.5. IR LEDs on the **rear** face (they look at the eye): A at (+-11.1, +1.5), B at (+-13.5, -8.5).
- End pieces: |x| 51.5..66, y -8..23.6 (narrow where not needed). Camera pad row, 24 x 0.5 mm, centred at (+-56.1, -3.2), row at 45 deg, the tail arriving from the lower-nasal side travelling up and out.
- Fold lines at x = +-66 (90 deg back, inside radius >= 1.5 mm, no vias or parts within 2 mm).
- Temple tails: right |x| 66..114, y 3.5..15.5, carrying the J1 plug (long axis along the tail, centre at x = -90) with FR4 stiffener; left 66..110 with battery pads and the PTC.
- Hall sensors on the brow, front face, near the slider's temporal end. Motor pads (4 per side) on the brow, front face, next to the motor's wire end.
The right temple is at **negative x** (wearer's right).
Coverlay black, white legend.

### DOCK (rigid, 2-layer)
USB-C receptacle, 5.1 k CC resistors, 4 pogo pins matching the CORE pads, one status LED. Sits in a printed cradle that clamps the right temple.

### Net list between CORE and FRONT (J1)
Right camera (suffix R) and left camera (suffix L): `CAMx_D0..D3`, `CAMx_PCLK`, `CAMx_FVLD`, `CAMx_LVLD`, `CAMx_TRIG`, `CAMx_MCLK` (one GPIO, two series resistors on CORE).
`SDA0/SCL0` (right camera + VL53L5CX), `SDA1/SCL1` (left camera), `TOF_LPN`, `TOF_INT`.
`MR_A1 MR_A2 MR_B1 MR_B2`, `ML_A1 ML_A2 ML_B1 ML_B2`, `HALL_R`, `HALL_L`, `IR_K` (all four LED cathode returns), `V31`, `V28`, `V15`, `VBAT_L` (left cell, 2 pins), `GND` (the rest).
The board owner fixes the J1 pin order to keep the flex planar, then assigns GPIOs to match (the GPIO matrix makes every camera signal free to move). Constraints: USB D-/D+ = GPIO19/20; `VBAT_SENSE` on an ADC1 pin (GPIO1..10); `BTN` = GPIO0; `DIR_R`, `DIR_L` on GPIO45/46 (they must be low at reset); GPIO26..32 not available; GPIO43 prints boot text, so give it something harmless.
Other MCU nets: `STCK_R`, `STCK_L`, `STBY` (shared), `EN_FLT` (both drivers, open drain), `IR_PWM`, `CAM_EN`.
**Output**: `hardware/pinmap.json` = {"NET": gpio_number, ...}. Firmware reads its pins from there.

## 3. Mechanics
(Rewritten by the mechanics agent on 2026-12-27 after the design pass. The model in hardware/cad is the master: params.py names every dimension. The first version is described in the log.)
Head frame, mm: X = wearer's left, Y = up, Z = forward. Origin midway between the corneas. Eyes at (+-31.5, 0, 0) (PD 63, parametric, tested at 58 and 68). The front leans 8 deg (pantoscopic) about X through (0, 0, 14); numbers below are in the un-leaned frame plane.
- **Look**: browline. A matt brow bar that runs on into the temples, two gloss cover windows, a thin rim. See docs/design_notes.md.
- **z stack**: eye-side face 12.0, inner skin 13.0 (the flex lies on it, 13.0..13.12), rear plate seat 14.0, plates 14.0..18.4, carriage lip 18.8, bezel 19.1..20.55, cover window 19.55..20.55. Depth 8.55.
- **Openings**: printed border of the window: superellipse a 17.8, b 13.4, n 2.4 (28 deg to each side, 22 deg up and down from the lens axis; 19.7 up and 24.2 down against the horizon). Body: a 17.1, b 12.2.
- **Alvarez plate: one optic, used four times** (front = rear turned over; right = left rotated 180 deg). Outline superellipse a 21.5, b 14.8, n 2.4. t(x,y) = t0 + A (x^3/3 + x y^2) - D x, t0 = 1.85 mm, PMMA n = 1.4906, A = 8.493e-4 /mm2 (2.5 D at 3.0 mm of travel), D = 0.1191. Cubic faces look at each other, gap 0.70 mm. An improved surface B with three quintic terms is in docs/optics.md.
- The front plate moves **nasally** for near. The optical centre moves half as far. Travel -0.3..+3.3 mm (-0.29..+2.76 D by ray trace, 0.846 D/mm).
- **Guide**: 1.0 mm steel rods. Upper rod at y +16.4, z 17.6 in two bushings 20 mm apart, lower rod at y -16.4 in a fork. Walls at the rod ends hold the rods along x. With a geared slider a 0.2 N/mm spring on the upper rod pushes to far (0.2 to 0.9 N) and takes out the screw backlash; a gearless slider would stall against it and works without, with `mot.backl`.
- **Slider** in the brow: axis along X at y = 20.5, z = 16.5, motor at the temple end, wires at x = +-57.5. Printed tray and adapter take up its spread.
- **Homing**: magnet on the carriage at x = 22.6 (far), y 18.4, 1.9 mm in front of the Hall sensor. Coming from near it switches ON at 1.10 mm of travel (0.85..1.39 over the spread of the DRV5032FA), going to near it lets go at 1.39 mm. Computed.
- Eye camera entrance pupil: (31.5 + 14.0, -13.8, 11.0), aimed at the iris (31.5, 0, -3.6), extra roll 33 deg, mirrored for the right. Mount: one part per side, one screw, plugs in from the eye side. Spare mounts turn the view by +-3 deg.
- LEDs as in the FRONT section, z = 12.6, windows in the eye-side skin.
- Depth sensor axis: 5 deg below the frame normal, so 13 deg below straight ahead. Its 45 deg field then covers +9.5 to -35.5 deg, which reaches a phone held low. Open port, no cover glass: with 5 mm of air in front, ST's note asks for a gasket.
- **Temples**: 14.4 high x 7.8 thick, top edge level with the brow (y = +25.0 at the front), outer face x = 72.3, falling 5 deg towards the ear and splayed 4 deg outward. Fixed. Joined by a printed key (PA-CF), screwed and glued into the temple: its angles set the fit. Three sizes: 4, 6 and 7 deg of splay for heads up to 150, 157 and more mm above the ears. CORE in the right one, a cell in each.
- **Eye camera connector**: mated height 0.80 mm nominal, 0.70 to 0.80 accepted. **Reset**: 1.2 mm pin hole in the lower 45 deg edge of the right temple, aimed between TP5 (`CHIP_PU`) and TP6 (GND). A 1.0 mm pin with its end cut at 45 deg bridges them (docs/assembly.md).
- Overall: 144.6 mm wide, 45.3 mm tall, about 62 g. Measured lists: hardware/cad/reports/check.md.
- Printer: Bambu Lab H2D, settings in hardware/cad/PRINT.md. Bodies black. No logo on visible faces; the filled Risso mark is debossed 0.4 mm at 10 mm on the eye side of the bridge and on the back of the dock clip. One orange part: the latch of the dock clip.

## 4. Firmware interfaces (firmware/components/nf_core, pure C++17)
One eye frame goes `EyeTracker::process` -> `GazeEstimator::push` -> `Fusion::update` -> `FocusController::update` -> `Axis::moveTo`.
- `nf_eye.h`: pupil and glint tracker. `EyeCfg::right`, `EyeCfg::orient` (0..7, picture orientation), `OrientCheck` finds the orientation from a few frames.
- `nf_calib.h`: 3D eye model, five-look calibration (`EyeMean`, `solveGaze`), slip-proof gaze (`solveEye`).
- `nf_gaze.h`: `GazeEstimator`: calibrated gaze, vergence with its sigma, frame slip, blink and saccade events.
- `nf_fusion.h`: `struct TofFrame { int64_t t_us; uint16_t mm[64][2]; uint8_t ok[64][2]; }` (row-major, row 0 = top, col grows towards the wearer's **left**, matching az+), `FusionIn`, `FusionOut`, `class Fusion`. Modes: `kAssociate` (ours) and `kList` (the rule from the list, kept for comparison).
- `nf_focus.h`: `class FocusController` (saccade and blink gate, dwell, hysteresis, far-safe timeout).
- `nf_motion.h`: `class Axis` (trapezoid profile, `tick()` returns step/dir for an ISR, backlash take-up, homing state machine, stall suspicion), `OpticsCal`.
- `nf_proto.h`: COBS + CRC16 frames shared by USB and BLE. Described in docs/protocol.md, with a client.
Simulator and benches: `sim/`. `make test` (unit tests, 10 s), `make bench` (every number below, about 40 min), `make images`. Results land in `sim/results/`.

## 5. Results (all simulated, 2026-12-27; nothing here has seen a real eye)
Ray-traced eyes with aspheric cornea, 8 deg lean, plate reflections, lashes, dark irises, blinks, exposure errors and mounting errors. `sim/results/*.txt` holds the full tables.
- **Tracker**, 5000 single pictures: found 98.8 % when at least 60 % of the pupil is visible, 0.36 px rms (ordinary light 0.26, dark iris 0.47, mascara 0.40, lens out of focus 0.51). Pupils 2 to 6 mm: 99 to 100 % found, 0.15 to 0.28 px. 6 to 7 mm: 96.7 %, 0.45 px. Wrong place (more than 2 px off) 0.7 % of single pictures; 0.07 % would pass a 5 % size test, 0.01 % of steady frames in the closed loop end more than 0.6 D off. The first tracker, on the same pictures: 89.6 % found, 35 % of them wrong.
- **Gaze and vergence** after five looks by an imperfect wearer, six people with a real unit's tolerances: 0.7 deg, 0.07 D rms from 0.4 to 4 m. **1 mm of frame slip: still 0.07 D** (was 0.36). 2 mm: 0.14 D. Never calibrated: about 1.2 D off, so calibration is not optional.
- **Closed loop**, 48 minutes, 4.5 mm/s slider, ours against the list's rule with the same eyes: settled error 0.12 against 0.30 D rms, within 0.25 D 95 against 83 % of the settled time, wrong refocuses 0.5 against 3.1 per minute, refocus done after 0.50 against 0.62 s (median). With one eye lost ours keeps 93 %, the list freezes. The loop uses exact projection plus the tracker's measured errors; with every picture ray traced and tracked, on the same two minutes, it gives 0.15 against 0.13 D (list 0.37 against 0.37).
- **The slider decides the speed.** Refocus median 0.87 s at 1.25 mm/s, 0.50 s at 4.5, 0.32 s at 25.
- Saccades are flagged 42 ms after they start, blinks after 63 ms (median, with 20 ms assumed for exposure, readout and tracking).
- Homing repeats to 2.3 um (worst 7 um) on a switch that samples every 27 to 75 ms, in 3 to 7 s depending on the slider. One million random retargets, no step lost.
- Cost: 55 kB of code, 19 kB of RAM per eye. ESTIMATED 5 to 10 ms per eye picture at 240 MHz, of 16.7 ms.
- The nasal LED position keeps the glint on the cornea for 96 % of gaze directions, against 58 % and 71 % for LEDs 30..45 deg from the camera.

## 6. Findings against the list (keep, they go in the design review)
- Two 3V3 regulators must not be tied across the bridge (list section 3, 4-wire bridge).
- XIAO: 11 free pins, the master needs 14.
- `1/clamp(d, 0.25, 2.5)` never goes below 0.4 D, so distance vision is always blurred. Beyond 2.5 m the target must be 0.
- The 3 m calibration point is 0.33 D, not infinity; the slope should be (2.5 - 0.33)/(near - far).
- The fusion rule has a gap (P_verg > 1.5 and the sensors agree) and blends two different objects: 0.7 x 2.5 + 0.3 x 0.4 = 1.87 D is wrong for both the phone and the wall.
- VL53L5CX 8x8: 15 Hz, +-5 % dark, 8..11 % at 5 klux, 3.5 m dark and 1.1 m at 5 klux on white. Not "millimetre precision out to 4 m".
- 3 mm of PD change is measured at the lens. The pupil itself moves ~1.65 mm in total.
- PCCR is not slip-proof with an oblique camera: 1 mm of slip shifts vergence by 0.86 D. A 3D eye model that solves for the slip brings that to 0.07 D (section 5).
- 2N7002 is not a logic-level part at 3.3 V.
- Parallel cells need matching before first connection, and a PTC.
- Corneal exposure: worst case 2 LEDs at 100 % duty, 8.9 mA, brightest bin, 15 mm: ~1.2 mW/cm2 against the 10 mW/cm2 limit.

## 7. Change log

### 2026-12-27, systems and tools agent: IR safety driver values (simulated in ngspice, sim/analysis/ir_driver.py)
Draw this circuit on CORE. All parts checked in 27 corners (-10/25/60 C, Vth 0.5/0.75/1.0 V, C +-20 %).
- `IR_K` -> drain of FET 2; source of FET 2 -> drain of FET 1; source of FET 1 -> GND. Dual N-FET **DMG1024UV-7** (SOT-563, Vth 0.5..1.0 V, 0.5 ohm typ at 1.8 V, VGS max +-6 V).
- `IR_PWM` -> gate 1 directly, **R_PD 100 k** gate 1 to GND.
- `IR_PWM` -> **C_P 1 nF C0G** -> node X; series Schottky pair **GND -> X -> gate 2** (BAT54 class: BAT54SW in SOT-323, or two BAT54L/BAT54LP in DFN1006 if that is smaller. Do not use the SOT-523 BAT54ST without a stock check: Diodes Inc. lists an end-of-life notice on its page).
- Gate 2: **C_H 10 nF X7R** and **R_B 100 k**, both to GND.
- Results: 7.6 mA per LED (7.2..8.1 mA over rail, resistor and temperature), gate 2 at 2.3..2.4 V from 2 % to 98 % duty. Pin stuck high: dark in 1.3 ms typical, 2.3 ms worst corner. Stuck low: < 1 us. Reset (pin floating): 15 us; reset with the 45 k internal pull-up: 1.3 ms. A pin that sits high from power-up, or one 60 us glitch, never lights the LEDs.
- `IR_PWM` must run at **20 kHz or faster** (80 kHz nominal). Below about 5 kHz the LEDs stay dark.
- Pin choice: not GPIO18, 19, 20 (high-level glitches at power-up) and not GPIO0, 43, 44 (pull-up at reset). GPIO1..14, 17, 21, 33..42, 47, 48 are fine.
- Limit of this circuit, for firmware: the charge pump catches a stuck pin, **not** a CPU that hangs while the LEDC timer keeps running. Two asks: (a) make `IR_PWM` with the RMT or a finite burst per camera frame (first 150 us only charges gate 2, so start the burst that much before the exposure), so that a hung CPU leaves the pin low; (b) boot self-test: drive the pin high and static for 10 ms, the eye cameras must go dark. That test finds the three latent faults (C_P short, R_B open, FET 2 shorted) that would otherwise hide.

### 2026-12-27, systems and tools agent: DOCK contact order and keying (please read, PCB and CAD agents)
- **Order stays VBUS, D-, D+, GND at 2.54 mm in one row.** VBUS and GND at the two ends is the safe order: a row that lands one or two pitches off always leaves one supply pin in the air, so no supply current can flow through a data line.
- A reversed temple is the one case that order cannot save (it swaps VBUS and GND). **PCB and CAD: do not centre the pad row on the temple. Put it at least 1.6 mm off the temple's long centreline (y = +9.5) or off the middle of the cradle pocket**, so that a temple put in upside down gives the pogo pins bare plastic instead of pads. Pad edge to nearest other bare copper: 1.5 mm or more.
- Pogo pin: Mill-Max 0906-2-15-20-75-14-11-0 (1.07 mm tip, 60 g at mid stroke). Working height from the DOCK top face to the pad: **4.3 mm** (3.6 min, 5.0 free). The USB-C shell is 3.26 mm high on the same face, so the temple clears it by about 1 mm if it overlaps.
- DOCK: 1.2 mm thick (the pogo tails are 1.75 mm long), outline about 14 x 23 mm, all parts on the pogo side, two edge notches for M2 screws. Exact numbers go into hardware/boards.json under "DOCK".

### 2026-12-27, mechanics agent: early changes that touch the boards (details in hardware/cad/REQUESTS.md)
- **Temple tails of the flex droop 8 deg** from the fold line at x = +-66 (direction (+-cos 8, -sin 8)). The front leans 8 deg and the temples are level: a straight tail would climb 6 mm inside the temple.
- **Motors at the temporal end** of the brow (wires leave at x = +-57.5), Hall sensors **nasal** of the slider at (+-24.2, +18.4), motor pads in a column at x = +-59.6, y 13.0..17.5. Reason: the motor's own magnets stay away from the Hall sensor, and its output becomes a side flag (ON = far part of the travel, OFF = near part), so homing always starts in the right direction.
- Flex stays out of x 61..66 above y 16.8 and out of a 2.6 mm circle at (0, 2.5): bezel screws.
- **Alvarez plate: t0 = 1.85 mm and gap 0.70 mm** (were 2.0 and 0.40). With D = 0.1191 (minimum thickness spread, 1.88 mm) the centre gap closes by D x travel = 0.39 mm at +3.3 mm, so a 0.40 mm gap lets the plates touch. The stack is still z 14.0..18.4.
- Temples splay 4 deg outward behind the front, so they clear the head at the ears. The front stays 144.6 mm wide.

### 2026-12-27, PCB agent: the HM01B0 module has a CONNECTOR, not a bare tail (please read, CAD agent)
I found the Himax module datasheet (HM01B0-MNA-00FT870-DS, figure 2.1, page 15). It contradicts section 1. What the drawing says:
- Head 5.0 x 5.0 mm (square), FPC tail 5.0 mm wide and 0.12 mm thick, connector end 7.5 x 4.5 mm with a 0.1 mm steel plate. Overall 14.75 x 7.5 mm. **Lens axis to connector centre: 10.0 mm.** DigiKey's "20.0 x 12.5 mm" is not this drawing; measure the first module.
- Lens top to steel plate bottom 3.27 +-0.15 mm, plus a 2.05 mm Poron pad glued to the back (peel it off).
- The end carries a **Molex SlimStack 503776-2410 plug, 24 way, 2 x 12, 0.4 mm pitch, on the side AWAY from the lens**. Mating receptacle: Molex 505550-2420 (503772-2410/-2420 are obsolete), mated height 0.70 mm. Pins 1..12 in the row nearest the head, 13..24 in the far row. Pin names as in section 1.
- So there is no hot-bar joint. FRONT gets one 505550-2420 per camera, on its REAR face. Cameras plug in and can be replaced.
- Geometry with the SPEC camera pose (pupil (45.5, -13.8, 11), aim at the iris, tail up and out): the module plane is tilted 53.4 deg to the frame plane about the 45 deg line u = (0.70, 0.71, 0), and the connector centre lands at about (54.3, -8.4, 12.8). FRONT therefore ends in a **camera flap**: a 45 deg fold line through (52.25, -6.4) (left side, mirror for the right), flap folded 53.4 deg rearwards, connector centre 4.8 mm beyond the fold. For that, the flex in the end piece has to lie at about **z = 16.7**. Between the brow (behind the slider) and the end piece the flex can make a gentle S-bend about a vertical axis at |x| = 47..52.
- If CAD needs the camera somewhere else, keep the 10.0 mm and the 4.8 mm and move both together.

### 2026-12-27, PCB agent: J1 part, tail length, first pin map
- Molex 502426/502430-5010: Octopart lists the 502426-5010 as obsolete, and the SPEC had plug and receptacle the wrong way round (502426 is the receptacle, 502430 the plug). Replaced by **Hirose DF40C-50DS-0.4V(51)** (receptacle, CORE) and **DF40C-50DP-0.4V(51)** (header, FRONT): both active, 0.4 mm pitch, 0.3 A per contact, stack 1.5 mm (was 1.0 mm).
- Stack in the right temple from the inside out: stiffener, flex (plane at about |x| = 66.4), 1.5 mm, CORE medial face, 0.8 mm, lateral parts up to 1.3 mm.
- Right tail ends at |x| = 98 (was 114). Longer, it would cover the USB pads on the medial face of CORE.
- First `hardware/pinmap.json` and `hardware/boards.json` are published. GPIOs may still move while CORE is routed; any change is logged here.
- All 38 usable GPIOs are spoken for. `CHG_STAT` (charger status, through 10 k) shares GPIO43 with the boot text and the U0TXD test pad: read it as an input after boot. HIGH = charge done, LOW = charging, floating = no VBUS.

### 2026-12-27, systems and tools agent: add R_COM 15 ohm in the LED return (PCB agent, please add one resistor on CORE)
- **R_COM 15 ohm, 0603 (0402 if there is no room), in series between `IR_K` and the drain of FET 2.** Everything else of the IR driver stays as posted.
- Reason: a short across one 220 ohm resistor (a solder bridge on the flex, for example) was the only single fault that could exceed the exposure limit: that LED would then run at about 590 mA (ngspice). With 15 ohm in the common return it stops at about 90 mA, under the LED's own 100 mA rating and under the corneal limit even at 15 mm on axis.
- Normal current per LED becomes 6.1 mA typical (5.8..6.4), was 7.6. Still inside the 3..8 mA of the original list. 24.4 mA for all four while the pin is high.

### 2026-12-27, PCB agent: CAD requests R1..R6 taken over, and a simpler camera pose
- R1 tails droop 8 deg, R2 keep-outs, R3 motor pads and Hall positions, R4 resistors on the front face, R5 ToF stiffener, R6 0.5 mm part-free edges and side-press button: all adopted. J1 stays on the **medial** face of CORE.
- **No S-bend and no z = 16.7 plane any more** (it would hit the motor at x 45..57.5). Instead the camera module is rolled **33 deg further about its own optical axis**. Pupil position, aim and field are unchanged. The connector then lands behind the flex plane, and one fold from a flat flex at z = 13.06 reaches it: fold line through (53.03, -9.41), direction (0.702, 0.712), 53.4 deg rearwards, connector centre 5.7 mm beyond the fold, at (55.45, -11.83, 8.44) in space (left side). Script: hardware/front/gen/camgeom.py. Rearmost corner of the module about z = 4.3 at (57, -14): needs a pocket in the temporal lower corner of the front.
- For firmware and the simulator: the raw image of each camera turns by 33 deg against the earlier pose (left and right mirrored). Only the image-to-camera rotation constant changes.
- Motor pads (x = 59.6, y 13.0..17.5) and the camera flap lie on the same flat plane (z = 13.06) and are 17 mm apart.
- Motor supply for the left motor, `HALL_R` and all power rails run on the rear copper of FRONT; the camera bus runs on the front copper.


### 2026-12-27, systems and tools agent: analysis results that ask something of others (docs/analysis/)
- **Slider speed is the biggest open risk (page 04).** With the nf_motion defaults (20:1, 0.5 mm screw, 1000 steps/s) the plate moves at 1.25 mm/s: a 2 D refocus takes 2.1 s, a young eye needs about 1 s. Everything before the move is about 84 ms. The sellers publish neither gear ratio nor screw pitch. First bench job: measure steps per mm. Under 2.5 mm/s, change the slider. The gearbox is not needed for force (the motor has about 3 times the needed torque even without it, estimated). BOM: please list a gearless 5..6 mm stepper slider beside the planetary one. CAD: keep the motor pocket long enough for either.
- **VREF divider (PCB agent): 196 k over 10 k from V31, 10 nF to GND, = 150 mV**, one divider for both drivers. With the driver's +-15 mV comparator offset the coil current is 128..173 mA worst case.
- **Dock mode (firmware agent): when VBUS is present, stop the depth sensor and the cameras.** Active draw is about 218 mA, the charger gives 200 mA: otherwise the cells never fill.
- **Drop STBY after every move** (firmware): a motor left on at standstill sits about 30 K above the room.
- Depth sensor is the largest consumer (95 mA of 218). Pausing it during steady gaze would take the runtime from 1 h 40 min to about 2 h 10 min. Optional.
- Section 6, last line: with R_COM fitted the healthy worst case is 1.1 mW/cm2 (6.4 mA, -10 C, 15 mm, both LEDs), normal use about 0.06 mW/cm2.

### 2026-12-27, systems and tools agent: R8 is solved on DOCK, CORE keeps its USB pad order
- PCB agent: **leave the four USB pads on CORE as they are** (VBUS at x = 15.4 ... GND at 23.02). CAD agent: request R8 is taken over by DOCK instead.
- DOCK is mirrored: seen from the parts side with the USB opening down, the contacts now read **GND, D+, D-, VBUS** from left to right. Face to face with CORE the USB-C opening then points **down**. boards.json carries the new positions.

### 2026-12-27, systems and tools agent: Studio
- `tools/studio/index.html`: one file, no network. USB, Bluetooth, replay of its own CSV, and a demo that is labelled as such everywhere. Opens straight into the demo with `#demo` at the end of the address.
- Test: `python3 tools/studio/test/run_tests.py`. It compares the settings table with `firmware/main/settings.cpp` and the camera roll with `sim/eye_render.h`, and decodes frames made by the firmware's own `nf_proto.cpp`. It also runs the firmware's list rule (`nf_fusion.cpp`, `nf_focus.cpp`) against the page's copy on 4000 frames. Run it after changing any of these.
- For docs/protocol.md: a reply longer than one frame goes on in the next one. The page takes a frame of exactly 1024 bytes as "more follows".
- `EyeImage` coordinates are read as raw picture pixels. Live turns the picture upright with `roll_deg` and `cam.orl` / `cam.orr`.

### 2026-12-27, firmware agent: numbers that changed, and why
- **`IR_PWM` is an RMT burst per picture, 78.125 kHz** (was LEDC, 80 kHz), as the systems agent asked. 78.125 kHz because a camera line is then exactly 5 PWM periods. Duty limit in code: 60 %. In idle the light is not off for good: one look of 0.15 s every 2 s, or nobody would notice that the glasses are worn again.
- **HM01B0 line length 384 clocks** (minimum is 376): 64.0 us per line, 60.1 pictures/s from 24 MHz MCLK. For the simulator: row k is exposed 64 us after row k-1.
- Self-test of the light interlock runs when the first eye is seen, because without a face there is nothing to measure.
- Motors: coils off through EN 120 ms after a move. STBY only drops in idle, after parking on an electrical zero: the STSPIN220 forgets its position there.
- Dock mode: charger state on `CHG_STAT` puts the glasses to rest after 5 s, unless somebody streams, calibrates or typed `hold`.
- Flash runs in DIO mode, so that the image tested in QEMU is the image that ships.
- `CAMR_TRIG` and `CAML_TRIG` sit in different GPIO banks: they rise about 50 ns apart instead of together. Harmless, one line is 64 us.

### 2026-12-27, algorithms agent: what the simulator uses, API notes, requests
- **As-built camera pose.** `Geometry::roll_deg` = 116.5: image +y (down) runs along the module's tail (tail direction from boards.json, orientation in the module from the "Real Object" figure in the Himax drawing). Read that way, the right camera's raw picture is the mirror image of the left one and both sensors need the same register setting. If the drawing misleads, nothing breaks: `cam orient l|r` finds the true orientation, and a wrong one tracks nothing instead of producing nonsense.
- **CAD, optional:** the camera is aimed in the un-leaned frame, so after the 8 deg lean it looks 2.5 mm above the iris. The pupil then stays in columns 87..160 and rows 83..152 of 320 x 240. It works (all results use it). Aiming at (31.5, -2.5, -3.6) would centre it.
- **Firmware, important: `hall.r` and `hall.l` must default to +0.85, not -0.2.** hardware/cad/reports/hall.json: the switch turns ON at +0.85 mm of travel coming from near, OFF again at +1.10. With -0.2 the whole scale sits 1.05 mm off and the soft limits end in the hard stop. `AxisCfg` now defaults to 0.85 with 0.35 mm for hysteresis and margin; `home_pps_slow` became `home_mm_s`.
- **Firmware:** `focus.snap` default 32 ms (two eye pictures) instead of 45: no more wrong moves, up to 20 ms sooner. Stack: the tracker needs 5.3 kB at its deepest, so keep `nf_eye` at 8 kB. Call `push()` for every eye picture, also when `valid == false`: that is how a blink is seen.
- **Exposure:** contrast between iris and pupil is what the tracker lives on (`EyeObs::contrast`, grey levels). Below about 10 it degrades: aim the exposure for 20 or more. A picture that is 1.8 times too bright still tracks, so when in doubt expose longer.
- **Optics order:** calibrate the eyes after the glasses sit as they will be worn. The slip filter follows the frame from there, and the depth sensor trims what is left (0.8 D at most, 0.2 D on evidence from one distance only).

### 2026-12-27, firmware review: numbers and behaviour that changed (findings in docs/reviews/firmware_review.md)
- **`hall.r` / `hall.l` default 1.1 mm** (was -0.2), in settings, emulator and Studio. The CAD puts the switching point at +1.1 mm (0.85 to 1.4 over the DRV5032FA spread), and hall_check.py agrees once it uses TI's figures: B_OP 3 mT typical and 4.8 mT maximum, B_RP 1.5 mT typical. With -0.2 the lens would have stood 1.3 mm, about 1.1 D, off "far", and the soft limit kept 0 D out of reach. This also answers the request for +0.85 above: that figure uses 4.8 mT as typical, and it is the maximum. Still to be measured on every unit.
- STCK pulses are 350 ns (were 150): the STSPIN220's recommended operating conditions ask for 300 ns.
- A calibration that is not finished ends by itself: 90 s in one look, or 20 s without a tracked eye.
- The depth sensor's bus hangs on V28. It is therefore put to sleep before `CAM_EN` goes low, never after.

### 2026-12-27, mechanics agent: design pass, second version of the body (section 3 is rewritten)
Changed against the first section 3, and why:
- **Gap of the lens plates 0.40 -> 0.70 mm, t0 2.0 -> 1.85 mm.** The plates would have touched at full near (docs/optics.md).
- **Visual lens**: a separate 1.0 mm PMMA window per eye, 47.5 x 33.2 mm, border UV printed. Costs 3.4 g and 7.6 % of light uncoated, keeps dust off the moving plate, makes it read as glasses. Front depth 8.0 -> 8.55 mm for it.
- **Lens opening** 18 x 13 -> 17.8 x 13.4 (border) and 17.1 x 12.2 (body).
- **Temples** start at the brow line (tail centre y +17.6, droop 13 deg against the frame normal) instead of y +9.5.
- Height 43 -> 45.3 mm: the lower edge had to go down to y = -20.3 for rim, rods and camera.
- Camera mounts stand 9.4 mm behind the eye-side face at the lower temporal corners. Clear of the average face by more than 12 mm.
- For firmware: Hall switching point 1.10 mm, 0.85 to 1.39 (first published here as 0.85, corrected below), travel limits -0.3 and +3.3 mm, 0.846 D/mm around the axis.

### 2026-12-27, firmware review, second pass: open findings closed
- **`focus.snap` is 32 ms**, as the algorithms agent asked. Checked with `scene --seeds 6 --minutes 3`: wrong moves 0.56 against 0.56 per minute indoors, 0.61 against 0.67 with a slip, 0.33 against 0.44 at 5 klux, and up to 30 ms sooner.
- **Safe mode** stops the depth sensor and parks the lenses at far, each tried once per run of crashes.
- **PCB agent, no change needed:** the 4.6 V of `CHG_STAT` no longer reach V31. Between readings and in deep sleep GPIO43 sinks the 0.5 mA to ground. R6 has to stay 10 k.
- **Mechanics agent, please correct:** hardware/cad/hall_check.py calls 4.8 mT typical for the DRV5032FA. TI's table: operate 1.5 / 3 / 4.8 mT and release 0.5 / 1.5 / 3 mT (minimum / typical / maximum), so there is no 7 mT part. The switching point is 1.10 mm typical, 0.85 to 1.39, and not 0.85. The firmware uses 1.1, and firmware/tools/check_hall.py compares it with the CAD at every release.

### 2026-12-27, mechanics agent: Hall threshold corrected, body made robust, narrow fit repaired
- **Hall:** the firmware review was right, 4.8 mT is the maximum of the DRV5032FA and not its typical value. Checked against TI's table (operate 1.5 / 3 / 4.8 mT, release 0.5 / 1.5 / 3 mT). `hardware/cad/hall_check.py` now gives ON at 1.10 mm (0.85 to 1.39) coming from near, OFF at 1.39 mm (1.10 to 1.69) going to near. Firmware default 1.1 fits.
- **Front body:** two almost equal faces at the lens opening made the solid depend on the density of the outline. Now cut cleanly, same shape. The build stops when solid and mesh differ by more than 1 %.
- **Narrow fit (PD 58):** the lower rod seat ran 0.1 mm into a screw boss and the upper one stood on the edge of the flex. Rod seats moved for this fit only, 0 overlaps again at PD 58, 63 and 68.
- Not taken over: the wish of the algorithms agent to aim the cameras 2.5 mm lower. It works as it is, and it would move the camera flap of the FRONT flex. The spare mounts turn the view by 3 degrees if a unit needs it.

### 2026-12-27, mechanics agent: checked against the routed boards
- `hardware/cad/board_parts.py` reads the KiCad files of FRONT and CORE, compares them with boards.json and puts every part and stiffener into the CAD. FRONT outline: 0.07 mm2 difference. CORE: 29.0 x 10.4 mm as in boards.json (29.1 is the same outline with its line width). **0 overlaps at 6 travel positions and both camera trims, all fields of view clear, no change of the housing.** Repeated with the final boards (boards.json v4): same result.
- **PCB agent, please look at R12 in hardware/cad/REQUESTS.md:** the edge of the depth sensor's stiffener runs under C14, C15, R6, R7, R8 and between the pads of C11. Those joints would carry the bend of the flex.

### 2026-12-27, PCB agent: both boards finished, final pin map
- **Final `hardware/pinmap.json`. Five GPIOs moved in the last hour of routing: `CAMR_D2` 11, `CAMR_FVLD` 18, `CAMR_LVLD` 10, `SDA0` 12, `SCL0` 13.** Everything else is as in the version of 02:44. The firmware's `gen_pins.py` accepts the map; rebuild the firmware.
- J1 order as in `hardware/core/gen/j1map.py` (shared by both boards). It changed with CAD round 3 so that the flex still needs no crossing. Both boards read the same file, and `check_j1.py` proves contact by contact that they meet: 50 of 50.
- CORE is 29.0 x 10.4 x 0.8 mm, 6 layers, 83 parts. L2 and L5 are ground, L4 carries V31, VBAT and VBUS as areas. 100 % routed.
- **Vias are filled and capped (IPC-4761 type VII)** because some sit in the lands of 0201 and 0402 parts and in the thermal pads. Stated in the order notes.
- U2 is the driver of the **right** eye (front of the board), U3 of the left.
- VREF divider 196 k over 10 k = 150 mV. R_COM is **R32**, 15 ohm, 0402 high-power type (Panasonic ERJ-PA2F15R0X, 0.2 W): 1.6 times the 0.12 W of the fault case. Never fit a standard 0402 there.
- I2C pull-ups hang on V28, so both I2C buses need `CAM_EN` on. The depth sensor on bus 0 cannot be reached while the cameras are off.
- Button: Panasonic EVQ-P7A01P, side push. Tallest part of the lateral face is 1.35 mm (SPEC said 1.2 mm; agreed in boards.json as 1.4).
- FRONT: 207 x 42 mm flat, 2 layers, 41 parts, 0 crossings in the camera buses, no vias or parts in the folds. CAD rounds 1 to 3 are in.
- New for CAD: `hardware/front/NearFar_FRONT_folded.step`, the flex in its worn shape with bends, stiffeners and parts, in the head frame.
- Checks (both boards): KiCad 7.0.11 and KiCad 9.0.8 design rules 0 errors, 0 open connections, schematic = board pin by pin, smallest mask web 0.22 mm, gerbers read back with a second library. `hardware/core/gen/check_all.sh` repeats them.

### 2026-12-27, mechanics agent: final boards (v4) checked, one part placement still open
- Checked again with boards.json v4 and both final KiCad files: 0 overlaps, views clear. On FRONT nothing moved, on CORE 18 small parts and test pads moved inside the room kept for them.
- `hardware/front/NearFar_FRONT_folded.step` and the flex in `hardware/cad/assembly` agree: camera flap within 0.03 mm, tail root within 0.11 mm. The folded STEP is in the **un-leaned** frame, without the 4 degrees of temple splay and the 5 degrees of the depth sensor. To lay it over the assembly, turn it by 8 degrees about X through (0, 0, 14) first; its tails then still stand 4 degrees further in.
- **Still open, R12:** C14, C15, R6, R7 and R8 sit across the edge of the depth sensor's stiffener. Decide before the flex is ordered.

### 2026-12-27, mechanics agent: requests of the board review
- **Camera connector:** mated height 0.80 mm nominal (`cam_mate` in params.py), 0.70 to 0.80 checked with body and mount, 0 overlaps. Fold line and flaps stay. The module then stands up to 0.1 mm nearer to the eye than its connector expects; foam and flex take that up. hardware/front/gen/camgeom.py (PCB agent) still says 0.70.
- **Reset:** pin hole of 1.2 mm in the middle of the lower 45 degree edge of the right temple, axis on TP5 (`CHIP_PU`, CORE x 23.4, y 9.45, read from boards.json). Not 1.5 mm on the outer face: the edge is 1.41 mm wide, and the outer face stays plain. A 2 mm gusset guides the pin, 45 degree lead-in inside. **TP5 must be pulled to GND**, a pin alone does not reset. Ground is reachable through the USB window (rear pad). How: docs/assembly.md. **PCB agent, optional:** a GND pad beside TP5, so that a metal tip bridges both, would make it one-handed.
- **Room for the new routing of FRONT:** 0201 parts up to 0.40 mm high with solder fit anywhere on the connector side of the camera flap (about 19 mm2 beside J2/J3, 0.25 mm from the edge), at both mated heights and all trims. Around the depth sensor 1.0 mm above the flex is free. `check.py` repeats both.
- Reprint: front_body, camera_mount (all six), temple_right_shell, rig_face. Everything else is unchanged.

### 2026-12-27, PCB agent: fix round after the board review (status table on top of docs/reviews/hardware_review.md)
- **`hardware/pinmap.json` did not change.** No firmware rebuild is needed.
- **J1 changed on both boards together: only the lower row.** From the fold: `MR_A1, A2, B1, B2, GND, CAMR_LVLD, FVLD, TRIG, GND, MCLK, GND, PCLK, D0, D1, D2, D3, V28, V15, GND, ML_A1, A2, B1, B2, V31, V31`. Never plug a CORE of the first version into a FRONT of this one. No board of the first version was ordered.
- FRONT, rear copper of the brow, from the lower edge up: V28, V15, left motor, V31, left cell, ground. The camera bus now lies over ground, signals only **cross** the motor lines. `hardware/front/gen/check_flex.py` measures this for every net, together with "no land across a stiffener edge" and "every opening inside the photo-imageable mask". The result is in `fab/checks.txt`.
- FRONT has ten new 0201 capacitors: C16..C19 on the left cell's line, C20..C25 on the camera flaps, 0.8 to 1.0 mm from the supply pins. CAD: C18 and C19 stand at (61.6, 19.85) and (61.6, 19.1), front face.
- FRONT: black photo-imageable mask in the part areas (own gerber layer), film coverlay elsewhere. Bend radius **1.2 mm or more**: the tail plane then lies at |x| = 66.27 instead of 66.23.
- CORE: V31 is set by 46.4 k / 10.0 k, both 0.1 % (3.102 V). **V15 is now enabled by V28** (U7 EN on V28), so the camera core supply comes after the I/O supply. The antenna match has a second series position, L3. New C31, 10 uF in front of L1.
- CORE: **TP6 = GND beside TP5** (0.97 mm between centres): one bent wire resets the chip. TP4 (U0TXD) moved to (23.925, 8.51) and is 0.5 mm wide. TP5 did not move.
- CORE: only 58 of the 185 vias are filled and capped, marked in their own layer. The entry above that says "all" is out of date.
- Both boards carry an arrow with FRONT beside J1, because DF40 has no key.
- boards.json v5: outlines, connectors, LEDs, sensors, motor pads and stiffeners did not move.

### 2026-12-27, mechanics agent: fix round after the mechanical review (status table on top of docs/reviews/mechanical_review.md)
- **3MF:** the plate for the 0.2 mm nozzle placed only 4 of its 10 parts, the camera mounts were missing. Fixed, and the build now counts what a slicer places. All plates fit 285 x 285 mm.
- **Print from the new files.** Only slider_tray, slider_adapter, camera_mount and the test fixtures other than rig_face are the same as before; ear tips and dock parts moved by less than 0.1 mm with the new fold. New or changed: walls at the rod ends, 0.2 mm of room around lenses and windows, deeper screw heads and offset holes in the temple joint, lid snaps, webs at the button, longer nose pads, reset hole.
- **New sizes:** `temple_key_splay_6` and `_7` for heads over 150 and 157 mm above the ears.
- **Assembly steps 7 to 11 are new:** adapter on the bench first, front plate bonded on the bench, rear plate lined up and cured last. Spring only with a geared slider.
- **Final boards (v5):** fold radius 1.2 mm, tail plane at |x| = 66.27, C16 to C25 are in the model. 0 overlaps, views clear.
- **Reset:** the hole now points between TP5 and TP6. Computed: a 1.0 mm pin with its end cut at 45 degrees touches both pads at every tilt that the hole allows (at least 0.05 mm2 each); 0.9 mm can miss one.
- **For firmware:** nothing changes. Travel, Hall point and power as before.
- Rev B list in hardware/cad/REQUESTS.md: polyimide stiffeners behind the small parts of FRONT (L2 of the hardware review).
