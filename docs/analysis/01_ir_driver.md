# IR safety driver

**Status: simulated in ngspice. Not built, not measured.** Script: `sim/analysis/ir_driver.py`, charts: `ir_report.py`.

The four eye LEDs share one return. It passes two transistors in series. The first follows the control pin. The second only opens while that pin keeps switching. If the pin stops, high or low, the LEDs go dark by themselves.

## Circuit
| Part | Value | Job |
|---|---|---|
| R_LED, four | 220 ohm | One per LED, on the flex beside it |
| R_COM | 15 ohm | In the common return. Caps the current if an LED resistor is shorted |
| Q1, Q2 | DMG1024UV | Dual N-FET. Threshold 0.5 to 1.0 V, so 2.4 V on the gate is plenty |
| C_P | 1 nF C0G | Couples only the edges of IR_PWM |
| D1, D2 | BAT54 class pair | GND to X, X to gate 2 |
| C_H, R_B | 10 nF, 100 k | Hold and bleed: 1 ms |
| R_PD | 100 k | Holds gate 1 low in reset |

## Normal running
![LED current at three duty settings](img/ir_normal.png)

| Duty | Current while on | Average | Gate 2 |
|---|---|---|---|
| 2 % | 6.1 mA | 0.1 mA | 2.33 to 2.37 V |
| 10 % | 6.1 mA | 0.6 mA | 2.38 to 2.42 V |
| 50 % | 6.1 mA | 3.0 mA | 2.41 to 2.44 V |
| 90 % | 6.1 mA | 5.5 mA | 2.39 to 2.41 V |
| 98 % | 6.1 mA | 5.9 mA | 2.33 to 2.35 V |

On-state current over rail +-2 %, resistor +-1 %, -10 to 60 C: **5.7 to 6.4 mA**. Light starts about 60 us after the first edge.

## Faults
![Gate voltage and LED current after three faults](img/ir_faults.png)

| What happens to the pin | Dark after |
|---|---|
| Stuck high | 1.3 ms. 0.7 to 2.4 ms over 27 corners (-10, 25, 60 C; threshold 0.5, 0.75, 1.0 V; both capacitors +-20 %) |
| Stuck low | under 1 us |
| Reset, pin floating | 15 us |
| Reset, 45 k internal pull-up on | 1.3 ms |
| High from power-up, never switching | never lights. Gate 2 reaches 0.26 V |
| One 60 us high glitch | never lights. Same 0.26 V |

"Dark" means under 1 % of the normal current. The design target was 10 ms.

## One part failed
Each row is one failed part. The last column adds a second fault on top: the pin stuck high.

| Failed part | Average at 50 % duty | And then the pin sticks high |
|---|---|---|
| none | 3.0 mA | dark in 1.3 ms |
| FET 1 drain-source short | 6.1 mA | dark in 1.3 ms |
| FET 2 drain-source short | 3.1 mA | **stays on, 6.1 mA** |
| C_P short | 3.0 mA | **stays on, 6.1 mA** |
| C_P open | 0.0 mA | dark always |
| D1 open | 0.0 mA | dark always |
| D1 short | 0.0 mA | dark always |
| D2 open | 0.0 mA | dark always |
| D2 short | 0.0 mA | dark always |
| C_H open | 3.0 mA | dark in 0.1 ms |
| C_H short | 0.0 mA | dark always |
| R_B open | 3.0 mA | **stays on, 6.1 mA** |
| R_PD open | 3.0 mA | dark in 1.3 ms |

Three parts can fail without anyone noticing: Q2 shorted, C_P shorted, R_B open. The LEDs still work, but the protection is gone. **Boot test:** hold IR_PWM high for 10 ms and grab a frame. Both eye cameras must be dark. That finds all three.

**One LED resistor shorted:** without R_COM that LED would draw 587 mA. With 15 ohm it stops at 88 mA (91 worst case), under its 100 mA rating. Page 02 shows what that means for the eye.

## Limits of this circuit
- It catches a stuck pin. It does **not** catch a processor that hangs while its PWM timer runs on. So the firmware should send a finite burst per camera frame: a hung processor then leaves the pin low. Even with the timer stuck on, exposure stays under the limit (page 02).
- It needs 20 kHz or more. Below about 5 kHz the LEDs stay dark.
- The first 150 us of each burst charge gate 2. Start the burst that much before the exposure.

## Models and assumptions
FET: VDMOS model fitted to the datasheet threshold, on-resistance and capacitances. Diodes: fitted to the datasheet **maximum** forward voltages, which is the pessimistic side. LED: fitted to 1.65 V at 100 mA and 2.9 V at 1 A; below 10 mA the voltage is an extrapolation of about 1.39 V. Pin: 40 ohm. Trace: 100 pF on the return.

Sources: [DMG1024UV datasheet](https://www.mikrocontroller.net/attachment/406571/DMG1024UV.pdf), [VSMY1850 datasheet](https://wwwlegacy.vishay.com/docs/83397/vsmy1850.pdf), [BAT54ST product page](https://www.diodes.com/part/view/BAT54ST), [ESP32-S3 datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.html) (reset states and power-up glitches).
