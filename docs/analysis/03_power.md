# Power, runtime, charging, heat

**Status: calculated from datasheet values and the assumptions listed. Nothing measured.** Script: `sim/analysis/power.py`.

## Result
| State | Current | Runtime on 2 x 200 mAh |
|---|---|---|
| Active, typical | 218 mA | **1 h 40 min** |
| Active, every part at its maximum and both motors always moving | 488 mA | 45 min |
| Idle: glasses off the head or no gaze found | 11 mA | 33 h |
| The list's V2: two S3 boards, two OV2640, 250 to 350 mA (its own estimate) on 600 mAh | 250 to 350 mA | 1 h 35 min to 2 h 10 min |

Near Far runs about as long as the list's version on two thirds of the battery, with one processor instead of two. It is still a two-hour device, not an all-day one.

![Current of each consumer in the active state](img/power.png)

## Active
| Consumer | Typical mA | Maximum mA | Where the number comes from |
|---|---|---|---|
| Depth sensor VL53L5CX | 95.0 | 130 | datasheet: 45 + 50 mA typical, 50 + 80 mA maximum while ranging |
| ESP32-S3, 240 MHz | 70.8 | 116 | datasheet: 47.6 mA idle, 81.3 mA both cores busy, 107.9 mA with vector code; taken as 60 % busy. PSRAM +3 to +8 mA is an assumption |
| Motors and drivers | 31.6 | 189 | 189 mA while both lenses move at 150 mA peak. Typical: 10 moves of 1 s a minute |
| IR LEDs | 12.1 | 26 | 24 mA while on, 50 % duty typical, 100 % maximum. The firmware default is 25 % |
| Eye cameras, both | 4.9 | 6 | datasheet: 0.27 + 0.29 + 1.2 mA each at 60 fps, I/O scaled to 2.8 V, plus 1.1 mA to drive the clock line |
| Bluetooth LE | 3.0 | 20 | 176 mA transmit, 93 mA receive for about 1 ms every 50 ms. Maximum: eye images streaming |
| Regulators, Hall, dividers | 0.3 | 1 | estimate |
| **Total** | **218** | **488** | |

All rails come from linear regulators, so rail current equals battery current. Runtime counts 90 % of the rated capacity, down to about 3.3 V.

**The depth sensor is the largest consumer, not the cameras.** Stopping it while the gaze rests on one thing (on about half the time) would bring the total to about 168 mA and the runtime to 2 h 10 min. That is a firmware change, worth doing after the first bench tests.

## Idle
| Part | mA |
|---|---|
| Awake 12 % of the time: one look at one eye, twice a second | 9.13 |
| ESP32-S3 light sleep | 0.21 |
| Bluetooth kept alive, 1 s interval | 1.00 |
| Depth sensor, low-power idle | 0.05 |
| Cameras in standby, regulators, Hall | 0.50 |
| **Total** | **10.9** |

This is a design target. It needs light sleep between looks, which the firmware has to implement.

## Charging
- 200 mA into 400 mAh: about 1.6 h to 80 %, about **2.5 h** to full.
- The charger feeds the same node that runs the glasses. In the active state they draw more (218 mA) than the charger gives (200 mA). **In the dock, firmware must stop the depth sensor and the cameras,** or the cells never fill and the charger never sees the end of charge.
- The linear charger turns 0.23 W into heat at 3.7 V, up to 0.45 W with an empty cell and a high USB voltage. It protects itself by cutting the current.

## Heat
| Place | Heat | Rise above the room | In a 25 C room |
|---|---|---|---|
| Right temple, active | 0.38 W | about 12 K | 37 C |
| Right temple, charging in the dock | 0.38 W | about 12 K | 37 C |
| Bridge, depth sensor | 0.29 W | about 13 K | 38 C |

Model: natural convection plus radiation, 10 W/m2K, from 70 mm of the temple's outer skin (31 cm2), and from 22 cm2 around the bridge. A model this simple is good to about +-40 %. IEC 62368-1 allows 48 C for skin contact from one minute to eight hours, and 43 to 48 C beyond that. A 25 C room is fine. In a 35 C room the active temple reaches about 47 C: put a limit in firmware, using the processor's own temperature sensor.

Measure first: cell current in each state with a USB power meter or a 0.1 ohm shunt, and the temple skin with a thermocouple after 30 minutes.

Sources: [ESP32-S3 datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.html), table 5-9 and the Bluetooth table; [VL53L5CX datasheet](https://cdn.sparkfun.com/assets/6/e/3/0/6/vl53l5cx-datasheet.pdf), table 12; [HM01B0-MNA datasheet](https://cdn.sparkfun.com/assets/b/3/e/8/e/HM01B0-MNA-Datasheet.pdf); [STSPIN220 datasheet](https://www.pololu.com/file/0J1624/STSPIN220.pdf); [touch temperature limits](https://www.electronics-cooling.com/2025/07/thermal-design-for-externally-worn-wearable-electronics/).
