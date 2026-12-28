#!/usr/bin/env python3
"""Page 05: STSPIN220 current setting, voltage headroom, torque margin, coil heating."""
import json, math
from nfplot import *
RS, R, RDS, RDSM, VREF_T = 1.0, 14.0, 0.53, 0.80, 0.150
R1, R2, V31 = 196e3, 10e3, 3.1
vref = V31*R2/(R1+R2); I = vref/RS
tol = dict(rail=0.02, div=0.0196, rs=0.01, cmp=0.015/vref); lo = I*(1-sum(tol.values())); hi = I*(1+sum(tol.values())); rss = math.sqrt(sum(v*v for v in tol.values()))
al = 0.00393; Rhot = lambda T: R*(1+al*(T-25)); need = lambda i, T, rds=RDS: i*(Rhot(T)+rds*(1+0.003*(T-25))+RS)
v25, v80 = need(I, 25), need(I, 80, RDSM)
RINT = 0.35/2+0.25+0.05     # two cells of about 0.35 ohm in parallel, PTC and joints on the shared path
bat_load = 0.42; 
imax = lambda vb, T: max(0, (vb-RINT*bat_load))/(Rhot(T)+RDS*(1+0.003*(T-25))+RS)
# load on the screw
G = math.gamma; area = 4*21.5*14.8*G(1+1/2.4)**2/G(1+2/2.4); m_lens = area*1.85*1.18e-3; m = m_lens+1.5
F = m*1e-3*9.81; Ff = 0.3*(F+0.10); Ftot = F+Ff+m*1e-3*3.0; P = 0.5e-3; eta = 0.25
T_screw = Ftot*P/(2*math.pi*eta); T_mot20, T_mot1 = T_screw/20/0.6, T_screw
# the anti-backlash spring on the upper rod: 0.2 N/mm, 13 mm long, 11.7 mm of room at far (hardware/cad/params.py). It pushes against the motor on the way to near
KS, L0, LF, TN = 200.0, 13.0, 11.7, 3.3; spring = lambda t: KS*(L0-LF+t)*1e-3; TM = 100e-6
def torque(pitch, gear, sp): f = Ftot+(spring(TN) if sp else 0); return f*pitch/(2*math.pi*eta)/(gear*0.6 if gear > 1 else 1)
opts = [("20:1, 0.5 mm pitch", .5e-3, 20, True), ("20:1, 1 mm pitch", 1e-3, 20, True), ("no gearbox, 0.5 mm pitch", .5e-3, 1, True), ("no gearbox, 0.5 mm pitch", .5e-3, 1, False), ("no gearbox, 1 mm pitch", 1e-3, 1, False)]
def row(n, q, g, sp):
    t = torque(q, g, sp); v = 1000/20/g*q*1e3; ok = TM/t
    return f"| {n} | {'yes' if sp else 'no'} | {t*1e6:.0f} uN m | {'**%.1f, stalls**' % ok if ok < 1 else '%.1f' % ok} | {v:.3g} mm/s | {3.0/v:.2g} s |"
force_table = "\n".join(row(*o) for o in opts)
Pm = I*I*R; Cth = 1.5e-3*460+0.2e-3*385; dT10 = Pm*10/Cth; Pavg = Pm*10*1.0/60; Rth = 100
json.dump(dict(vref=vref, I=I, lo=lo, hi=hi, v25=v25, v80=v80, area=area, m_lens=m_lens, F=Ftot, T_screw=T_screw, Pm=Pm), open(HERE/"out/motor.json", "w"), indent=1)
fig, ax = plt.subplots(figsize=(10, 3.9)); fig.subplots_adjust(left=0.075, right=0.80, top=0.88, bottom=0.2); vb = [2.8+i*0.02 for i in range(71)]
for T, ls in ((25, "-"), (80, (0, (6, 3)))):
    ax.plot(vb, [min(max(0, imax(v-0.45, T)), I)*1e3 for v in vb], color=TEXT, ls=ls)
