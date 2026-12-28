#!/usr/bin/env python3
"""Writes the FRONT schematic: cover, cameras, sensors and light, connector and motion"""
import pathlib
from parts import P
from nfsch import *
from j1map import PIN as J1_
UNUSED = {"HALL_R", "HALL_L", "MR_B1", "MR_B2", "ML_A1", "ML_A2", "ML_B1", "ML_B2"}; J1 = {k: ("MR_A1" if n == "MR_A1" else n) for k, n in J1_.items()}
ROOT = pathlib.Path(__file__).resolve().parents[1]
L = Lib("nf")
for n in ("R", "C", "LED", "Polyfuse"): L.copy("Device", n)
L.copy("power", "PWR_FLAG"); L.copy("Connector", "TestPoint")
for n in ("V31", "V28", "V15"): L.add(n, power_symbol(n))
L.add("GND", power_symbol("GND", "gnd"))
CAM = ["AGND", "AVDD28", "DGND", "TRIG", "FVLD", "LVLD", "SCL", "SDA", "INT", "DGND", "IOVDD", "DVDD15", "DGND", "MCLK", "DGND", "PCLK", "D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7"]
L.add("HM01B0_FT870", mk_symbol("HM01B0_FT870", "J",
    [("2", "AVDD28", "passive"), ("11", "IOVDD", "passive"), ("12", "DVDD15", "passive"), None, ("7", "SCL", "passive"), ("8", "SDA", "passive"), None, ("14", "MCLK", "passive"), ("4", "TRIG", "passive"), None, ("1", "AGND", "passive"), ("3", "DGND", "passive"), ("10", "DGND", "passive"), ("13", "DGND", "passive"), ("15", "DGND", "passive")],
    [("16", "PCLK", "passive"), ("5", "FVLD", "passive"), ("6", "LVLD", "passive"), None, ("17", "D0", "passive"), ("18", "D1", "passive"), ("19", "D2", "passive"), ("20", "D3", "passive"), None, ("21", "D4", "passive"), ("22", "D5", "passive"), ("23", "D6", "passive"), ("24", "D7", "passive"), ("9", "INT", "passive"), ("MP", "MP", "passive")], width=25.4, desc="Receptacle for the Himax HM01B0-MNA-00FT870 module"))
L.add("VL53L5CX", mk_symbol("VL53L5CX", "U",
    [(["B1", "B7"], "AVDD", "power_in"), ("A4", "IOVDD", "power_in"), None, ("C4", "SCL", "input"), ("C3", "SDA", "bidirectional"), None, ("A5", "LPn", "input"), ("A3", "INT", "open_collector"), ("A1", "I2C_RST", "input")],
    [("C2", "RSVD6", "open_collector"), ("C5", "RSVD5", "no_connect"), None, (["A2", "A6", "A7", "C6"], "RSVD to GND", "passive"), (["C1", "C7"], "GND", "power_in"), ("B4", "THERMAL", "power_in")], width=27.94, desc="8x8 zone depth sensor"))
L.add("LC_CELL", mk_symbol("LC_CELL", "J", [("1", "A", "passive"), ("2", "B", "passive")], [], width=10.16, desc="Contacts of a liquid crystal cell"))
L.add("CELL", mk_symbol("CELL", "BT", [], [("1", "+", "passive"), ("2", "-", "passive")], width=7.62, desc="Cell wire pads"))
L.add("DF40_50P", mk_symbol("DF40_50P", "J", [(str(n), str(n), "passive") for n in range(49, 0, -2)]+[None, ("MP", "MP", "passive")], [(str(n), str(n), "passive") for n in range(50, 0, -2)], width=20.32, desc="50 way board-to-board header"))
d = Design("front", L, P, "Near Far FRONT Rev B", "2026-12-27", ("Two-layer polyimide flex for the thin frame, 0.09 mm", "Black coverlay, white legend, ENIG"))
root = d.sheet("Cover", "front.kicad_sch", "A4"); cn = d.sheet("Connector, liquid crystal, left cell", "connector.kicad_sch", "A3"); cam = d.sheet("Eye cameras", "cameras.kicad_sch", "A3"); se = d.sheet("Depth sensor, IR light", "sensors.kicad_sch", "A3")
s = root
s.text("NEAR FAR FRONT", 20.32, 27.94, 5, True); s.text("Flex circuit of the thin frame: eye cameras, IR light, depth sensor, liquid crystal cells, left battery cell. Rev B.", 20.32, 34.29, 2)
for ch, x, t in ((cn, 20.32, "J1 to CORE, contacts of the\nliquid crystal cells, left\nbattery cell with its fuse"), (cam, 106.68, "Two Himax HM01B0 modules\non board-to-board receptacles,\n4-bit mode"), (se, 193.04, "VL53L5CX at the bridge,\nfour 850 nm LEDs")):
    s.sheet_symbol(ch, x, 48.26, 66.04, 35.56, ch.idx+1); s.text(t, x+2.54, 63.5, 1.27)
