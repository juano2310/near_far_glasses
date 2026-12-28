#!/usr/bin/env python3
"""Writes the CORE schematic: core.kicad_sch (cover) + four sheets, and the local symbol library."""
import pathlib
from nfsch import *
from parts import P, PINMAP
from j1map import PIN as J1
ROOT = pathlib.Path(__file__).resolve().parents[1]
L = Lib("nf")
for n in ("R", "C", "L", "D_Schottky"): L.copy("Device", n)
L.copy("Switch", "SW_Push"); L.copy("power", "PWR_FLAG"); L.copy("Connector", "TestPoint")
for n in ("V31", "V28", "V15", "VBAT", "VBUS"): L.add(n, power_symbol(n))
L.add("GND", power_symbol("GND", "gnd"))
GP = {0:5,1:6,2:7,3:8,4:9,5:10,6:11,7:12,8:13,9:14,10:15,11:16,12:17,13:18,14:19,15:21,16:22,17:23,18:24,19:25,20:26,21:27,33:38,34:39,35:40,36:41,37:42,
      38:43,39:44,40:45,41:47,42:48,43:49,44:50,45:51,46:52,47:37,48:36}
used = {g: n for n, g in PINMAP.items()}; assert len(used) == len(PINMAP)
groups = [["CAMR_D0", "CAMR_D1", "CAMR_D2", "CAMR_D3", "CAMR_PCLK", "CAMR_LVLD", "CAMR_FVLD", "CAMR_TRIG"],
          ["CAML_D0", "CAML_D1", "CAML_D2", "CAML_D3", "CAML_PCLK", "CAML_LVLD", "CAML_FVLD", "CAML_TRIG"],
          ["CAM_MCLK", "CAM_EN"], ["SDA0", "SCL0", "SDA1", "SCL1"], ["TOF_INT", "TOF_LPN"],
          ["STCK_R", "DIR_R", "STCK_L", "DIR_L", "STBY", "EN_FLT"], ["HALL_R", "HALL_L"], ["IR_PWM"]]
right, rnet = [], []
for g in groups:
    for n in g: right.append((str(GP[PINMAP[n]]), f"GPIO{PINMAP[n]}", "bidirectional")); rnet.append(n)
    right.append(None); rnet.append(None)
right.pop(); rnet.pop()
left = [("1", "RF", "bidirectional"), None, (["2", "3"], "VDD3P3", "power_in"), (["55", "56"], "VDDA", "power_in"), ("46", "VDD3P3_CPU", "power_in"), ("20", "VDD3P3_RTC", "power_in"), ("29", "VDD_SPI", "power_out"), None,
        ("4", "CHIP_PU", "input"), (str(GP[PINMAP["BTN"]]), "GPIO0", "bidirectional"), None, (str(GP[19]), "GPIO19/D-", "bidirectional"), (str(GP[20]), "GPIO20/D+", "bidirectional"), None,
        (str(GP[PINMAP["VBAT_SENSE"]]), f'GPIO{PINMAP["VBAT_SENSE"]}/ADC1', "bidirectional"), (str(GP[43]), "GPIO43/U0TXD", "bidirectional"), None, ("28", "SPICS1", "no_connect")]
left += [(str(n), "NC", "no_connect") for n in (30, 31, 32, 33, 34, 35, 53, 54)]
L.add("ESP32-S3-PICO-1", mk_symbol("ESP32-S3-PICO-1", "U", left, right, bottom=[("57", "GND", "power_in")], width=43.18, desc="ESP32-S3 SiP, LGA-56"))
L.add("STSPIN220", mk_symbol("STSPIN220", "U",
    [("16", "MODE1", "input"), ("15", "MODE2", "input"), None, ("2", "STCK", "input"), ("1", "DIR", "input"), None, ("14", "STBY/RESET", "input"), ("13", "EN/FAULT", "bidirectional"), None, ("11", "REF", "input"), ("12", "TOFF", "passive")],
    [("3", "OUTA1", "output"), ("5", "OUTA2", "output"), ("4", "SENSEA", "passive"), None, None, ("10", "OUTB1", "output"), ("8", "OUTB2", "output"), ("9", "SENSEB", "passive")],
    top=[("6", "VS", "power_in")], bottom=[("7", "GND", "power_in"), ("17", "EP", "passive")], width=27.94, desc="Low-voltage stepper driver"))
L.add("MCP73831_DFN", mk_symbol("MCP73831_DFN", "U", [(["1", "2"], "VDD", "power_in"), None, ("5", "STAT", "output"), ("8", "PROG", "passive"), ("7", "NC", "no_connect")], [(["3", "4"], "VBAT", "power_out")],
    bottom=[("6", "VSS", "power_in"), ("9", "EP", "passive")], width=20.32, desc="Li-ion charger, DFN-8"))
