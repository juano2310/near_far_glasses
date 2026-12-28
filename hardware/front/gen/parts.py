"""FRONT flex bill of materials"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]/"core/gen"))
P = {}
def part(refs, value, fp, manufacturer="", mpn="", description="", package="", **k):
    for r in refs.split():
        assert r not in P, r
        P[r] = dict(value=value, fp=fp, manufacturer=manufacturer, mpn=mpn, description=description, package=package, **k)
part("J1", "DF40C-50DP", "DF40C-50DP", "Hirose", "DF40C-50DP-0.4V(51)", "Board-to-board header 50 way, 0.4 mm, stack 1.5 mm", "SMD 11.5x3.4", note="Exact part, mates DF40C-50DS-0.4V(51) on CORE")
part("J2 J3", "505550-2420", "CAM_505550-2420", "Molex", "505550-2420", "SlimStack receptacle 24 way, 0.4 mm, mates 503776-2410 on the HM01B0 module", "SMD 7.1x2.8", note="Rear face. Mates 503776-2410 on the camera module")
part("J4 J5", "Motor pads", "MOTOR_PADS_4", description="Solder pads, stepper", nobom=1)
part("BT1", "Left cell", "WIRE_PADS_2_BIG", description="Solder pads, left cell", nobom=1)
part("U1", "VL53L5CX", "VL53L5CX", "STMicroelectronics", "VL53L5CXV0GC/1", "Depth sensor 8 x 8 zones", "LGA-16 6.4x3.0x1.5", note="Keep the film on until the front is closed. Moisture level 3. No washing")
part("U2 U3", "DRV5032FA", "DRV5032_X2SON", "Texas Instruments", "DRV5032FADMRR", "Hall switch, omnipolar, 20 Hz, push-pull", "X2SON-4 1.1x1.4")
part("D1 D2 D3 D4", "VSMY1850X01", "LED_0805_IR", "Vishay", "VSMY1850X01", "IR LED 850 nm, +-60 deg", "0805", note="Rear face. The line on the legend is the cathode")
part("F1", "0.5 A hold", "PTC_1206", "Bel Fuse", "0ZCJ0050FF2G", "Resettable fuse, 0.5 A hold, 1 A trip, 8 V", "1206")
part("R1 R2 R3 R4", "220R", "R_0402", "Yageo", "RC0402FR-07220RL", "Resistor 220 ohm 1 %, LED current", "0402", note="Safety part: 220 ohm or more, never less")
part("R5 R6 R7 R8", "47k", "R_0201", "Yageo", "RC0201FR-0747KL", "Resistor 47 k 1 %", "0201")
CM = "Murata"
part("C1 C5", "10u 6V3", "C_0402", CM, "GRM155R60J106ME15D", "Ceramic 10 uF 6.3 V X5R", "0402")
part("C3 C7 C11", "4u7 10V", "C_0402", CM, "GRM155R61A475MEAAD", "Ceramic 4.7 uF 10 V X5R", "0402")
part("C16 C18", "1u 6V3", "C_0201", CM, "GRM033R60J105MEA2D", "Ceramic 1 uF 6.3 V X5R", "0201")
part("C2 C4 C6 C8 C9 C10 C12 C13 C14 C15 C17 C19 C20 C21 C22 C23 C24 C25", "100n", "C_0201", CM, "GRM033R61A104KE15D", "Ceramic 100 nF 10 V X5R", "0201")
for i, n in enumerate(("V31", "V28", "V15", "GND"), 1): part(f"TP{i}", n, "TP_0.8", description="Test pad", nobom=1)
