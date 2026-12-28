#!/usr/bin/python3.12
"""Builds ../dock.kicad_pcb from the schematic netlist (fab/dock.net). KiCad 7 python API."""
import pcbnew, re, json, pathlib, math, os, shutil
from pcbnew import FromMM as mm, VECTOR2I, F_Cu, B_Cu, F_SilkS, B_SilkS, Edge_Cuts, F_Mask, B_Mask
from parts import PARTS
ROOT = pathlib.Path(__file__).resolve().parent.parent
FP = "/usr/share/kicad/footprints"; LIB = str(ROOT/"nf_dock.pretty")
W, H, OX, OY = 15.0, 25.0, 100.0, 100.0
CX = W/2
def V(x, y): return VECTOR2I(mm(OX+x), mm(OY+y))
# load every footprint first: later calls lose the plugin type in the KiCad 7 bindings
LOADED = {}
for ref in PARTS:
    lib, name = PARTS[ref][1].split(":"); LOADED[ref] = pcbnew.FootprintLoad(LIB if lib == "nf_dock" else f"{FP}/{lib}.pretty", name)
board = pcbnew.BOARD()
ds = board.GetDesignSettings()
board.SetCopperLayerCount(2); ds.SetBoardThickness(mm(1.2))
ds.m_TrackMinWidth = mm(0.15); ds.m_MinClearance = mm(0.15); ds.m_ViasMinSize = mm(0.5); ds.m_MinThroughDrill = mm(0.3)
ds.m_CopperEdgeClearance = mm(0.3); ds.m_HoleClearance = mm(0.2); ds.m_HoleToHoleMin = mm(0.25)
ds.m_SolderMaskExpansion = 0; ds.m_SolderMaskMinWidth = mm(0.2)
ds.m_SilkClearance = mm(0.1)
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(mm(0.15)); nc.SetTrackWidth(mm(0.2)); nc.SetViaDiameter(mm(0.6)); nc.SetViaDrill(mm(0.3))
tb = board.GetTitleBlock(); tb.SetTitle("Near Far DOCK"); tb.SetCompany("Risso Design"); tb.SetRevision("A"); tb.SetDate("2026-12-27")

# ---- nets from the schematic
net = (ROOT/"fab/dock.net").read_text(); net = net[net.index("(nets"):]
padnet = {}
for blk in re.split(r'\(net \(code', net)[1:]:
    n = re.search(r'\(name "([^"]+)"', blk).group(1)
    for r, p in re.findall(r'\(ref "([^"]+)"\) \(pin "([^"]+)"', blk): padnet[(r, p)] = n
nets = {}
for n in sorted(set(padnet.values())):
    nets[n] = pcbnew.NETINFO_ITEM(board, n); board.Add(nets[n])

# ---- placement: ref -> x, y, angle
PY = 2.6
# seen from the parts side, USB down: GND, D+, D-, VBUS. Face to face with CORE the USB opening then points down
POS = {"P4": (CX-3.81, PY, 0), "P3": (CX-1.27, PY, 0), "P2": (CX+1.27, PY, 0), "P1": (CX+3.81, PY, 0),
       "U1": (CX, 8.2, 90), "F1": (11.25, 8.2, 90), "C1": (4.75, 8.0, 270), "R3": (3.05, 7.4, 270), "D1": (1.35, 17.5, 90),   # beside the connector: the temple covers everything above y = 13.5
      
       "R1": (6.05, 13.4, 90), "R2": (9.35, 13.4, 90), "J1": (CX, 21.325, 0)}
FPS = {}
for ref, (x, y, a) in POS.items():
    f = LOADED[ref]; f.SetFPID(pcbnew.LIB_ID(*PARTS[ref][1].split(":")))
    f.SetReference(ref); f.SetValue(PARTS[ref][0]); board.Add(f); f.SetPosition(V(x, y)); f.SetOrientationDegrees(a); FPS[ref] = f
    for p in f.Pads():
        n = padnet.get((ref, p.GetNumber()))
        if n: p.SetNet(nets[n])
    f.Reference().SetLayer(pcbnew.F_Fab); f.Reference().SetTextSize(VECTOR2I(mm(0.6), mm(0.6))); f.Reference().SetTextThickness(mm(0.1))

def pad(ref, num): 
    p = [q for q in FPS[ref].Pads() if q.GetNumber() == num][0].GetPosition(); return (pcbnew.ToMM(p.x)-OX, pcbnew.ToMM(p.y)-OY)
def track(net, layer, w, *pts):
    for a, b in zip(pts, pts[1:]):
        if math.dist(a, b) < 1e-6: continue
        t = pcbnew.PCB_TRACK(board); t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(nets[net]); board.Add(t)