L.add("TLV758P", mk_symbol("TLV758P", "U", [("6", "IN", "power_in"), ("4", "EN", "input"), ("5", "DNC", "no_connect")], [("1", "OUT", "power_out"), ("2", "FB", "input")], bottom=[("3", "GND", "power_in"), ("7", "EP", "passive")], width=17.78, desc="Adjustable LDO 500 mA"))
L.add("TPS7A20", mk_symbol("TPS7A20", "U", [("4", "IN", "power_in"), ("3", "EN", "input")], [("1", "OUT", "power_out")], bottom=[("2", "GND", "power_in"), ("5", "EP", "passive")], width=17.78, desc="Low-noise LDO 300 mA"))
L.add("USBLC6-2P6", mk_symbol("USBLC6-2P6", "U", [("1", "I/O1", "passive"), ("3", "I/O2", "passive")], [("6", "I/O1", "passive"), ("4", "I/O2", "passive")], top=[("5", "VBUS", "passive")], bottom=[("2", "GND", "passive")], width=15.24, desc="USB ESD array, flow-through"))
L.add("NFET_DUAL", mk_symbol("NFET_DUAL", "Q", [("5", "G2", "input"), None, None, ("2", "G1", "input")], [("3", "D2", "passive"), ("4", "S2", "passive"), ("6", "D1", "passive"), ("1", "S1", "passive")], width=12.7, desc="Dual N-channel FET, SOT-563"))
L.add("ANT_CHIP", mk_symbol("ANT_CHIP", "ANT", [("1", "FEED", "input")], [("2", "NC", "no_connect")], width=12.7, desc="Chip antenna"))
L.add("USB_PADS", mk_symbol("USB_PADS", "J", [], [("1", "VBUS", "passive"), ("2", "D-", "passive"), ("3", "D+", "passive"), ("4", "GND", "passive")], width=10.16, desc="Contact pads for DOCK"))
L.add("CELL", mk_symbol("CELL", "BT", [], [("1", "+", "passive"), ("2", "-", "passive")], width=7.62, desc="Cell wire pads"))
L.add("DF40_50", mk_symbol("DF40_50", "J", [(str(n), str(n), "passive") for n in range(49, 0, -2)], [(str(n), str(n), "passive") for n in range(50, 0, -2)], width=20.32, desc="50 way board-to-board connector"))
d = Design("core", L, P, "Near Far CORE", "2026-12-27", ("Rigid board in the right temple, 29.0 x 10.4 x 0.8 mm, 6 layers", "Black mask, white silkscreen, ENIG"))
root = d.sheet("Cover", "core.kicad_sch", "A4"); mcu = d.sheet("MCU, RF, USB", "mcu.kicad_sch", "A3"); pw = d.sheet("Power", "power.kicad_sch", "A4")
mo = d.sheet("Motion", "motion.kicad_sch", "A3"); fr = d.sheet("Front interface", "front_if.kicad_sch", "A3")

# ------------------------------------------------------------------ cover
s = root
s.text("NEAR FAR CORE", 20.32, 27.94, 5, True); s.text("Gaze-aware autofocus glasses: main board, right temple. Rev A.", 20.32, 34.29, 2)
for ch, x, y, h, t in ((mcu, 20.32, 48.26, 35.56, "ESP32-S3-PICO-1, antenna match,\nUSB pads and ESD, button,\nbattery sense, I2C pull-ups"), (pw, 91.44, 48.26, 35.56, "Charger 196 mA, V31 3.10 V 500 mA,\nV28 and V15 for the cameras"),
                       (mo, 162.56, 48.26, 35.56, "Two STSPIN220,\n150 mA peak, 1/8 to 1/256 step"), (fr, 233.68, 48.26, 35.56, "J1 to FRONT, camera clock,\nIR safety driver")):
    s.sheet_symbol(ch, x, y, 43.18, h, ch.idx+1); s.text(t, x+2.54, y+15.24, 1.27)
s.block("Supply tree", 20.32, 99.06, 134.62, 160.02)
s.text("VBUS (DOCK, 5 V)  ->  U4 MCP73831, 196 mA  ->  VBAT\nVBAT 3.0 .. 4.2 V: right cell on BT1, left cell through the PTC on FRONT\nVBAT  ->  U5 TLV75801P  ->  V31 3.10 V: MCU, depth sensor, Hall sensors, IR LEDs\nVBAT  ->  U6 TPS7A2028  ->  V28 2.8 V: camera AVDD and IOVDD   (CAM_EN)\nV31   ->  U7 TPS7A2015  ->  V15 1.5 V: camera DVDD   (CAM_EN)\nVBAT  ->  U2, U3: motor supply, 22 uF bulk\n\nThe I2C pull-ups hang on V28: switch CAM_EN on before any I2C transfer,\nthe depth sensor included.", 24.13, 142.24)
s.block("Rules for the firmware", 142.24, 99.06, 276.86, 160.02)
s.text("DIR_R and DIR_L sit on the strapping pins GPIO45 and 46: low at reset, never add a pull-up.\nMODE1 = MODE2 = high: DIR and STCK at the rising edge of STBY choose the step size.\nEN_FLT is open drain, shared by both drivers. A fault in one stops both.\nIR_PWM at 20 kHz or faster. A static level turns the LEDs off within 2.3 ms.\nGPIO43 prints boot text, then reads the charger status through R6:\n   low = charging, high = done, floating = no VBUS.\nHold the button at power-up for the ROM loader. USB is the console.", 146.05, 142.24)

