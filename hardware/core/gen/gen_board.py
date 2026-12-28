#!/usr/bin/python3.12
"""CORE: placed board with planes, keep-outs and hand routes, before the autorouter -> build/placed.kicad_pcb"""
import sys, pathlib, pcbnew
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from nfpcb import *; from parts import P; from netread import read; from place import POS, W, H, ZONE, UX; import prj
ROOT = pathlib.Path(__file__).resolve().parents[1]; F, I1, I2, I3, I4, BK = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu
ALL = [F, I1, I2, I3, I4, BK]
RULES = dict(allow_blind_buried_vias=False, allow_microvias=False, max_error=0.005, min_clearance=0.1, min_copper_edge_clearance=0.2, min_hole_clearance=0.2, min_hole_to_hole=0.25,
  min_microvia_diameter=0.3, min_microvia_drill=0.1, min_resolved_spokes=1, min_silk_clearance=0.0, min_text_height=0.6, min_text_thickness=0.08, min_through_hole_diameter=0.2, min_track_width=0.1, min_via_annular_width=0.1, min_via_diameter=0.4, solder_mask_clearance=0.0, solder_mask_min_width=0.0, use_height_for_length_calcs=True)
CLASSES = [prj.cls("Default", 0.1), prj.cls("Rail", 0.2), prj.cls("Motor", 0.2), prj.cls("RF", 0.15), prj.cls("USB", 0.12)]
PAT = {"Rail": ["VBAT", "V31", "VBUS", "VDD_RF", "V28", "V15"], "Motor": ["MR_*", "ML_*", "*SENSE_R*", "*SENSE_L*"], "RF": ["RF_*", "*RF_ANT", "*RF_MID"], "USB": ["USB_*", "ESD_*", "PAD_*"]}
def outline(b):
    r = 0.6; L = pcbnew.Edge_Cuts; k = r*(1-2**-0.5)
    b.gline((r, 0), (W-r, 0), L); b.gline((W, r), (W, H-r), L); b.gline((W-r, H), (r, H), L); b.gline((0, H-r), (0, r), L)
    b.garc((0, r), (k, k), (r, 0), L); b.garc((W-r, 0), (W-k, k), (W, r), L); b.garc((W, H-r), (W-k, H-k), (W-r, H), L); b.garc((r, H), (k, H-k), (0, H-r), L)
def base():
    nets, comps = read(ROOT/"build/core.net"); b = B(6, 0.8, "Near Far CORE"); b.load(ROOT/"nf.pretty", P); b.set_nets(nets)
    assert set(comps) == set(P), set(comps) ^ set(P)
    for r, (x, y, a, s) in POS.items(): b.place(r, x, y, a, s)
    assert set(b.fp) == set(P), set(P)-set(b.fp)
    for l in (I1, I4): b.b.SetLayerType(l, pcbnew.LT_POWER)
    outline(b)
    # antenna: nothing on any layer rearwards of ZONE, except the feed on the lateral face
    yf = 2.6; e = 0.0
    b.keepout([F, I1, I2, I3, I4], [(ZONE, 0), (W, 0), (W, H), (ZONE, H)], "ANTENNA inner")
    b.keepout([BK], [(ZONE, 0), (W, 0), (W, yf-0.3), (ZONE, yf-0.3)], "ANTENNA lateral 1"); b.keepout([BK], [(ZONE, yf+0.3), (W, yf+0.3), (W, H), (ZONE, H)], "ANTENNA lateral 2")
    # under the contacts for the DOCK: no vias, so the gold stays flat
    x0, y0 = b.pad("J2", 1); x1, _ = b.pad("J2", 4); b.keepout([F], [(x0-0.8, y0-0.8), (x1+0.8, y0-0.8), (x1+0.8, y0+0.8), (x0-0.8, y0+0.8)], "DOCK pads", tracks=False, pour=False)
    return b, nets
