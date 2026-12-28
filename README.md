# Near Far

Glasses that focus where you look.

**https://juano2310.github.io/near_far_glasses/** shows how it works: two eyes that follow your pointer, the firmware's own eye tracker running in the browser, and the glasses coming apart down to the flex board.

![Near Far](site/img/og.jpg)

Two small infrared cameras watch the eyes and a depth sensor on the bridge measures what is in front. When you look at something near, a liquid crystal lens switches on and adds +1.00. When you look up, it switches off. The distance prescription is an ordinary lens in front of it, so no power means far. By [Risso Design](https://rissodesign.com). The name is a placeholder.

**Status: designed, simulated and checked by rule tools. Nothing here has been built or worn.** Every number is simulated or calculated. A research prototype, not a medical device. Do not drive, cycle or climb stairs with it.

## Start here

| | |
|---|---|
| [`docs/rev_b.md`](docs/rev_b.md) | The current design: frame, flex board, firmware, how to print and put it together, what is open |
| [`docs/BOM_rev_b.md`](docs/BOM_rev_b.md) | What to buy, with prices and links |
| [`docs/two_state.md`](docs/two_state.md) | Why one switched lens, and how it decides between near and far |
| [`docs/bringup.md`](docs/bringup.md) | First power-up, in the order that finds the big risks first |

## Numbers

| | |
|---|---|
| Front | 140.0 x 44.8 x 6.5 mm |
| Weight | about 55 g complete |
| Near lens | on closer than 60 cm, off beyond 80 cm, no change in between |
| Right state | 99.9 % of the time indoors, calibrated. 93 % if never calibrated |
| Sharp again | 0.28 s (median) with a lens that switches in 0.05 s, 0.82 s with one that needs 0.6 s |
| Flex board | 206 x 27 mm, 0.09 mm, 2 layers. About 800 to 2,400 folds at the hinge |
| Main board | 29.0 x 10.4 mm, 6 layers, ESP32-S3-PICO-1 |
| Cost of one pair | USD 788 to 1,992 without the switching lens, which has no public price |

## Order of work

1. Print the frame and wear it with plain prescription lenses: look and fit.
2. Buy **one** camera and one 505550-2420 socket. Distributors describe two versions of this camera, with a plug and with a flat cable. The flex fits only the plug.
3. Order the boards. Bring the main board up alone on the bench first, then prove two cameras on one port. That is the boldest idea in the firmware.
4. Measure the infrared before anyone looks into it: [`docs/analysis/02_eye_safety.md`](docs/analysis/02_eye_safety.md).
5. The liquid crystal lens goes in last, once a supplier delivers one.

## Where things are

| Folder | What |
|---|---|
| `hardware/cad/revb` | The frame: scripts, print plates (`out/3mf`), single parts, lens sheet for the optician |
| `hardware/front_revb` | The flex board: KiCad project, order package in `fab/` |
| `hardware/core`, `hardware/dock` | Main board and charging dock, shared with the first design. Order packages in `fab/` |
| `firmware/` | ESP-IDF project. Ready images in `release/revb`, with a flash script for PowerShell |
| `sim/` | Ray-traced eyes and the benchmarks behind the numbers |
| `tools/studio/index.html` | Near Far Studio: live view, calibration, tuning. Chrome or Edge. Add `#demo` to try it without hardware |
| `site/`, `tools/build_site.py` | The web site, see below |
| `docs/` | Protocol, analysis, reviews, research on switchable lenses |

## Rebuild

| | |
|---|---|
| Firmware | `. $IDF_PATH/export.sh`, then `firmware/tools/release_revb.sh` (ESP-IDF 5.4.1, QEMU) |
| Simulator | `make -C sim test`, `make -C sim revb` (about 8 min) |
| Frame | in `hardware/cad`: `python3 -m revb.build mesh export`, then `python3 -m revb.check` (CadQuery) |
| Flex board | `hardware/front_revb/gen/make_fab.sh` (KiCad 7) |
| Studio tests | `python3 tools/studio/test/run_tests.py` |

The frame is drawn for a pupil distance of 59 mm. Another face means changing the numbers in `hardware/cad/revb/pb.py` and rebuilding frame and flex.

## Web site

Every push to `main` that touches the site or its files publishes it through GitHub Actions (`.github/workflows/pages.yml`). One-time setup: Settings > Pages > Source: GitHub Actions. To build it here: `python3 tools/build_site.py`, the result is `_site/`. How the page works: [`site/README.md`](site/README.md).

## The first design

Rev A moved two lens plates per eye with small motors and could focus to any distance. It is complete and stays in the repository: `docs/design_review.md`, `docs/BOM.md`, `docs/assembly.md`, `docs/optics.md`, `hardware/cad/3mf`, `hardware/front`. The [site](https://juano2310.github.io/near_far_glasses/rev-a.html) shows it too.

Parts made by others and their licences: [`THIRD_PARTY.md`](THIRD_PARTY.md).
