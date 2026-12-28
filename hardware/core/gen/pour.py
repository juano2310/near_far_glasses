"""What a ground pour really connects. Fills the zones, builds the graph pieces-vias-tracks-pads the way KiCad does, adds a via to every piece that
hangs alone and names the ones it cannot help. Runs under python3.12 (pcbnew)."""
import pcbnew, math, collections
from pcbnew import ToMM
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
O = 100.0
P = lambda q: (ToMM(q.x)-O, ToMM(q.y)-O)
def pieces(b, net):
    out = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != net: continue
        for l in z.GetLayerSet().Seq():
            if not z.HasFilledPolysForLayer(l): continue
            ps = z.GetFilledPolysList(l)
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i); g = Polygon([P(o.CPoint(j)) for j in range(o.PointCount())], [[P(ps.Hole(i, k).CPoint(j)) for j in range(ps.Hole(i, k).PointCount())] for k in range(ps.HoleCount(i))]).buffer(0)
                out.append((l, g, z.GetZoneName()))
    return out
def graph(b, net):
    pc = pieces(b, net); n = len(pc); par = list(range(n)); items = []
    def find(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    fat = [(l, g.buffer(0.01)) for l, g, _ in pc]
    for t in b.GetTracks():
        if t.GetNetname() != net: continue
        if t.GetClass() == "PCB_VIA": sh = Point(P(t.GetPosition())); ls = None
        else: sh = None; ls = t.GetLayer()
        hit = []
        for i, (l, g) in enumerate(fat):
            if sh is not None: ok = g.distance(sh) < ToMM(t.GetWidth())/2
            else: ok = l == ls and (g.contains(Point(P(t.GetStart()))) or g.contains(Point(P(t.GetEnd()))))
            if ok: hit.append(i)
        items.append((t, hit))
    for f in b.GetFootprints():
        for q in f.Pads():
            if q.GetNetname() == net:
                ps = pcbnew.SHAPE_POLY_SET(); L = pcbnew.F_Cu if q.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu; q.TransformShapeToPolygon(ps, L, 0, 5000); o = ps.Outline(0); sh = Polygon([P(o.CPoint(j)) for j in range(o.PointCount())])
                items.append((q, [i for i, (l, g) in enumerate(fat) if q.IsOnLayer(l) and g.intersects(sh)]))
    # tracks, vias and pads are nodes too: a chain of ground traces joins two pieces even where its middle has no pour around it
    par += [n+k for k in range(len(items))]; ends = collections.defaultdict(list)
    for k, (t, h) in enumerate(items):
        for i in h: par[find(i)] = find(n+k)
        if t.GetClass() in ("PCB_TRACK", "PCB_ARC"):
            for e in (t.GetStart(), t.GetEnd()): ends[(t.GetLayer(), round(e.x/2000), round(e.y/2000))].append((k, e))
    for v in ends.values():
        for k, _ in v[1:]: par[find(n+k)] = find(n+v[0][0])
    for k, (t, h) in enumerate(items):
        if t.GetClass() in ("PCB_VIA", "PAD"):
            for (l, _, _), v in ends.items():
                if t.IsOnLayer(l) and t.HitTest(v[0][1]): par[find(n+k)] = find(n+v[0][0])
    c = collections.defaultdict(list)
    for i in range(n): c[find(i)].append(i)
    comps = sorted(c.values(), key=lambda v: -sum(pc[i][1].area for i in v)); return pc, items, comps
def tidy(b, net, add_via, verbose=True):
    """add_via(p) -> bool tries to place a stitching via at p (board coordinates, mm)"""
    F = pcbnew.ZONE_FILLER(b)
    for rnd in range(6):
        F.Fill(b.Zones()); pc, items, comps = graph(b, net)
        main = set(comps[0]) if comps else set(); added = 0
        for c in comps[1:]:
            done = False
            for i in c:
                l, g, nm = pc[i]; m = unary_union([pc[k][1] for k in main if pc[k][0] != l]).intersection(g).buffer(-0.1)
                if m.is_empty: continue
                x0, y0, x1, y1 = m.bounds; nx = max(1, int((x1-x0)/0.1)); ny = max(1, int((y1-y0)/0.1))
                for a in range(nx+1):
                    for k in range(ny+1):
                        p = (x0+(x1-x0)*a/nx, y0+(y1-y0)*k/ny)
                        if m.contains(Point(p)) and add_via(p): done = True; added += 1; break
                    if done: break
                if done: break
            if verbose and not done: print("  loose piece", [(b.GetLayerName(pc[i][0]), pc[i][2], [round(v, 2) for v in pc[i][1].bounds], round(pc[i][1].area, 3)) for i in c])
        if verbose: print(f"  pour {net} round {rnd}: {len(pc)} pieces, {len(comps)} groups, {added} vias added")
        if not added: break
    return comps
