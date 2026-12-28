#!/usr/bin/env python3
"""3D models for CORE and FRONT, drawn from the datasheet outlines (mm, origin = footprint centre, z = 0 on the board). -> hardware/3d/*.step
All house models except EVQP7A (KiCad library). Dimensions are the maximum body sizes, so the STEP boards are safe for clearance checks."""
import cadquery as cq, pathlib, sys, math
OUT = pathlib.Path(__file__).resolve().parents[2]/"3d"; OUT.mkdir(exist_ok=True)
C = lambda r, g, b, a=1.0: cq.Color(r, g, b, a)
BLACK, GREY, SILVER, GOLD, CERAM, ANTW, LENS, DARK, BEIGE, BROWN = C(.075, .078, .085), C(.17, .175, .185), C(.77, .77, .76), C(.86, .69, .36), C(.66, .56, .43), C(.86, .87, .85), C(.62, .70, .78, .55), C(.10, .11, .15), C(.80, .74, .62), C(.42, .32, .24)
def box(x, y, z0, l, w, h): return cq.Workplane("XY").box(l, w, h, centered=(True, True, False)).translate((x, y, z0))
def many(bs):
    """list of boxes -> one compound"""
    return cq.Workplane(obj=cq.Compound.makeCompound([box(*b).val() for b in bs]))
def save(name, parts):
    a = cq.Assembly(name=name)
    for i, (s, c) in enumerate(parts): a.add(s, name=f"{name}_{i}", color=c)
    a.save(str(OUT/f"{name}.step"), "STEP"); return a
def chip(name, L, W, H, t, body, term=SILVER, lid=None):
    e = 0.012 if L < 1.2 else 0.02
    b = box(0, 0, e, L-2*t*0.5, W-2*e, H-2*e); p = [(b, body)]
    ends = many([(sx*(L-t)/2, 0, 0, t, W, H) for sx in (-1, 1)]); p[0] = (box(0, 0, e, L-2*t, W-2*e, H-2*e), body); p.append((ends, term))
    if lid: p.append((box(0, 0, H-e, L-2*t, W-2*e-0.02, e), lid))
    save(name, p)
def ic(name, L, W, H, pads, ep=None, top=BLACK, dot=None, extra=()):
    """leadless package: lands 0.03 mm below the body, dot = pin 1 mark"""
    b = box(0, 0, 0.03, L, W, H-0.03).edges("|Z").fillet(0.05).edges(">Z").chamfer(0.03)
    p = [(b, top)]
    if dot: d = cq.Workplane("XY").circle(dot[2]).extrude(0.012).translate((dot[0], dot[1], H-0.006)); p.append((d, SILVER))
    p.append((many([(x, y, 0, l, w, 0.035) for x, y, l, w in pads]), GOLD))
    if ep: p.append((many([(ep[0], ep[1], 0, ep[2], ep[3], 0.033)]), GOLD))
    save(name, p+list(extra))
def quadpads(n, pitch, half, l, w):
    o = (n-1)/2*pitch; q = []
    for i in range(n): q += [(-half+l/2, o-i*pitch, l, w), (half-l/2, o-i*pitch, l, w), (-o+i*pitch, half-l/2, w, l), (-o+i*pitch, -half+l/2, w, l)]
    return q
# ---- passives
chip("C_0201", 0.60, 0.30, 0.33, 0.15, CERAM); chip("C_0402", 1.00, 0.50, 0.55, 0.25, CERAM); chip("C_0603", 1.60, 0.80, 0.90, 0.35, CERAM)
chip("R_0201", 0.60, 0.30, 0.23, 0.13, ANTW, lid=BLACK); chip("R_0402", 1.00, 0.50, 0.35, 0.22, ANTW, lid=BLACK)
chip("L_0402", 1.00, 0.50, 0.50, 0.22, C(.55, .60, .62)); chip("PTC_1206", 3.20, 1.60, 0.75, 0.45, C(.12, .30, .22), lid=C(.16, .38, .28))
# ---- ICs. Footprint y points down, model y points up
save("D_DFN1006", [(box(0, 0, 0.02, 1.0, 0.6, 0.46), BLACK), (many([(-0.35, 0, 0, 0.25, 0.5, 0.03), (0.35, 0, 0, 0.25, 0.5, 0.03)]), GOLD), (box(-0.38, 0, 0.475, 0.08, 0.5, 0.008), SILVER)])
ic("ESP32-S3-PICO-1", 7, 7, 1.11, quadpads(14, 0.4, 3.5, 0.4, 0.18), (0, 0, 4, 4), dot=(-2.75, 2.75, 0.22), extra=[(box(0, 0, 1.105, 4.6, 1.1, 0.010), GREY)])
ic("QFN16_3x3", 3, 3, 1.0, quadpads(4, 0.5, 1.5, 0.4, 0.25), (0, 0, 1.7, 1.7), dot=(-1.1, 1.1, 0.12))
ic("DFN8_2x3", 2, 3, 0.9, [(s*0.8, -0.75+0.5*i, 0.4, 0.25) for i in range(4) for s in (-1, 1)], (0, 0, 0.6, 1.75), dot=(-0.65, 1.15, 0.12))
ic("WSON6_2x2", 2, 2, 0.8, [(s*0.85, -0.65+0.65*i, 0.3, 0.3) for i in range(3) for s in (-1, 1)], (0, 0, 0.9, 1.5), dot=(-0.65, 0.7, 0.12))
ic("X2SON4_1x1", 1, 1, 0.4, [(sx*0.36, sy*0.325, 0.22, 0.2) for sx in (-1, 1) for sy in (-1, 1)], (0, 0, 0.45, 0.45), dot=(-0.3, 0.3, 0.07))
ic("X2SON4_1.1x1.4", 1.1, 1.4, 0.4, [(sx*0.25, sy*0.55, 0.2, 0.25) for sx in (-1, 1) for sy in (-1, 1)], (0, 0, 0.8, 0.5), dot=(-0.33, 0.5, 0.08))
for n, y in (("SOT563", 0.5), ("SOT666", 0.5)):
    b = cq.Workplane("XZ").polyline([(-0.6, 0.02), (0.6, 0.02), (0.6, 0.25), (0.55, 0.58), (-0.55, 0.58), (-0.6, 0.25)]).close().extrude(0.8, both=True)
    leads = [(s*0.70, -y+y*i, 0, 0.22, 0.2, 0.14) for i in range(3) for s in (-1, 1)]
    save(n, [(b, BLACK), (many(leads), SILVER), (cq.Workplane("XY").circle(0.08).extrude(0.01).translate((-0.38, 0.6, 0.578)), SILVER)])
