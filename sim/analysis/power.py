#!/usr/bin/env python3
"""Page 03: power, runtime, charging, temperature. Calculated from datasheet values and stated assumptions."""
import json, math
from nfplot import *
IR = json.load(open(HERE/"out/ir_driver.json")); led_on = 4*[d for d in IR["duty"] if d["duty"] == 0.5][0]["i_on_mA"]; led_max = 4*IR["i_max"]
VB, V31 = 3.75, 3.1
# name: (typ mA, max mA, how)
busy = 0.6
s3 = 47.6+busy*(81.3-47.6)
motor = 2*(0.15**2*(14+0.53+1.0))/VB*1e3+2*1.5       # both drivers, constant-power microstepping, plus their own supply
refocus_min, move_s = 10, 1.0; md = refocus_min*move_s/60
active = {
 "Depth sensor VL53L5CX": (95.0, 130.0, "datasheet: 45 + 50 mA typical, 50 + 80 mA maximum while ranging"),
 "ESP32-S3, 240 MHz": (s3+3, 107.9+8, f"datasheet: 47.6 mA idle, 81.3 mA both cores busy, 107.9 mA with vector code; taken as {busy*100:.0f} % busy. PSRAM +3 to +8 mA is an assumption"),
 "Motors and drivers": (motor*md, motor, f"{motor:.0f} mA while both lenses move at 150 mA peak. Typical: {refocus_min} moves of {move_s:.0f} s a minute"),
 "IR LEDs": (led_on*0.5, led_max, f"{led_on:.0f} mA while on, 50 % duty typical, 100 % maximum. The firmware default is 25 %"),
 "Eye cameras, both": (2*(0.27+0.45+1.2)+1.1, 2*2.4+1.5, "datasheet: 0.27 + 0.29 + 1.2 mA each at 60 fps, I/O scaled to 2.8 V, plus 1.1 mA to drive the clock line"),
 "Bluetooth LE": (3.0, 20.0, "176 mA transmit, 93 mA receive for about 1 ms every 50 ms. Maximum: eye images streaming"),
 "Regulators, Hall, dividers": (0.3, 0.6, "estimate"),
}
act_t, act_m = sum(v[0] for v in active.values()), sum(v[1] for v in active.values())
# IDLE: light sleep, two looks a second (60 ms awake: one camera, LEDs, tracker), depth sensor in LP idle, BLE sleeping
wake = 2*0.060; awake_ma = 60+4+led_on*0.5
idle = {"Awake 12 % of the time: one look at one eye, twice a second": wake*awake_ma, "ESP32-S3 light sleep": 0.24*(1-wake), "Bluetooth kept alive, 1 s interval": 1.0, "Depth sensor, low-power idle": 0.05, "Cameras in standby, regulators, Hall": 0.5}
idl = sum(idle.values()); CAP = 400; USE = 0.90; run = lambda i, c=CAP: c*USE/i
eco_tof = 45.0  # depth sensor on for about half the time
eco = act_t-95+eco_tof
LIST_LO, LIST_HI = 250, 350
# charging
ICH, VBUS = 200, 4.86; t_cc = 0.80*CAP/ICH; t_cv = 0.9; p_ch = (VBUS-3.7)*ICH/1e3; p_ch_max = (5.25-3.0)*ICH/1e3
# heat
h = 10.0; per = 2*(14.4+7.8)/1e3; Aeff = per*0.070; p_core = V31*(active["ESP32-S3, 240 MHz"][0]+3)/1e3+(VB-V31)*(act_t-motor*md)/1e3+0.03; dT = p_core/(h*Aeff)
p_chg_t = p_ch+0.15; dT_ch = p_chg_t/(h*Aeff); p_tof = 95*V31/1e3; dT_tof = p_tof/(h*2.2e-3)
json.dump(dict(active={k: v[:2] for k, v in active.items()}, act_typ=act_t, act_max=act_m, idle=idl, run_typ=run(act_t), run_max=run(act_m), run_idle=run(idl), motor_mA=motor, p_core=p_core, dT=dT, dT_ch=dT_ch), open(HERE/"out/power.json", "w"), indent=1)
fig, ax = plt.subplots(figsize=(10, 3.7)); fig.subplots_adjust(left=0.25, right=0.97, top=0.9, bottom=0.2); it = list(active.items())
for k, (n, v) in enumerate(it):
    ax.barh(k, v[0], height=0.34, color=TEXT, lw=0); ax.plot([v[1], v[1]], [k-0.3, k+0.3], color=MUTED, lw=1.6); ax.plot([v[0], v[1]], [k, k], color=MUTED, lw=1)
    label(ax, v[1]+3, k, f"{v[0]:.0f}" if v[0] >= 10 else f"{v[0]:.1f}", family="NFMono"); ax.text(-3, k, n, ha="right", va="center", fontsize=10.5)
