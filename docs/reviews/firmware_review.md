# Near Far firmware v0.1.0: independent review

2026-12-27, second pass. Reviewed: `firmware/main`, `nf_cam`, `nf_tof`, `nf_motor`, `nf_ir`, `nf_link`, `nf_core`, against ESP-IDF v5.4.1, `ll_cam.c`, the HM01B0, STSPIN220, DRV5032, VL53L5CX and MCP73831 datasheets, and the CORE and FRONT schematics.

**Nothing here has run on hardware, and neither have the fixes.** The second pass closed everything that needs no board, and found one more Critical fault (C3) on the way. What shows each fix is listed under "How each fix is checked".

| Severity | Total | Fixed | Accepted | Needs hardware |
|---|---|---|---|---|
| Critical | 3 | 3 | 0 | 0 |
| High | 11 | 9 | 0 | 2 |
| Medium | 15 | 13 | 0 | 2 |
| Low | 8 | 6 | 2 | 0 |

Critical: the wearer gets near focus where far was promised, or the last line of defence fails. High: a function is lost, the battery runs flat, or bring-up stops. Medium: happens rarely, or has a way out.

## Critical

### C1. "Lock to far" left the lens at near. Fixed
`main/pipeline.cpp` (`nod`), called from `main/power.cpp` (`onButton`).
A click sends the lens to far, then the lenses nod to confirm. The nod read the *present* position, still near because the slider had just started, moved around it and ended there. In `kFar` nothing moves the lens again, so the one control for "I am going to walk now" ended with up to +2.5 D in front of the eyes. The nod now works around the target, and the target is sent once more afterwards. The emulator has no button, so this is proven by reading only. **Check:** look at a phone, click, and read `lens` in `status`: it must be 0.00 mm.

### C2. Every "far" was 1.3 mm off, and 0 D could not be reached. Fixed, measure it
`main/settings.cpp` (`hall.r`, `hall.l`), was -0.2 mm.
With the CAD positions of magnet and sensor and TI's typical B_OP of 3 mT, the switch closes at +1.1 mm of travel. With -0.2 the home position is 1.3 mm out: "far" stands at about +1.1 D, and because the soft limit is -0.3 mm even `cal far` cannot get below about 0.8 D. All fallbacks to far use this scale. The default is now 1.1 in settings, emulator and Studio.
The algorithms agent found the same fault on its own and asked for 0.85. That figure takes 4.8 mT as typical, but in TI's table it is the maximum. The spread of the part is 0.85 to 1.4 mm, or +-0.25 D, so **measure both sides** (README, bring-up step 6).

### C3. Safe mode was itself a crash loop. Fixed, reproduced
`components/nf_cam/src/nf_cam.cpp` (`take`).
Safe mode does not start the cameras, but the eye task still asked them for pictures. The queue did not exist, and FreeRTOS answers that with an assertion. So after three crashes the glasses restarted for ever, a core dump each time, lens wherever it was and the depth sensor on, until the cells were empty. I missed this in the first pass; the new test for H4 ran into it. A camera driver that was never started now answers "no picture".

## High

### H1. The lens stayed where it was after homing, a mode change or a calibration. Fixed, reproduced
`main/pipeline.cpp` (`decide`), rule in `components/nf_core/include/nf_rules.h` (`LensDebt`).
The focus controller announces a new power once and then assumes the lens is there. If the motors were homing, in standby, or the lens was in another mode, the message was lost. On the old image in QEMU: demand 2.73 D, controller at 2.50 D, lens at 0.00 mm, for as long as the gaze stayed there. This happens at every start, because homing takes longer than finding the eyes. The other direction, lens near and controller at far, was possible too. A missed answer is now remembered and sent as soon as the motors are ready. Same sequence on the new image: 3.00 mm.

### H2. The button was dead after the first sleep. Fixed, confirm on hardware
`main/board.cpp` (`early`).
After an ext0 wake-up GPIO0 stays an RTC pad until `rtc_gpio_deinit()`; IDF does not do that at start-up, and `gpio_set_direction()` does not either. The button would read a constant level: no click, no sleep. If that level is low, pairing opens by itself after 3 s, and `deepSleep()` waits for a release that never comes until the watchdog restarts the chip. **Check:** sleep, wake, click.