# ------------------------------------------------------------------ MCU sheet
s = mcu
s.block("1  MCU", 157.48, 20.32, 320.04, 226.06)
U = s.place("U1", "ESP32-S3-PICO-1", 228.6, 119.38, r=(-21.59, -56.0), v=(-21.59, 56.0))
yt = min(p[1] for p in U.values()); yb = max(p[1] for p in U.values())
for (r, n) in zip(right, rnet):
    if r: s.out(U[r[0]], n, "right", 7.62)
s.wire(U["57"], (U["57"][0], U["57"][1]+2.54)); s.pwr("GND", U["57"][0], U["57"][1]+2.54)
s.out(U["1"], "RF_MCU", "left"); s.out(U["2"], "VDD_RF", "left")
yv = [U[k][1] for k in ("55", "46", "20")]; xv = U["55"][0]-10.16
for k in ("55", "46", "20"): s.wire(U[k], (xv, U[k][1]))
s.wire((xv, yv[0]), (xv, yv[-1])); s.wire((xv, yv[0]), (xv-7.62, yv[0])); s.wire((xv-7.62, yv[0]), (xv-7.62, yv[0]-2.54)); s.pwr("V31", xv-7.62, yv[0]-2.54)
s.out(U["29"], "VDD_SPI", "left"); s.out(U["4"], "CHIP_PU", "left"); s.out(U[str(GP[0])], "BTN", "left")
s.out(U["25"], "USB_DM", "left"); s.out(U["26"], "USB_DP", "left"); s.out(U[str(GP[PINMAP["VBAT_SENSE"]])], "VBAT_SENSE", "left"); s.out(U["49"], "U0TXD", "left")
for n in (28, 30, 31, 32, 33, 34, 35, 53, 54): s.nc(U[str(n)])
s.text("GPIO26 (SPICS1) belongs to the PSRAM inside.\nAll other GPIOs are used: 38 of 38.", 162.56, 218.44)
# RF
s.block("2  Antenna and matching", 20.32, 20.32, 149.86, 66.04); y = 40.64
s.lab("RF_MCU", 35.56, y, "left"); s.wire((35.56, y), (45.72, y))
a = s.place("C9", "C", 45.72, 49.53); s.wire((45.72, y), a["1"]); s.wire(a["2"], (45.72, 55.88)); s.pwr("GND", 45.72, 55.88)
b = s.place("L2", "R", 60.96, y, 90, r=(0, -2.54), v=(0, 2.54), just="center"); s.wire((45.72, y), min(b.values())); s.wire(max(b.values()), (76.2, y))
c = s.place("C10", "C", 76.2, 49.53); s.wire((76.2, y), c["1"]); s.wire(c["2"], (76.2, 55.88)); s.pwr("GND", 76.2, 55.88)
e = s.place("L3", "R", 91.44, y, 90, r=(0, -2.54), v=(0, 2.54), just="center"); s.wire((76.2, y), min(e.values())); s.loc("RF_MID", 77.47, y)
A = s.place("ANT1", "ANT_CHIP", 119.38, y, r=(-6.35, -5.08), v=(-6.35, 4.445)); yy = A["1"][1]
s.wire(max(e.values()), (106.68, y), (106.68, yy), A["1"]); s.nc(A["2"]); s.loc("RF_ANT", 97.79, y)
s.text("50 ohm: 0.15 mm on L6 over ground on L5.\nL2, C10, L3 = tee for the antenna maker's\nnetwork, C9 spare. C9 and C10 not fitted,\nL2 = L3 = 0 ohm at first. Tune in the temple.", 93.98, 56.515)
# supply filter + decoupling
s.block("3  MCU supply", 20.32, 71.12, 149.86, 124.46)
l1 = s.place("L1", "L", 45.72, 86.36, 90, r=(0, -2.54), v=(0, 2.54), just="center"); pl, pr = min(l1.values()), max(l1.values())
s.wire((25.4, 86.36), pl); s.wire((25.4, 86.36), (25.4, 83.82)); s.pwr("V31", 25.4, 83.82); p = s.place("C31", "C", 33.02, 93.98); s.wire((33.02, 86.36), p["1"]); s.wire(p["2"], (33.02, 99.06)); s.pwr("GND", 33.02, 99.06)
s.wire(pr, (60.96, 86.36)); s.lab("VDD_RF", 78.74, 86.36, "right")
for r, x in (("C2", 60.96), ("C3", 71.12)):
    p = s.place(r, "C", x, 93.98); s.wire((x, 86.36), p["1"]); s.wire(p["2"], (x, 99.06))
