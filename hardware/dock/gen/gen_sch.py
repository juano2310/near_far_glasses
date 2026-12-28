#!/usr/bin/env python3
"""Writes ../dock.kicad_sch (KiCad 7). Symbols come from the installed KiCad library and are embedded."""
import re, uuid, pathlib
from parts import PARTS
ROOT = pathlib.Path(__file__).resolve().parent.parent
NS = uuid.UUID("7d5a3c52-0000-4000-8000-0000000d0c01")
_n = [0]
def U(tag=None):
    _n[0] += 1
    return str(uuid.uuid5(NS, tag or f"u{_n[0]}"))
def raw(lib, name):
    s = open(f"/usr/share/kicad/symbols/{lib}.kicad_sym").read(); i = s.index(f'(symbol "{name}"'); d = 0
    for j in range(i, len(s)):
        d += (s[j] == '(') - (s[j] == ')')
        if d == 0: return s[i:j+1]
def symbol(lib, name):
    t = raw(lib, name); m = re.search(r'\(extends "([^"]+)"\)', t)
    if m:   # flatten: parent graphics, child properties
        par = m.group(1); p = raw(lib, par)
        props = "".join(re.findall(r'\(property .*?\n    \)', t, re.S))
        body = p[p.index(f'(symbol "{par}_'):]
        head = p[:p.index("(property")]
        t = head + props + body
        t = t.replace(f'"{par}', f'"{name}')
    return t.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)
def pins(lib, name):
    t = symbol(lib, name)
    return {m.group(3): (float(m.group(1)), float(m.group(2))) for m in
            re.finditer(r'\(pin \w+ \w+ \(at ([-\d.]+) ([-\d.]+) [\d.]+\) .*?\(number "([^"]*)"', t, re.S)}