### H3. The depth sensor kept ranging through deep sleep. Fixed, measure
`main/power.cpp` (`goToSleep`), `components/nf_tof/src/nf_tof.cpp` (`taskMain`, `setRate`).
Sleep normally follows idle, where the sensor runs at 2 Hz and its task looks at requests every 0.75 s. The code waited 0.15 s, then switched off `CAM_EN`, which also feeds the I2C pull-ups: after that nobody can stop the sensor. Scaled from ST's autonomous figures that is roughly 10 mA, so the cells are flat in about two days. `setRate()` now wakes the task and sleep waits until the sensor is off. A pause requested during the firmware upload is no longer forgotten. **Measure** the sleep current; anything above 0.3 mA is suspect.

### H4. Safe mode left the depth sensor running and the lens where it was. Fixed
`main/power.cpp` (`safeDown`, `parkOne`), `components/nf_tof/src/silence.h`.
A reset of the ESP32 does not reset the VL53L5CX: 95 mA until the cells are empty, also through a later deep sleep. Safe mode now first stops the sensor, with the same writes as ST's driver but without its upload, then homes the lenses one after the other and parks them at far. Light, cameras and their supply are off. Each step is noted in RTC memory before it begins and is tried once per run of crashes. If the step itself is what crashes, the next start says so and leaves it alone; the lenses then hold where they are.
Two more faults in the same place: `active` "woke" glasses whose cameras had never been started, and now restarts them; and safe mode never slept, and now does so after `sleep.s`. **Check** that the sensor's current falls to below 1 mA.

### H5. `cam tune` and `cam grab` could hardly work on hardware. Fixed, confirm
`components/nf_cam/src/nf_cam.cpp` (`autotune`), `main/commands.cpp` (`cCam`).
Both took pictures from the queue that `nf_eye` (priority 15) also waits on, from a task of priority 6. FreeRTOS serves the highest priority first, so they only got what came while the tracker was busy. In bring-up, with no eye in view, that is next to nothing: "no clear winner" and "no frame", in step 2. `cam tune` now counts frames in the camera task, `cam grab` raises its priority for the moment.

### H6. One eye could be lost until the next idle. Fixed
`components/nf_cam/src/hm01b0.cpp` (`kI2cMs`), `components/nf_cam/src/nf_cam.cpp` (`freeRun`).
The right camera shares I2C0 with the depth sensor, which holds the bus for 18 ms per frame and 46 ms per upload block. The camera's time limit was 20 ms including that wait, and a failed start command was ignored. The dead eye was only muted and asked again; since the good eye kept the error count at zero, nothing ever restarted it. No vergence for the rest of the session. The limit is now 120 ms, and a silent eye restarts both sensors, five times at most.

### H7. ST's driver waited for ever when the sensor stopped answering. Fixed
`components/nf_tof/uld/vl53l5cx_api.cpp` (`_vl53l5cx_poll_for_answer`, `vl53l5cx_stop_ranging`).
Version 1.1.1 counts its timeouts but does not leave the loops. A loose flex or a brown-out of the sensor ended the depth task for good, without the watchdog noticing, and the restart logic in `nf_tof` was never reached. Three `break`s added, noted in `uld/README.txt`.

### H8. A hall switch stuck at "magnet" ended with both lenses at near. Fixed, unit test
`components/nf_core/src/nf_motion.cpp` (`Axis::poll`).
Homing first moves towards near until the switch lets go. If it never does (shorted line, stray magnet), it went 9 mm to the near stop, gave up there, and tried three times. It now pushes back over the whole travel before it gives up. New case in `test_core.cpp`.

### H9. An abandoned calibration held the lens and kept the glasses awake for ever. Fixed
`main/power.cpp` (`active`), rule in `nf_rules.h` (`CalWatch`).
A double click starts it. While it runs, the lens takes no orders, the return to far without eyes is off, and idling is blocked. Nothing ended it. It now stops after 90 s in one look, or 20 s without a tracked eye.

