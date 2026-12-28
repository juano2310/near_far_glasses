#!/usr/bin/env python3
"""Charts and page 01 from out/ir_driver.json and out/ir_traces.npz (made by ir_driver.py)."""
import json
import numpy as np
from nfplot import *
R = json.load(open(HERE/"out/ir_driver.json")); T = np.load(HERE/"out/ir_traces.npz")
tr = lambda n: {k: T[f"{n}__{k}"] for k in ("t", "i", "pad", "g2", "g1")}
def cyc(r, f=80e3):
    """cycle average, so that 80 kHz reads as a level"""
    T_ = 1/f; e = np.arange(0, r["t"][-1], T_); c = np.concatenate([[0], np.cumsum(np.diff(r["t"])*(r["i"][1:]+r["i"][:-1])/2)])
    v = np.diff(np.interp(e, r["t"], c))/T_; return e[1:], np.maximum(v, 0)*1e3
# ---- figure 1: normal running
fig, ax = plt.subplots(1, 3, figsize=(10, 3.1), sharey=True); fig.subplots_adjust(left=0.07, right=0.985, top=0.83, bottom=0.24, wspace=0.08)
for a, d in zip(ax, (10, 50, 90)):
    r = tr(f"d{d}"); m = (r["t"] > 1.4e-3) & (r["t"] < 1.4e-3+37.5e-6)
    a.plot((r["t"][m]-1.4e-3)*1e6, np.clip(r["i"][m]*1e3, 0, 7.4), color=TEXT, lw=1.4)
    v = next(x for x in R["duty"] if abs(x["duty"]-d/100) < 1e-6); a.axhline(v["i_avg_mA"], color=MUTED, ls=(0, (3, 4)), lw=1.2)
    a.set_title(f"{d} % duty: {v['i_avg_mA']:.1f} mA average"); a.set_xlim(0, 37.5); a.set_ylim(0, 8); a.set_xlabel("microseconds"); mono(a); a.grid(axis="x", visible=False)
ax[0].set_ylabel("mA, one LED"); save(fig, "ir_normal.png", "SIMULATED, NGSPICE. 80 KHZ, 25 C. DASHED: AVERAGE")
# ---- figure 2: faults
fig, ax = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True, gridspec_kw={"height_ratios": [1, 1]}); fig.subplots_adjust(left=0.07, right=0.985, top=0.93, bottom=0.15, hspace=0.28)
tf = 1.003
for n, ls, lab in (("stuck_high", "-", "stuck high"), ("corner_slow", (0, (6, 3)), "stuck high, slowest corner"), ("reset_float", (0, (1, 1.6)), "reset")):
    r = tr(n); t = r["t"]*1e3-tf; m = (t > -0.6) & (t < 4); ax[0].plot(t[m], r["g2"][m], color=TEXT if n != "corner_slow" else MUTED, ls=ls)
    tc, ic = cyc(r); tc = tc*1e3-tf; m = (tc > -0.6) & (tc < 4); ax[1].plot(tc[m], ic[m], color=TEXT if n != "corner_slow" else MUTED, ls=ls)
