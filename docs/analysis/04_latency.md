# Latency: from eye movement to lens in place

**Status: calculated from datasheet values and from the constants in `nf_focus.h` and `nf_motion.h`. Not measured.** Script: `sim/analysis/latency.py`.

## Result
The electronics and software need about **71 ms** (worst case 215 ms). Then the slider moves, and **the slider decides everything**. With the gearing the firmware assumes today (20:1, 0.5 mm screw) it travels at 1.25 mm/s, and a 2 D refocus takes **2.1 s**. A young human eye needs about 1 s. So this slider would feel slow.

**The gearing is an assumption.** The sellers list 14 ohm coils, a 12.1 mm motor and about 8.5 mm of travel, one states a 1:20 gearbox and another a 1 mm screw pitch, never both. Measuring the first slider is the first job on the bench.

![Total time against refocus size for four gearings](img/latency.png)

## Before the lens moves
| Step | Typical ms | Worst ms | Basis |
|---|---|---|---|
| Wait for the next frame of that eye | 17 | 33 | each eye 30 times a second: half a period, or a whole one |
| Read the frame out | 17 | 17 | 320 x 240 at 60 fps |
| Track pupil and glints, fuse | 6 | 15 | budget. Not yet timed on the chip |
| Confirm that the gaze has settled | 32 | 150 | nf_focus.h: 32 ms when both sensors agree, 150 ms when only one has an answer |
| **Total** | **71** | **215** | |

The depth sensor adds nothing here. Its grid already covers the whole view 15 times a second, so a new gaze only picks another cell of a map that is there. Only when the head turns does the map have to catch up (67 ms).

## The move
Time in seconds, 1000 full steps/s with a ramp of 12000 steps/s2. Includes 0.06 mm of backlash, which is only there when the direction changes.

| Slider | mm/s | 0.5 D | 1 D | 2 D | 2.5 D | 2 D, total |
|---|---|---|---|---|---|---|
| 5 mm planetary slider, 20:1, 0.5 mm screw (firmware default, a guess) | 1.25 | 0.59 | 1.07 | 2.03 | 2.51 | 2.10 |
| Same with a 10:1 gearbox | 2.50 | 0.32 | 0.56 | 1.04 | 1.28 | 1.12 |
| Same with a 5:1 gearbox | 5.00 | 0.19 | 0.31 | 0.55 | 0.67 | 0.62 |
| No gearbox, 0.5 mm screw | 25.00 | 0.07 | 0.11 | 0.16 | 0.18 | 0.23 |

## Compared with an eye
| | Time for about 2 D |
|---|---|
| Human accommodation | 300 to 400 ms reaction, then 560 to 640 ms: **about 1 s** |
| Stanford Autofocals, tethered, liquid lenses | 150 ms in total, 100 ms of it the lens |
| Near Far with a 20:1 slider | 2.1 s |
| Near Far with a 5:1 slider | 0.6 s |
| Near Far without a gearbox | 0.2 s |

## What to do
1. **Measure the slider first.** Send 4000 full steps, measure the travel with calipers. Rule: **5 mm/s or more** (a full 2.5 D sweep in 0.6 s) is good. Under 2.5 mm/s, change the slider.
2. **Buy the geared slider with a 1 mm screw pitch as well.** Same force class, twice the speed. A slider without a gearbox is 20 times faster, but page 05 shows it only works without the anti-backlash spring.
3. If the geared slider stays: raise the step rate as far as it runs without stalling. Small PM motors of this class are specified up to 2000 to 3000 steps/s.
4. A stronger Alvarez plate shortens the travel in proportion, at the price of a thicker plate and more distortion.
5. The wearer gets the benefit before the end: the picture is usable once the lens is within about 0.3 D.

Sources: [Gray and Winn, Accommodation dynamics](https://researchonline.gcu.ac.uk/ws/files/27585008/BookChapter.pdf), citing Campbell and Westheimer 1960; [Padmanaban, Konrad, Wetzstein, Autofocals, 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6598771); [slider listing](https://www.ebay.de/itm/404215663581); [NMB SM6 motor sheet](https://nmbtc.com/wp-content/uploads/parts/documents/SM_6%20data%20sheet.pdf) for the step rates of the class.
