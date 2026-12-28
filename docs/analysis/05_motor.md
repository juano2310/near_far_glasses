# Motor drive

**Status: calculated. The motor has no public datasheet, so its torque, inductance and gearing are estimates and marked as such.** Script: `sim/analysis/motor.py`.

## Result
150 mA peak works down to a 3.3 V battery. The geared slider has enough force and little speed (page 04). A slider without a gearbox is fast, but only works **without the anti-backlash spring**.

## Current setting
| Item | Value |
|---|---|
| Sense resistor | 1.0 ohm, one per bridge |
| VREF divider from 3.1 V | 196 k over 10 k, 10 nF to ground: 150.5 mV. The driver wants 100 to 500 mV |
| Peak coil current | VREF / R_sense = **150 mA** |
| Spread, all errors adding up | 128 to 173 mA. Likely (rms): +-10 % |
| Largest error | the driver's own comparator, +-15 mV of 150 |

A single divider can feed both drivers. The current must stay under the 0.3 A of one J1 contact: it does.

## Voltage headroom
| | Coil 25 C | Coil 80 C |
|---|---|---|
| Coil resistance | 14.0 ohm | 17.0 ohm |
| Voltage needed at 150 mA, standing | 2.34 V | 2.85 V |
| Left at a 3.3 V battery (3.1 V at the driver under load) | 0.76 V | 0.25 V |

![Coil current against battery voltage](img/motor_current.png)

At speed the motor also makes its own voltage, estimated at 0.45 V at 1000 steps/s. With a hot coil and an empty battery the current then falls to about 142 mA. That costs some torque but does not stop the motor. **Firmware: below 3.5 V, cut the top step rate by a third.**

## Force
| Item | Value |
|---|---|
| Moving plate, PMMA, 1063 mm2 x 1.85 mm | 2.3 g |
| With carriage and magnet | about 3.8 g |
| Force on the screw: weight (head tilted on its side) + rail friction | 90 mN |
| Anti-backlash spring, 0.2 N/mm | 260 mN at far, **920 mN at near**. It works against the motor on the way to near |
| What a 5 to 6 mm PM motor gives | of the order of 100 uN m (NMB plots its 6 mm motors on a 10^-4 N m scale) |

The spring was missing in the first version of this page. An independent review found it (`docs/reviews/mechanical_review.md`, H2), and it changes the advice.

| Slider | Spring | Torque needed at near | Margin | Speed at 1000 steps/s | Far to near, 3 mm |
|---|---|---|---|---|---|
| 20:1, 0.5 mm pitch | yes | 27 uN m | 3.7 | 1.25 mm/s | 2.4 s |
| 20:1, 1 mm pitch | yes | 54 uN m | 1.9 | 2.5 mm/s | 1.2 s |
| no gearbox, 0.5 mm pitch | yes | 322 uN m | **0.3, stalls** | 25 mm/s | 0.12 s |
| no gearbox, 0.5 mm pitch | no | 29 uN m | 3.5 | 25 mm/s | 0.12 s |
| no gearbox, 1 mm pitch | no | 57 uN m | 1.7 | 50 mm/s | 0.06 s |

Screw efficiency 25 %, gearbox 60 %, motor 100 uN m: all three are assumptions.

- **With a gearbox: keep the spring.** Look for the 1 mm pitch and raise `mot.pps` until it stalls, then use 60 % of that. The firmware allows 2000 steps/s.
- **Without a gearbox: leave the spring out**, use a 0.5 mm pitch, and let the firmware cross the backlash by counting it (`mot.backl`, measure it).
- A 0.5 mm screw does not turn by itself under the weight of the plate, so the plate stays put with the coils off. A 1 mm screw without a gearbox may creep.

## Heat
- Both coils of one motor: 0.32 W while moving, whatever the microstep.
- Ten seconds without a pause (a long homing run) warms the motor by about 4 K.
- Normal use, ten one-second moves a minute: 53 mW on average, about 5 K.
- Left on by mistake at standstill: about 32 K above the room, next to the brow. **Firmware must drop STBY after every move.** Then the drivers take under 0.1 uA each.

## Check on the bench
1. Measure VREF: 150 mV +-5.
2. Coil resistance between A1-A2 and B1-B2: 13 to 15 ohm. Anything else is another motor.
3. Current clamp or the voltage over the sense resistor while stepping: 150 mV peaks.
4. Steps per millimetre (page 04), then raise the step rate until it stalls and set 60 % of that.

Sources: [STSPIN220 datasheet](https://www.pololu.com/file/0J1624/STSPIN220.pdf) (VREF range, on-resistance at 3 V, comparator offset, standby current), [slider listing](https://www.ebay.de/itm/404215663581) (14 ohm), [NMB SM6 motor sheet](https://nmbtc.com/wp-content/uploads/parts/documents/SM_6%20data%20sheet.pdf).
