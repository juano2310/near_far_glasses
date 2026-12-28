#!/usr/bin/env python3
"""Writes the FRONT schematic: cover, cameras, sensors and light, connector and motion"""
import pathlib
from parts import P
from nfsch import *
from j1map import PIN as J1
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
L.add("DRV5032_X2SON", mk_symbol("DRV5032_X2SON", "U", [("1", "VCC", "power_in")], [("4", "OUT", "output"), ("3", "NC", "no_connect")], bottom=[("2", "GND", "power_in"), ("5", "EP", "passive")], width=15.24, desc="Hall switch"))
L.add("MOTOR_4", mk_symbol("MOTOR_4", "J", [("1", "A1", "passive"), ("2", "A2", "passive"), ("3", "B1", "passive"), ("4", "B2", "passive")], [], width=10.16, desc="Stepper solder pads"))
L.add("CELL", mk_symbol("CELL", "BT", [], [("1", "+", "passive"), ("2", "-", "passive")], width=7.62, desc="Cell wire pads"))
L.add("DF40_50P", mk_symbol("DF40_50P", "J", [(str(n), str(n), "passive") for n in range(49, 0, -2)]+[None, ("MP", "MP", "passive")], [(str(n), str(n), "passive") for n in range(50, 0, -2)], width=20.32, desc="50 way board-to-board header"))
d = Design("front", L, P, "Near Far FRONT", "2026-12-27", ("Two-layer polyimide flex behind the lenses, 0.12 mm", "Black coverlay, white legend, ENIG"))
root = d.sheet("Cover", "front.kicad_sch", "A4"); cn = d.sheet("Connector, motion, left cell", "connector.kicad_sch", "A3"); cam = d.sheet("Eye cameras", "cameras.kicad_sch", "A3"); se = d.sheet("Depth sensor, IR light", "sensors.kicad_sch", "A3")
s = root
s.text("NEAR FAR FRONT", 20.32, 27.94, 5, True); s.text("Flex circuit behind the lenses: eye cameras, IR light, depth sensor, motors, Hall sensors, left cell. Rev A.", 20.32, 34.29, 2)
for ch, x, t in ((cn, 20.32, "J1 to CORE, stepper pads,\nHall sensors, left cell\nwith its fuse, test pads"), (cam, 106.68, "Two Himax HM01B0 modules\non board-to-board receptacles,\n4-bit mode"), (se, 193.04, "VL53L5CX at the bridge,\nfour 850 nm LEDs")):
    s.sheet_symbol(ch, x, 48.26, 66.04, 35.56, ch.idx+1); s.text(t, x+2.54, 63.5, 1.27)
s.block("How it folds", 20.32, 99.06, 276.86, 160.02)
s.text("Seen from the front, flat. The right temple is at negative x.\n"
       "Temple tails: 90 deg back at x = +-66, inside radius 1.2 mm or more. They droop 13 deg, because the front leans and the temples are level.\n"
       "Camera flaps: 53.4 deg back about a 45 deg line. After the fold the receptacle looks along the axis of the camera.\n"
       "The front copper of the right tail then looks outwards and meets J1 on the medial face of CORE.\n"
       "Everything is folded once, at assembly. No trace carries a via within 2 mm of a temple fold.\n\n"
       "Rear face: camera receptacles and LEDs only. All other parts sit on the front face.", 24.13, 140.97)
# ---- connector sheet
s = cn
s.block("1  J1 to CORE", 15.24, 20.32, 187.96, 177.8)
J = s.place("J1", "DF40_50P", 101.6, 96.52, r=(-10.16, -39.37), v=(-10.16, 40.64))
for n, net in J1.items():
    p = J[str(n)]; side = "left" if n % 2 else "right"
    if net == "GND": s.wire(p, (p[0]+(-2.54 if n % 2 else 2.54), p[1])); s.lab("GND", p[0]+(-2.54 if n % 2 else 2.54), p[1], side, "passive")
    else: s.out(p, net, side, 7.62)
s.wire(J["MP"], (J["MP"][0]-2.54, J["MP"][1])); s.lab("GND", J["MP"][0]-2.54, J["MP"][1], "left", "passive")
s.text("Contact numbers match J1 on CORE one to one.\nContact 49 is nearest the fold, contact 1 nearest the ear.", 19.05, 165.1)
for i, n in enumerate(("V31", "V28", "V15", "GND")):
    x = 127+i*12.7
    if n == "GND": s.wire((x, 160.02), (x, 165.1)); s.pwr("GND", x, 165.1); s.flag(x, 160.02)
    else: s.wire((x, 160.02), (x, 165.1)); s.pwr(n, x, 160.02); s.flag(x, 165.1, 180)
s.block("2  Stepper motors", 195.58, 20.32, 297.18, 93.98)
for r, y, sd, nm in (("J4", 40.64, "R", "right eye"), ("J5", 71.12, "L", "left eye")):
    m = s.place(r, "MOTOR_4", 254, y, r=(-5.08, -7.62), v=(-5.08, 7.62)); s.text(nm, 264.16, y, 1.27)
    for k, q in (("1", "A1"), ("2", "A2"), ("3", "B1"), ("4", "B2")): s.out(m[k], f"M{sd}_{q}", "left", 7.62)