ax.set_ylim(len(it)-0.4, -0.6); ax.set_xlim(0, max(v[1] for v in active.values())+22); ax.set_yticks([]); ax.grid(axis="y", visible=False); ax.spines["left"].set_visible(False); ax.set_xlabel("mA from the cells. Bar and number: typical. Tick: maximum"); mono(ax)
ax.set_title(f"Active: {act_t:.0f} mA typical"); save(fig, "power.png", "CALCULATED. NOT MEASURED")
tb = "\n".join(f"| {k} | {v[0]:.1f} | {v[1]:.0f} | {v[2]} |" for k, v in active.items()); ti = "\n".join(f"| {k} | {v:.2f} |" for k, v in idle.items())
hm = lambda x: (f"{int(x)} h " if x >= 1 else "")+f"{int(round((x-int(x))*60/5)*5):02d} min"
(DOC/"03_power.md").write_text(f"""# Power, runtime, charging, heat

**Status: calculated from datasheet values and the assumptions listed. Nothing measured.** Script: `sim/analysis/power.py`.

## Result
| State | Current | Runtime on 2 x 200 mAh |
|---|---|---|
| Active, typical | {act_t:.0f} mA | **{hm(run(act_t))}** |
| Active, every part at its maximum and both motors always moving | {act_m:.0f} mA | {hm(run(act_m))} |
| Idle: glasses off the head or no gaze found | {idl:.0f} mA | {run(idl):.0f} h |
| The list's V2: two S3 boards, two OV2640, 250 to 350 mA (its own estimate) on 600 mAh | {LIST_LO} to {LIST_HI} mA | {hm(run(LIST_HI, 600))} to {hm(run(LIST_LO, 600))} |

Near Far runs about as long as the list's version on two thirds of the battery, with one processor instead of two. It is still a two-hour device, not an all-day one.

![Current of each consumer in the active state](img/power.png)

## Active
| Consumer | Typical mA | Maximum mA | Where the number comes from |
|---|---|---|---|
{tb}
| **Total** | **{act_t:.0f}** | **{act_m:.0f}** | |

All rails come from linear regulators, so rail current equals battery current. Runtime counts 90 % of the rated capacity, down to about 3.3 V.

**The depth sensor is the largest consumer, not the cameras.** Stopping it while the gaze rests on one thing (on about half the time) would bring the total to about {eco:.0f} mA and the runtime to {hm(run(eco))}. That is a firmware change, worth doing after the first bench tests.

## Idle
| Part | mA |
|---|---|
{ti}
| **Total** | **{idl:.1f}** |

This is a design target. It needs light sleep between looks, which the firmware has to implement.

## Charging
- {ICH} mA into 400 mAh: about {t_cc:.1f} h to 80 %, about **{t_cc+t_cv:.1f} h** to full.
- The charger feeds the same node that runs the glasses. In the active state they draw more ({act_t:.0f} mA) than the charger gives ({ICH} mA). **In the dock, firmware must stop the depth sensor and the cameras,** or the cells never fill and the charger never sees the end of charge.
- The linear charger turns {p_ch:.2f} W into heat at 3.7 V, up to {p_ch_max:.2f} W with an empty cell and a high USB voltage. It protects itself by cutting the current.

## Heat
| Place | Heat | Rise above the room | In a 25 C room |
|---|---|---|---|
| Right temple, active | {p_core:.2f} W | about {dT:.0f} K | {25+dT:.0f} C |
| Right temple, charging in the dock | {p_chg_t:.2f} W | about {dT_ch:.0f} K | {25+dT_ch:.0f} C |
| Bridge, depth sensor | {p_tof:.2f} W | about {dT_tof:.0f} K | {25+dT_tof:.0f} C |

Model: natural convection plus radiation, {h:.0f} W/m2K, from 70 mm of the temple's outer skin ({Aeff*1e4:.0f} cm2), and from 22 cm2 around the bridge. A model this simple is good to about +-40 %. IEC 62368-1 allows 48 C for skin contact from one minute to eight hours, and 43 to 48 C beyond that. A 25 C room is fine. In a 35 C room the active temple reaches about {35+dT:.0f} C: put a limit in firmware, using the processor's own temperature sensor.

Measure first: cell current in each state with a USB power meter or a 0.1 ohm shunt, and the temple skin with a thermocouple after 30 minutes.

Sources: [ESP32-S3 datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.html), table 5-9 and the Bluetooth table; [VL53L5CX datasheet](https://cdn.sparkfun.com/assets/6/e/3/0/6/vl53l5cx-datasheet.pdf), table 12; [HM01B0-MNA datasheet](https://cdn.sparkfun.com/assets/b/3/e/8/e/HM01B0-MNA-Datasheet.pdf); [STSPIN220 datasheet](https://www.pololu.com/file/0J1624/STSPIN220.pdf); [touch temperature limits](https://www.electronics-cooling.com/2025/07/thermal-design-for-externally-worn-wearable-electronics/).
"""); print("page 03", act_t, act_m, idl, run(act_t), run(act_m), run(idl), eco, run(eco), dT, dT_ch, dT_tof, p_core)