def hand(b):
    """hand routes: RF feed, thermal vias"""
    p1, l1, l2, a1 = b.pad("U1", 1), b.pad("L2", 1), b.pad("L2", 2), b.pad("ANT1", 1); nn = lambda t: [n for n in b.nets if n.split("/")[-1] == t][0]
    b.track("RF_MCU", BK, 0.15, p1, (23.15, 2.6), l1); b.track("RF_MCU", BK, 0.15, b.pad("C9", 1), (23.15, 2.6))
    c = b.pad("C10", 1); b.track(nn("RF_MID"), BK, 0.15, l2, b.pad("L3", 1)); b.track(nn("RF_MID"), BK, 0.15, (c[0], 2.6), c); b.track(nn("RF_ANT"), BK, 0.15, b.pad("L3", 2), a1)
    c2, c3, l = b.pad("C2", 1), b.pad("C3", 1), b.pad("L1", 2)          # RF supply: inductor, 1 uF, 100 nF, pins, all on this face
    for k in (2, 3): q = b.pad("U1", k); b.track("VDD_RF", BK, 0.2, q, (22.85, q[1]), (23.05, c2[1]), c2)
    b.track("VDD_RF", BK, 0.15, c2, (23.45, c2[1]), (23.56, c2[1]+0.11), (23.56, 4.1), (23.4, 4.26), c3); b.track("VDD_RF", BK, 0.2, c3, (l[0]-0.1, l[1]-0.1), l)
    j = b.pad("J1", 20); nm = b.padnet[("J1", "20")]; b.track(nm, F, 0.1, (j[0], j[1]+0.2), (j[0], 7.2), (8.4, 7.5)); b.via(nm, 8.4, 7.5)      # CAMR_D3 between the coil pins of U3
    j = b.pad("J1", 26); nm = b.padnet[("J1", "26")]; b.track(nm, F, 0.1, (j[0], j[1]+0.2), (j[0], 7.1), (7.05, 7.25), (7.05, 8.05), (7.1, 8.1)); b.via(nm, 7.1, 8.1); b.track(nm, I3, 0.1, (7.1, 8.1), (7.35, 8.35), (9.9, 8.35))      # CAMR_D0 dives under the camera supplies
    b.via("VBAT", 21.75, 9.45); b.via("VBAT", 21.25, 9.45)      # the cell current into layer 4
    for y0, y1 in ((3.5, 3.42), (3.85, 3.93)): b.track("VBAT", F, 0.3, (11.7, y0), (12.4, y1)); b.via("VBAT", 12.4, y1)      # left cell: contacts 1 and 3
    b.track("VBAT", F, 0.3, (11.3, 3.66), (11.7, 3.66)); b.track("V31", BK, 0.3, b.pad("U5", 1), (14.75, b.pad("U5", 1)[1]), (14.75, 7.2)); b.via("V31", 14.75, 7.7); b.via("V31", 14.75, 7.2)      # regulator output
    q = b.pad("R14", 2) if b.padnet[("R14", "2")] == "GND" else b.pad("R14", 1); b.via("GND", 4.75, 3.0); b.track("GND", BK, 0.15, (4.75, 3.0), q)
    for a, c, n in ((("U8", 4), ("R3", 1), "ESD_DM"), (("U8", 6), ("R4", 1), "ESD_DP")): b.track([k for k in b.nets if k.split("/")[-1] == n][0], F, 0.12, b.pad(*a), b.pad(*c))
    for x, y in ((20.35, 3.6), (20.35, 4.5), (20.35, 5.5), (20.35, 6.6), (17.35, 3.6), (17.95, 3.6), (17.5, 5.85), (18.75, 4.85), (19.65, 4.85)): b.via("GND", x, y)
    for ux in (3.7, 9.6):
        for dx in (-0.55, 0, 0.55):
            for y in (5.43, 5.98): b.via("GND", ux+dx, y)
    for x in (16.2, 16.7, 17.2): b.via("GND", x, 7.7)
def planes(b):
    e = 0.2; full = [(e, e), (ZONE, e), (ZONE, H-e), (e, H-e)]
    b.zone("GND", [I1, I4], full, "GND plane", clear=0.12, prio=0)
def save(b, name):
    p = ROOT/"build"; p.mkdir(exist_ok=True); b.b.Save(str(p/f"{name}.kicad_pcb")); prj.project(p/f"{name}.kicad_pro", name, RULES, CLASSES, PAT)
if __name__ == "__main__":
    b, _ = base(); hand(b); planes(b); save(b, "placed")
