# Design review of the V2 list

What the list got right, what would have failed on the bench, and what Near Far does instead. Each finding says how it was checked: **datasheet**, **calculated** or **simulated**. Nothing here has been measured on hardware.

## Kept from the list
Two inner-rim IR eye cameras. A VL53L5CX at the bridge as the depth map. Gaze picks the depth cell, vergence validates near focus. Alvarez plates on 5 mm stepper sliders with STSPIN220 drivers and DRV5032 homing. Pupil minus glint as the gaze signal. Two-point optics and five-point eye calibration. 850 nm, not 940 nm. Bench rig before frame.

## Would have failed

| # | The list | Problem | Near Far | Checked |
|---|---|---|---|---|
| 1 | Bridge wires: 3V3, GND, TX, RX | Each S3 board has its own 3.3 V regulator. Tying two regulator outputs together makes them fight. | One processor, one regulator. Only the cell crosses the bridge, through a fuse. | Datasheet |
| 2 | XIAO as the master | It has 11 free edge pins. The master's job needs 13 to 14: link 2, I2C 2, step and direction 4, enable 1, Hall 2, IR 1, battery 1, sensor enable 1. | ESP32-S3-PICO-1-N8R2, 38 usable GPIOs, 7 x 7 mm. | Datasheet |
| 3 | OV2640 on the XIAO Sense | Seeed's OV2640 is discontinued and the boards now ship with other sensors. The head is 8 x 8 mm and wants about 125 mW. | Himax HM01B0: 5 x 5 mm head, mono, under 4 mW, in stock. | Datasheet |
| 4 | `P_tof = 1 / clamp(d, 0.25, 2.5)` | The result can never go below 0.4 D, so distance vision is always 0.4 D out of focus. | Beyond range the target is 0 D. | Calculated |
| 5 | Vergence slope `2.5 / (near - far)`, far point at 3 m | 3 m is 0.33 D, not zero. The line reads 0.33 D low at 3 m, 0.23 D low at 1 m. | Both points keep their true dioptres, and all five points fit the line. | Calculated |
| 6 | Weights 0.7 / 0.3 when the sensors disagree | Phone at 40 cm, wall behind at 2.5 m or more: 0.7 x 2.5 + 0.3 x 0.4 = 1.87 D. That is wrong for the phone and wrong for the wall. | Decide which object the eyes are on, then use that object's depth. Never average two objects. | Calculated and simulated |
| 7 | Rule for `P_verg > 1.5` when the sensors agree | Missing. | Covered: inverse-variance average. | |
| 8 | LEDs 30 to 45 degrees from the camera axis | With the camera at the rim, the glint slides off the cornea in 29 to 42 % of gaze directions. | LEDs on the nasal rim, about 90 degrees from the camera. The glint stays on the cornea in 96 % of gaze directions. | Simulated |
| 9 | Camera angled 20 to 30 degrees up | At a normal 14 mm lens distance a camera on the rim looks up at about 45 degrees. 25 degrees would need it 30 mm in front of the face. | Designed for the real angle: the pupil is an ellipse as flat as 0.3 to 1, so the tracker fits an ellipse. | Calculated |
| 10 | 2N7002 for the LEDs | Its threshold can be as high as 2.5 V, too close to a 3.3 V pin. | Dual FET with a 1 V threshold. | Datasheet |

## Would have disappointed