s.block("How it folds", 20.32, 99.06, 276.86, 160.02)
s.text("Seen from the front, flat. The right temple is at negative x.\n"
       "Temple tails: bent back at x = +-63.5, then through the axis of the hinge. This piece moves every time the glasses are folded:\n"
       "no vias, no parts, no stiffener, traces at a right angle to the axis.\n"
       "Camera flaps: 65 deg back about a line beside the lens. LED branches: a step of 2 mm back through the rear plate.\n"
       "CORE is the board of Rev A. Its right stepper driver makes the square wave for the cells; the contacts of the motors and Hall sensors stay open.\n\n"
       "Rear face: camera receptacles, their capacitors, LEDs and their resistors. All other parts sit on the front face.", 24.13, 140.97)
# ---- connector sheet
s = cn
s.block("1  J1 to CORE", 15.24, 20.32, 187.96, 177.8)
J = s.place("J1", "DF40_50P", 101.6, 96.52, r=(-10.16, -39.37), v=(-10.16, 40.64))
for n, net in J1.items():
    p = J[str(n)]; side = "left" if n % 2 else "right"
    if net in UNUSED: s.nc(p)
    elif net == "GND": s.wire(p, (p[0]+(-2.54 if n % 2 else 2.54), p[1])); s.lab("GND", p[0]+(-2.54 if n % 2 else 2.54), p[1], side, "passive")
    else: s.out(p, net, side, 7.62)
s.wire(J["MP"], (J["MP"][0]-2.54, J["MP"][1])); s.lab("GND", J["MP"][0]-2.54, J["MP"][1], "left", "passive")
s.text("Contact numbers match J1 on CORE one to one.\nContact 49 is nearest the fold, contact 1 nearest the ear.", 19.05, 165.1)
for i, n in enumerate(("V31", "V28", "V15", "GND")):
    x = 127+i*12.7
    if n == "GND": s.wire((x, 160.02), (x, 165.1)); s.pwr("GND", x, 165.1); s.flag(x, 160.02)
    else: s.wire((x, 160.02), (x, 165.1)); s.pwr(n, x, 160.02); s.flag(x, 165.1, 180)
s.block("2  Liquid crystal cells", 195.58, 20.32, 297.18, 177.8)
for i, (r_, a_, b_) in enumerate((("R9", "MR_A2", "LC_B"), ("R10", "MR_A1", "LC_A"))):
    y = 45.72+i*15.24; q = s.place(r_, "R", 236.22, y, 90, r=(0, -2.54), v=(0, 2.54), just="center"); l, r2 = min(q.values()), max(q.values())
    s.wire(l, (223.52, y)); s.lab(a_, 223.52, y, "left", "passive"); s.wire(r2, (254, y)); s.lab(b_, 254, y, "right", "passive")
q = s.place("C28", "C", 256.54, 86.36); s.wire(q["1"], (256.54, 78.74)); s.lab("LC_A", 256.54, 78.74, "up"); s.wire(q["2"], (256.54, 93.98)); s.lab("LC_B", 256.54, 93.98, "down")
q = s.place("R11", "R", 236.22, 86.36); s.wire(q["1"], (236.22, 78.74)); s.lab("LC_A", 236.22, 78.74, "up"); s.wire(q["2"], (236.22, 93.98)); s.lab("LC_B", 236.22, 93.98, "down")
for r_, y, nm in (("J4", 113.03, "right eye"), ("J5", 135.89, "left eye")):
    m = s.place(r_, "LC_CELL", 254, y, r=(-5.08, -5.08), v=(-5.08, 5.08)); s.text(nm, 264.16, y, 1.27); s.out(m["1"], "LC_A", "left", 7.62); s.out(m["2"], "LC_B", "left", 7.62)
