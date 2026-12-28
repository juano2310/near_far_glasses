# Near Far firmware

ESP-IDF 5.4.1, C++17, ESP32-S3-PICO-1-N8R2 (8 MB flash, 2 MB quad PSRAM). Version 0.1.0.

**Status: compiled and emulated, never run on hardware.** The table at the end says which part has which kind of proof.

**Two builds from one source.** The plain build is Rev A (sliding lenses, motors). Rev B (one switched liquid crystal lens per eye, no motors) is

```
idf.py -B build_revb -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.revb" build      # or tools/release_revb.sh: tests, build, emulator, images
```

What differs in Rev B: `nf_core/include/nf_switch.h` decides near or far (closer than 60 cm on, beyond 80 cm off, no change between; `near.cm`, `far.cm`), `nf_motor/src/nf_lc.cpp` makes the 1 kHz square wave for the cells through bridge A of the right STSPIN220, a click or the command `flip` switches by hand until the wearer looks into another zone. Homing, sliders and Hall sensors are left out. Images: `release/revb`. The rest of this file describes Rev A; cameras, tracking, depth, links and power states are the same code.

## What runs where

```
 LEFT EYE  HM01B0 ─┐ 4-bit, own pins                                       core 1
                   ├─ GPIO matrix ─ LCD_CAM ─ GDMA ring ─ nf_cam ─ picture ─ nf_eye ──────────────┐
 RIGHT EYE HM01B0 ─┘ re-pointed in the 1 ms gap           unpacks nibbles   tracker, gaze, fusion, │
      ▲ light: one RMT burst per frame, asked for by nf_cam                 focus                  │ mm
      │                                                                     ▲                      ▼
 4 x IR LED ◄─ nf_ir                              VL53L5CX ─ I2C ─ nf_tof ──┘          step timer ISR, 20 kHz
                                                                  core 0               2 x STSPIN220, 2 sliders
 USB ─┐                                                                                 ▲
      ├─ nf_link ─ nf_cmd (commands)        nf_sys: power, button, battery, interlock   │ hall, faults
 BLE ─┘   frames out, text lines in         nf_motor: 100 Hz ───────────────────────────┘
```

| Folder | Holds |
|---|---|
| `main/` | start-up, settings, eye-to-lens loop, calibration, power states, self-test, commands |
| `components/nf_core` | the maths, pure C++17, shared with the simulator |
| `components/nf_cam` | two cameras on one port, exposure loop, clock measuring |
| `components/nf_tof` | ST's Ultra Lite Driver 1.1.1 (BSD 3-clause) and our I2C layer |
| `components/nf_motor`, `nf_ir`, `nf_link` | drivers, light, USB and BLE |
| `components/nf_fake` | pretend wearer for QEMU. Empty in the release build |

## Tasks

| Task | Core | Priority | Stack | Runs |
|---|---|---|---|---|
| step timer interrupt | 1 | level 3 | - | every 50 us while a lens moves, else stopped. In IRAM |
| nf_cam | 1 | 22 | 4 kB | 61 times per picture, 60 pictures/s |
| nf_eye | 1 | 15 | 10 kB | once per picture. Watchdog |
| Bluetooth controller, NimBLE host | 0 | 23, 21 | IDF | on radio events |
| nf_motor | 0 | 18 | 3 kB | every 10 ms. Watchdog |
| nf_tof | 0 | 12 | 4 kB | depth interrupt, 15 Hz |
| nf_usb_rx, nf_usb_tx, nf_ble_tx | 0 | 9, 8, 7 | 2.5, 3, 3 kB | on data |
| nf_cmd | 0 | 6 | 6 kB | one command at a time |
| nf_sys | 0 | 5 | 5 kB | every 50 ms. Watchdog |

The task watchdog (5 s) and the interrupt watchdog (300 ms) restart the chip. A panic first turns off LEDs and coils, then
prints, then saves a core dump to flash.

Three crashes in a row without a good minute in between start **safe mode**. It stops the depth sensor, which a reset does
not do, homes the lenses one after the other and parks them at far, and keeps light, cameras and motors off. Each of these
is tried once: if that is what crashes, the next start leaves it alone and the lenses hold. Only the link runs. The way out
is `active`, or the button: hold it for a second, then click. After `sleep.s` without a listener it goes to sleep by itself.

