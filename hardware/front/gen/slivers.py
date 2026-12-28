#!/usr/bin/python3.12
"""Ground copper that no via, bar or pad ties to the rest: small slivers get a no-copper area, a large piece stops the build. slivers.py board"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]/"core/gen"))
import pcbnew, pour
from pcbnew import VECTOR2I
from shapely.ops import unary_union
from shapely.geometry import Polygon
p = sys.argv[1]; tot = 0
for rnd in range(5):
    for _ in range(2): b = pcbnew.LoadBoard(p); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(p)
    b = pcbnew.LoadBoard(p); pc, _, comps = pour.graph(b, "GND"); lay = {}
    for c in comps[1:]:
        a = sum(pc[i][1].area for i in c); assert a < 6, ("separate ground", [(b.GetLayerName(pc[i][0]), pc[i][1].bounds) for i in c])
        for i in c: lay.setdefault(pc[i][0], []).append(pc[i][1].buffer(0.07))
    if not lay: break
    for l, gs in lay.items():
        u = unary_union(gs); 
        for g in (u.geoms if u.geom_type == "MultiPolygon" else [u]):
            tot += 1; z = pcbnew.ZONE(b); z.SetIsRuleArea(True); s = pcbnew.LSET(); s.AddLayer(l); z.SetLayerSet(s); o = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in list(Polygon(g.exterior).simplify(0.01).exterior.coords)[:-1]: o.Append(VECTOR2I(int((x+100)*1e6), int((y+100)*1e6)))
            o.SetClosed(True); z.Outline().AddOutline(o); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowCopperPour(True); z.SetZoneName(f"no copper sliver {tot}"); b.Add(z)
    b.Save(p)
b.BuildConnectivity(); print("slivers closed", tot, "ground groups", len(comps), "open connections as saved", b.GetConnectivity().GetUnconnectedCount(False))