s.wire((60.96, 86.36), (76.2, 86.36)); s.wire((76.2, 86.36), (78.74, 86.36)); s.wire((60.96, 99.06), (71.12, 99.06)); s.pwr("GND", 60.96, 99.06); s.flag(76.2, 86.36)
s.bank(["C1", "C4", "C5", "C6"], 30.48, 114.3, "V31", 12.7)
p = s.place("C7", "C", 96.52, 93.98); s.wire((96.52, 86.36), p["1"]); s.lab("VDD_SPI", 96.52, 86.36, "right"); s.wire(p["2"], (96.52, 99.06)); s.pwr("GND", 96.52, 99.06)
s.text("C31 before L1. C2, C3 at pins 2-3; C4 at 55-56; C5 at 46;\nC6 at 20; C7 at 29.", 85.09, 119.38)
# reset + button
s.block("4  Reset, button", 20.32, 129.54, 81.28, 180.34)
r1 = s.place("R1", "R", 30.48, 146.05); s.pwr("V31", 30.48, 139.7); s.wire((30.48, 139.7), r1["1"]); s.wire(r1["2"], (30.48, 152.4)); s.wire((30.48, 152.4), (38.1, 152.4)); s.lab("CHIP_PU", 38.1, 152.4)
c8 = s.place("C8", "C", 30.48, 158.75); s.wire((30.48, 152.4), c8["1"]); s.wire(c8["2"], (30.48, 165.1)); s.pwr("GND", 30.48, 165.1)
r29 = s.place("R29", "R", 60.96, 146.05); s.pwr("V31", 60.96, 139.7); s.wire((60.96, 139.7), r29["1"]); s.wire(r29["2"], (60.96, 152.4)); s.wire((60.96, 152.4), (66.04, 152.4)); s.lab("BTN", 66.04, 152.4)
sw = s.place("SW1", "SW_Push", 60.96, 160.02, 90, r=(2.54, -1.27), v=(2.54, 1.27), just="right"); yk = sorted(sw.values(), key=lambda q: q[1]); s.wire((60.96, 152.4), yk[0]); s.wire(yk[1], (60.96, 167.64)); s.pwr("GND", 60.96, 167.64)
# VBAT sense
s.block("5  Battery sense", 86.36, 129.54, 149.86, 180.34)
r30 = s.place("R30", "R", 101.6, 144.78); s.pwr("VBAT", 101.6, 139.7); s.wire((101.6, 139.7), r30["1"]); r31 = s.place("R31", "R", 101.6, 160.02); s.wire(r30["2"], r31["1"]); s.wire(r31["2"], (101.6, 166.37)); s.pwr("GND", 101.6, 166.37)
c30 = s.place("C30", "C", 116.84, 160.02); s.wire((101.6, 152.4), (121.92, 152.4)); s.wire((116.84, 152.4), c30["1"]); s.wire(c30["2"], (116.84, 166.37)); s.pwr("GND", 116.84, 166.37); s.lab("VBAT_SENSE", 121.92, 152.4)
s.text("V(ADC) = VBAT / 2, draws 4.5 uA", 90.17, 177.8)
# USB
s.block("6  USB pads to DOCK, ESD", 20.32, 185.42, 149.86, 271.78)
j = s.place("J2", "USB_PADS", 33.02, 208.28, r=(-5.08, -7.62), v=(-5.08, 7.62))
s.wire(j["1"], (45.72, j["1"][1]), (45.72, 198.12)); s.pwr("VBUS", 45.72, 198.12); s.flag(53.34, j["1"][1]); s.wire((45.72, j["1"][1]), (53.34, j["1"][1]))
s.wire(j["4"], (43.18, j["4"][1]), (43.18, 217.17)); s.pwr("GND", 43.18, 217.17); s.flag(53.34, 217.17, 180); s.wire((43.18, 217.17), (53.34, 217.17))
s.out(j["2"], "PAD_DM", "right", 7.62); s.out(j["3"], "PAD_DP", "right", 7.62)
u8 = s.place("U8", "USBLC6-2P6", 104.14, 208.28, r=(-7.62, -6.35), v=(-7.62, 8.89))
s.wire(u8["5"], (u8["5"][0], u8["5"][1]-2.54)); s.pwr("VBUS", u8["5"][0], u8["5"][1]-2.54); s.wire(u8["2"], (u8["2"][0], u8["2"][1]+2.54)); s.pwr("GND", u8["2"][0], u8["2"][1]+2.54)
s.out(u8["1"], "PAD_DP", "left"); s.out(u8["3"], "PAD_DM", "left")
for pn, rr, net, yy in (("4", "R3", "USB_DM", 236.22), ("6", "R4", "USB_DP", 246.38)):
    mid = {"R3": "ESD_DM", "R4": "ESD_DP"}[rr]; s.out(u8[pn], mid, "right")
    q = s.place(rr, "R", 73.66, yy, 90, r=(0, -2.54), v=(0, 2.54), just="center"); s.wire((63.5, yy), min(q.values())); s.lab(mid, 63.5, yy, "left"); s.wire(max(q.values()), (83.82, yy)); s.lab(net, 83.82, yy)
