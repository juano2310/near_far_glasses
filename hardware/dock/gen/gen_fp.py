#!/usr/bin/env python3
"""Local footprints in ../nf_dock.pretty, as text (no pcbnew needed)."""
import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent; LIB = ROOT/"nf_dock.pretty"; LIB.mkdir(exist_ok=True)
(LIB/"Pogo_MillMax_0906-2.kicad_mod").write_text('''(footprint "Pogo_MillMax_0906-2" (version 20221018) (generator near_far) (layer "F.Cu")
  (descr "Mill-Max 0906-2 spring contact, 0.432 mm tail, 0.6 mm finished hole") (attr through_hole)
  (fp_text reference "REF**" (at 0 -1.8) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1))))
  (fp_text value "Pogo_MillMax_0906-2" (at 0 1.8) (layer "F.Fab") hide (effects (font (size 0.6 0.6) (thickness 0.1))))
  (fp_circle (center 0 0) (end 1.1 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
  (fp_circle (center 0 0) (end 0.75 0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
  (pad "1" thru_hole circle (at 0 0) (size 1.7 1.7) (drill 0.6) (layers "*.Cu" "*.Mask"))
  (model "${KIPRJMOD}/3d/pogo_0906-2.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
''')
n = "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"
t = open(f"/usr/share/kicad/footprints/Connector_USB.pretty/{n}.kicad_mod").read()
t = t.replace(f'(footprint "{n}"', '(footprint "USB4105_NF"', 1)
t = re.sub(r'\(descr "[^"]*"\)', '(descr "GCT USB4105. KiCad footprint with the leads narrowed to 0.28 and 0.58 mm so black solder mask keeps a 0.22 mm web")', t, count=1)
t = t.replace("(size 0.3 1.15)", "(size 0.28 1.15)").replace("(size 0.6 1.15)", "(size 0.58 1.15)")
for n_ in ("A1", "A12", "B1", "B12"):   # 0.02 mm shorter at the locating-hole end: 0.2 mm copper to hole
    t = re.sub(r'(\(pad "%s" smd roundrect \(at [-\d.]+) -3.68\) \(size 0.58 1.15\)' % n_, r'\1 -3.69) (size 0.58 1.13)', t)
    t = re.sub(r'(\(pad "%s" smd .*?\(roundrect_rratio 0.25\))' % n_, r'\1 (zone_connect 0)', t)   # these go to the shell legs by track
def house(t):   # library silkscreen goes to the comments layer: the board carries only the house legend
    return re.sub(r'(\(fp_(?:line|circle|arc|poly|rect)\b.*?)"F\.SilkS"', r'\1"Cmts.User"', t, flags=re.S)
(LIB/"USB4105_NF.kicad_mod").write_text(house(t))
for lib, name in (("Resistor_SMD", "R_0603_1608Metric"), ("Capacitor_SMD", "C_0603_1608Metric"), ("LED_SMD", "LED_0603_1608Metric"), ("Fuse", "Fuse_1206_3216Metric"), ("Package_TO_SOT_SMD", "SOT-23-6")):
    (LIB/f"{name}.kicad_mod").write_text(house(open(f"/usr/share/kicad/footprints/{lib}.pretty/{name}.kicad_mod").read()))
print("footprints written")