# depth sensor: dark cover with the two apertures (receiver, laser)
b = box(0, 0, 0.03, 6.4, 3.03, 1.47).edges("|Z").fillet(0.12).edges(">Z").chamfer(0.05)
rx = cq.Workplane("XY").circle(0.62).extrude(0.012).translate((-1.55, 0, 1.494)); tx = cq.Workplane("XY").circle(0.36).extrude(0.012).translate((1.95, 0, 1.494))
g = [(2.25-0.75*i, s*1.05, 0, 0.5, 0.5, 0.035) for i in range(7) for s in (-1, 1)]+[(s*2.65, 0, 0, 0.5, 0.5, 0.035) for s in (-1, 1)]+[(0, 0, 0, 2.316, 1.216, 0.033)]
save("VL53L5CX", [(b, DARK), (rx, LENS), (tx, C(.45, .12, .16)), (many(g), GOLD)])
# IR LED 0805
b = cq.Workplane("XY").box(2.0, 1.25, 0.40, centered=(True, True, False)); lens = box(0, 0, 0.40, 1.7, 1.15, 0.45).edges("|Z").fillet(0.2).edges(">Z").fillet(0.15)
save("LED_0805_IR", [(b, BEIGE), (lens, LENS), (many([(s*0.8, 0, -0.0, 0.42, 1.27, 0.42) for s in (-1, 1)]), GOLD), (box(0.0, 0, 0.40, 0.3, 0.3, 0.12), C(.35, .10, .12))])
# ---- connectors
def ds40():
    """DF40C-50DS receptacle: housing 1.41 mm tall mated height 1.5, contacts in two rows, a slot for the header"""
    L, W, H = 12.58, 2.96, 1.29; h = box(0, 0, 0.05, L, W, H-0.05).edges("|Z").fillet(0.15).cut(box(0, 0, 0.55, L-0.9, W-0.8, H)).union(box(0, 0, 0.05, L-2.4, 0.85, H-0.25))
    pins = [(-4.8+0.4*i, s*1.52, 0, 0.16, 0.36, 0.12) for i in range(25) for s in (-1, 1)]+[(-4.8+0.4*i, s*1.06, 0.5, 0.16, 0.10, 0.62) for i in range(25) for s in (-1, 1)]
    save("DF40C-50DS", [(h, BLACK), (many(pins), GOLD)])
def dp40():
    L, W, H = 11.52, 2.20, 1.04; h = box(0, 0, 0.04, L, W, H-0.04).edges("|Z").fillet(0.12).cut(box(0, 0, 0.45, L-1.6, 1.05, H))
    pins = [(-4.8+0.4*i, s*1.28, 0, 0.16, 0.46, 0.10) for i in range(25) for s in (-1, 1)]+[(-4.8+0.4*i, s*1.09, 0.1, 0.16, 0.05, H-0.2) for i in range(25) for s in (-1, 1)]
    save("DF40C-50DP", [(h, BLACK), (many(pins+[(sx*5.285, sy*1.28, 0, 0.30, 0.46, 0.35) for sx in (-1, 1) for sy in (-1, 1)]), GOLD)])
def cam24():
    L, W, H = 6.9, 2.24, 0.66; h = box(0, 0, 0.03, L, W, H-0.03).edges("|Z").fillet(0.1).cut(box(0, 0, 0.25, L-1.3, W-0.7, H)).union(box(0, 0, 0.03, L-2.2, 0.62, H-0.12))
    pins = [(-2.2+0.4*i, s*1.19, 0, 0.15, 0.30, 0.10) for i in range(12) for s in (-1, 1)]+[(-2.2+0.4*i, s*0.80, 0.2, 0.15, 0.08, 0.34) for i in range(12) for s in (-1, 1)]
    save("505550-2420", [(h, BLACK), (many(pins+[(sx*2.98, sy*1.1, 0, 0.42, 0.42, 0.30) for sx in (-1, 1) for sy in (-1, 1)]+[(sx*3.42, 0, 0.0, 0.16, 1.7, 0.66) for sx in (-1, 1)]), GOLD)])
ds40(); dp40(); cam24()
# ---- antenna
b = box(0, 0, 0, 3.2, 1.6, 1.3).edges("|Z").fillet(0.05); save("ANT_2450AT18", [(box(0, 0, 0.01, 2.6, 1.58, 1.28), ANTW), (many([(s*1.45, 0, 0, 0.3, 1.6, 1.3) for s in (-1, 1)]), SILVER), (box(-0.95, -0.45, 1.285, 0.35, 0.35, 0.02), GREY)])
print("models", sorted(p.stem for p in OUT.glob("*.step")))
