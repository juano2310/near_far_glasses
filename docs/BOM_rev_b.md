# What to buy, Rev B

One pair. Prices of December 27, 2026 in US dollars. "Estimate" means no page was found or no quote asked. 

| | Low | High |
|---|---|---|
| Frame with prescription lenses, worn as normal glasses | 139 | 371 |
| Electronics parts, one set | 89 | 131 |
| Bare boards (five each, the usual minimum) and assembly of **one** set | 560 | 1,490 |
| **Total without the switching lens** | **788** | **1,992** |

## Frame first
Prescription lenses (from [97](https://lensabl.com/choose-my-lenses)), ASA or PETG, a little TPU, 13 screws M1.6 x 5 DIN 965, [stainless rod 1.5 mm](https://www.ebay.com/itm/156880652966) 10.91, [nose pads 7 x 16 x 1 mm](https://sigonna.com/products/sigonna-eyeglass-nose-pads) 11.99, foam tape 0.5 mm, glue.

## Electronics, not before one camera has been tried
| Part | Qty | Each | |
|---|---|---|---|
| Eye camera HM01B0-MNA-00FT870 | 2 | 19.51 | [DigiKey](https://www.digikey.com/en/products/detail/himax/HM01B0-MNA-00FT870/14109821). It was 12.33 in the Rev A list. Buy one first: it must have the 24-pin plug |
| Socket Molex 505550-2420 | 2, plus 2 loose for the test | about 1 | estimate |
| Battery cell 501235, about 200 mAh, with protection | 2 | 5 to 10 | estimate. 5 x 12 x 35 mm |
| Infrared filter window | 2 | 1 to 5 | estimate |
| Parts on CORE | | | `hardware/core/fab/NearFar_CORE_RevA_BOM.xlsx`. The left stepper driver stays on the board but drives nothing |
| Parts on FRONT Rev B | | | `hardware/front_revb/fab/NearFar_FRONT_RevB_BOM.xlsx` |
| Parts on DOCK | | | `hardware/dock/fab/dock_bom.xlsx` |

Main prices: [VL53L5CX 8.77](https://www.digikey.com/en/products/detail/stmicroelectronics/VL53L5CXV0GC-1/14552424), [ESP32-S3-PICO-1-N8R2 6.25](https://www.digikey.com/en/products/detail/espressif-systems/ESP32-S3-PICO-1-N8R2/21264372), [STSPIN220 1.16](https://www.lcsc.com/product-detail/C2150516.html), [VSMY1850X01 0.95 GBP](https://uk.farnell.com/vishay/vsmy1850x01/ir-emitter-850nm-0805/dp/2251605).

Not needed any more: motors, sliders, Alvarez plates, Hall sensors, magnets, guide rods, springs.

## No price yet
Switching lens, +1.00 D, two: [BEAM Co.](https://www.beamco.com/Switchable-lens) publishes none. Order it with wires or a flex tail attached: `rev_b.md`, "Connect the liquid crystal cell".