s.text("Order on the board, front to rear: VBUS, D-, D+, GND. 2.54 mm pitch.\nFull speed (12 Mbit/s). Pads are bare gold on the medial face.", 24.13, 264.16)
# I2C pull-ups, test pads
s.block("7  I2C pull-ups, 2.8 V", 157.48, 231.14, 233.68, 271.78)
xs = [167.64+i*15.24 for i in range(4)]
for x, r, n in zip(xs, ("R23", "R24", "R25", "R26"), ("SDA0", "SCL0", "SDA1", "SCL1")):
    p = s.place(r, "R", x, 252.73); s.wire((x, 246.38), p["1"]); s.wire(p["2"], (x, 259.08)); s.lab(n, x, 259.08, "down")
s.wire((xs[0], 246.38), (xs[-1], 246.38)); s.pwr("V28", xs[0], 246.38)
s.block("8  Test pads", 325.12, 20.32, 393.7, 66.04)
for i, (r, n) in enumerate((("TP1", "V31"), ("TP2", "V28"), ("TP3", "V15"), ("TP4", "U0TXD"), ("TP5", "CHIP_PU"), ("TP6", "GND"))):
    x = 334.01+i*10.16; p = s.place(r, "TestPoint", x, 40.64, r=(-2.54, -5.08), show_value=False)["1"]
    if n in ("V31", "V28", "V15", "VBAT"): s.wire(p, (x, 45.72)); s.lab(n, x, 45.72, "down", "passive")
    elif n == "GND": s.wire(p, (x, 45.72)); s.pwr("GND", x, 45.72)
    else: s.wire(p, (x, 45.72)); s.lab(n, x, 45.72, "down")