ax[0].axhspan(0.5, 1.0, color=SURF, lw=0); label(ax[0], 3.95, 0.75, "FET threshold, 0.5 to 1.0 V", ha="right", color=MUTED)
ax[0].set_title("Gate 2: runs down once the edges stop"); ax[0].set_ylabel("volts"); ax[0].set_ylim(0, 2.8)
ax[1].set_title("Current of one LED, averaged over each PWM cycle"); ax[1].set_ylabel("mA"); ax[1].set_ylim(0, 7.4); ax[1].set_xlim(-0.6, 4); ax[1].set_xlabel("milliseconds after the fault")
label(ax[1], 0.98, 5.0, "stuck high: 1.3 ms", ha="right"); label(ax[1], 2.0, 3.4, "slowest corner: 2.4 ms", ha="left", color=MUTED); label(ax[1], 0.06, 1.0, "reset: 15 us", ha="left")
for a in ax: a.axvline(0, color=ALERT, lw=1); a.grid(axis="x", visible=False); mono(a)
ax[1].text(-0.03, 7.05, "fault", color=ALERT, ha="right", va="center", fontsize=10.5); save(fig, "ir_faults.png", "SIMULATED, NGSPICE. 50 % DUTY BEFORE THE FAULT")
# ---- page
c = R["corners"]; lo, hi = min(x["t_dark_ms"] for x in c), max(x["t_dark_ms"] for x in c); D = {round(x["duty"]*100): x for x in R["duty"]}; S = R["stuck"]
sr = {(x["rcom"], x["case"]): x for x in R["short_r"]}; V = R["values"]
fm_ = "\n".join(f"| {x['fault']} | {x['pwm_avg_mA']:.1f} mA | {'dark in %.1f ms' % x['t_dark_ms'] if x['stuck_high_avg_mA_after_50ms'] < 0.01 and x['pwm_avg_mA'] > 0.01 else ('dark always' if x['pwm_avg_mA'] < 0.01 else '**stays on, %.1f mA**' % x['stuck_high_avg_mA_after_50ms'])} |" for x in R["fmea"])
(DOC/"01_ir_driver.md").write_text(f"""# IR safety driver

**Status: simulated in ngspice. Not built, not measured.** Script: `sim/analysis/ir_driver.py`, charts: `ir_report.py`.

The four eye LEDs share one return. It passes two transistors in series. The first follows the control pin. The second only opens while that pin keeps switching. If the pin stops, high or low, the LEDs go dark by themselves.

## Circuit
| Part | Value | Job |
|---|---|---|
| R_LED, four | {V['rled']:.0f} ohm | One per LED, on the flex beside it |
| R_COM | {V['rcom']:.0f} ohm | In the common return. Caps the current if an LED resistor is shorted |
| Q1, Q2 | DMG1024UV | Dual N-FET. Threshold 0.5 to 1.0 V, so 2.4 V on the gate is plenty |
| C_P | 1 nF C0G | Couples only the edges of IR_PWM |
| D1, D2 | BAT54 class pair | GND to X, X to gate 2 |
| C_H, R_B | 10 nF, 100 k | Hold and bleed: 1 ms |
| R_PD | 100 k | Holds gate 1 low in reset |

## Normal running
![LED current at three duty settings](img/ir_normal.png)

| Duty | Current while on | Average | Gate 2 |
|---|---|---|---|
""" + "\n".join(f"| {k} % | {D[k]['i_on_mA']:.1f} mA | {D[k]['i_avg_mA']:.1f} mA | {D[k]['g2_min']:.2f} to {D[k]['g2_max']:.2f} V |" for k in (2, 10, 50, 90, 98)) + f"""

On-state current over rail +-2 %, resistor +-1 %, -10 to 60 C: **{R['i_min']:.1f} to {R['i_max']:.1f} mA**. Light starts about 60 us after the first edge.

## Faults
![Gate voltage and LED current after three faults](img/ir_faults.png)

| What happens to the pin | Dark after |
|---|---|
| Stuck high | {S['stuck_high']['t_dark_ms']:.1f} ms. {lo:.1f} to {hi:.1f} ms over 27 corners (-10, 25, 60 C; threshold 0.5, 0.75, 1.0 V; both capacitors +-20 %) |
| Stuck low | under 1 us |
| Reset, pin floating | {S['reset_float']['t_dark_ms']*1000:.0f} us |
| Reset, 45 k internal pull-up on | {S['reset_pullup']['t_dark_ms']:.1f} ms |
| High from power-up, never switching | never lights. Gate 2 reaches {R['boot_high']['g2_peak']:.2f} V |
| One 60 us high glitch | never lights. Same {R['glitch_60us']['g2_peak']:.2f} V |

"Dark" means under 1 % of the normal current. The design target was 10 ms.

## One part failed
Each row is one failed part. The last column adds a second fault on top: the pin stuck high.

| Failed part | Average at 50 % duty | And then the pin sticks high |
|---|---|---|
{fm_}

Three parts can fail without anyone noticing: Q2 shorted, C_P shorted, R_B open. The LEDs still work, but the protection is gone. **Boot test:** hold IR_PWM high for 10 ms and grab a frame. Both eye cameras must be dark. That finds all three.

**One LED resistor shorted:** without R_COM that LED would draw {sr[(0.0,'typ')]['i_short_mA']:.0f} mA. With 15 ohm it stops at {sr[(15.0,'typ')]['i_short_mA']:.0f} mA ({sr[(15.0,'max')]['i_short_mA']:.0f} worst case), under its 100 mA rating. Page 02 shows what that means for the eye.

## Limits of this circuit
- It catches a stuck pin. It does **not** catch a processor that hangs while its PWM timer runs on. So the firmware should send a finite burst per camera frame: a hung processor then leaves the pin low. Even with the timer stuck on, exposure stays under the limit (page 02).
- It needs 20 kHz or more. Below about 5 kHz the LEDs stay dark.
- The first 150 us of each burst charge gate 2. Start the burst that much before the exposure.

## Models and assumptions
FET: VDMOS model fitted to the datasheet threshold, on-resistance and capacitances. Diodes: fitted to the datasheet **maximum** forward voltages, which is the pessimistic side. LED: fitted to 1.65 V at 100 mA and 2.9 V at 1 A; below 10 mA the voltage is an extrapolation of about 1.39 V. Pin: 40 ohm. Trace: 100 pF on the return.

Sources: [DMG1024UV datasheet](https://www.mikrocontroller.net/attachment/406571/DMG1024UV.pdf), [VSMY1850 datasheet](https://wwwlegacy.vishay.com/docs/83397/vsmy1850.pdf), [BAT54ST product page](https://www.diodes.com/part/view/BAT54ST), [ESP32-S3 datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.html) (reset states and power-up glitches).
"""); print("page 01")
