# The page

`index.html` is one page without a framework or a build step. `tools/build_site.py` only copies files, fills in addresses and checks them.

| File | What it does |
|---|---|
| `page.js` | Turns the scroll position into a place in the shot, moves the eyes, draws the marks over the picture, shows the live tracker |
| `stage.js` | The 3D scene in five shots plus the wearer's view. Depth of field, film grain and tone in one pass at the end |
| `parts.js` | The glasses as parts: printed shells, lenses, screws, both boards with their components, batteries, cameras, and the flex board that folds |
| `eyes.js` | The eyes: iris seen through a refracting cornea, lids that follow the gaze and blink, lashes, tear line |
| `live/` | The firmware's eye tracker, gaze estimator and lens switch (`nf_core`) with the simulated eye cameras, compiled to WebAssembly. Runs in a worker |
| `tokens.css`, `rd.css` | Risso Design: fonts, colours, components |
| `page.css` | This page |
| `rev-a.html`, `site.css`, `viewer.js`, `chart.js` | The page of the first design |

## Where the data comes from

| Data | Made by | From |
|---|---|---|
| `data/glasses.bin`, `.json`, `img/parts_ao.webp`, `img/core.webp` | `tools/all.sh` | The CAD parts with rounded edges (Blender) and the light that reaches each pocket (`ao.cpp`), both KiCad boards with their component models, and the flex board in nine steps from flat to folded |
| `img/flex_front.webp`, `flex_back.webp` | `tools/copper.py` | The copper of the KiCad board. The light runs along the real traces |
| `img/iris.webp` | `tools/iris.py` | Painted by code, no photograph |
| `live/live.wasm` | `live/build.sh` | `firmware/components/nf_core` and `sim/eye_render.h` |
| `img/still-*.webp`, `img/og.jpg` | `tools/stills.py` | The page's own 3D scene |
| `vendor/three.js` | `esbuild vendor/three.entry.js --bundle --format=esm --minify` | three.js 0.188 |

## What happens when something is missing

- No WebGL 2, no scripts, or reduced motion: every scene shows its own still picture. A computer that takes longer than 75 ms per picture at the lowest resolution gets the stills too.
- No WebAssembly: the tracker section shows a still.
- The resolution follows the clock of the graphics card, up to 1.5 times the screen on a fast one. `data-scale` on the page's root element shows it. Nothing is drawn while the picture is out of sight.

To look at it: `python3 tools/build_site.py`, then serve `_site/` with any web server. `?film` keeps the 3D scene on however slow the computer is.
