#!/usr/bin/env python3
"""Page 02: eye exposure, calculated from datasheet values against IEC 62471 and ICNIRP 2013. Not a certification."""
import json, math
from nfplot import *
IR = json.load(open(HERE/"out/ir_driver.json"))
I_TYP = [d for d in IR["duty"] if d["duty"] == 0.5][0]["i_on_mA"]; I_MAX = IR["i_max"]
sr = {(x["rcom"], x["case"]): x for x in IR["short_r"]}
# VSMY1850X01: radiant intensity at 100 mA 5 / 10 / 15 mW/sr, +-60 deg half angle, 0.5 mm virtual source, -0.35 %/K
IE_TYP, IE_MAX, SRC = 10e-3, 15e-3, 0.5e-3
COLD, LIN = 1+0.0035*35, 1.10           # -10 C, and 10 % for not being exactly proportional below 100 mA
R850 = 10**((700-850)/500)
LIM_E = 100.0                           # W/m2, 780..3000 nm, more than 1000 s
lim_L = lambda d: 6000/min(0.1, max(SRC/d, 0.011))      # W/m2/sr, weak visual stimulus, more than 10 s
# real geometry (SPEC sections 2 and 3): lamp A (11.1, 1.5), lamp B (13.5, -8.5) at z 12.5, eye axis at x 31.5, cornea at z 0
def lamp(x, y, z=12.5, ex=31.5):
    d = math.sqrt((ex-x)**2+y*y+z*z); return d, math.acos(z/d)
A, B = lamp(11.1, 1.5), lamp(13.5, -8.5)
pat = lambda th: math.cos(th)**(math.log(0.5)/math.log(math.cos(math.radians(60))))    # half intensity at 60 deg
def E_real(i, ie): return sum(ie*i/100*pat(th)/(d*1e-3)**2 for d, th in (A, B))
def E_axis(i, ie, d=15e-3): return ie*i/100/d**2
L = lambda i, ie: ie*i/100*R850/(math.pi*SRC**2/4)
f = COLD*LIN; rows = []
def case(name, E, Lr, d, note): rows.append(dict(name=name, E=E, mw=E/10, margin=LIM_E/E, L=Lr, Llim=lim_L(d), note=note))
case("Normal: 50 % duty, typical LED, real distance", 0.5*E_real(I_TYP, IE_TYP), 0.5*L(I_TYP, IE_TYP), 24e-3, "both LEDs, 24 mm, 59 deg off axis")
case("PWM stuck at 100 %, typical LED, real distance", E_real(I_TYP, IE_TYP), L(I_TYP, IE_TYP), 24e-3, "one firmware fault")
case("Worst healthy: 100 %, brightest LED, 15 mm on axis", 2*E_axis(I_MAX, IE_MAX)*f, L(I_MAX, IE_MAX)*f, 15e-3, "both LEDs, coldest day, brightest bin")
i15, i0, o15 = sr[(15.0, "max")]["i_short_mA"], sr[(0.0, "max")]["i_short_mA"], sr[(15.0, "max")]["i_other_mA"]
case("One LED resistor shorted, real distance", E_axis(i15, IE_MAX, A[0]*1e-3)*pat(A[1])*f, L(i15, IE_MAX)*f, 24e-3, "R_COM fitted, 100 % duty, brightest LED")
case("One LED resistor shorted, 15 mm on axis", (E_axis(i15, IE_MAX)+E_axis(o15, IE_MAX))*f, L(i15, IE_MAX)*f, 15e-3, "same, at the bound for distance")
case("The same without R_COM", 85e-3*1.5*i0/1000/(15e-3)**2, 85e-3*1.5*i0/1000*R850/(math.pi*SRC**2/4), 15e-3, "why R_COM is there. The LED would burn out in seconds")
json.dump(dict(rows=rows, lampA=A, lampB=B), open(HERE/"out/eye_safety.json", "w"), indent=1)
fig, ax = plt.subplots(figsize=(10, 3.9)); fig.subplots_adjust(left=0.40, right=0.965, top=0.88, bottom=0.2); ax.set_xscale("log"); ax.set_xlim(0.3, 1000); ax.set_ylim(len(rows)-0.4, -0.75)
for k, r in enumerate(rows):
    bad = r["E"] > LIM_E; ax.plot([0.3, r["E"]], [k, k], color=MUTED, lw=1); ax.plot(r["E"], k, "o", ms=8, color=TEXT, mfc=TEXT if not bad else BG, mew=1.6)
    side = r["E"] > 50 and r["E"] < LIM_E
    label(ax, r["E"]/1.28 if side else r["E"]*1.28, k, f"{r['E']:.1f}" if r["E"] < 100 else f"{r['E']:.0f}", family="NFMono", ha="right" if side else "left", bbox=dict(facecolor=BG, edgecolor="none", pad=1.5)); ax.text(0.27, k, r["name"], ha="right", va="center", fontsize=10.5, color=TEXT)
