# Eye safety of the infrared LEDs

**Status: a calculation from datasheet numbers. It is not a certification and not a measurement.** Nobody should wear the glasses before the measurement at the end of this page is done and logged. Script: `sim/analysis/eye_safety.py`.

## Result
In normal use each eye gets about **0.06 mW/cm2**. With every healthy part at its worst it is **1.1 mW/cm2**. The limit for all-day exposure is 10 mW/cm2.

![Corneal irradiance for six cases against the limit](img/eye_exposure.png)

| Case | Cornea, W/m2 | mW/cm2 | Below the limit by | Retina, kW/m2/sr | Retina limit |
|---|---|---|---|---|---|
| Normal: 50 % duty, typical LED, real distance | 0.6 | 0.06 | 176.4 x | 0.8 | 288 |
| PWM stuck at 100 %, typical LED, real distance | 1.1 | 0.11 | 88.2 x | 1.5 | 288 |
| Worst healthy: 100 %, brightest LED, 15 mm on axis | 10.5 | 1.05 | 9.5 x | 3.0 | 180 |
| One LED resistor shorted, real distance | 15.3 | 1.53 | 6.5 x | 43.1 | 288 |
| One LED resistor shorted, 15 mm on axis | 76.4 | 7.64 | 1.3 x | 43.1 | 180 |
| The same without R_COM | 354.3 | 35.43 | 0.3 x | 203.5 | 180 |

A margin under 1 means over the limit. That last row is the reason for the 15 ohm resistor R_COM (page 01).

## Limits used
| Hazard | Limit | Source |
|---|---|---|
| Cornea and lens, 780 to 3000 nm, longer than 1000 s | 100 W/m2 (10 mW/cm2) | IEC 62471; ICNIRP 2013, equation 21 |
| Retina, infrared without a bright visible light ("weak visual stimulus"), longer than 10 s | 6000 / alpha W/m2/sr, weighted with R | IEC 62471 |
| Weighting at 850 nm | R = 10^((700-850)/500) = 0.50 | both |
| alpha | source size / distance, never under 0.011 rad for long looks | IEC 62471 |

ICNIRP 2013 lets infrared under 1000 nm count at 0.3 for the cornea. That would make every margin above about three times larger. It is not used here.

## How it was worked out
- LED: VSMY1850X01, 5 / 10 / 15 mW/sr (min, typical, max) at 100 mA, half intensity at 60 degrees, source 0.5 mm wide.
- Current: 6.1 mA typical, 6.4 mA worst case, from page 01. Intensity is taken as proportional to current, plus 10 %.
- Cold day: -10 C adds 12 %.
- Real distance: LED A is 24 mm from the cornea, 59 degrees off its axis. LED B: 24 mm, 58 degrees.
- Worst distance: 15 mm, both LEDs aimed straight at the eye. The frame does not allow that; it is a bound.
- The firmware runs the LEDs at 25 % duty by default and never above 60 % (`ir.duty`), and only in short bursts while a camera exposes. None of that is counted here: 50 % and 100 % continuous are used.

## The depth sensor
The VL53L5CX sends out 940 nm laser pulses. ST rates it a **Class 1** laser product, safe in normal use, and it points away from the wearer. Two rules from its datasheet: do not raise its output, and put no lens in front of it. A flat window is fine. Class 1 also covers the people being looked at.

## Measure before anyone wears it
You need a BPW34 photodiode (7.5 mm2), a multimeter that reads microamps, and a printed jig that holds the diode where the cornea will be.

1. Dark room, or a black cloth over the jig. Note the current with the LEDs off.
2. Diode straight across the meter on its microamp range. About **4.5 uA per W/m2** (50 uA at 1 mW/cm2 and 950 nm from the datasheet, times about 0.9 for 850 nm).
3. LEDs at 50 % duty: expect about **3 uA**. At 100 %: about **5 uA**.
4. Tilt and shift the diode a few millimetres and keep the highest reading.
5. Pull IR_PWM high by hand. The reading must fall to the dark value.
6. Repeat for the other eye, and after 30 minutes warm.

**Stop rule: over 90 uA (2 mW/cm2) anywhere, do not wear it.** The photodiode method is good to about +-25 %. Before a second person wears them, repeat it with a calibrated power meter set to 850 nm.

Keep the total short while you test: 15 minutes at a time. If your eyes feel warm or dry, stop.

Sources: [ICNIRP 2013](http://www.icnirp.org/cms/upload/publications/ICNIRPVisible_Infrared2013.pdf), [Renesas AN1737](https://www.renesas.com/en/document/apn/an1737-eye-safety-proximity-sensing-using-infrared-light-emitting-diodes?language=en) and [Osram: Eye safety of IREDs](https://www.mikrocontroller.net/attachment/430118/Eye_Safety_of_IREDs_used_in_Lamp_Applications.pdf) for the IEC 62471 formulas, [VSMY1850 datasheet](https://wwwlegacy.vishay.com/docs/83397/vsmy1850.pdf), [VL53L5CX datasheet](https://cdn.sparkfun.com/assets/6/e/3/0/6/vl53l5cx-datasheet.pdf), [BPW34 datasheet](https://led.det.polito.it/datasheet/bpw34.pdf). The IEC standard itself was not read; its limits come from the two application notes.