def via(net, x, y, d=0.6, h=0.3):
    v = pcbnew.PCB_VIA(board); v.SetPosition(V(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(h)); v.SetNet(nets[net]); board.Add(v)

# ---- outline with two M2 edge notches
NY, NR = 8.2, 1.1
def line(a, b, lay=Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*b)); s.SetLayer(lay); s.SetWidth(mm(w)); board.Add(s)
def arc(a, m, b):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetArcGeometry(V(*a), V(*m), V(*b)); s.SetLayer(Edge_Cuts); s.SetWidth(mm(0.1)); board.Add(s)
line((0, 0), (W, 0)); line((W, 0), (W, NY-NR)); arc((W, NY-NR), (W-NR, NY), (W, NY+NR)); line((W, NY+NR), (W, H)); line((W, H), (0, H))
line((0, H), (0, NY+NR)); arc((0, NY+NR), (NR, NY), (0, NY-NR)); line((0, NY-NR), (0, 0))

# ---- routing
S = 0.2
# D+ on the left, D- on the right. A6 and A7 go straight up; B7 joins A7 under the lead tips, B6 joins D+ with two vias
b7, a7, a6, b6 = pad("J1", "B7"), pad("J1", "A7"), pad("J1", "A6"), pad("J1", "B6")
u1, u6, u3, u4 = pad("U1", "1"), pad("U1", "6"), pad("U1", "3"), pad("U1", "4"); xl, xr = 6.9, 8.1
track("/USB_D-", F_Cu, S, b7, (b7[0], 18.5), (a7[0], 18.5), a7)
track("/USB_D-", F_Cu, S, a7, (a7[0], 16.6), (xr, 16.25), (xr, 11.2), (u3[0], 11.2-(u3[0]-xr)), u3, u4, (u4[0], 5.2), (pad("P2", "1")[0], 5.2-(pad("P2", "1")[0]-u4[0])), pad("P2", "1"))
track("/USB_D+", F_Cu, S, a6, (a6[0], 16.65), (xl, 16.3), (xl, 11.2), (u1[0], 11.2-(xl-u1[0])), u1, u6, (u6[0], 5.2), (pad("P3", "1")[0], 5.2-(u6[0]-pad("P3", "1")[0])), pad("P3", "1"))
track("/USB_D+", F_Cu, S, b6, (b6[0], 16.85), (8.7, 16.4)); via("/USB_D+", 8.7, 16.4, 0.5); via("/USB_D+", xl, 16.3, 0.5); track("/USB_D+", B_Cu, S, (8.7, 16.4), (8.6, 16.3), (xl, 16.3))
# CC
for r, p in (("R1", "A5"), ("R2", "B5")):
    n = {"R1": "/CC1", "R2": "/CC2"}[r]; q = pad("J1", p); e = pad(r, "1"); track(n, F_Cu, S, q, (q[0], e[1]+abs(q[0]-e[0])), e)
# VBUS_IN: both lead pairs, joined on the back, up to the fuse
a4, b4 = pad("J1", "A4"), pad("J1", "B4"); f1 = pad("F1", "1"); f2 = pad("F1", "2"); VY = 15.55
for q in (a4, b4): via("/VBUS_IN", q[0], VY); track("/VBUS_IN", F_Cu, 0.5, q, (q[0], VY))
track("/VBUS_IN", B_Cu, 0.6, (a4[0], VY), (b4[0], VY))
track("/VBUS_IN", F_Cu, 0.8, (b4[0]+0.2, VY), (f1[0], VY-(f1[0]-b4[0]-0.2)), f1)
# VBUS after the fuse
p1 = pad("P1", "1"); track("/VBUS", F_Cu, 0.8, f2, p1)
track("/VBUS", B_Cu, 0.6, p1, (p1[0], 4.0), (p1[0]-1.2, 5.2), (4.1, 5.2))
via("/VBUS", CX, 5.2); track("/VBUS", F_Cu, 0.3, (CX, 5.2), pad("U1", "5"))
via("/VBUS", 4.1, 5.2); c1 = pad("C1", "1"); r3 = pad("R3", "1")
track("/VBUS", F_Cu, 0.4, (4.1, 5.2), (4.1, 5.6), (c1[0], 5.6+(c1[0]-4.1)), c1); track("/VBUS", F_Cu, 0.4, (4.1, 5.2), (r3[0], 5.2+(4.1-r3[0])), r3)
r = pad("R3", "2"); d = pad("D1", "2"); track("Net-(D1-A)", F_Cu, 0.25, r, (r[0], 9.0), (2.2, 9.0+r[0]-2.2), (2.2, d[1]-(2.2-d[0])), d)
# GND vias
for x, y in ((CX, 10.9), (1.0, 5.6), (14.0, 5.6), (1.0, 11.4), (14.0, 11.4), (1.0, 15.0), (14.0, 15.0), (CX, 13.0), (CX, 14.8), (6.05, 11.6), (9.35, 11.6), (4.9, 20.2), (10.1, 20.2), (3.7, 12.6), (7.5, 0.8), (1.0, 1.2), (14.0, 1.2), (7.5, 21.5), (4.75, 10.0), (1.0, 23.8), (14.0, 23.8)):
    via("GND", x, y)
