#!/usr/bin/env python3
"""House footprints for CORE and FRONT, KiCad 7 format. Rules kept here:
 * no two mask openings closer than 0.22 mm unless they merge (black mask web limit), so 0.4 mm pitch pads are 0.18 mm wide
 * silkscreen: pin-1 dot and body corners only, never over a pad. References live on F.Fab
 * every body has a 3D model in hardware/3d (STEP)"""
import uuid, pathlib, re, math
NS = uuid.UUID("7d5a3c52-0000-4000-8000-0000000f0f0f")
M3D = "${KIPRJMOD}/../3d/"
K9 = None
class FP:
    def __init__(s, name, descr, model=None, attr="smd"):
        s.name, s.descr, s.model, s.attr, s.o, s.n = name, descr, model, attr, [], 0
        s.mrot = (0, 0, 0); s.moff = (0, 0, 0); s.boxes = []
    def u(s): s.n += 1; return str(uuid.uuid5(NS, s.name+str(s.n)))
    def pad(s, num, x, y, w, h, shape="roundrect", rr=0.25, layers="F.Cu F.Paste F.Mask", extra="", a=0):
        r = f" (roundrect_rratio {rr})" if shape == "roundrect" else ""
        L = " ".join(f'"{l}"' for l in layers.split())
        s.o.append(f'  (pad "{num}" smd {shape} (at {round(x,4)} {round(y,4)}{f" {a}" if a else ""}) (size {w} {h}) (layers {L}){r}{extra} (tstamp {s.u()}))')
        if "F.Cu" in layers: s.boxes.append((x-w/2, y-h/2, x+w/2, y+h/2))
    def window(s, x1, y1, x2, y2):
        """one coverlay opening over a whole row of pads: no web between 0.4 mm pitch pads on the flex"""
        s.o.append(f'  (fp_poly (pts (xy {x1} {y1}) (xy {x2} {y1}) (xy {x2} {y2}) (xy {x1} {y2})) (stroke (width 0) (type solid)) (fill solid) (layer "F.Mask") (tstamp {s.u()}))')
    def paste(s, x, y, w, h): s.pad("", x, y, w, h, layers="F.Paste", rr=0.2)
    def line(s, x1, y1, x2, y2, layer="F.SilkS", w=0.12): s.o.append(f'  (fp_line (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) (stroke (width {w}) (type solid)) (layer "{layer}") (tstamp {s.u()}))')
    def rect(s, x1, y1, x2, y2, layer, w=0.05): s.o.append(f'  (fp_rect (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) (stroke (width {w}) (type solid)) (fill none) (layer "{layer}") (tstamp {s.u()}))')
    def dot(s, x, y, r=0.1, layer="F.SilkS"): r = round(r*0.6, 4); s.o.append(f'  (fp_circle (center {x:.4f} {y:.4f}) (end {x+r/2:.4f} {y:.4f}) (stroke (width {r}) (type solid)) (fill solid) (layer "{layer}") (tstamp {s.u()}))')
    def body(s, w, h, pin1=None, cx=0, cy=0):
        """fab outline; pin1 = 'tl' chamfers the top left corner"""
        x1, y1, x2, y2 = cx-w/2, cy-h/2, cx+w/2, cy+h/2; c = min(0.5, w/4, h/4)
        if pin1: pts = [(x1+c, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1+c), (x1+c, y1)]
        else: pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
        for a, b in zip(pts, pts[1:]): s.line(*a, *b, "F.Fab", 0.05)
        s.bw, s.bh = w, h
    def court(s, m=0.1, box=None):
        if box is None:
            xs = [b[0] for b in s.boxes]+[b[2] for b in s.boxes]+[-s.bw/2, s.bw/2]; ys = [b[1] for b in s.boxes]+[b[3] for b in s.boxes]+[-s.bh/2, s.bh/2]
            box = (min(xs)-m, min(ys)-m, max(xs)+m, max(ys)+m)
        s.rect(*box, "F.CrtYd", 0.05); s.cy = box
    def corners(s, w, h, l=0.35, skip=(), o=0.08):
        """silk ticks at the body corners"""
        x, y = w/2+o, h/2+o
        for n, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            if n in skip: continue
            s.line(sx*x, sy*y, sx*(x-l), sy*y); s.line(sx*x, sy*y, sx*x, sy*(y-l))
    def text(s):
        fs = min(0.6, max(0.25, getattr(s, "bh", 1)*0.35))
        t = lambda k, v, y, lay, hide="": f'  (fp_text {k} "{v}" (at 0 {y}) (layer "{lay}"){hide} (effects (font (size {fs} {fs}) (thickness {round(fs*0.15,3)}))) (tstamp {s.u()}))'
        return [t("reference", "REF**", 0, "F.Fab"), t("value", s.name, 0, "F.Fab", " hide")]
    def write(s, d):
        h = [f'(footprint "{s.name}" (version 20221018) (generator near_far)', '  (layer "F.Cu")', f'  (descr "{s.descr}")', f'  (attr {s.attr})' if s.attr else ""]+s.text()+s.o
        if s.model: h.append(f'  (model "{M3D}{s.model}" (offset (xyz {s.moff[0]} {s.moff[1]} {s.moff[2]})) (scale (xyz 1 1 1)) (rotate (xyz {s.mrot[0]} {s.mrot[1]} {s.mrot[2]})))')
        pathlib.Path(d, s.name+".kicad_mod").write_text("\n".join(h)+"\n)\n")