## The camera trick

An ESP32-S3 has one camera port. Both HM01B0 run from one 24 MHz MCLK, so their frame clocks cannot drift. Hardware
trigger mode starts both within about 50 ns. From then on both are between frames at the same moment, for 1.02 ms, and that is
when `nf_cam` re-points eight signals through the GPIO matrix. Order: left, right, left, right. 60 pictures/s, 30 per eye.

Three details that are easy to get wrong:
- **VSYNC is made by firmware.** After `cam_start` the S3 wants to see VSYNC rise and stay high. The real FVLD only goes to a
  GPIO interrupt, so its polarity cannot matter and the other camera cannot start a frame.
- **A line is 384 clocks, not the minimum 376.** That is 64.0 us, exactly five periods of the 78.125 kHz LED PWM. Every row
  gets the same light at any exposure. The fallback MCLK of 20 MHz gives six periods.
- **No buffer free?** The same eye is offered again. With strict alternation a slow tracker would only ever see one eye.

## From light to lens

| Step | Time | Known from |
|---|---|---|
| middle of the exposure to the last row read | 8.8 ms | arithmetic, 32 lines exposure |
| track the pupil and glints | 0.6 to 1.4 M instructions, 3 to 9 ms expected. A full search takes 0.8 to 1.2 M on average, a difficult picture up to 6 M | counted in QEMU, times 1.3 to 1.6 for stalls (assumed) |
| gaze, fusion, focus | 0.2 M instructions, about 1 ms | same |
| **light to motor command** | **13 to 19 ms**. The emulated run shows 21 to 25 ms, because pretending to be a camera costs time too | |
| new look confirmed (`focus.snap` 32 ms, two pictures) | 33 to 50 ms more | settings |
| coils on, first step | 0.5 ms | code |
| lens travel, 2 D | **about 2 s** with the assumed gearbox (20:1, 0.5 mm screw) | nf_motion, slider data unknown |

The slider decides how fast these glasses feel. Its gear ratio and pitch are guesses until someone measures them.

## Memory

| | |
|---|---|
| flash | app 0.92 MB of a 3 MB slot. Two slots with rollback, 24 kB settings, 64 kB core dump, 1.8 MB unused |
| internal RAM, static | 72 kB code in RAM, 39 kB data |
| internal RAM, run time | two eye pictures 154 kB, two trackers 37 kB, stacks 41 kB plus the radio's, camera ring 16 kB |
| PSRAM | link queues, replies, pictures being sent |

About 58 kB of internal RAM stays free in the emulator, **without Bluetooth**, which cannot run there. The radio starts
first. If too little is left, the driver puts an eye picture into PSRAM. Check with `tasks` on the first real board.

## Light safety

- The PWM is a finite RMT burst, one per picture. No picture, no light: dark within 50 ms (three bursts can be waiting), also when the CPU hangs.
- Duty is limited to 60 % in code. Off at boot, in idle, in safe mode, on panic and after any fault.
- The board drives the LEDs through two transistors; the second only opens while the pin keeps switching. Firmware proves it
  each time it starts and first sees an eye: pin high and still, the picture must go dark. If not, the light stays off.

## Power

| State | When | What |
|---|---|---|
| active | eyes seen | everything on, coils released 120 ms after a move |
| idle | 15 s without eyes, or on the dock | lens to far, drivers in standby, cameras and light off. One look of 0.15 s every 2 s, or when something moves in front of the depth sensor. No looks on the dock |
| sleep | 5 min of idle, button held 1 to 3 s, or battery below 3.25 V | deep sleep, the button wakes |

Before standby the sliders park on an electrical zero, because the STSPIN220 wakes up there. That keeps the home position.
There is no motion sensor on the board, so "glasses lie still" is judged from the eyes and the depth picture.

**Button**: click = lock to far and back. Double click = calibrate. Hold 1 s = sleep. Hold 3 s = Bluetooth pairing for a minute.
The lenses nod to confirm: once for far, twice for pairing.

## Build and flash, Windows PowerShell

Flash the finished image. Put the glasses in the dock, then:

```powershell
py -m pip install "esptool<5"
Get-CimInstance Win32_PnPEntity | Where-Object Name -match "COM\d+" | Select-Object Name
cd release
py -m esptool --chip esp32s3 --port COM5 --baud 921600 write_flash 0x0 near_far_v0.1.0_merged.bin
```

