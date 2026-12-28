#!/usr/bin/env python3
"""Page 04: from eye movement to lens in place. Reads its firmware numbers from the nf_core headers."""
import json, math, re
from nfplot import *
INC = HERE.parents[1]/"firmware/components/nf_core/include"
def num(h, n): return float(re.search(rf"\b{n}\s*=\s*(-?[\d.]+)", (INC/h).read_text()).group(1))
FS, GEAR, PITCH = num("nf_motion.h", "full_steps"), num("nf_motion.h", "gear"), num("nf_motion.h", "pitch_mm")
PMAX, PSTART, PACC, BL = num("nf_motion.h", "pps_max"), num("nf_motion.h", "pps_start"), num("nf_motion.h", "pps_s"), num("nf_motion.h", "backlash_mm")
SNAP, DWELL = num("nf_focus.h", "snap_ms"), num("nf_focus.h", "dwell_ms")
MM_PER_D = 3.0/2.5
def t_move(mm, gear=GEAR, pitch=PITCH, vmax=PMAX, v0=PSTART, a=PACC):
    s = mm/pitch*FS*gear                                   # full steps
    ta = (vmax-v0)/a; sa = (v0+vmax)/2*ta
    if s >= 2*sa: return 2*ta+(s-2*sa)/vmax
    vp = math.sqrt(v0*v0+a*s); return 2*(vp-v0)/a
stages = [("Wait for the next frame of that eye", 16.7, 33.3, "each eye 30 times a second: half a period, or a whole one"),
          ("Read the frame out", 16.7, 16.7, "320 x 240 at 60 fps"),
          ("Track pupil and glints, fuse", 6, 15, "budget. Not yet timed on the chip"),
          ("Confirm that the gaze has settled", SNAP, DWELL, f"nf_focus.h: {SNAP:.0f} ms when both sensors agree, {DWELL:.0f} ms when only one has an answer")]
pre_t, pre_m = sum(s[1] for s in stages), sum(s[2] for s in stages)
D = [0.5, 1.0, 2.0, 2.5]
kin = [("5 mm planetary slider, 20:1, 0.5 mm screw (firmware default, a guess)", GEAR, PITCH), ("Same with a 10:1 gearbox", 10, 0.5), ("Same with a 5:1 gearbox", 5, 0.5), ("No gearbox, 0.5 mm screw", 1, 0.5)]
tab = [(n, FS*g/p/8*8, PMAX/(FS*g)*p, [t_move(d*MM_PER_D+BL, g, p) for d in D]) for n, g, p in kin]
need = 3.0/0.6
json.dump(dict(pre_typ=pre_t, pre_max=pre_m, speed=tab[0][2], moves={n: dict(zip(D, t)) for n, _, _, t in tab}), open(HERE/"out/latency.json", "w"), indent=1)
# figure: total time against size of the refocus
fig, ax = plt.subplots(figsize=(10, 4.4)); fig.subplots_adjust(left=0.075, right=0.80, top=0.93, bottom=0.18)
xs = [0.1+i*0.02 for i in range(121)]; sty = ["-", (0, (7, 3)), (0, (3, 2)), (0, (1, 1.6))]; nm = ["20:1 gearbox", "10:1 gearbox", "5:1 gearbox", "no gearbox"]
for (n, g, p), ls, sn in zip(kin, sty, nm):
    y = [pre_t/1e3+t_move(x*MM_PER_D+BL, g, p) for x in xs]; ax.plot(xs, y, color=TEXT, ls=ls); label(ax, 2.55, y[-1], sn)