for x, y, q in ((CX, 10.9, pad("U1", "2")), (6.05, 11.6, pad("R1", "2")), (9.35, 11.6, pad("R2", "2")), (4.75, 10.0, pad("C1", "2"))): track("GND", F_Cu, 0.3, (x, y), q)
for num, x in (("A1", 3.18), ("A12", 11.82)):      # outer ground leads go straight into the shell legs
    q = pad("J1", num); track("GND", F_Cu, 0.4, q, (x, q[1]))
for lay in (F_Cu, B_Cu):
    z = pcbnew.ZONE(board); z.SetLayer(lay); z.SetNet(nets["GND"]); z.SetZoneName("GND"); z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(mm(0.25)); z.SetThermalReliefSpokeWidth(mm(0.35))
    o = z.Outline(); o.NewOutline()
    for x, y in ((0.35, 0.35), (W-0.35, 0.35), (W-0.35, H-0.35), (0.35, H-0.35)): o.Append(V(x, y))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); board.Add(z)

# ---- silkscreen
G = json.load(open(pathlib.Path(__file__).with_name("silk_glyphs.json")))
def silk_text(t, x, y, cap, lay, track_=0.06, right=False):
    """x = left edge as read, y = baseline"""
    adv = (G["adv"]+track_)*cap; width = adv*len(t)-track_*cap; m = -1 if lay == B_SilkS else 1
    if right: x = x-width
    ps = pcbnew.SHAPE_POLY_SET()
    for i, ch in enumerate(t):
        if ch == " ": continue
        cs = G["glyph"][ch]
        def area(c): return sum(c[k][0]*c[(k+1) % len(c)][1]-c[(k+1) % len(c)][0]*c[k][1] for k in range(len(c)))/2
        cs = sorted(cs, key=lambda c: -abs(area(c))); sg = area(cs[0]) > 0
        outer = [c for c in cs if (area(c) > 0) == sg]; holes = [c for c in cs if (area(c) > 0) != sg]
        for c in outer:
            q = pcbnew.SHAPE_POLY_SET(); q.NewOutline()
            for px, py in c: q.Append(V(x+m*(i*adv+px*cap), y+py*cap))
            for h in holes:
                hs = pcbnew.SHAPE_POLY_SET(); hs.NewOutline()
                for px, py in h: hs.Append(V(x+m*(i*adv+px*cap), y+py*cap))
                q.BooleanSubtract(hs, pcbnew.SHAPE_POLY_SET.PM_FAST)
            ps.BooleanAdd(q, pcbnew.SHAPE_POLY_SET.PM_FAST)
    ps.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
    for k in range(ps.OutlineCount()):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_POLY); s.SetLayer(lay); s.SetFilled(True); s.SetWidth(0)
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ps.Outline(k)); s.SetPolyShape(one); board.Add(s)
    return width
def mark(x, y, size, lay):
    """Risso Design outline mark, 48-unit box, x = left edge as read, y = top"""
    k = size/42.0; m = -1 if lay == B_SilkS else 1
    P = lambda a, b: (x+m*(a-3)*k, y+(b-3)*k)
    def poly(pts, w, close):
        pts = pts+[pts[0]] if close else pts
        for a, b in zip(pts, pts[1:]): line(P(*a), P(*b), lay, w*k)
    poly([(12, 3), (45, 3), (45, 45), (3, 45), (3, 12)], 2.5, True)
    poly([(17, 37), (17, 13), (27, 13), (32, 18), (32, 22), (27, 27), (17, 27)], 3.5, False); poly([(23, 27), (30, 34), (30, 37)], 3.5, False)
# front: supply contacts, LED word, cathode bar
silk_text("GND", 0.4, 5.0, 1.0, F_SilkS); silk_text("5V", W-0.4, 5.0, 1.0, F_SilkS, right=True)
silk_text("ON", 0.5, 15.5, 1.0, F_SilkS); line((0.75, 18.95), (1.95, 18.95), F_SilkS, 0.15)
# back: mark and legend, read from the back
BX = W-1.75
mark(BX, 5.9, 5.0, B_SilkS)
silk_text("RISSO DESIGN", BX, 13.1, 1.0, B_SilkS); silk_text("NEAR FAR DOCK", BX, 14.8, 1.0, B_SilkS); silk_text("REV A", BX-6.6, 10.9, 1.0, B_SilkS)

pcbnew.SaveBoard(str(ROOT/"dock.kicad_pcb"), board)
print("board written; run finish_board.py to fill zones and check")
# physical stack-up, written as text (no python binding for it in KiCad 7)
P = ROOT/"dock.kicad_pcb"; t = P.read_text()
STACK = '''(setup
    (stackup
      (layer "F.SilkS" (type "Top Silk Screen") (color "White"))
      (layer "F.Paste" (type "Top Solder Paste"))
      (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
      (layer "F.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 1" (type "core") (thickness 1.11) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "B.Cu" (type "copper") (thickness 0.035))
      (layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
      (layer "B.Paste" (type "Bottom Solder Paste"))
      (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
      (copper_finish "ENIG") (dielectric_constraints no)
    )'''
P.write_text(t.replace("(setup", STACK, 1))