### H10. Do both cameras really run from MCLK? Needs hardware
`components/nf_cam/src/hm01b0.cpp` (`configure`, register 0x3067 = 0).
The whole scheme rests on it. Himax's table says 0 = internal oscillator, 1 = MCLK; OpenMV writes 0 with the comment "disable internal oscillator", on hardware that works. If the table is right, two free oscillators drift through each other: five resynchronisations, then about 40 instead of 60 pictures per second, uneven light between rows, and no fixed phase. The capture code survives that, because it waits for each camera's own gap and counts bytes.
**Measure:** `cam measure l` and `r`: PCLK must be 12.00 MHz on both. Then `cam` for ten minutes: phase constant to a few us, resyncs 0. If not, write 0x01.

### H11. Bluetooth has never run, and memory is tight. Needs hardware
`sdkconfig.defaults`, `components/nf_link/src/nf_ble.cpp`.
58 kB of internal RAM are free *without* the radio. By the numbers it fits, because the camera driver then moves one eye picture to PSRAM, but the largest free block is already down to 31 kB. The controller runs from flash (`BT_CTRL_RUN_IN_FLASH_ONLY`), and Espressif warns that it may misbehave while flash is being erased.
**Measure:** `tasks` with a phone connected (more than 25 kB free, lowest above 15 kB, how many pictures in internal RAM, `track the eye` in `bench`). Then `save` 200 times with changing values while connected.

## Medium

### M1. Two interlock tests at once could condemn good hardware. Fixed
`main/power.cpp` (`irInterlockTest`). The boot self-test at 4 s, the first tracked eye and a command could overlap. One then lit the LEDs in the other's dark phase: "FAILED, do not wear", light latched off. The second caller now gets the last result.

### M2. The interlock test did not check that the pin was high. Fixed
`main/power.cpp` (`irInterlockTest`). "Dark" also results when the pad never goes high, and then the test proves nothing. The pad is now read back, otherwise the result stays "not proven".

### M3. Waking by eye was slow at 80 MHz. Fixed
`main/power.cpp` (`idle`). In idle the CPU runs at 80 MHz, and the look at the eyes lasts 150 ms including sensor start. A full search takes 0.8 to 1.2 M instructions on average, or about 20 ms, but up to 6 M for a difficult picture, or 100 ms. The look now runs at 240 MHz. (The first pass took the difficult picture for the normal case and called this a probable failure.)

### M4. Step pulses were too short. Fixed
`components/nf_motor/src/nf_motor.cpp` (`onTick`). 150 ns meets the STCK timing table (100 ns) but not the recommended operating conditions (300 ns for any logic pulse). Now 350 ns. Rest of the timing: DIR set-up 200 ns, mode set-up 2 ms and hold 150 us, 500 us from EN to the first step against 60 to 75 us for the 10 k / 10 nF on EN. All fine.

### M5. Lost steps were reported but nobody acted. Fixed for far
`main/power.cpp` (`active`). If the lens should be at far and the switch does not see the magnet, the glasses now home again. This works only because of C2: with the switch at -0.2 mm "believed far, really near" could not be seen at all. On the near side it stays a report, because the switch's hysteresis (0.3 mm typical) could raise false alarms there.

### M6. A slow slider was cut off on its way to far. Fixed
`main/power.cpp` (`parkFar`). The limit before standby was 5 s, or 0.7 mm/s for the full travel, and the gear ratio is still a guess. Now 30 s.

### M7. A short driver fault went unseen. Fixed
`components/nf_motor/src/nf_motor.cpp` (`onFaultEdge`). EN/FAULT was read 100 times per second, but the STSPIN220 holds it low for only about 0.15 ms after an over-current event. A single event cost steps and nobody knew. A falling edge while the coils should be on is now a fault like any other: release, count, home again. Our own release of the line does not count.

### M8. A stranger could block Bluetooth. Fixed, confirm
`components/nf_link/src/nf_ble.cpp` (`sendAway`), rule in `nf_rules.h`. There is one connection, and an unbonded device could keep it. Outside the pairing window it is now sent away as soon as its attempt has failed, or after 35 s. **Check** with a second phone, and that pairing inside the window still works.

### M9. The list's fusion rule never returned to far. Fixed
`components/nf_core/src/nf_focus.cpp`, `FocusCfg::list_safe`. The list's rule freezes when the eyes are lost. The glasses now give it our glide to far; simulator and Studio leave the switch off, so the comparison still shows the list as written.