ax.plot([0.1, 2.5], [1.0, 1.0], color=MUTED, lw=1); label(ax, 2.55, 1.0, "young eye, 2 D step", color=MUTED)
ax.plot([0.1, 2.5], [0.15, 0.15], color=MUTED, lw=1); label(ax, 2.55, 0.10, "Stanford rig, liquid lens", color=MUTED)
ax.set_xlim(0.1, 2.5); ax.set_ylim(0, 2.8); ax.set_xlabel("size of the refocus, dioptres"); ax.set_ylabel("seconds, eye movement to lens in place"); ax.set_xticks([0.5, 1, 1.5, 2, 2.5]); mono(ax); ax.grid(axis="x", visible=False)
save(fig, "latency.png", "CALCULATED. SLIDER GEARING IS NOT YET KNOWN: THE SELLERS DO NOT PUBLISH IT")
st = "\n".join(f"| {n} | {a:.0f} | {b:.0f} | {w} |" for n, a, b, w in stages)
kt = "\n".join(f"| {n} | {v:.2f} | "+" | ".join(f"{x:.2f}" for x in t)+f" | {pre_t/1e3+t[2]:.2f} |" for n, _, v, t in tab)
(DOC/"04_latency.md").write_text(f"""# Latency: from eye movement to lens in place

**Status: calculated from datasheet values and from the constants in `nf_focus.h` and `nf_motion.h`. Not measured.** Script: `sim/analysis/latency.py`.

## Result
The electronics and software need about **{pre_t:.0f} ms** (worst case {pre_m:.0f} ms). Then the slider moves, and **the slider decides everything**. With the gearing the firmware assumes today (20:1, 0.5 mm screw) it travels at {tab[0][2]:.2f} mm/s, and a 2 D refocus takes **{pre_t/1e3+tab[0][3][2]:.1f} s**. A young human eye needs about 1 s. So this slider would feel slow.

**The gearing is an assumption.** The sellers list 14 ohm coils, a 12.1 mm motor and about 8.5 mm of travel, one states a 1:20 gearbox and another a 1 mm screw pitch, never both. Measuring the first slider is the first job on the bench.

![Total time against refocus size for four gearings](img/latency.png)

## Before the lens moves
| Step | Typical ms | Worst ms | Basis |
|---|---|---|---|
{st}
| **Total** | **{pre_t:.0f}** | **{pre_m:.0f}** | |

The depth sensor adds nothing here. Its grid already covers the whole view 15 times a second, so a new gaze only picks another cell of a map that is there. Only when the head turns does the map have to catch up (67 ms).

## The move
Time in seconds, {PMAX:.0f} full steps/s with a ramp of {PACC:.0f} steps/s2. Includes {BL:.2f} mm of backlash, which is only there when the direction changes.

| Slider | mm/s | 0.5 D | 1 D | 2 D | 2.5 D | 2 D, total |
|---|---|---|---|---|---|---|
{kt}

## Compared with an eye
| | Time for about 2 D |
|---|---|
| Human accommodation | 300 to 400 ms reaction, then 560 to 640 ms: **about 1 s** |
| Stanford Autofocals, tethered, liquid lenses | 150 ms in total, 100 ms of it the lens |
| Near Far with a 20:1 slider | {pre_t/1e3+tab[0][3][2]:.1f} s |
| Near Far with a 5:1 slider | {pre_t/1e3+tab[2][3][2]:.1f} s |
| Near Far without a gearbox | {pre_t/1e3+tab[3][3][2]:.1f} s |

## What to do
1. **Measure the slider first.** Send 4000 full steps, measure the travel with calipers. Rule: **{need:.0f} mm/s or more** (a full 2.5 D sweep in 0.6 s) is good. Under 2.5 mm/s, change the slider.
2. **Buy the geared slider with a 1 mm screw pitch as well.** Same force class, twice the speed. A slider without a gearbox is 20 times faster, but page 05 shows it only works without the anti-backlash spring.
3. If the geared slider stays: raise the step rate as far as it runs without stalling. Small PM motors of this class are specified up to 2000 to 3000 steps/s.
4. A stronger Alvarez plate shortens the travel in proportion, at the price of a thicker plate and more distortion.
5. The wearer gets the benefit before the end: the picture is usable once the lens is within about 0.3 D.

Sources: [Gray and Winn, Accommodation dynamics](https://researchonline.gcu.ac.uk/ws/files/27585008/BookChapter.pdf), citing Campbell and Westheimer 1960; [Padmanaban, Konrad, Wetzstein, Autofocals, 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6598771); [slider listing](https://www.ebay.de/itm/404215663581); [NMB SM6 motor sheet](https://nmbtc.com/wp-content/uploads/parts/documents/SM_6%20data%20sheet.pdf) for the step rates of the class.
"""); print("page 04", pre_t, pre_m); [print(n, round(v, 2), [round(x, 2) for x in t]) for n, _, v, t in tab]
