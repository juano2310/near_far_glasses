# Two states: far and near

Requirement: the prescription works when looking far and is gone when looking near.

## How to build it
The distance prescription, astigmatism included, is an ordinary lens and always there. The switched part adds **+1.00 D** for near. The wearer sees the same thing as with "distance on, distance off", with two gains: a dead battery leaves far vision, and near vision keeps the astigmatism correction.

| State | Electronics | Wearer sees |
|---|---|---|
| Far, and whenever power fails | off | full distance prescription |
| Near | on | prescription plus 1.00 |

## What this changes
- **+1.00 D is what liquid crystal eyeglass lenses reach today.** The earlier verdict "not strong enough" was for +2.5 D.
- **Rev A has no place for a distance prescription.** Its front window is flat and its lens only adds power. A nearsighted wearer would have blurred far vision. The front window becomes the prescription lens.
- **Rev A is made for a pupil distance of 60 to 66 mm.** Rev B is drawn for 59 mm. New front, new flex outline.

## Sliding plates for +1.00 only (ray traced, `hardware/cad/sketches/thin_pair.py`)
| | Rev A, 2.5 D | New pair, 1.0 D over 3 mm |
|---|---|---|
| Two plates and gap | 4.40 mm | 2.60 mm |
| One plate | 2.3 g | 1.4 g |
| Worst astigmatism at near, 12 / 24 degrees off centre | 0.41 / 4.63 D | 0.10 / 0.71 D |

Much better optics, but the frame stays about as deep: the 6 mm motor sets the depth, and the prescription lens needs up to about 1 mm more at its edge than in the middle.

## Deciding far or near (simulated, `sim/two_state.cpp`)
Twelve wearers, 4 minutes each, the real tracking code. Near above 1.45 D (69 cm), far below 1.10 D (91 cm), nothing in between.

| Lens switches in | Wrong switches | Right state after the first second of a look | Sharp again, median |
|---|---|---|---|
| 40 ms | 0 | 100 % | 0.26 s |
| 0.6 s | 0 | 99.8 % | 0.82 s |
| 1.0 s | 0 | 95.5 % | 1.22 s |

With one eye not tracked, or never calibrated, 0.2 to 0.3 wrong switches a minute. The simulated room has things at 0.40, 0.65, 1.5, 4 and 60 m, so nothing sits between the two thresholds: this is the easy case.

## Laptop: a neutral zone
A laptop sits between near and far. So the lens keeps the state it had there: near closer than 60 cm (1.67 D), far beyond 80 cm (1.25 D), no change in between. A click on the button flips it by hand. **This is the rule in the firmware now.** Simulated with the Rev B camera places and the firmware's own switch code: right 99.9 % of the time with a 50 ms cell, 99.2 % with a 600 ms cell, no wrong switches, 7.5 switches a minute. Never calibrated: right 93 % of the time.

Test with +1.00 and +1.50 readers over the distance glasses before choosing a lens.

## Battery, 2 x 200 mAh (calculated from `docs/analysis/03_power.md`)
| Version | Current | Runtime |
|---|---|---|
| Rev A | 218 mA | 1 h 40 min |
| Liquid crystal instead of motors, nothing else changed | 186 mA | 1 h 55 min |
| Depth sensor on 10 % of the time | 101 mA | 3 h 35 min |
| Also 20 looks a second instead of 60, chip asleep in between | 45 mA | 8 h |

The last two rows are firmware that does not exist yet, and their effect on the far or near decision has not been simulated.

## Cost of one prototype
USD 788 to 1,992 for one assembled set, without the switching lens, which has no public price. Details and links: `BOM_rev_b.md`. Boards and assembly are estimates, no quote.

Sliding plates instead of liquid crystal would add four machined plates: USD 800 to 5,000 for a single prototype (estimate).

## Decision, December 27, 2026: first prototype
Plain distance prescription plus one switched +1.00 D per eye. No fixed boost in the lower part: it only changes the front lens, so it can be added later without touching the rest.

Order of proof (no flip-up test rig, straight to the glasses):
1. Readers over the distance glasses (+1.00 and +1.50): is the near state good enough?
2. The thin frame, printed and worn as plain glasses with the prescription lenses: look and fit. `rev_b.md`
3. Eye cameras and boards in that frame: how often does it choose far or near correctly, before any lens switches?
4. The liquid crystal cell goes into the slot once a supplier delivers.

Ask every liquid crystal supplier whether one layer focuses unpolarized light. A single layer of ordinary liquid crystal focuses only half of it and leaves a ghost, so it needs two crossed layers or a polarizer.