### M10. One-shot mode may never see a frame. Needs hardware
`components/nf_cam/src/nf_cam.cpp` (`makeVsync`, `capture`). The hand-made VSYNC comes before TRIG. In standby the sensor stops PCLK, and if the port samples VSYNC with PCLK the edge is lost and every capture times out. Only affects `cam.sync` = 2; the normal mode has a running PCLK. **Try** it, and if it fails move `makeVsync()` behind TRIG. The frame rate limit of this mode did not work either; that is fixed (`freeRun`).

### M11. Brown-out when both motors start. Needs hardware
Two drivers, 150 mA per coil, plus 218 mA of system load through cell, protection board and PTC. The LDO needs about 3.2 V at the cell, the detector trips at 2.67 V on V31. Every brown-out counts towards safe mode, see H4. **Measure** VBAT and V31 during `motor home` at 3.4 V on the cell. If it dips, start the axes 100 ms apart.

### M12. 5 V reached GPIO43 through 10 k. Fixed in firmware, measure
`main/board.cpp` (`charge`, `deepSleep`). The MCP73831 drives STAT to about 4.6 V when charging is done. About 0.1 mA flowed through the pad's protection diode into V31, and docked, full and asleep that is about all the board draws, so V31 could creep up. The pad now sinks the current to ground, except for 0.05 ms per reading, and is held that way in deep sleep. No change on the board: R6 has to stay 10 k, because telling low, high and floating apart depends on it. **Measure** V31 docked, full and asleep: 3.1 V.

### M13. Commands and power control could start the cameras under each other. Fixed
`components/nf_cam/include/nf_cam.h` (`Claim`). `cam tune`, `cam measure`, `ir test`, `bench` and settings now claim the cameras for the whole job. Others get "busy" after 0.3 s, and power control puts the cameras back into the right state afterwards.

### M14. A finished self-test cancelled `hold`. Fixed
`main/power.cpp` (`powerHold`), `main/commands.cpp` (`cHold`). `selftest`, `bench` and `cam grab` cleared the same flag, so the glasses fell asleep 15 s later in the middle of bring-up. It is a counter now.

### M15. The exposure loop corrected twice. Fixed, was L5
`components/nf_cam/include/nf_cam_ae.h`, `kAeSettle`. The HM01B0 applies a new exposure two of its pictures after the write; the loop judged the pictures until then by the new value. The first pass called that "some overshoot". Simulated with the real timing, it is three times the wanted brightness and up to 14 changes from a dark start. Waiting for three pictures gives 3 changes and no overshoot.

## Low

- **L1. `charge()` raced with itself. Fixed.** `main/board.cpp` (`charge`). Three tasks switched the pulls of one pin.
- **L2. `EN_FLT` was held low in deep sleep. Fixed.** `main/board.cpp` (`deepSleep`). 0.3 mA through its 10 k pull-up, more than the rest of the board. `STBY` alone is enough. The wait for the button release no longer starves the idle task, and shutting down the radio is watched.
- **L3. I2C time limits were too short at 100 kHz. Fixed.** `components/nf_tof/src/platform.cpp` (`ms`).
- **L4. No priority inheritance on the I2C bus. Accepted.** IDF's bus lock is a binary semaphore. The camera task (22) can wait for the depth task (12), at most about 50 ms and only at start and stop.
- **L6. What the interlock proves. Accepted.** It proves "dark within about 0.1 s", not the 2.3 ms of the design: with R_B open, leakage alone may discharge the gate in time. A shorted FET 1 is not found; the light then runs at 100 % during a burst and still ends with it. Both stay within the exposure limit. A photodiode on the bench shows the rest.
- **L7. The README was optimistic in two places. Fixed.** The light ends after 50 ms at worst, not 34. A full search is now given with its worst case.
- **L8. Replies could be lost while pictures stream. Fixed.** `components/nf_link/src/nf_link.cpp` (`queueBytes`). Pictures leave 4.2 kB of the queue to replies and telemetry.
- **L9. `mot.pps` was capped silently. Fixed.** `set` now says "limited to 1225 full steps/s by 1/16 steps".

## Checked, no fault found