def chip(name, L, W, pw, ph, px, model, descr, pol=False):
    f = FP(name, descr, model); f.pad("1", -px, 0, pw, ph); f.pad("2", px, 0, pw, ph); f.body(L, W); f.court(0.1); 
    if pol: f.line(-px-pw/2-0.14, -ph/2, -px-pw/2-0.14, ph/2, w=0.12)
    return f
def quad(f, n, pitch, r, pw, pl, first=1):
    """n pads per side, pin 1 top left, counter-clockwise"""
    k = first; o = (n-1)/2*pitch
    for i in range(n): f.pad(str(k), -r, -o+i*pitch, pl, pw); k += 1
    for i in range(n): f.pad(str(k), -o+i*pitch, r, pw, pl); k += 1
    for i in range(n): f.pad(str(k), r, o-i*pitch, pl, pw); k += 1
    for i in range(n): f.pad(str(k), o-i*pitch, -r, pw, pl); k += 1
    return k

def make(out, which):
    out = pathlib.Path(out); out.mkdir(exist_ok=True)
    for p in out.glob("*.kicad_mod"): p.unlink()
    F = {}
    def add(f): F[f.name] = f; return f
    # ---- passives (0201 pads leave a 0.25 mm gap: KiCad's own 0201 pads leave 0.18, too little for a black mask web)
    add(chip("C_0201", 0.6, 0.3, 0.35, 0.36, 0.30, "C_0201.step", "Capacitor 0201 (0603 metric), dense, 0.25 mm mask web"))
    add(chip("R_0201", 0.6, 0.3, 0.35, 0.36, 0.30, "R_0201.step", "Resistor 0201 (0603 metric), dense, 0.25 mm mask web"))
    add(chip("C_0402", 1.0, 0.5, 0.50, 0.55, 0.45, "C_0402.step", "Capacitor 0402 (1005 metric), dense"))
    add(chip("R_0402", 1.0, 0.5, 0.50, 0.55, 0.45, "R_0402.step", "Resistor 0402 (1005 metric), dense"))
    add(chip("L_0402", 1.0, 0.5, 0.50, 0.55, 0.45, "L_0402.step", "Inductor 0402 (1005 metric), dense"))
    add(chip("C_0603", 1.6, 0.8, 0.70, 0.90, 0.75, "C_0603.step", "Capacitor 0603 (1608 metric), dense"))
    add(chip("PTC_0603", 1.6, 0.8, 0.80, 0.95, 0.80, "PTC_0603.step", "Resettable fuse 0603"))
    add(chip("PTC_1206", 3.2, 1.6, 1.0, 1.7, 1.5, "PTC_1206.step", "Resettable fuse 1206, Bel Fuse 0ZCJ"))
    f = add(chip("D_DFN1006", 1.0, 0.6, 0.40, 0.60, 0.35, "D_DFN1006.step", "X1-DFN1006-2, pad 1 = cathode (Diodes Inc. BAT54LP)", pol=True))
    f = add(FP("LED_0805_IR", "Vishay VSMY1850X01, 2.0 x 1.25 x 0.85 mm, pad 1 = cathode", "LED_0805_IR.step"))
    f.pad("1", -0.95, 0, 0.80, 1.20); f.pad("2", 0.95, 0, 0.80, 1.20); f.body(2.0, 1.25); f.court(0.1)
    f.line(-1.5, -0.6, -1.5, 0.6, w=0.15)
    # ---- ICs
    f = add(FP("LGA56_7x7", "ESP32-S3-PICO-1, LGA-56, 0.4 mm pitch. Pads 0.18 mm wide: 0.22 mm mask web", "ESP32-S3-PICO-1.step"))
    quad(f, 14, 0.4, 3.425, 0.18, 0.65); f.pad("57", 0, 0, 4.0, 4.0, "rect", layers="F.Cu F.Mask", extra=" (property pad_prop_heatsink) (zone_connect 2)")
    for i in (-1, 0, 1):
        for j in (-1, 0, 1): f.paste(i*1.333, j*1.333, 1.0, 1.0)
    f.body(7, 7, "tl"); f.court(0.1); f.dot(-3.45, -3.45, 0.3)
    f = add(FP("QFN16_3x3_EP1.7", "ST VFQFPN-16 3x3 mm, 0.5 mm pitch (STSPIN220). EP land 1.74 mm: 0.23 mm web to the pads", "QFN16_3x3.step"))
    quad(f, 4, 0.5, 1.4875, 0.25, 0.775); f.pad("17", 0, 0, 1.74, 1.74, "rect", layers="F.Cu F.Mask", extra=" (property pad_prop_heatsink) (zone_connect 2)")
    for i in (-1, 1):
        for j in (-1, 1): f.paste(i*0.43, j*0.43, 0.68, 0.68)
    f.body(3, 3, "tl"); f.court(0.1); f.dot(-1.55, -1.55, 0.25)
    f = add(FP("DFN8_2x3", "Microchip DFN-8 2x3 mm (MC), 0.5 mm pitch (MCP73831)", "DFN8_2x3.step"))
    for i in range(4): f.pad(str(i+1), -0.95, -0.75+0.5*i, 0.65, 0.25); f.pad(str(8-i), 0.95, -0.75+0.5*i, 0.65, 0.25)
    f.pad("9", 0, 0, 0.61, 2.2, "rect", layers="F.Cu F.Mask", extra=" (property pad_prop_heatsink) (zone_connect 2)")
    for j in (-1, 0, 1): f.paste(0, j*0.734, 0.5, 0.56)
    f.body(2, 3, "tl"); f.court(0.1); f.dot(-1.0, -1.25, 0.22)
    f = add(FP("WSON6_2x2", "TI DRV WSON-6 2x2 mm, 0.65 mm pitch (TLV75801)", "WSON6_2x2.step"))
    for i in range(3): f.pad(str(i+1), -0.9, -0.65+0.65*i, 0.40, 0.38); f.pad(str(6-i), 0.9, -0.65+0.65*i, 0.40, 0.38)
    f.pad("7", 0, 0, 0.94, 1.6, "rect", layers="F.Cu F.Mask", extra=" (property pad_prop_heatsink) (zone_connect 2)")
    for j in (-1, 1): f.paste(0, j*0.4, 0.78, 0.62)
    f.body(2, 2, "tl"); f.court(0.1); f.dot(-1.0, -1.02, 0.2)
    f = add(FP("SOT563", "SOT-563, 0.5 mm pitch, pads 0.28 mm: 0.22 mm web (DMG1024UV)", "SOT563.step"))
    for i in range(3): f.pad(str(i+1), -0.75, -0.5+0.5*i, 0.62, 0.28); f.pad(str(6-i), 0.75, -0.5+0.5*i, 0.62, 0.28)
    f.body(1.2, 1.6, "tl"); f.court(0.1); f.dot(-0.72, -0.8, 0.18)
    f = add(FP("SOT666", "SOT-666, 0.5 mm pitch (USBLC6-2P6)", "SOT666.step"))
    for i, h in ((0, 0.34), (1, 0.30), (2, 0.34)):
        y = (i-1)*0.545; f.pad(str(i+1), -0.85, y, 0.55, h); f.pad(str(6-i), 0.85, y, 0.55, h)
    f.body(1.2, 1.6, "tl"); f.court(0.1); f.dot(-0.8, -0.86, 0.18)
    f = add(FP("DRV5032_X2SON", "TI DMR X2SON-4 1.1 x 1.4 mm (DRV5032FADMR). EP may float or go to GND", "X2SON4_1.1x1.4.step"))
    for n, x, y in (("1", -0.25, -0.775), ("2", -0.25, 0.775), ("3", 0.25, 0.775), ("4", 0.25, -0.775)): f.pad(n, x, y, 0.25, 0.55)
    f.pad("5", 0, 0, 0.8, 0.54, "rect", layers="F.Cu F.Mask"); f.paste(0, 0, 0.62, 0.42)
    f.body(1.1, 1.4, "tl"); f.court(0.1); f.dot(-0.62, -0.95, 0.18)
    f = add(FP("VL53L5CX", "ST VL53L5CX, top view, land pattern DS13754 figure 32. Thermal land 1.16 mm high: 0.22 mm web", "VL53L5CX.step"))
    for n in range(1, 8):
        x = 2.25-0.75*(n-1); f.pad(f"A{n}", x, 1.05, 0.5, 0.5, rr=0.1); f.pad(f"C{n}", x, -1.05, 0.5, 0.5, rr=0.1)
    f.pad("B1", 2.65, 0, 0.5, 0.5, rr=0.1); f.pad("B7", -2.65, 0, 0.5, 0.5, rr=0.1)
    f.pad("B4", 0, 0, 2.316, 1.16, "rect", layers="F.Cu F.Mask", extra=" (zone_connect 2)"); f.paste(-0.55, 0, 0.9, 0.9); f.paste(0.55, 0, 0.9, 0.9)
    f.body(6.4, 3.03); f.court(0.1); f.dot(2.75, 1.82, 0.25); f.corners(6.4, 3.03, 0.5, skip=(2,))
    # ---- connectors
    f = add(FP("DF40C-50DS", "Hirose DF40C-50DS-0.4V(51) receptacle, 1.5 mm stack. Contact 1 at the left end, lower row (same numbering as KiCad's own DF40 footprint)", "DF40C-50DS.step"))
    for i in range(25): f.pad(str(2*i+1), -4.8+0.4*i, 1.54, 0.18, 0.7, rr=0.2); f.pad(str(2*i+2), -4.8+0.4*i, -1.54, 0.18, 0.7, rr=0.2)
    f.body(12.6, 3.38); f.court(0.08); f.dot(-5.15, 1.8, 0.2)
    for sx in (-1, 1): f.line(sx*6.4, -1.0, sx*6.4, 1.0)
    f = add(FP("DF40C-50DP", "Hirose DF40C-50DP-0.4V(51) header, 1.5 mm stack. Contact 1 at the left end, upper row (same numbering as KiCad's own DF40 footprint)", "DF40C-50DP.step"))
    for i in range(25): f.pad(str(2*i+1), -4.8+0.4*i, -1.355, 0.18, 0.66, rr=0.2); f.pad(str(2*i+2), -4.8+0.4*i, 1.355, 0.18, 0.66, rr=0.2)
    for sx in (-1, 1):
        for sy in (-1, 1): f.pad("MP", sx*5.285, sy*1.355, 0.33, 0.66, "rect")
    for sy in (-1, 1): f.window(-5.5, sy*1.355-0.37, 5.5, sy*1.355+0.37)
    f.attr += " allow_soldermask_bridges"; f.body(11.52, 2.85); f.court(0.1); f.dot(-5.15, -1.95, 0.2)
    f = add(FP("CAM_505550-2420", "Molex 505550-2420 receptacle, pads numbered like the HM01B0 module: 1..12 in the row nearest the camera head (here: top), 13..24 back along the other row", "505550-2420.step"))
    for i in range(12): f.pad(str(i+1), -2.2+0.4*i, -1.175, 0.18, 0.45, rr=0.2); f.pad(str(24-i), -2.2+0.4*i, 1.175, 0.18, 0.45, rr=0.2)
    for sx in (-1, 1):
        for sy in (-1, 1): f.pad("MP", sx*2.95, sy*1.145, 0.5, 0.47, "rect")
    for sy in (-1, 1): f.window(-2.35, sy*1.175-0.265, 2.35, sy*1.175+0.265)
    f.attr += " allow_soldermask_bridges"; f.body(7.1, 2.5); f.court(0.1); f.dot(-2.5, -1.62, 0.2)
    # ---- switch, antenna, bare pads
    f = add(FP("SW_EVPBB", "Panasonic EVP-BB4A9B000, 2.6 x 1.6 x 0.55 mm, top push", "EVPBB.step"))
    for sy in (-1, 1): f.pad("1", -1.325, sy*0.375, 0.55, 0.52, rr=0.1); f.pad("2", 1.325, sy*0.375, 0.55, 0.52, rr=0.1)
    f.body(2.6, 1.6); f.court(0.1); f.line(-1.0, -0.92, 1.0, -0.92); f.line(-1.0, 0.92, 1.0, 0.92)
    f = add(FP("SW_EVQP7A", "Panasonic EVQ-P7A01P, side press, 3.5 x 2.9 x 1.35 mm, plunger towards +y. Body front face on the board edge", "EVQP7A.step"))
    for sx in (-1, 1): f.pad("1", sx*1.8, -0.72, 1.4, 1.0, rr=0.15); f.pad("2", sx*1.8, 0.72, 1.4, 1.0, rr=0.15)
    f.body(3.5, 2.9); f.court(0.1, (-2.55, -1.47, 2.55, 1.47))
    f = add(FP("ANT_2450AT18", "Johanson 2450AT18A0100001E (2450AT18A100), pad 1 = feed, pad 2 = not connected", "ANT_2450AT18.step"))
    f.pad("1", -1.45, 0, 0.9, 1.7); f.pad("2", 1.45, 0, 0.9, 1.7); f.body(3.2, 1.6); f.court(0.1); f.dot(-2.15, -0.7, 0.2)
    f = add(FP("USB_PADS", "Four bare gold contacts for DOCK pogo pins, 1.6 mm, 2.54 mm pitch: VBUS, D-, D+, GND", None, "exclude_from_pos_files exclude_from_bom"))
    for i in range(4): f.pad(str(i+1), -3.81+2.54*i, 0, 1.6, 1.6, layers="F.Cu F.Mask", rr=0.12)
    f.body(9.22, 1.6); f.court(0.05)
    f = add(FP("WIRE_PADS_2", "Two solder pads for the cell wires, pad 1 = plus", None, "exclude_from_pos_files exclude_from_bom"))
    f.pad("1", -0.85, 0, 1.3, 1.6, layers="F.Cu F.Mask", rr=0.12); f.pad("2", 0.85, 0, 1.3, 1.6, layers="F.Cu F.Mask", rr=0.12); f.body(3.0, 1.6); f.court(0.05)
    f = add(FP("WIRE_PADS_2_BIG", "Two solder pads for the cell wires on the flex, pad 1 = plus", None, "exclude_from_pos_files exclude_from_bom"))
    f.pad("1", 0, -2.2, 3.0, 2.0, layers="F.Cu F.Mask", rr=0.12); f.pad("2", 0, 2.2, 3.0, 2.0, layers="F.Cu F.Mask", rr=0.12); f.body(3.0, 6.4); f.court(0.05)
    f = add(FP("LC_PADS_2", "Two solder pads for the contacts of a liquid crystal cell, 1.6 x 0.7 mm, 5 mm apart", None, "exclude_from_pos_files exclude_from_bom"))
    f.pad("1", -2.5, 0, 1.6, 0.7, layers="F.Cu F.Mask", rr=0.12); f.pad("2", 2.5, 0, 1.6, 0.7, layers="F.Cu F.Mask", rr=0.12); f.body(6.6, 0.7); f.court(0.05)
    f = add(FP("MOTOR_PADS_4", "Four solder pads for one stepper, 1.0 x 1.5 mm, 1.5 mm pitch: A1 A2 B1 B2", None, "exclude_from_pos_files exclude_from_bom"))
    for i in range(4): f.pad(str(i+1), -2.25+1.5*i, 0, 1.0, 1.5, layers="F.Cu F.Mask", rr=0.15)
    f.body(5.5, 1.5); f.court(0.05)
    f = add(FP("TP_0.8", "Test pad, 0.8 mm", None, "exclude_from_pos_files exclude_from_bom")); f.pad("1", 0, 0, 0.8, 0.8, "circle", layers="F.Cu F.Mask"); f.body(0.8, 0.8); f.court(0.03)
    f = add(FP("TP_0.6", "Test pad, 0.6 mm", None, "exclude_from_pos_files exclude_from_bom")); f.pad("1", 0, 0, 0.6, 0.6, "circle", layers="F.Cu F.Mask"); f.body(0.6, 0.6); f.court(0.0)
    f = add(FP("TP_0.5", "Test pad, 0.5 mm", None, "exclude_from_pos_files exclude_from_bom")); f.pad("1", 0, 0, 0.5, 0.5, "circle", layers="F.Cu F.Mask"); f.body(0.5, 0.5); f.court(0.0)
    f = add(FP("FID_0.5", "Fiducial, 0.5 mm copper, 1.0 mm mask opening", None, "exclude_from_pos_files exclude_from_bom")); f.pad("", 0, 0, 0.5, 0.5, "circle", layers="F.Cu F.Mask", extra=" (solder_mask_margin 0.25) (clearance 0.25)"); f.body(1.0, 1.0); f.court(0.0)
    for n in which:
        if n == "X2SON4_1x1": continue
        F[n].write(out)
    if "X2SON4_1x1" in which:   # TI's own chamfered land pattern, from the KiCad library: 0.22 mm mask web to the centre pad
        t = pathlib.Path(__file__).with_name("X2SON4_1x1.src.kicad_mod").read_text(); (out/"X2SON4_1x1.kicad_mod").write_text(t)
    return F