libs, items, ROOTUUID = {}, [], U("root")
def rot(x, y, a):
    x, y = x, -y            # symbol y up -> sheet y down
    for _ in range(int(a)//90 % 4): x, y = y, -x
    return x, y
def place(ref, lib, name, x, y, a=0, value=None, rpos=None, vpos=None, just="left", mirror=False):
    libs.setdefault((lib, name), symbol(lib, name))
    P = PARTS.get(ref); val = value or P[0]
    rx, ry = rpos or (2.54, -1.27); vx, vy = vpos or (2.54, 1.27)
    hid = " hide" if ref.startswith("#") else ""
    ta = a if a in (0, 90) else (a-180) % 180
    def prop(k, v, i, px, py, extra=""):
        return f'(property "{k}" "{v}" (at {px:.3f} {py:.3f} {90 if a in (90,270) else 0}) (effects (font (size 1.27 1.27)) (justify {just}){extra}))'
    pr = prop("Reference", ref, 0, x+rx, y+ry, hid) + prop("Value", val, 1, x+vx, y+vy, "" if lib != "power" or name == "GND" else "")
    if P:
        pr += prop("Footprint", P[1], 2, x, y, " hide") + prop("Datasheet", "", 3, x, y, " hide")
        pr += prop("Manufacturer", P[2], 4, x, y, " hide") + prop("MPN", P[3], 5, x, y, " hide")
    pn = pins(lib, name)
    items.append(f'(symbol (lib_id "{lib}:{name}") (at {x} {y} {a}){" (mirror y)" if mirror else ""} (unit 1) (in_bom {"yes" if P else "no"}) (on_board yes) (dnp no) (uuid {U("sym"+ref)}) {pr}'
        + "".join(f'(pin "{k}" (uuid {U()}))' for k in pn)
        + f'(instances (project "dock" (path "/{ROOTUUID}" (reference "{ref}") (unit 1)))))')
    out = {}
    for k, (px, py) in pn.items():
        dx, dy = rot(px, py, a)
        if mirror: dx = -dx
        out[k] = (round(x+dx, 3), round(y+dy, 3))
    return out
WIRES = []
def wire(*pts):
    WIRES.extend((a, b) for a, b in zip(pts, pts[1:]) if a != b)
def emit_wires(nodes):
    """KiCad wants a wire to end at every junction: cut the segments there"""
    for a, b in WIRES:
        cut = [n for n in nodes if min(a[0], b[0]) <= n[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= n[1] <= max(a[1], b[1])
               and (a[0] == b[0] or a[1] == b[1]) and n not in (a, b)]
        seq = [a] + sorted(set(cut), key=lambda n: abs(n[0]-a[0])+abs(n[1]-a[1])) + [b]
        for a_, b_ in zip(seq, seq[1:]): _wire(a_, b_)
def _wire(a, b): items.append(f'(wire (pts (xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})) (stroke (width 0) (type default)) (uuid {U()}))')
JN = []
def junction(x, y): JN.append((x, y)); items.append(f'(junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid {U()}))')
def label(t, x, y, a=0, just="left bottom"): items.append(f'(label "{t}" (at {x} {y} {a}) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {U()}))')
def nc(p): items.append(f'(no_connect (at {p[0]} {p[1]}) (uuid {U()}))')
def text(t, x, y, s=1.5, b=False): items.append(f'(text "{t}" (at {x} {y} 0) (effects (font (size {s} {s}){" bold" if b else ""}) (justify left bottom)) (uuid {U()}))')
def rect(x1, y1, x2, y2): items.append(f'(rectangle (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0) (type dash)) (fill (type none)) (uuid {U()}))')
_g = [0]
def gnd(x, y):
    _g[0] += 1; place(f"#PWR0{_g[0]}", "power", "GND", x, y, 0, "GND", (0, 6.35), (0, 3.81), "left" if False else "right")

# ---- 1 USB-C receptacle
text("1  USB-C receptacle, 5 V sink", 25.4, 33.02, 2, True)
J = place("J1", "Connector", "USB_C_Receptacle_USB2.0_16P", 48.26, 66.04, 0, rpos=(-10.16, -20.32), vpos=(-2.54, -20.32))
vb = J["A4"]; wire(vb, (93.98, vb[1])); label("VBUS_IN", 67.31, vb[1])
for p, n in (("A5", "CC1"), ("B5", "CC2")):
    wire(J[p], (71.12, J[p][1])); label(n, 66.04, J[p][1])
for a, b, n in (("A7", "B7", "USB_D-"), ("A6", "B6", "USB_D+")):
    wire(J[a], (66.04, J[a][1]), (66.04, J[b][1]), J[b]); junction(66.04, J[b][1] if n == "USB_D-" else J[a][1])
yd, yp = J["B7"][1], J["A6"][1]
wire((66.04, yd), (76.2, yd)); label("USB_D-", 67.31, yd); wire((66.04, yp), (76.2, yp)); label("USB_D+", 67.31, yp)
nc(J["A8"]); nc(J["B8"])
gy = J["A1"][1]; wire(J["A1"], (48.26, gy+2.54)); wire(J["S1"], (J["S1"][0], gy+2.54), (48.26, gy+2.54)); junction(48.26, gy+2.54); gnd(48.26, gy+2.54)
f = [0]
def flag(x, y): f[0] += 1; place(f"#FLG0{f[0]}", "power", "PWR_FLAG", x, y, 0, "PWR_FLAG", (0, -5), (0, -3.81), "left")
wire((J["S1"][0], gy+2.54), (30.48, gy+2.54)); junction(J["S1"][0], gy+2.54); flag(30.48, gy+2.54)
# ---- CC pull-downs
text("CC pull-downs: ask any source for 5 V", 25.4, 106.68, 1.5)
for i, (r, n) in enumerate((("R1", "CC1"), ("R2", "CC2"))):
    x = 35.56 + i*20.32; p = place(r, "Device", "R", x, 118.11)
    wire((x, 111.76), p["1"]); label(n, x, 111.76); wire(p["2"], (x, 124.46)); gnd(x, 124.46)
# ---- 2 fuse, LED
text("2  Fuse and power LED", 88.9, 33.02, 2, True)
F = place("F1", "Device", "Polyfuse", 97.79, vb[1], 90, rpos=(-2.54, -5.08), vpos=(5.08, -5.08), just="right")
Fl, Fr = (F["1"], F["2"]) if F["1"][0] < F["2"][0] else (F["2"], F["1"])
wire((93.98, vb[1]), Fl); flag(81.28, vb[1]); junction(81.28, vb[1])
wire(Fr, (147.32, vb[1])); label("VBUS", 104.14, vb[1])
C = place("C1", "Device", "C", 113.03, 59.69); wire((113.03, vb[1]), C["1"]); junction(113.03, vb[1]); wire(C["2"], (113.03, 66.04)); gnd(113.03, 66.04)
R = place("R3", "Device", "R", 128.27, 57.15); wire((128.27, vb[1]), R["1"]); junction(128.27, vb[1])
L = place("D1", "Device", "LED", 128.27, 67.31, 90, rpos=(5.08, 1.27), vpos=(5.08, -1.27), just="right"); wire(R["2"], L["2"]); wire(L["1"], (128.27, 73.66)); gnd(128.27, 73.66)
flag(139.7, vb[1]); junction(139.7, vb[1])
text("LED sits after the fuse: it goes out when a contact is shorted", 88.9, 85.09, 1.27)
# ---- 3 ESD
text("3  ESD, flow-through", 88.9, 93.98, 2, True)
S = place("U1", "Power_Protection", "USBLC6-2SC6", 114.3, 114.3, rpos=(2.54, -6.35), vpos=(2.54, 7.62))
wire(S["5"], (114.3, 104.14)); label("VBUS", 114.3, 104.14)
wire(S["2"], (114.3, 124.46)); gnd(114.3, 124.46)
for a, b, n in (("1", "6", "USB_D+"), ("3", "4", "USB_D-")):
    wire((96.52, S[a][1]), S[a]); label(n, 96.52, S[a][1]); wire(S[b], (132.08, S[b][1])); label(n, 124.46, S[b][1])
# ---- 4 contacts
text("4  Spring contacts to CORE", 157.48, 33.02, 2, True)
for i, (r, n) in enumerate((("P1", "VBUS"), ("P2", "USB_D-"), ("P3", "USB_D+"), ("P4", "GND"))):
    y = vb[1] + i*10.16
    p = place(r, "Connector", "Conn_01x01_Pin", 180.34, y, 180, rpos=(2.54, 0), vpos=(8.89, 0), just="right")["1"]
    if n == "GND": wire((166.37, y+2.54), (166.37, y), p); gnd(166.37, y+2.54)
    elif n == "VBUS": wire((147.32, y), p)
    else: wire((166.37, y), p); label(n, 166.37, y)
text("2.54 mm pitch. Supply pins at the two ends:\\na row that lands one or two pitches off leaves\\none of them open, so no supply current can\\nflow through a data line.", 157.48, 99.06, 1.27)
text("Working height 4.3 mm from this board to the pads on CORE", 157.48, 104.14, 1.27)
text("Current: the charger on CORE takes about 200 mA. Fuse 0.5 A hold, 1 A trip,\\n0.7 ohm after a trip: 0.14 V lost at 200 mA.", 157.48, 114.3, 1.27)

emit_wires(JN)
sheet = f"""(kicad_sch (version 20230121) (generator near_far_dock)
(uuid {ROOTUUID}) (paper "A4")
(title_block (title "Near Far DOCK") (date "2026-12-27") (rev "A") (company "Risso Design") (comment 1 "USB-C charging and flashing dock for the right temple") (comment 2 "Black mask, white silkscreen, ENIG, 1.2 mm, 2 layers"))
(lib_symbols {' '.join(libs.values())})
{chr(10).join(items)}
(sheet_instances (path "/" (page "1")))
)"""
(ROOT/"dock.kicad_sch").write_text(sheet)
print("schematic written")
