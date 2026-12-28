#!/usr/bin/python3.12
"""board -> json geometry for the previewer and the checks: dump.py in.kicad_pcb out.json"""
import sys, json, math, pcbnew
from pcbnew import ToMM
b = pcbnew.LoadBoard(sys.argv[1]); O = 100.0
def pt(p): return [round(ToMM(p.x)-O, 4), round(ToMM(p.y)-O, 4)]
def polys(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i); h = [[pt(ps.Hole(i, k).CPoint(j)) for j in range(ps.Hole(i, k).PointCount())] for k in range(ps.HoleCount(i))]
        out.append([[pt(o.CPoint(j)) for j in range(o.PointCount())], h])
    return out
d = dict(pads=[], tracks=[], vias=[], zones=[], fps=[], edge=[], silk=[], maskwin=[])
def shp(q, layer, margin=0):
    ps = pcbnew.SHAPE_POLY_SET(); q.TransformShapeToPolygon(ps, layer, margin, 5000); return polys(ps)
for f in b.GetFootprints():
    cy = f.GetCourtyard(pcbnew.F_CrtYd if not f.IsFlipped() else pcbnew.B_CrtYd)
    d["fps"].append(dict(ref=f.GetReference(), pos=pt(f.GetPosition()), side="B" if f.IsFlipped() else "F", court=polys(cy), rot=f.GetOrientationDegrees()))
    for q in f.Pads():
        ls = [l for l in ("F.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Paste", "B.Paste") if q.IsOnLayer(b.GetLayerID(l))]
        L = b.GetLayerID(ls[0]); d["pads"].append(dict(ref=f.GetReference(), num=q.GetNumber(), net=q.GetNetname(), layers=ls, poly=shp(q, L), pos=pt(q.GetPosition()), **({"mask": shp(q, L, q.GetSolderMaskExpansion())} if any("Mask" in l for l in ls) else {})))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: d["vias"].append(dict(net=t.GetNetname(), pos=pt(t.GetPosition()), d=ToMM(t.GetWidth()), h=ToMM(t.GetDrill())))
    else:
        e = dict(net=t.GetNetname(), layer=t.GetLayerName(), w=ToMM(t.GetWidth()), a=pt(t.GetStart()), b=pt(t.GetEnd()))
        if t.Type() == pcbnew.PCB_ARC_T: e["m"] = pt(t.GetMid())
        d["tracks"].append(e)
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for l in z.GetLayerSet().Seq():
        if z.HasFilledPolysForLayer(l): d["zones"].append(dict(net=z.GetNetname(), layer=b.GetLayerName(l), poly=polys(z.GetFilledPolysList(l)), name=z.GetZoneName()))
def circle(c, r, n=24): return [[c[0]+r*math.cos(2*math.pi*k/n), c[1]+r*math.sin(2*math.pi*k/n)] for k in range(n)]
def capsule(a, b_, w, n=8):
    t = math.atan2(b_[1]-a[1], b_[0]-a[0]); r = w/2
    return [[b_[0]+r*math.cos(t-math.pi/2+math.pi*k/n), b_[1]+r*math.sin(t-math.pi/2+math.pi*k/n)] for k in range(n+1)]+[[a[0]+r*math.cos(t+math.pi/2+math.pi*k/n), a[1]+r*math.sin(t+math.pi/2+math.pi*k/n)] for k in range(n+1)]
def g(it, key):
    if it.GetClass() in ("PTEXT", "MTEXT", "PCB_TEXT", "FP_TEXT"): return
    S = it.GetShape(); w = max(ToMM(it.GetWidth()), 0.001); out = []
    if S == pcbnew.SHAPE_T_SEGMENT: out = [[capsule(pt(it.GetStart()), pt(it.GetEnd()), w), []]]
    elif S == pcbnew.SHAPE_T_ARC:
        c = pt(it.GetCenter()); a = pt(it.GetStart()); r = math.dist(c, a); t0 = math.atan2(a[1]-c[1], a[0]-c[0]); sw = math.radians(it.GetArcAngle().AsDegrees()); n = 12
        q = [[c[0]+r*math.cos(t0+sw*k/n), c[1]+r*math.sin(t0+sw*k/n)] for k in range(n+1)]; out = [[capsule(u, v, w), []] for u, v in zip(q, q[1:])]
    elif S == pcbnew.SHAPE_T_CIRCLE:
        c = pt(it.GetCenter()); r = ToMM(it.GetRadius()); out = [[circle(c, r+w/2), [] if it.IsFilled() else [circle(c, max(r-w/2, 0.001))]]]
    elif S == pcbnew.SHAPE_T_POLY: out = polys(it.GetPolyShape())
    elif S == pcbnew.SHAPE_T_RECT:
        a, c = pt(it.GetStart()), pt(it.GetEnd()); q = [a, [c[0], a[1]], c, [a[0], c[1]], a]; out = [[capsule(u, v, w), []] for u, v in zip(q, q[1:])]
    d[key].append(dict(layer=it.GetLayerName(), poly=out, center=[pt(it.GetStart()), pt(it.GetEnd())] if S in (pcbnew.SHAPE_T_SEGMENT, pcbnew.SHAPE_T_ARC) else None))
for it in b.GetDrawings():
    if it.GetLayerName() == "Edge.Cuts": g(it, "edge")
    elif it.GetLayerName() in ("F.Silkscreen", "B.Silkscreen", "F.SilkS", "B.SilkS"): g(it, "silk")
for f in b.GetFootprints():
    for it in f.GraphicalItems():
        if it.GetLayerName() in ("F.Silkscreen", "B.Silkscreen", "F.SilkS", "B.SilkS"): g(it, "silk")
for f in b.GetFootprints():
    for it in f.GraphicalItems():
        if it.GetLayerName() in ("F.Mask", "B.Mask") and it.GetClass() != "MTEXT":
            a, c = pt(it.GetStart()), pt(it.GetEnd()); r = [a, [c[0], a[1]], c, [a[0], c[1]]] if f.GetOrientationDegrees() % 90 == 0 and it.GetShape() == pcbnew.SHAPE_T_RECT else None
            if r is None and it.GetShape() == pcbnew.SHAPE_T_POLY: 
                th = f.GetOrientation().AsRadians(); fx, fy = pt(f.GetPosition()); r = [[round(fx+(x+O)*math.cos(th)+(y+O)*math.sin(th), 4), round(fy-(x+O)*math.sin(th)+(y+O)*math.cos(th), 4)] for x, y in polys(it.GetPolyShape())[0][0]]   # footprint polygons are stored in local coordinates
            if r is None: raise SystemExit("mask shape in "+f.GetReference())
            d["maskwin"].append(dict(ref=f.GetReference(), layer=it.GetLayerName(), poly=[[r, []]]))
json.dump(d, open(sys.argv[2], "w"))
