# First power-up

Electrical safety, light and order of work. The firmware side of each step is in `firmware/README.md`, section Bring-up.

Do these in order. Each step protects the next one. Stop when a value is wrong.

You need a bench supply with a current limit, a multimeter, a scope, a photodiode with a known response at 850 nm (or a laser power meter), and a magnifier.

## 0. Before you order FRONT
- [ ] Buy one **HM01B0-MNA-00FT870** and one Molex **505550-2420**. The module must have a 24-pin plug, 0.4 mm pitch. If it has a flat cable tail, stop: the flex does not fit it.
- [ ] Plug them together. They click. Pin 1 is AGND, pin 2 is AVDD.
- [ ] Lens axis to connector: 10.0 mm.
- [ ] Run two sliders from any driver at 150 mA: one with the planetary gearbox, one without. Note millimetres per step, top speed without lost steps, and length. Set `sl_*` in `hardware/cad/params.py`. Later, `motor jog r 3200` and calipers give the values for `mot.gear` and `mot.pitch`.

## 1. CORE alone, no cell, no FRONT
- [ ] Look at every joint. Measure VBAT to GND and V31 to GND: no short.
- [ ] Bench supply on BT1: **3.8 V, limit 0.1 A**. Plus is the pad marked +. Never together with a cell.
- [ ] V31 reads 3.10 V (3.02 to 3.18).
- [ ] Raise the limit to 0.5 A.
- [ ] Set the supply to 4.25 V, then connect the DOCK to USB. That is just above the charger's 4.20 V, so the charger stays idle and cannot push current into the supply.
- [ ] Flash from PowerShell: `firmware\release\flash.ps1`. A chip without firmware starts its USB loader by itself.
- [ ] Type `selftest` on the serial port. Without FRONT the cameras, depth sensor and Hall switches must fail, the rest must pass.

CORE does not start reliably from USB alone. Its charger gives 196 mA and Bluetooth needs more in peaks. Keep the bench supply on.

**If the firmware blocks USB:** hold the button, bridge TP5 and TP6 for a moment, let go of the button. TP6 is ground, 1 mm beside it. The pin hole in the lower edge of the closed temple leads to them. The chip waits in its loader.

## 2. FRONT
- [ ] J1 also goes in turned by 180 degrees, and then puts the battery on a motor driver. Check the edge mark. First power-up with the limit at 0.1 A.
- [ ] V28 reads 2.80 V and V15 reads 1.50 V while the cameras run.
- [ ] `hold`, so it does not idle. `cam` shows id 01B0 twice. `cam measure l` and `cam measure r`: MCLK 24, PCLK 12, 60.1 pictures/s.
- [ ] `cam tune l`, `cam grab l`, the same for r, then `save`.
- [ ] `cam` for a minute: phase within 600 us, no short frames. **This proves or breaks the idea of two cameras on one port.** If the trigger does not work, try `set cam.sync 1`.
- [ ] `tof once` with a hand at the top left. Wrong corner: `set tof.orient 0..7`.
- [ ] Move the left slider and watch the left picture. Broken lines mean noise from the motor on the camera bus.

## 3. Light. Before anyone looks into it
- [ ] Photodiode where the eye will be, 15 to 20 mm from the LEDs. `ir test 10` runs the light for ten seconds. Average over a second.
- [ ] About 0.06 mW/cm2 is expected. **Stop above 2 mW/cm2.**
- [ ] `ir interlock` with a hand 3 cm behind the front. It holds the control pin high on purpose, and the picture must go dark. It must answer **works**. On the scope the light goes out in about 1.3 ms.
- [ ] Bridge TP5 and TP6 (processor in reset): dark.

## 4. Lenses
- [ ] `motor home`. Both sliders find the Hall switch. Write the measured switch point to `hall.r` and `hall.l`.
- [ ] `hall watch`, then `selftest full`. It moves the lenses and checks that no steps were lost.

## 5. Eyes
- [ ] The dummy eyes on `phantom_base`, all four pin positions. Vergence is a straight line, noise is under 0.1 D.
- [ ] Then a person, sitting, for ten minutes at most at first. `cam orient l`, `cam orient r`, then the five calibration looks in the Studio.
- [ ] Record two minutes with the Studio. Compare with `sim/results`.

## 6. Close it
- [ ] Both cells within 20 mV of each other before the second one is connected.
- [ ] Charge once under supervision. It takes about 2.5 hours, the temple stays below 45 degrees C.