**LCD_CAM.** Register set-up and reset order match `ll_cam.c`: `cam_stop_en` 0, end of transfer by byte count, 8-bit mode, DE gating, no line interrupt, D4..D7 tied to constant zero. The descriptor size equals the byte count, the ring runs without owner check, and the overrun test (`head - tail >= 6`) is exact. Inputs are only re-routed while the port is stopped, and it is reset afterwards. A camera that stops in mid-frame gives a short frame or a timeout after 60 ms, never a hang. Data changes just after the falling PCLK edge, so the default rising edge has 37 ns set-up and 44 ns hold. MCLK is 240 MHz / 10. Line and frame arithmetic gives 60.1 pictures/s at the datasheet's 6 MHz core limit. FVLD only goes to the GPIO interrupt.

**Memory.** DMA only touches internal RAM, which the S3 does not cache; PSRAM pictures are written by the CPU. In the map file every interrupt handler for frames, chunks, steps and depth is in IRAM, including the 64-bit atomics and `Axis::tick()`. Steps go on during a flash write, pictures do not.

**Light.** Panic, watchdog, brown-out, restart, hung task and deep sleep all end dark: the burst is finite with hardware auto-stop, the panic hook clears the pin first, reset releases it to the gate pull-down, and sleep holds it low. The S3 erratum about the RMT idle level after a loop is covered by IDF. Light sleep is off. The light does run *before* the interlock is proven, which is unavoidable.

**Straps.** GPIO0 has 10 k to V31 and is not sampled again after deep sleep. GPIO45 and 46 only see high-impedance inputs. GPIO3 only matters for JTAG.

**Position after power loss.** Never trusted: every boot homes. In standby the position is kept, and parking on an electrical zero matches the driver's home state.

## Where each fault leaves the lens

| Fault | Lens |
|---|---|
| eyes or cameras lost, `mode auto`, either rule | far after 1.5 s |
| eyes lost, `mode hold` or `lens` | holds, far after 15 s of idling |
| a task hangs or crashes | restart within 5 s, homing, far |
| hall switch missing or stuck | far stop (stuck: since H8) |
| driver fault | homes again up to three times, then holds |
| steps lost on the way to far | homes again (since M5) |
| battery low, button, idling | far first, then off |
| three crashes in a row | homes, far. Holds if the homing itself is what crashes |

It never drifts: without current the screw holds.

## How each fix is checked

`tools/release.sh` runs all of these and fails when one fails. "Proven" means that the check also failed when the fix was taken out again.

| Check | Findings |
|---|---|
| emulator, fault to order, proven | C1, C3, H1, H6, H9, M1, M5, M6, M7, M9, M14 |
| emulator, fault to order | H4: both lenses at far, sensor told to stop, no second try after a reset |
| host test, proven | H7 (ST's original driver still waits after ten minutes), M15 |
| host test | C2 (default against the CAD), H4 (same writes as ST's), H8, H9, M8, M9, L8, the rule behind H1 |
| compiler | M4 (`static_assert` on the pulse length), OnceEach in RTC memory |
| runs in the emulator, but passed there without the fix too | H5, M13, M3, L8 |
| emulator, output only | L9, `focus.snap` |
| reading only, needs the board | H2, H3, M2, M8 (radio), M12, L1, L2, L3 |

`focus.snap` went from 45 to 32 ms, as the algorithms agent asked. I agree: over 6 wearers and 3 minutes each, wrong moves per minute were 0.56 against 0.56 indoors, 0.61 against 0.67 with a slip, 0.33 against 0.44 in bright light, and the lens is up to 30 ms sooner.

QEMU's step timer does not survive a restart about half the time (the timer group keeps its state, core 1 hangs in its interrupt). On silicon IDF resets that block, so this is the emulator. The regression checks start a new emulator instead.

## Bench list, in this order

1. Current with everything asleep (H3, L2). 2. `cam measure` (H10). 3. `cam tune` and `cam grab` (H5). 4. `hall.r` and `hall.l` on both sides, including where the switch lets go (C2). 5. Click for far while reading (C1). 6. Sleep, wake, click (H2). 7. V31 at motor start (M11). 8. Bluetooth memory (H11). 9. Pull the FRONT connector while running, plug it in again: depth and both eyes must come back (H6, H7).