# ------------------------------------------------------------------ power sheet
s = pw
s.block("1  Charger", 12.7, 20.32, 144.78, 88.9)
u4 = s.place("U4", "MCP73831_DFN", 68.58, 48.26, r=(-10.16, -8.89), v=(-5.08, -8.89), just="left")
vy = u4["1"][1]
s.wire(u4["1"], (25.4, vy)); s.wire((25.4, vy), (25.4, vy-2.54)); s.pwr("VBUS", 25.4, vy-2.54)
c = s.place("C11", "C", 33.02, 54.61); s.wire((33.02, vy), c["1"]); s.wire(c["2"], (33.02, 60.96)); s.pwr("GND", 33.02, 60.96)
s.wire(u4["8"], (50.8, u4["8"][1])); r5 = s.place("R5", "R", 50.8, 60.96); s.wire((50.8, u4["8"][1]), r5["1"]); s.wire(r5["2"], (50.8, 67.31)); s.pwr("GND", 50.8, 67.31)
s.wire(u4["5"], (45.72, u4["5"][1])); s.lab("CHG_ST", 45.72, u4["5"][1], "left"); s.nc(u4["7"])
s.wire(u4["6"], (u4["6"][0], u4["6"][1]+2.54)); s.wire(u4["9"], (u4["9"][0], u4["9"][1]+2.54)); s.wire((u4["6"][0], u4["6"][1]+2.54), (u4["9"][0], u4["6"][1]+2.54)); s.pwr("GND", u4["6"][0], u4["6"][1]+2.54)
s.wire(u4["3"], (106.68, vy)); s.wire((106.68, vy), (106.68, vy-2.54)); s.pwr("VBAT", 106.68, vy-2.54); c = s.place("C12", "C", 93.98, 54.61); s.wire((93.98, vy), c["1"]); s.wire(c["2"], (93.98, 60.96)); s.pwr("GND", 93.98, 60.96)
r6 = s.place("R6", "R", 101.6, 76.2, 90, r=(0, -2.54), v=(0, 2.54), just="center"); s.wire((91.44, 76.2), min(r6.values())); s.lab("CHG_ST", 91.44, 76.2, "left"); s.wire(max(r6.values()), (111.76, 76.2)); s.lab("U0TXD", 111.76, 76.2)
s.text("I = 1000 / R5 = 196 mA, 0.5 C for two 200 mAh cells in parallel", 16.51, 85.09)
s.block("2  Right cell, bulk", 149.86, 20.32, 284.48, 88.9)
bt = s.place("BT1", "CELL", 160.02, 45.72, r=(-3.81, -5.08), v=(-3.81, 6.35))
s.wire(bt["1"], (171.45, bt["1"][1]), (171.45, 38.1)); s.pwr("VBAT", 171.45, 38.1)
s.wire(bt["2"], (171.45, bt["2"][1]), (171.45, 52.07)); s.pwr("GND", 171.45, 52.07)
s.bank(["C21", "C22"], 200.66, 48.26, "VBAT", 20.32)
s.text("The left cell joins VBAT through J1, behind its PTC on FRONT.\nBoth cells must be within 20 mV of each other before\nthe first connection. Both need their own protection board.", 153.67, 81.28)
s.block("3  V31, 3.10 V, always on", 12.7, 93.98, 144.78, 157.48)
u5 = s.place("U5", "TLV758P", 63.5, 114.3, r=(-8.89, -6.35), v=(-3.81, -6.35)); y = u5["6"][1]
s.wire(u5["6"], (25.4, y)); s.wire((25.4, y), (25.4, y-2.54)); s.pwr("VBAT", 25.4, y-2.54); s.wire(u5["4"], (45.72, u5["4"][1]), (45.72, y)); s.nc(u5["5"])
c = s.place("C13", "C", 33.02, 120.65); s.wire((33.02, y), c["1"]); s.wire(c["2"], (33.02, 127)); s.pwr("GND", 33.02, 127)
s.wire(u5["3"], (u5["3"][0], u5["3"][1]+2.54)); s.wire(u5["7"], (u5["7"][0], u5["7"][1]+2.54)); s.wire((u5["3"][0], u5["3"][1]+2.54), (u5["7"][0], u5["3"][1]+2.54)); s.pwr("GND", u5["3"][0], u5["3"][1]+2.54)
s.wire(u5["1"], (109.22, y)); s.wire((109.22, y), (109.22, y-2.54)); s.pwr("V31", 109.22, y-2.54)
r7 = s.place("R7", "R", 83.82, 120.65); s.wire((83.82, y), r7["1"]); yf = 127; s.wire(r7["2"], (83.82, yf)); r8 = s.place("R8", "R", 83.82, 133.35); s.wire((83.82, yf), r8["1"]); s.wire(r8["2"], (83.82, 139.7)); s.pwr("GND", 83.82, 139.7)
s.wire(u5["2"], (78.74, u5["2"][1]), (78.74, yf), (83.82, yf)); s.loc("FB", 78.74, yf)
c = s.place("C14", "C", 99.06, 120.65); s.wire((99.06, y), c["1"]); s.wire(c["2"], (99.06, 127)); s.pwr("GND", 99.06, 127)
s.text("V = 0.55 V x (1 + R7/R8) = 3.10 V, 0.1 % resistors. Runs from cells down to about 3.25 V.", 16.51, 153.67)
s.block("4  Camera supplies, on with CAM_EN", 149.86, 93.98, 284.48, 157.48)
for ref, x, vin, vo, ci, co in (("U6", 179.07, "VBAT", "V28", "C15", "C16"), ("U7", 246.38, "V31", "V15", "C17", "C18")):
    q = s.place(ref, "TPS7A20", x, 114.3, r=(-8.89, -6.35), v=(-3.81, -6.35)); y = q["4"][1]
    xi = x-19.05; s.wire(q["4"], (xi, y)); s.wire((xi, y), (xi, y-2.54)); s.pwr(vin, xi, y-2.54)
    c = s.place(ci, "C", xi, 121.92, r=(-1.905, -2.54), v=(-1.905, 2.54), just="right"); s.wire((xi, y), c["1"]); s.wire(c["2"], (xi, 128.27)); s.pwr("GND", xi, 128.27)
    s.wire(q["3"], (q["3"][0], 134.62)); s.lab("CAM_EN" if ref == "U6" else "V28", q["3"][0], 134.62, "down", *([] if ref == "U6" else ["passive"]))
    s.wire(q["2"], (q["2"][0], q["2"][1]+2.54)); s.wire(q["5"], (q["5"][0], q["5"][1]+2.54)); s.wire((q["2"][0], q["2"][1]+2.54), (q["5"][0], q["5"][1]+2.54)); s.pwr("GND", q["5"][0], q["5"][1]+2.54)
    xo = x+17.78; s.wire(q["1"], (xo, y)); s.wire((xo, y), (xo, y-2.54)); s.pwr(vo, xo, y-2.54); c = s.place(co, "C", xo, 121.92, r=(1.905, -2.54), v=(1.905, 2.54)); s.wire((xo, y), c["1"]); s.wire(c["2"], (xo, 128.27)); s.pwr("GND", xo, 128.27)
s.text("EN has 500 k to GND inside: off at reset. U7 takes its enable from V28, so the camera core (V15)\nalways starts after its I/O (V28), as Himax asks.", 153.67, 151.13)

