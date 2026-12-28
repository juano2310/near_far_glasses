"""FRONT flex Rev B, bill of materials"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]/"core/gen"))
P = {}
def part(refs, value, fp, manufacturer="", mpn="", description="", package="", **k):
    for r in refs.split():
        assert r not in P, r
        P[r] = dict(value=value, fp=fp, manufacturer=manufacturer, mpn=mpn, description=description, package=package, **k)
part("J1", "DF40C-50DP", "DF40C-50DP", "Hirose", "DF40C-50DP-0.4V(51)", "Board-to-board header 50 way, 0.4 mm, stack 1.5 mm", "SMD 11.5x3.4", note="Exact part, mates DF40C-50DS-0.4V(51) on CORE")
part("J2 J3", "505550-2420", "CAM_505550-2420", "Molex", "505550-2420", "SlimStack receptacle 24 way, 0.4 mm, mates 503776-2410 on the HM01B0 module", "SMD 7.1x2.8", note="Rear face")
part("J4 J5", "Cell contacts", "LC_PADS_2", description="Solder pads, liquid crystal cell", nobom=1)
part("BT1", "Left cell", "WIRE_PADS_2_BIG", description="Solder pads, left battery cell", nobom=1)
part("U1", "VL53L5CX", "VL53L5CX", "STMicroelectronics", "VL53L5CXV0GC/1", "Depth sensor 8 x 8 zones", "LGA-16 6.4x3.0x1.5", note="Keep the film on until the front is closed. Moisture level 3. No washing")
part("D1 D2 D3 D4", "VSMY1850X01", "LED_0805_IR", "Vishay", "VSMY1850X01", "IR LED 850 nm, +-60 deg", "0805", note="Rear face. The line on the legend is the cathode")
part("F1", "0.5 A hold", "PTC_1206", "Bel Fuse", "0ZCJ0050FF2G", "Resettable fuse, 0.5 A hold, 1 A trip, 8 V", "1206")
part("R1 R2 R3 R4", "220R", "R_0402", "Yageo", "RC0402FR-07220RL", "Resistor 220 ohm 1 %, LED current", "0402", note="Rear face. Safety part: 220 ohm or more, never less")
part("R9 R10", "220R", "R_0402", "Yageo", "RC0402FR-07220RL", "Resistor 220 ohm 1 %, in series with the liquid crystal cells", "0402")
part("R5 R6 R7 R8", "47k", "R_0201", "Yageo", "RC0201FR-0747KL", "Resistor 47 k 1 %", "0201")
part("R11", "100k", "R_0201", "Yageo", "RC0201FR-07100KL", "Resistor 100 k 1 %, empties the liquid crystal cells", "0201")
CM = "Murata"
part("C1 C3 C5 C7 C11", "4u7 10V", "C_0402", CM, "GRM155R61A475MEAAD", "Ceramic 4.7 uF 10 V X5R", "0402")
part("C16 C23 C27", "1u 6V3", "C_0201", CM, "GRM033R60J105MEA2D", "Ceramic 1 uF 6.3 V X5R", "0201")
part("C14 C15 C17 C20 C21 C22 C24 C25 C26", "100n", "C_0201", CM, "GRM033R61A104KE15D", "Ceramic 100 nF 10 V X5R", "0201")
part("C28", "10n", "C_0201", CM, "GRM033R71A103KA01D", "Ceramic 10 nF 10 V X7R, slows the edges of the square wave, with or without cells", "0201")