s.text("MR_A1 and MR_A2 are bridge A of the right STSPIN220 on CORE: a square wave of plus and minus\nthe battery voltage, 1 kHz. Both cells in parallel. A short in a cell draws 10 mA, no more.", 199.39, 168.91)
s.block("3  Left battery cell", 304.8, 20.32, 398.78, 93.98)
b = s.place("BT1", "CELL", 314.96, 50.8, r=(-3.81, -6.35), v=(-3.81, 7.62)); f = s.place("F1", "Polyfuse", 340.36, b["1"][1], 90, r=(0, -3.302), v=(0, 3.302), just="center"); fl, fr = min(f.values()), max(f.values())
s.wire(b["1"], fl); s.loc("CELL_L", 326.39, b["1"][1]); s.wire(fr, (353.06, b["1"][1])); s.lab("VBAT_L", 353.06, b["1"][1]); s.wire(b["2"], (328.93, b["2"][1]), (328.93, b["2"][1]+3.81)); s.pwr("GND", 328.93, b["2"][1]+3.81)
for i, c in enumerate(("C16", "C17")):
    cc = s.place(c, "C", 326.39+i*15.24, 74.93); s.wire((326.39+i*15.24, 68.58), cc["1"]); s.wire(cc["2"], (326.39+i*15.24, 80.01))
s.wire((326.39, 68.58), (341.63, 68.58)); s.wire((326.39, 80.01), (341.63, 80.01)); s.lab("VBAT_L", 326.39, 68.58, "left"); s.pwr("GND", 326.39, 80.01)
s.text("Cells in parallel, the fuse limits what one can push into the other. Bring them\nwithin 20 mV first. C16, C17 at J1.", 308.61, 91.44)
# ---- cameras
s = cam
for ref, sd, ox, bus, caps in (("J2", "R", 0, ("SCL0", "SDA0"), ("C1", "C20", "C21", "C23", "C3", "C22")), ("J3", "L", 193.04, ("SCL1", "SDA1"), ("C5", "C24", "C25", "C27", "C7", "C26"))):
    s.block(f'{1 if sd == "R" else 2}  {"Right" if sd == "R" else "Left"} eye camera', 15.24+ox, 20.32, 201.93+ox, 190.5)
    q = s.place(ref, "HM01B0_FT870", 105.41+ox, 71.12, r=(-12.7, -21.59), v=(-12.7, 22.86))
    for k in ("2", "11"): s.out(q[k], "V28", "left", 5.08, "passive")
    s.out(q["12"], "V15", "left", 5.08, "passive"); s.out(q["7"], bus[0], "left"); s.out(q["8"], bus[1], "left"); s.out(q["14"], f"CAM{sd}_MCLK", "left"); s.out(q["4"], f"CAM{sd}_TRIG", "left")
    xg = q["1"][0]-10.16
    for k in ("1", "3", "10", "13", "15"): s.wire(q[k], (xg, q[k][1]))
    s.wire((xg, q["1"][1]), (xg, q["15"][1]+3.81)); s.pwr("GND", xg, q["15"][1]+3.81)
    for k, n in (("16", "PCLK"), ("5", "FVLD"), ("6", "LVLD"), ("17", "D0"), ("18", "D1"), ("19", "D2"), ("20", "D3")): s.out(q[k], f"CAM{sd}_{n}", "right", 7.62)
    for k in ("21", "22", "23", "24", "9"): s.nc(q[k])
    s.wire(q["MP"], (q["MP"][0]+5.08, q["MP"][1]), (q["MP"][0]+5.08, q["MP"][1]+3.81)); s.pwr("GND", q["MP"][0]+5.08, q["MP"][1]+3.81)
    s.bank(caps[:4], 33.02+ox, 132.08, "V28", 16.51); s.bank(caps[4:], 127+ox, 132.08, "V15", 16.51)
    s.text("The small ones sit on the flap, 1 mm from their pins. The 4.7 uF stand at J1 (right) and in the end piece (left).\nI2C address 0x24 on both modules, so each has its own bus.\nD4..D7 and INT are not used: register 0x3059 = 0x42 selects the 4-bit bus.\nI/O rail 2.8 V. Module behind the outer rim, tail up (docs/rev_b.md).", 19.05+ox, 180.34)