| # | The list | Reality | Near Far | Checked |
|---|---|---|---|---|
| 11 | "Millimetre precision out to 4 m" | In 8x8 mode: 15 Hz, about 5 % error in the dark, 8 to 11 % at 5 klux. Range on white is 3.5 m in the dark and 1.1 m at 5 klux. | The error is small in dioptres (5 % at 1 m is 0.05 D), so the sensor is still the right one. Bright light is handled as "no answer", not as a wall. | Datasheet |
| 12 | "p - g cancels frame slip" | Not for a camera this oblique. A 1 mm slip reads as 0.86 D of false vergence. | A 3D model of the eye solves for the slip in every picture. With 1 mm of slip the error stays at 0.07 D, the same as without slip. At 2 mm it is 0.14 D. | Simulated |
| 13 | Pupils narrow by 3 mm for reading | That is measured at the lens. The pupils themselves move about 0.75 mm each. | Resolution chosen for the real number. | Calculated |
| 14 | 96 x 96 with a 120 to 160 degree lens | About 0.3 px per degree of gaze. | 320 x 240 behind an 87 degree lens: about 1.2 px per degree. | Calculated |
| 15 | Sensor pointing straight ahead | Its field stops 22.5 degrees down. A phone in the hand is lower. | Tilted, so it covers 9.5 degrees up to 35.5 degrees down. | Calculated |
| 16 | Freeze the last focus on a blink | Right for a blink. If tracking is lost while walking, near focus is a trip hazard. | Holds through blinks, then glides to far. | |
| 17 | Cells "wired in parallel" | Two cells at different voltages dump current into each other when first joined. | Fuse in the link and a voltage match step in the build guide. | |
| 18 | 5 mm slider with a planetary gearbox | The gearbox adds force and takes speed. At 20:1 and 0.5 mm of screw pitch, far to near takes about 2.4 s. A wearer will call that slow. | Three ways out, all fit the same tray: a geared slider with 1 mm pitch (1.2 s), a higher step rate, or a slider without gearbox (0.12 s, only without the anti-backlash spring, otherwise it stalls). **Measure before you print anything.** `docs/analysis/05_motor.md` | Calculated |

## The list against Near Far, same eyes, same tracker
Twelve simulated wearers, 4 minutes each, slider at 4.5 mm/s. Both runs get the same eye tracker, which flatters the list.

| | The list's rule | Near Far |
|---|---|---|
| Settled looks in focus, within 0.25 D | 82.6 % | **94.6 %** |
| Focus error once settled | 0.30 D | **0.12 D** |
| Wrong refocuses | 3.10 per minute | **0.46 per minute** |
| Median time to focus | 0.62 s | **0.50 s** |

Median time to focus is 0.87 s with a 1.25 mm/s slider and 0.32 s with a 25 mm/s one. It is shorter than the full travel because most looks need only part of it.

**Where it still misses its own targets.** Very dark irises (pupil found in 96.8 %), pupils of 6 to 7 mm (96.7 %), and a wrong pupil in 0.74 % of pictures where the target was 0.1 %. A wearer who never calibrates is about 1.2 D off.

## Known limits
- **Rev A has no distance prescription and is made for pupil distances of 60 to 66 mm.** A nearsighted wearer sees far blurred. The next version puts the prescription in the front lens: `docs/two_state.md`.
- **Sharp only near the lens centre.** A plain Alvarez pair adds astigmatism off the axis: 0.3 D at 12 degrees, 1.4 to 4.1 D at 24 degrees (ray traced). The head has to turn with the eyes. The boards and the firmware stay if a better optic replaces this one.
- **Slider speed is unknown** until one is measured. See 18.
- **62.6 g**, most of it on the nose. Fine for a demo, too much for a day.
- **About 1 h 40 min** of battery with everything running.
- **Pupil distance 60 to 66 mm.** Outside that the flex needs a new outline.

## New ideas in this version
- **One processor for two cameras.** The ESP32-S3 has one camera port. Near Far wires both cameras to it on separate pins and re-points the port between frames. No second processor, radio or clock to line up. This is the riskiest part of the firmware and the first thing to prove on the bench.
- **IR that cannot stick on.** The LED current passes two transistors in series. One follows the control pin, the other only opens while that pin keeps switching. Simulated: a stuck pin goes dark in about 1.3 ms.
- **One optic, four times.** Turned over, an Alvarez plate is its own partner. Turned half way round, the left one is the right one. One part number to machine.
- **Near inset for free.** The moving plate slides towards the nose, and the optical centre follows by half as much. That puts it about 1.5 mm in for reading, where the eyes are.
- **An eye model instead of a subtraction.** Pupil, glint and lids are fitted to a 3D eye, so a frame that slides down the nose does not change the focus.
- **The whole brain in 29 x 10.4 mm.** Controller, two motor drivers, charger, supplies, antenna and a 50-pin connector on one six-layer board that hides in the temple.
- **One flex for the whole front.** Cameras, depth sensor, infrared, homing and the left battery on one 0.12 mm piece. No wires cross the bridge.