# ------------------------------------------------------------------ motion sheet
s = mo
for i, (u, side, rs, roff, rc, cc, cv) in enumerate((("U2", "R", ("R10", "R11"), "R14", "R15", "C23", "C19"), ("U3", "L", ("R12", "R13"), "R16", "R17", "C24", "C20"))):
    ox = i*195.58; name = "right" if side == "R" else "left"
    s.block(f"{i+1}  Driver, {name} eye", 15.24+ox, 20.32, 203.2+ox, 165.1)
    q = s.place(u, "STSPIN220", 109.22+ox, 81.28, r=(3.81, -19.05), v=(3.81, -16.51))
    s.wire(q["6"], (q["6"][0], 50.8)); s.wire((q["6"][0], 50.8), (134.62+ox, 50.8)); s.pwr("VBAT", q["6"][0], 50.8); c = s.place(cv, "C", 134.62+ox, 57.15); s.wire((134.62+ox, 50.8), c["1"]); s.wire(c["2"], (134.62+ox, 63.5)); s.pwr("GND", 134.62+ox, 63.5)
    s.wire(q["7"], (q["7"][0], q["7"][1]+2.54)); s.wire(q["17"], (q["17"][0], q["17"][1]+2.54)); s.wire((q["7"][0], q["7"][1]+2.54), (q["17"][0], q["17"][1]+2.54)); s.pwr("GND", q["7"][0], q["7"][1]+2.54)
    x1 = q["16"][0]-7.62; s.wire(q["16"], (x1, q["16"][1])); s.wire(q["15"], (x1, q["15"][1])); s.wire((x1, q["15"][1]), (x1, 58.42)); s.pwr("V31", x1, 58.42)
    s.out(q["2"], f"STCK_{side}", "left"); s.out(q["1"], f"DIR_{side}", "left"); s.out(q["14"], "STBY", "left"); s.out(q["13"], "EN_FLT", "left"); s.out(q["11"], "VREF_MOT", "left")
    yo = q["12"][1]; xt = 73.66+ox; s.wire(q["12"], (xt, yo)); 
    a = s.place(roff, "R", xt, 114.3); s.wire((xt, yo), a["1"]); s.wire(a["2"], (xt, 137.16)); s.pwr("GND", xt, 137.16)
    xr = xt-17.78; s.wire((xt, yo), (xr, yo)); b = s.place(rc, "R", xr, 114.3); s.wire((xr, yo), b["1"]); c = s.place(cc, "C", xr, 127); s.wire(b["2"], c["1"]); s.wire(c["2"], (xr, 137.16)); s.pwr("GND", xr, 137.16); s.loc(f"TOFF_{side}", xr+2.54, yo)
    for k, o1, o2, se, r in (("A", "3", "5", "4", rs[0]), ("B", "10", "8", "9", rs[1])):
        s.out(q[o1], f"M{side}_{k}1", "right", 17.78); s.out(q[o2], f"M{side}_{k}2", "right", 17.78)
        yy = q[se][1]; xs_ = q[se][0]+(7.62 if k == "A" else 7.62); yb_ = 111.76 if k == "B" else 111.76
        xx = 154.94+ox if k == "A" else 134.62+ox
        s.wire(q[se], (xx, yy)); p = s.place(r, "R", xx, 114.3); s.wire((xx, yy), p["1"]); s.wire(p["2"], (xx, 120.65)); s.pwr("GND", xx, 120.65); s.loc(f"SENSE_{side}{k}", q[se][0]+1.27, yy)
    s.text("Step size at the rising edge of STBY, MODE1 = MODE2 = high (DIR, STCK):\n(0,1) = 1/8    (1,1) = 1/16    (1,0) = 1/64    (0,0) = 1/256\nHold DIR and STCK 1 us before and 100 us after the edge.", 19.05+ox, 158.75)
s.block("3  Current reference and shared lines", 15.24, 170.18, 203.2, 236.22)
r = s.place("R18", "R", 35.56, 190.5); s.pwr("V31", 35.56, 184.15); s.wire((35.56, 184.15), r["1"]); q = s.place("R19", "R", 35.56, 207.01); s.wire(r["2"], q["1"]); s.wire(q["2"], (35.56, 213.36)); s.pwr("GND", 35.56, 213.36)
s.wire((35.56, 198.12), (60.96, 198.12)); c = s.place("C25", "C", 50.8, 207.01); s.wire((50.8, 198.12), c["1"]); s.wire(c["2"], (50.8, 213.36)); s.pwr("GND", 50.8, 213.36); s.lab("VREF_MOT", 60.96, 198.12)
r = s.place("R20", "R", 101.6, 190.5); s.pwr("V31", 101.6, 184.15); s.wire((101.6, 184.15), r["1"]); c = s.place("C26", "C", 101.6, 207.01); s.wire(r["2"], c["1"]); s.wire(c["2"], (101.6, 213.36)); s.pwr("GND", 101.6, 213.36); s.wire((101.6, 198.12), (109.22, 198.12)); s.lab("EN_FLT", 109.22, 198.12)
c = s.place("C27", "C", 142.24, 207.01); s.wire((142.24, 198.12), c["1"]); s.wire(c["2"], (142.24, 213.36)); s.pwr("GND", 142.24, 213.36); s.wire((142.24, 198.12), (149.86, 198.12)); s.lab("STBY", 149.86, 198.12)
s.text("VREF = 3.10 V x 10 / 206 = 0.150 V. Peak coil current = VREF / 1.0 ohm = 150 mA (128 .. 173 mA with the comparator offset). Fixed off time about 37 us (47 k).", 19.05, 231.14)

# ------------------------------------------------------------------ front interface sheet
s = fr
s.block("1  J1 to FRONT", 15.24, 20.32, 187.96, 226.06)
J = s.place("J1", "DF40_50", 101.6, 99.06, r=(-10.16, -36.83), v=(-10.16, 38.1))
gl, gr = [], []
for n, net in sorted(J1.items(), key=lambda t: -t[0]):
    p = J[str(n)]; side = "left" if n % 2 else "right"; sg = -1 if n % 2 else 1
    if net == "GND": (gl if n % 2 else gr).append(p)
    else: s.out(p, "VBAT" if net == "VBAT_L" else net, side, 7.62)