ax.axvline(LIM_E, color=ALERT, lw=1); ax.text(LIM_E, -0.95, "limit 100 W/m2", color=ALERT, ha="center", va="bottom", fontsize=10.5)
ax.set_yticks([]); ax.grid(axis="y", visible=False); ax.spines["left"].set_visible(False); ax.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"]); ax.minorticks_off(); ax.set_xlabel("irradiance at the cornea, W/m2 (log scale). 10 W/m2 = 1 mW/cm2"); mono(ax)
save(fig, "eye_exposure.png", "CALCULATED FROM DATASHEET VALUES. NOT MEASURED")
t = "\n".join(f"| {r['name']} | {r['E']:.1f} | {r['mw']:.2f} | {r['margin']:.1f} x | {r['L']/1000:.1f} | {r['Llim']/1000:.0f} |" for r in rows)
S = 5.0*0.9   # BPW34: 50 uA at 1 mW/cm2 (950 nm) = 5 uA per W/m2; about 0.9 of that at 850 nm
r0, r1, r2 = rows[0], rows[1], rows[2]
(DOC/"02_eye_safety.md").write_text(f"""# Eye safety of the infrared LEDs

**Status: a calculation from datasheet numbers. It is not a certification and not a measurement.** Nobody should wear the glasses before the measurement at the end of this page is done and logged. Script: `sim/analysis/eye_safety.py`.

## Result
In normal use each eye gets about **{r0['mw']:.2f} mW/cm2**. With every healthy part at its worst it is **{r2['mw']:.1f} mW/cm2**. The limit for all-day exposure is 10 mW/cm2.

![Corneal irradiance for six cases against the limit](img/eye_exposure.png)

| Case | Cornea, W/m2 | mW/cm2 | Below the limit by | Retina, kW/m2/sr | Retina limit |
|---|---|---|---|---|---|
{t}

A margin under 1 means over the limit. That last row is the reason for the 15 ohm resistor R_COM (page 01).

## Limits used
| Hazard | Limit | Source |
|---|---|---|
| Cornea and lens, 780 to 3000 nm, longer than 1000 s | 100 W/m2 (10 mW/cm2) | IEC 62471; ICNIRP 2013, equation 21 |
| Retina, infrared without a bright visible light ("weak visual stimulus"), longer than 10 s | 6000 / alpha W/m2/sr, weighted with R | IEC 62471 |
| Weighting at 850 nm | R = 10^((700-850)/500) = {R850:.2f} | both |
| alpha | source size / distance, never under 0.011 rad for long looks | IEC 62471 |

ICNIRP 2013 lets infrared under 1000 nm count at 0.3 for the cornea. That would make every margin above about three times larger. It is not used here.

## How it was worked out
- LED: VSMY1850X01, 5 / 10 / 15 mW/sr (min, typical, max) at 100 mA, half intensity at 60 degrees, source 0.5 mm wide.
- Current: {I_TYP:.1f} mA typical, {I_MAX:.1f} mA worst case, from page 01. Intensity is taken as proportional to current, plus 10 %.
- Cold day: -10 C adds {100*(COLD-1):.0f} %.
- Real distance: LED A is {A[0]:.0f} mm from the cornea, {math.degrees(A[1]):.0f} degrees off its axis. LED B: {B[0]:.0f} mm, {math.degrees(B[1]):.0f} degrees.
- Worst distance: 15 mm, both LEDs aimed straight at the eye. The frame does not allow that; it is a bound.
- The firmware runs the LEDs at 25 % duty by default and never above 60 % (`ir.duty`), and only in short bursts while a camera exposes. None of that is counted here: 50 % and 100 % continuous are used.

## The depth sensor
The VL53L5CX sends out 940 nm laser pulses. ST rates it a **Class 1** laser product, safe in normal use, and it points away from the wearer. Two rules from its datasheet: do not raise its output, and put no lens in front of it. A flat window is fine. Class 1 also covers the people being looked at.

## Measure before anyone wears it
You need a BPW34 photodiode (7.5 mm2), a multimeter that reads microamps, and a printed jig that holds the diode where the cornea will be.

1. Dark room, or a black cloth over the jig. Note the current with the LEDs off.
2. Diode straight across the meter on its microamp range. About **{S:.1f} uA per W/m2** (50 uA at 1 mW/cm2 and 950 nm from the datasheet, times about 0.9 for 850 nm).
3. LEDs at 50 % duty: expect about **{r0['E']*S:.0f} uA**. At 100 %: about **{r1['E']*S:.0f} uA**.
4. Tilt and shift the diode a few millimetres and keep the highest reading.
5. Pull IR_PWM high by hand. The reading must fall to the dark value.
6. Repeat for the other eye, and after 30 minutes warm.

**Stop rule: over {20*S:.0f} uA (2 mW/cm2) anywhere, do not wear it.** The photodiode method is good to about +-25 %. Before a second person wears them, repeat it with a calibrated power meter set to 850 nm.

Keep the total short while you test: 15 minutes at a time. If your eyes feel warm or dry, stop.

Sources: [ICNIRP 2013](http://www.icnirp.org/cms/upload/publications/ICNIRPVisible_Infrared2013.pdf), [Renesas AN1737](https://www.renesas.com/en/document/apn/an1737-eye-safety-proximity-sensing-using-infrared-light-emitting-diodes?language=en) and [Osram: Eye safety of IREDs](https://www.mikrocontroller.net/attachment/430118/Eye_Safety_of_IREDs_used_in_Lamp_Applications.pdf) for the IEC 62471 formulas, [VSMY1850 datasheet](https://wwwlegacy.vishay.com/docs/83397/vsmy1850.pdf), [VL53L5CX datasheet](https://cdn.sparkfun.com/assets/6/e/3/0/6/vl53l5cx-datasheet.pdf), [BPW34 datasheet](https://led.det.polito.it/datasheet/bpw34.pdf). The IEC standard itself was not read; its limits come from the two application notes.
"""); print("page 02"); [print(r["name"], round(r["E"], 2), round(r["margin"], 1), round(r["L"]), round(r["Llim"])) for r in rows]