That erases settings, calibrations and bonds. `.\flash.ps1 COM5 -AppOnly` keeps them. If no port shows up, the glasses are
asleep: hold the button while putting them in the dock.

Build it yourself, in the "ESP-IDF 5.4 PowerShell" of Espressif's installer:

```powershell
cd firmware
idf.py build
idf.py -p COM5 flash monitor
```

Pins come from `../hardware/pinmap.json`. A missing or doubled net stops the build. `monitor` gives plain text, because it ends
lines with CR; programs end them with LF and get frames (see `../docs/protocol.md`). Leave it with Ctrl+].

Emulator build, Linux: `tools/release.sh` runs the host tests, builds both variants, runs them in QEMU and writes `release/`. It
fails when a check fails. `tools/qemu_regress.py <build> <report> [case]` runs single regression cases: it orders faults with
the `fake` command (`fake slip r 2`, `fake fault`, `fake click`, `fake crash 3`) and looks at where the lens ends.

## Bring-up, riskiest first

Use CORE with the FRONT flex on the bench, no lenses, nobody wearing it. `hold` stops it from idling.

1. **Clocks.** `cam` must show id 01B0 twice. `cam measure l`, `cam measure r`: MCLK 24, PCLK 12, 648 per line, 244 lines, 60.1
   pictures/s. Wrong PCLK: see the note on register 0x3067 in `hm01b0.cpp`.
2. **One camera.** `cam tune l`: finds clock edge and nibble order by itself. `cam grab l` shows a picture. `save`.
3. **Two cameras.** `cam` for a minute: phase within +-600 us, no short frames. If TRIG does not work: `set cam.sync 1`.
4. **Light.** `ir interlock` with a hand 3 cm behind the front. It must pass before anybody puts the glasses on.
5. **Depth.** `tof once`, hand top left. Wrong corner: `set tof.orient 0..7`.
6. **Motors.** `motor jog r 3200`, measure the travel with calipers, set `mot.gear` and `mot.pitch`. Then measure `hall.r` and
   `hall.l`: the way from the carriage's far position to where the switch closes, coming from near. The default of 1.1 mm is
   computed from the CAD. Every 0.1 mm of error here is 0.08 D at every distance, "far" included. Then `hall watch`, `motor home`,
   `selftest full`.
7. **Worn.** `cam orient l`, `cam orient r`, `cal eye`, then `lens mm`, `cal far`, `cal near`.
8. **Radio and battery.** `ble pair`, `tasks` (free RAM), `bat cal <volts>`, sleep current.

## What has been shown, and what has not

| Part | Compiled | In QEMU | Hardware |
|---|---|---|---|
| start-up, tasks, settings over a restart, commands, self-test | yes | yes, release image | no |
| unpacking, exposure loop, tracking, gaze, fusion, focus, five-look calibration | yes | yes, rendered eyes through the real chain | no |
| step generation, homing, coil release, parking | yes | yes, step pulses move a pretend carriage | no |
| binary frames | yes | yes, decoded with the client from the protocol page | no |
| light interlock and fault logic | yes | logic only, the light is pretend | no |
| safe mode, lost steps, driver fault, abandoned calibration: the lens ends at far | yes | yes, faults to order | no |
| **LCD_CAM, GDMA, switching between cameras, HM01B0 registers, 4-bit order** | yes | **no** | **no** |
| VL53L5CX, both I2C buses | yes | "absent" path only | no |
| STSPIN220 mode latch, EN/FAULT, currents | yes | no | no |
| RMT bursts | yes | accepted, not verified: QEMU does not finish looped bursts | no |
| Bluetooth, pairing rules | yes | no radio | no |
| battery, charger state, dock, button, deep sleep, wake-up | yes | no | no |

Not built: update over Bluetooth. The two slots and the rollback are ready for it, USB does the job for now. Also not built:
pausing the depth sensor during a long steady look (worth about 30 minutes of battery according to `docs/analysis`).

## Third-party code

ESP-IDF (Apache-2.0). Register sequence of the S3 camera port after esp32-camera (Apache-2.0). HM01B0 register table from OpenMV
(MIT, text in `hm01b0.cpp`). VL53L5CX Ultra Lite Driver, STMicroelectronics (BSD 3-clause option, text in every file).