s.block("3  Hall sensors, home flags", 195.58, 99.06, 297.18, 177.8)
for u, c, y, n in (("U2", "C12", 119.38, "HALL_R"), ("U3", "C13", 154.94, "HALL_L")):
    q = s.place(u, "DRV5032_X2SON", 251.46, y, r=(-7.62, -6.35), v=(3.81, 6.35)); v = q["1"]
    s.wire(v, (223.52, v[1])); s.wire((223.52, v[1]), (223.52, v[1]-2.54)); s.pwr("V31", 223.52, v[1]-2.54); cc = s.place(c, "C", 223.52, v[1]+6.35, r=(-1.905, -1.27), v=(-1.905, 1.27), just="right"); s.wire((223.52, v[1]), cc["1"]); s.wire(cc["2"], (223.52, v[1]+12.7)); s.pwr("GND", 223.52, v[1]+12.7)
    s.wire(q["2"], (q["2"][0], q["2"][1]+2.54)); s.wire(q["5"], (q["5"][0], q["5"][1]+2.54)); s.wire((q["2"][0], q["2"][1]+2.54), (q["5"][0], q["5"][1]+2.54)); s.pwr("GND", q["2"][0], q["2"][1]+2.54); s.out(q["4"], n, "right", 7.62); s.nc(q["3"])
s.text("Low while the magnet is near: the far part of the travel.", 199.39, 173.99)
s.block("4  Left cell", 304.8, 20.32, 398.78, 93.98)
b = s.place("BT1", "CELL", 314.96, 50.8, r=(-3.81, -6.35), v=(-3.81, 7.62)); f = s.place("F1", "Polyfuse", 340.36, b["1"][1], 90, r=(0, -3.302), v=(0, 3.302), just="center"); fl, fr = min(f.values()), max(f.values())
s.wire(b["1"], fl); s.loc("CELL_L", 326.39, b["1"][1]); s.wire(fr, (353.06, b["1"][1])); s.lab("VBAT_L", 353.06, b["1"][1]); s.wire(b["2"], (328.93, b["2"][1]), (328.93, b["2"][1]+3.81)); s.pwr("GND", 328.93, b["2"][1]+3.81)
for i, c in enumerate(("C16", "C17", "C18", "C19")):
    cc = s.place(c, "C", 326.39+i*15.24, 74.93); s.wire((326.39+i*15.24, 68.58), cc["1"]); s.wire(cc["2"], (326.39+i*15.24, 80.01))
s.wire((326.39, 68.58), (372.11, 68.58)); s.wire((326.39, 80.01), (372.11, 80.01)); s.lab("VBAT_L", 326.39, 68.58, "left"); s.pwr("GND", 326.39, 80.01)
for x in (341.63, 356.87): s.dot(x, 68.58); s.dot(x, 80.01)
s.text("Cells in parallel, the fuse limits what one can push into the other. Bring them\nwithin 20 mV first. C16, C17 at J1; C18, C19 at the left fold.", 308.61, 91.44)
s.block("5  Test pads", 304.8, 99.06, 398.78, 177.8)
for i, n in enumerate(("V31", "V28", "V15", "GND")):
    x = 317.5+i*20.32; p = s.place(f"TP{i+1}", "TestPoint", x, 129.54, r=(-2.54, -5.08), show_value=False)["1"]; s.wire(p, (x, 135.89))
    s.pwr("GND", x, 135.89) if n == "GND" else s.lab(n, x, 135.89, "down", "passive")
# ---- cameras
s = cam
for ref, sd, ox, bus, caps in (("J2", "R", 0, ("SCL0", "SDA0"), ("C1", "C2", "C6", "C23", "C24", "C3", "C4", "C25")), ("J3", "L", 193.04, ("SCL1", "SDA1"), ("C5", "C8", "C10", "C20", "C21", "C7", "C9", "C22"))):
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
    s.bank(caps[:5], 33.02+ox, 132.08, "V28", 16.51); s.bank(caps[5:], 127+ox, 132.08, "V15", 16.51)
    s.text("The last two of V28 and the last one of V15 sit on the flap, 1 mm from their pins. The others stand in the end piece.\nI2C address 0x24 on both modules, so each has its own bus.\nD4..D7 and INT are not used: register 0x3059 = 0x42 selects the 4-bit bus.\nI/O rail 2.8 V. The module is rolled 33 deg further than the first pose (SPEC log).", 19.05+ox, 180.34)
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
s.text("6.1 mA per LED while IR_K is pulled low through 15 ohm on CORE.\nLEDs on the rear face, resistors opposite on the front face.\nAnode up: V31 -> resistor -> LED -> IR_K.", 224.79, 111.76)
write_all(d, ROOT)
