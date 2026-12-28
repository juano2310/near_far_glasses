"""Shared pcbnew (KiCad 7, python3.12) helpers for the Near Far boards"""
import pcbnew, json, math, pathlib
from pcbnew import FromMM as mm, ToMM, VECTOR2I
OX, OY = 100.0, 100.0
def V(x, y): return VECTOR2I(mm(OX+x), mm(OY+y))
def poly(pts):
    c = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts: c.Append(V(x, y))
    c.SetClosed(True); return c
class B:
    def __init__(s, layers, thick, title, date="2026-12-27"):
        s.b = pcbnew.BOARD(); s.b.SetCopperLayerCount(layers); s.ds = s.b.GetDesignSettings(); s.ds.SetBoardThickness(mm(thick))
        t = s.b.GetTitleBlock(); t.SetTitle(title); t.SetCompany("Risso Design"); t.SetRevision("A"); t.SetDate(date)
        s.nets = {}; s.fp = {}
    def reload(s, path):
        s.b = pcbnew.LoadBoard(path); s.nets = {n: s.b.FindNet(n) for n in s.nets}; s.fp = {f.GetReference(): f for f in s.b.GetFootprints()}
    def set_nets(s, nets):
        s.padnet = {k: n for n, v in nets.items() for k in v}
        for n in sorted(nets):
            i = pcbnew.NETINFO_ITEM(s.b, n); s.b.Add(i); s.nets[n] = i
    def load(s, lib, parts):
        s._l = {r: pcbnew.FootprintLoad(str(lib), p["fp"]) for r, p in parts.items()}; s.parts = parts
        for r, f in s._l.items(): assert f, r
    def place(s, ref, x, y, a=0, side="F", libname="nf"):
        """a = angle seen on the front view before mirroring; back parts are mirrored left-right"""
        f = s._l[ref]; p = s.parts[ref]; f.SetFPID(pcbnew.LIB_ID(libname, p["fp"])); f.SetReference(ref); f.SetValue(p["value"])
        s.b.Add(f); f.SetPosition(V(x, y)); f.SetOrientationDegrees(a)
        if side == "B": f.Flip(V(x, y), True)
        for q in f.Pads():
            n = s.padnet.get((ref, q.GetNumber()))
            if n: q.SetNet(s.nets[n])
        at = 0
        if p.get("dnp"): at = f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM; f.SetAttributes(at)
        s.fp[ref] = f; return f
    def pad(s, ref, num):
        for q in s.fp[ref].Pads():
            if q.GetNumber() == str(num): c = q.GetPosition(); return (round(ToMM(c.x)-OX, 4), round(ToMM(c.y)-OY, 4))
        raise KeyError((ref, num))
    def track(s, net, layer, w, *pts, lock=True):
        t = None
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) < 1e-5: continue
            t = pcbnew.PCB_TRACK(s.b); t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(s.nets[net]); t.SetLocked(lock); s.b.Add(t)
        return t
    def arc(s, net, layer, w, a, m, b, lock=True):
        t = pcbnew.PCB_ARC(s.b); t.SetStart(V(*a)); t.SetMid(V(*m)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(s.nets[net]); t.SetLocked(lock); s.b.Add(t)
    def via(s, net, x, y, d=0.4, h=0.2, lock=True):
        v = pcbnew.PCB_VIA(s.b); v.SetPosition(V(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(h)); v.SetNet(s.nets[net]); v.SetLocked(lock); s.b.Add(v); return v
    def zone(s, net, layers, pts, name="", clear=0.12, minw=0.1, prio=0, solid=False, hatch=None, thermal=(0.15, 0.15), islands=None):
        z = pcbnew.ZONE(s.b); z.SetLayerSet(lset(layers)); z.Outline().AddOutline(poly(pts))
        if net: z.SetNet(s.nets[net])
        z.SetLocalClearance(mm(clear)); z.SetMinThickness(mm(minw)); z.SetAssignedPriority(prio); z.SetZoneName(name)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(thermal[0])); z.SetThermalReliefSpokeWidth(mm(thermal[1]))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if islands: z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_AREA); z.SetMinIslandArea(int(islands*1e12))
        if hatch: z.SetFillMode(pcbnew.ZONE_FILL_MODE_HATCH_PATTERN); z.SetHatchThickness(mm(hatch[0])); z.SetHatchGap(mm(hatch[1])); z.SetHatchOrientation(pcbnew.EDA_ANGLE(hatch[2], pcbnew.DEGREES_T))
        s.b.Add(z); return z
    def keepout(s, layers, pts, name, tracks=True, vias=True, pads=False, pour=True, fps=False):
        z = pcbnew.ZONE(s.b); z.SetIsRuleArea(True); z.SetLayerSet(lset(layers)); z.Outline().AddOutline(poly(pts))
        z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowPads(pads); z.SetDoNotAllowCopperPour(pour); z.SetDoNotAllowFootprints(fps); z.SetZoneName(name); s.b.Add(z); return z
    def gline(s, a, b, layer, w=0.05):
        g = pcbnew.PCB_SHAPE(s.b, pcbnew.SHAPE_T_SEGMENT); g.SetStart(V(*a)); g.SetEnd(V(*b)); g.SetLayer(layer); g.SetWidth(mm(w)); s.b.Add(g)
    def garc(s, a, m, b, layer, w=0.05):
        g = pcbnew.PCB_SHAPE(s.b, pcbnew.SHAPE_T_ARC); g.SetArcGeometry(V(*a), V(*m), V(*b)); g.SetLayer(layer); g.SetWidth(mm(w)); s.b.Add(g)
    def gpoly(s, pts, layer, w=0.0):
        g = pcbnew.PCB_SHAPE(s.b, pcbnew.SHAPE_T_POLY); ps = pcbnew.SHAPE_POLY_SET(); ps.AddOutline(poly(pts)); g.SetPolyShape(ps); g.SetFilled(True); g.SetWidth(mm(w)); g.SetLayer(layer); s.b.Add(g)
def lset(l):
    q = pcbnew.LSET()
    for x in (l if isinstance(l, (list, tuple)) else [l]): q.AddLayer(x)
    return q