# ---- sensors
s = se
s.block("1  Depth sensor", 15.24, 20.32, 215.9, 144.78)
q = s.place("U1", "VL53L5CX", 121.92, 71.12, r=(-13.97, -13.97), v=(-13.97, 15.24))
for k in ("B1", "A4"): s.wire(q[k], (93.98, q[k][1]))
s.wire((93.98, q["B1"][1]), (93.98, q["A4"][1])); s.wire((93.98, q["B1"][1]), (93.98, q["B1"][1]-5.08)); s.pwr("V31", 93.98, q["B1"][1]-5.08)
s.out(q["C4"], "SCL0", "left"); s.out(q["C3"], "SDA0", "left"); s.out(q["A5"], "TOF_LPN", "left"); s.out(q["A3"], "TOF_INT", "left"); s.out(q["A1"], "TOF_RST", "left"); s.out(q["C2"], "TOF_IO", "right"); s.nc(q["C5"])
xg = q["A2"][0]+7.62
for k in ("A2", "C1", "B4"): s.wire(q[k], (xg, q[k][1]))
s.wire((xg, q["A2"][1]), (xg, q["B4"][1]+3.81)); s.pwr("GND", xg, q["B4"][1]+3.81)
s.bank(["C11", "C15", "C14"], 30.48, 60.96, "V31", 15.24)
for i, (r, n, up) in enumerate((("R5", "TOF_LPN", True), ("R6", "TOF_INT", True), ("R7", "TOF_IO", True), ("R8", "TOF_RST", False))):
    x = 40.64+i*27.94; p = s.place(r, "R", x, 116.84)
    if up: s.pwr("V31", x, 110.49); s.wire((x, 110.49), p["1"]); s.wire(p["2"], (x, 123.19)); s.lab(n, x, 123.19, "down")
    else: s.wire((x, 110.49), p["1"]); s.lab(n, x, 110.49, "up"); s.wire(p["2"], (x, 123.19)); s.pwr("GND", x, 123.19)
s.text("I/O at 3.1 V, bus pulled up to 2.8 V on CORE (V28: needs CAM_EN).", 147.32, 128.27) if False else s.text("I/O at 3.1 V. The bus is pulled up to V28 on CORE, so CAM_EN must be on.", 19.05, 140.97)
s.block("2  IR light, 850 nm", 220.98, 20.32, 398.78, 144.78)
for i, (r, dd, t) in enumerate((("R1", "D1", "right, upper"), ("R2", "D2", "right, lower"), ("R3", "D3", "left, upper"), ("R4", "D4", "left, lower"))):
    x = 241.3+i*38.1; p = s.place(r, "R", x, 55.88); s.pwr("V31", x, 45.72); s.wire((x, 45.72), p["1"]); l = s.place(dd, "LED", x, 73.66, 90, r=(2.54, -1.27), v=(2.54, 1.27), just="right"); ys = sorted(l.values(), key=lambda a: a[1])
    s.wire(p["2"], ys[0]); s.wire(ys[1], (x, 88.9)); s.text(t, x-5.08, 40.64)
s.wire((241.3, 88.9), (355.6, 88.9)); s.wire((355.6, 88.9), (363.22, 88.9)); s.lab("IR_K", 363.22, 88.9)
s.text("6.1 mA per LED while IR_K is pulled low through 15 ohm on CORE.\nLEDs and resistors on the rear face of the two branches.\nAnode up: V31 -> resistor -> LED -> IR_K.", 224.79, 111.76)
write_all(d, ROOT)
