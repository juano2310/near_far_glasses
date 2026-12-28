# What to buy

Boards come with their own parts lists, ready for assembly: `hardware/core/fab`, `hardware/front/fab`, `hardware/dock/fab`. This page lists the rest, for one pair of glasses, and the parts that need care. Prices were seen in December 2026 or are estimates, marked as such. Nothing was ordered and no quote was asked for.

## The parts that decide the project

| Part | Qty | Price | Care |
|---|---|---|---|
| Camera **HM01B0-MNA-00FT870**, Himax | 2, buy 3 | USD 12.33 each, DigiKey | **Buy one first.** It must have the 24-pin plug. Some sources describe a version with a flat cable |
| Socket **505550-2420**, Molex | 2, on FRONT | about USD 1 (estimate) | Buy two loose ones to test the camera |
| Slider, 5 mm stepper with planetary gearbox, 8 mm stroke | 2, buy 4 | [USD 2.45](https://www.ebay.com/itm/388451281690) to [37](https://www.ebay.com/itm/358013625741), eBay | Unbranded, no drawing. One seller states a [1:20 gearbox and 30.4 mm of length](https://www.ebay.com/itm/197050253275) |
| Slider, same kind, **screw pitch 1 mm** | 2 | [one listing](https://www.gearh.com/products/mini-5mm-2-phase-4-wire-3v-5v-planetary.html) states 1 mm pitch and 9.2 mm of stroke | **Try this one first.** Far to near in about 1.2 s instead of 2.4 (calculated). The other listings do not state their pitch |
| Slider, 5 mm stepper **without** gearbox, 0.5 mm pitch, up to 31.2 mm long | 2 | searched twice, every 5 mm listing had a gearbox | About 0.12 s (calculated). Only without the anti-backlash spring, or it stalls |
| Alvarez plate, PMMA, diamond turned | 4 of one part | one shop's guide: [USD 800 to 5,000](https://www.kuslaprototype.com/single-point-diamond-turning) for a single prototype | Order last. Ask for four on one blank holder. `docs/optics.md` lists cheaper ways to start |
| LiPo cell 501235, about 200 mAh, **with protection board** | 2 | about USD 5 each (estimate) | 5.0 x 12 x 35 mm. Match them within 20 mV |

## Boards

| Board | Order as | Care |
|---|---|---|
| CORE | 6 layers, 0.8 mm, black, ENIG | Ask the fab's engineers first. The instant quote will be wrong |
| FRONT | 2 layer flex, 0.12 mm, black, stiffeners | Order after the camera is confirmed |
| DOCK | 2 layers, 1.2 mm, black | Any fab |

A CORE from an older export must not be plugged into this FRONT: the contact order of J1 changed.

Estimate for five sets with assembly: **USD 1,100 to 2,300**, before shipping and duty. The reviewer found no published price for these classes, so treat it as a guess until PCBWay answers.

Buy these early, stock was low: TPS7A2015PDQNR (552 left), ESP32-S3-PICO-1-N8R2 (1,004, no second source), DMG1024UV-7 (none at DigiKey, LCSC C2759893).

## Frame, optics and small parts

| Part | Qty | Note |
|---|---|---|
| Countersunk screw M1.6 x 6 | 3 | M1.6 x 6, head 3.0 mm. ISO 7046 / DIN 965, black steel. bezel to body: bridge (1), beside the nose pads (2). from the eye side into the plastic bosses of the bezel |
| Countersunk screw M1.6 x 8 | 2 | M1.6 x 8. ISO 7046 / DIN 965, black steel. camera mounts. goes through the body into the bezel and holds all three |
| Countersunk screw M1.6 x 5 | 2 | M1.6 x 5. ISO 7046 / DIN 965, black steel. temple lids. also locks the ear tips |
| Countersunk screw M1.6 x 4 | 4 | M1.6 x 4. ISO 7046 / DIN 965, black steel. temple keys. 1.7 mm of thread in the shell; the tongue is glued as well |
| Countersunk screw M1.6 x 6 (dock) | 4 | M1.6 x 6. ISO 7046 / DIN 965, black steel. dock cover (2), latch (2) |
| Guide rod, upper | 2 | 1.0 x 40 mm, +0 / -0.2, h6 or better, ends deburred. stainless rod 1.4301 or music wire. front. cut from stock, polish with 2000 grit |
| Guide rod, lower | 2 | 1.0 x 14 mm, +0 / -0.2. same stock. front. cut the phantom pins (2 x 12 mm) from the same rod |
| Compression spring | 2 | wire 0.2, outside 2.0, free length 13 mm (cut from 15 or 20). stainless, about 0.2 N/mm. on the upper rod, nose side. only with a geared slider: takes out screw backlash, pushes to far (0.2 to 0.9 N). Leave it out with a gearless slider, which would stall near +3 mm; firmware setting mot.backl does the job then |
| Disc magnet | 2 | 2 x 1 mm, N52, axial. carriage arm. either pole forward: the Hall sensor is omnipolar |
| Cover window | 2 | lens/cover_window_L.dxf and _R.dxf, 1.0 mm. clear cast PMMA, laser cut. bezel. gloss black border UV printed on the inner face: lens/border_*.svg; AR-coated PMMA as an option |
| IR-pass filter 850 nm | 2 | 5.0 x 5.0 mm, 0.5 to 0.8 mm thick. cut from acrylic or film. camera mount |
| Foam tape | 1 | 0.5 mm, 3 mm wide. behind the camera heads, beside the cells. about 100 mm |
| Double-sided tape | 1 | 0.05 to 0.1 mm. tesa 4972 or similar. slider trays, flex, tilted ToF seat. about 200 mm |
| UV adhesive for PMMA | 1 | low shrink, medium viscosity, softens at 80 C or in isopropanol. plates in body and carriage, rod ends. 5 dots per plate, one per rod seat. One that can be released, for the first unit: the flex lies under the rear plates |
| Two-part epoxy | 1 | 30 minute. slider tab in the adapter, temple keys, magnets. 5 minute epoxy is shorter than the alignment of the lens |
| Silicone, neutral cure | 1 | leads of the cells. strain relief, one dot per solder joint |
| Protection film | 2 | clear PET, 0.1 mm, cut to 33 x 23 mm, rounded. screen protector film. flat face of the rear plate, inside the opening of the body. holds splinters: the plate stands 14 mm from the eye |
| Clear UV resin | 1 | LED windows. one drop each, flush |
| Glass cabochon | 3 | round, flat back, clear, 14 mm, 4.9 mm high (7.45 mm dome radius). craft supply. phantom (2), bench rig (1). a human cornea has about 7.8 mm |
| Paper iris | 3 | 13 mm disc, dark grey, with a 4 mm black pupil. laser print. behind the cabochons |
| IR LED VSMY1850X01, loose | 2 | 0805, 850 nm. Vishay. bench rig. besides the four on the flex |
| Resistor 220 ohm, wired | 2 | 0.1 W or more. bench rig. one per LED |
| Thin wire | 1 | 0.1 mm2 or enamelled 0.2 mm. bench rig, cells. about 1 m |

Printed parts: `hardware/cad/3mf`, seven plates. Settings and materials: `hardware/cad/PRINT.md`.

## Tools for the bench

Bench supply with current limit, scope, photodiode for 850 nm or a laser power meter, caliper, hot air, microscope. A network analyser if you want Bluetooth range.