label(ax, 4.22, I*1e3, "set current"); label(ax, 2.86, 153.5, "coil 25 C"); label(ax, 3.09, 128, "coil 80 C")
ax.set_title("Running at 1000 steps/s. Standing still, the set current is reached at every voltage above 3.1 V")
ax.axvline(3.3, color=LINE, lw=1); ax.text(3.31, 104, "battery cut-off in firmware", color=MUTED, ha="left", va="center", fontsize=10.5); ax.set_xlim(2.8, 4.2); ax.set_ylim(100, 158); ax.set_xlabel("battery voltage, V"); ax.set_ylabel("coil current, mA"); mono(ax); ax.grid(axis="x", visible=False)
save(fig, "motor_current.png", "CALCULATED. BACK-EMF OF 0.45 V AT 1000 STEPS/S IS AN ESTIMATE")
hz80 = imax(3.3-0.45, 80)*1e3
(DOC/"05_motor.md").write_text(f"""# Motor drive

**Status: calculated. The motor has no public datasheet, so its torque, inductance and gearing are estimates and marked as such.** Script: `sim/analysis/motor.py`.

## Result
{I*1e3:.0f} mA peak works down to a 3.3 V battery. The geared slider has enough force and little speed (page 04). A slider without a gearbox is fast, but only works **without the anti-backlash spring**.

## Current setting
| Item | Value |
|---|---|
| Sense resistor | {RS:.1f} ohm, one per bridge |
| VREF divider from 3.1 V | {R1/1e3:.0f} k over {R2/1e3:.0f} k, 10 nF to ground: {vref*1e3:.1f} mV. The driver wants 100 to 500 mV |
| Peak coil current | VREF / R_sense = **{I*1e3:.0f} mA** |
| Spread, all errors adding up | {lo*1e3:.0f} to {hi*1e3:.0f} mA. Likely (rms): +-{rss*100:.0f} % |
| Largest error | the driver's own comparator, +-15 mV of {vref*1e3:.0f} |

A single divider can feed both drivers. The current must stay under the 0.3 A of one J1 contact: it does.

## Voltage headroom
| | Coil 25 C | Coil 80 C |
|---|---|---|
| Coil resistance | {R:.1f} ohm | {Rhot(80):.1f} ohm |
| Voltage needed at {I*1e3:.0f} mA, standing | {v25:.2f} V | {v80:.2f} V |
| Left at a 3.3 V battery (3.1 V at the driver under load) | {3.3-RINT*bat_load-v25:.2f} V | {3.3-RINT*bat_load-v80:.2f} V |

![Coil current against battery voltage](img/motor_current.png)

At speed the motor also makes its own voltage, estimated at 0.45 V at 1000 steps/s. With a hot coil and an empty battery the current then falls to about {hz80:.0f} mA. That costs some torque but does not stop the motor. **Firmware: below 3.5 V, cut the top step rate by a third.**

## Force
| Item | Value |
|---|---|
| Moving plate, PMMA, {area:.0f} mm2 x 1.85 mm | {m_lens:.1f} g |
| With carriage and magnet | about {m:.1f} g |
| Force on the screw: weight (head tilted on its side) + rail friction | {Ftot*1e3:.0f} mN |
| Anti-backlash spring, 0.2 N/mm | {spring(0)*1e3:.0f} mN at far, **{spring(TN)*1e3:.0f} mN at near**. It works against the motor on the way to near |
| What a 5 to 6 mm PM motor gives | of the order of 100 uN m (NMB plots its 6 mm motors on a 10^-4 N m scale) |

The spring was missing in the first version of this page. An independent review found it (`docs/reviews/mechanical_review.md`, H2), and it changes the advice.

| Slider | Spring | Torque needed at near | Margin | Speed at 1000 steps/s | Far to near, 3 mm |
|---|---|---|---|---|---|
{force_table}

Screw efficiency 25 %, gearbox 60 %, motor 100 uN m: all three are assumptions.

- **With a gearbox: keep the spring.** Look for the 1 mm pitch and raise `mot.pps` until it stalls, then use 60 % of that. The firmware allows 2000 steps/s.
- **Without a gearbox: leave the spring out**, use a 0.5 mm pitch, and let the firmware cross the backlash by counting it (`mot.backl`, measure it).
- A 0.5 mm screw does not turn by itself under the weight of the plate, so the plate stays put with the coils off. A 1 mm screw without a gearbox may creep.

## Heat
- Both coils of one motor: {Pm:.2f} W while moving, whatever the microstep.
- Ten seconds without a pause (a long homing run) warms the motor by about {dT10:.0f} K.
- Normal use, ten one-second moves a minute: {Pavg*1e3:.0f} mW on average, about {Pavg*Rth:.0f} K.
- Left on by mistake at standstill: about {Pm*Rth:.0f} K above the room, next to the brow. **Firmware must drop STBY after every move.** Then the drivers take under 0.1 uA each.

## Check on the bench
1. Measure VREF: {vref*1e3:.0f} mV +-5.
2. Coil resistance between A1-A2 and B1-B2: 13 to 15 ohm. Anything else is another motor.
3. Current clamp or the voltage over the sense resistor while stepping: {vref*1e3:.0f} mV peaks.
4. Steps per millimetre (page 04), then raise the step rate until it stalls and set 60 % of that.

Sources: [STSPIN220 datasheet](https://www.pololu.com/file/0J1624/STSPIN220.pdf) (VREF range, on-resistance at 3 V, comparator offset, standby current), [slider listing](https://www.ebay.de/itm/404215663581) (14 ohm), [NMB SM6 motor sheet](https://nmbtc.com/wp-content/uploads/parts/documents/SM_6%20data%20sheet.pdf).
"""); print("page 05", vref, I, lo, hi, v25, v80, m_lens, Ftot, T_screw*1e6, T_mot20*1e6, dT10, hz80, area)