for g, sg in ((gl, -1), (gr, 1)):
    for p in g: s.wire(p, (p[0]+sg*2.54, p[1]))
    for p in g: s.lab("GND", p[0]+sg*2.54, p[1], "left" if sg < 0 else "right", "passive")
s.text("Contact 49 is nearest the lens, contact 1 nearest the ear. Odd contacts are the upper row.\nThe order is the order of the traces on the flex, so the flex needs no crossings.\n0.3 A per contact: V31 and VBAT_L use two each.", 19.05, 160.02)
s.block("2  Camera clock", 195.58, 20.32, 393.7, 71.12)
s.lab("CAM_MCLK", 218.44, 48.26, "left"); s.wire((218.44, 48.26), (231.14, 48.26)); s.wire((231.14, 40.64), (231.14, 55.88))
for yy, r, n in ((40.64, "R27", "CAMR_MCLK"), (55.88, "R28", "CAML_MCLK")):
    p = s.place(r, "R", 246.38, yy, 90, r=(0, -2.54), v=(0, 2.54), just="center"); s.wire((231.14, yy), min(p.values())); s.wire(max(p.values()), (261.62, yy)); s.lab(n, 261.62, yy)
s.text("One clock for both eyes, series resistors at the source.\nV31 is 0.3 V above the camera I/O rail: inside its limit.", 297.18, 52.07)
s.block("3  IR LED safety driver", 195.58, 76.2, 393.7, 226.06)
Q = s.place("Q1", "NFET_DUAL", 322.58, 116.84, r=(-6.35, -8.89), v=(-6.35, 8.89))
rc = s.place("R32", "R", 353.06, Q["3"][1], 90, r=(0, -2.54), v=(0, 2.54), just="center"); s.wire(Q["3"], min(rc.values())); s.loc("IR_D2", 334.01, Q["3"][1]); s.wire(max(rc.values()), (363.22, Q["3"][1])); s.lab("IR_K", 363.22, Q["3"][1]); xm = 337.82; s.wire(Q["4"], (xm, Q["4"][1])); s.wire(Q["6"], (xm, Q["6"][1])); s.wire((xm, Q["4"][1]), (xm, Q["6"][1])); s.loc("IR_MID", xm+0.0, Q["4"][1])
s.wire(Q["1"], (331.47, Q["1"][1]), (331.47, Q["1"][1]+5.08)); s.pwr("GND", 331.47, Q["1"][1]+5.08)
yp = Q["2"][1]; s.lab("IR_PWM", 215.9, yp, "left"); s.wire((215.9, yp), Q["2"]); 
r = s.place("R21", "R", 299.72, 132.08); s.wire((299.72, yp), r["1"]); s.wire(r["2"], (299.72, 139.7)); s.pwr("GND", 299.72, 139.7)
yg = Q["5"][1]; xc = 231.14; s.wire((226.06, yp), (226.06, yg)); c = s.place("C28", "C", 236.22, yg, 90, r=(0, -3.81), v=(0, 3.81), just="center"); s.wire((226.06, yg), min(c.values()))
X = (251.46, yg); s.wire(max(c.values()), X); s.loc("PUMP", 242.57, yg)
D2 = s.place("D2", "D_Schottky", 262.89, yg, 180, r=(0, -2.54), v=(0, -5.08), just="center"); s.wire(X, D2["2"]); s.wire(D2["1"], Q["5"])
D1 = s.place("D1", "D_Schottky", 251.46, yg+10.16, 270, r=(-2.54, -1.27), v=(-2.54, 1.27), just="right")
s.wire(X, D1["1"]); s.wire(D1["2"], (251.46, yg+17.78)); s.pwr("GND", 251.46, yg+17.78)
for ref, sym, x in (("C29", "C", 279.4), ("R22", "R", 292.1)):
    p = s.place(ref, sym, x, yg-10.16); s.wire((x, yg), p["2"]); s.wire(p["1"], (x, yg-17.78))
s.wire((279.4, yg-17.78), (292.1, yg-17.78)); s.wire((292.1, yg-17.78), (299.72, yg-17.78), (299.72, yg-15.24)); s.pwr("GND", 299.72, yg-15.24)
s.loc("IR_G2", 299.72, yg)
s.text("Two FETs in series. The pin drives G1 directly and G2 through a charge pump (C28, D1, D2, C29).\nThe LEDs light only while the pin keeps switching at 20 kHz or more.\n   pin stuck high:  dark after 1.3 ms typical, 2.3 ms worst corner\n   pin stuck low:   dark at once\n   reset, pin floating:  R21 holds G1 low\nSimulated in ngspice over 27 corners (sim/analysis/ir_driver.py), not yet measured.", 199.39, 185.42)
s.text("LED current is set on FRONT: 220 ohm per LED from V31, plus R32 here: 6.1 mA each, 24 mA for all four.\nR32 limits one LED to about 90 mA if its own resistor is shorted.", 199.39, 210.82)
write_all(d, ROOT)
