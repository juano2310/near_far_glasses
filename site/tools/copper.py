#!/usr/bin/env python3
"""The flex board's own artwork as two textures: red = copper, green = bare pads, blue = print. python3.12 copper.py (needs pcbnew, cairocffi, Pillow)"""
import json, pathlib, sys
import cairocffi as cairo, numpy as np, pcbnew
from PIL import Image
R = pathlib.Path(__file__).resolve().parents[2]; B = json.load(open(R / 'site/data/glasses.json'))['flex']['bounds']; b = pcbnew.LoadBoard(str(R / 'hardware/front_revb/front.kicad_pcb')); mm = pcbnew.ToMM
S = 4096/(B[2]-B[0]); W, H = 4096, int((B[3]-B[1])*S+.5)
e = b.GetBoardEdgesBoundingBox(); w = b.GetDrawings(); xs = []
pts = []
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts: bb = d.GetBoundingBox(); pts += [(mm(bb.GetLeft()), mm(bb.GetTop())), (mm(bb.GetRight()), mm(bb.GetBottom()))]
lw = 0.0; ox = (min(p[0] for p in pts)+max(p[0] for p in pts))/2; oy = max(p[1] for p in pts); print('edges', min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), oy, 'bounds', B)
X = lambda v: (mm(v)-ox-(B[0]+B[2])/2-B[0]+(B[0]+B[2]))*S if 0 else (mm(v)-ox+(B[2]-B[0])/2)*S
Y = lambda v: H-(oy-mm(v))*S if 0 else H-(oy-mm(v))*S
def paint(layer, what):
    s = cairo.ImageSurface(cairo.FORMAT_A8, W, H); c = cairo.Context(s); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(1, 1, 1, 1)
    def poly(ps):
        for i in range(ps.OutlineCount()):
            for o in [ps.Outline(i)]+[ps.Hole(i, h) for h in range(ps.HoleCount(i))]:
                for k in range(o.PointCount()): q = o.CPoint(k); (c.move_to if k == 0 else c.line_to)(X(q.x), Y(q.y))
                c.close_path()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.fill()
    if what == 'copper':
        for t in b.GetTracks():
            if t.GetClass() == 'PCB_VIA': c.arc(X(t.GetPosition().x), Y(t.GetPosition().y), mm(t.GetWidth())/2*S, 0, 7); c.fill()
            elif t.IsOnLayer(layer):
                c.set_line_width(max(1.5, mm(t.GetWidth())*S)); c.move_to(X(t.GetStart().x), Y(t.GetStart().y)); c.line_to(X(t.GetEnd().x), Y(t.GetEnd().y)); c.stroke()
    if what == 'pads':
        for f in b.GetFootprints():
            for p in f.Pads():
                if p.IsOnLayer(layer): ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, layer, 0, 2000); poly(ps)
    if what == 'silk':
        it = list(b.GetDrawings())+[g for f in b.GetFootprints() for g in f.GraphicalItems()]
        for d in it:
            if d.GetLayer() != layer: continue
            ps = pcbnew.SHAPE_POLY_SET()
            try: d.TransformShapeToPolygon(ps, layer, 0, 2000)
            except Exception: continue
            poly(ps)
    a = np.ndarray((H, s.get_stride()), np.uint8, bytes(s.get_data()))[:, :W].copy(); return a
for n, cu, sk in (('front', pcbnew.F_Cu, pcbnew.F_SilkS), ('back', pcbnew.B_Cu, pcbnew.B_SilkS)):
    im = np.stack([paint(sk, 'silk'), paint(cu, 'pads'), paint(cu, 'copper')], -1); Image.fromarray(im[..., ::-1]).save(R / f'site/img/flex_{n}.webp', quality=80, method=6); print(n, im.shape, im.mean((0, 1)))
