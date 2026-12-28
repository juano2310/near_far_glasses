#!/usr/bin/env python3
"""Reads the finished gerbers and drill file back with an independent library (gerbonara) and compares them with the board. usage: check_gerbers.py core|front"""
import sys, json, pathlib, warnings; warnings.filterwarnings("ignore")
from gerbonara import GerberFile, ExcellonFile
HW = pathlib.Path(__file__).resolve().parents[2]; n = sys.argv[1]; G = HW/n/"fab/gerbers"; d = json.load(open(HW/n/"build/geo_final.json")); bad = 0
edge = GerberFile.open(next(G.glob("*Edge_Cuts*"))); (x0, y0), (x1, y1) = edge.bounding_box(unit="mm"); print(f"{n}: outline {x1-x0-0.05:.2f} x {y1-y0-0.05:.2f} mm")
dr = ExcellonFile.open(next(G.glob("*.drl"))); holes = [o for o in dr.objects]; print(f"  holes {len(holes)}, vias on the board {len(d['vias'])}"); bad += len(holes) != len(d["vias"])
hs = {(round(o.x, 3), round(o.y, 3)) for o in holes}; vs = {(round(v["pos"][0]+100, 3), round(-v["pos"][1]-100, 3)) for v in d["vias"]}
miss = [v for v in vs if not any(abs(v[0]-h[0]) < 0.002 and abs(v[1]-h[1]) < 0.002 for h in hs)]; print("  vias without a hole at the same place:", len(miss)); bad += len(miss)
for f in sorted(G.glob("*.g*")):
    if f.suffix in (".gbrjob",): continue
    g = GerberFile.open(f); b = g.bounding_box(unit="mm"); inside = b is None or (b[0][0] > x0-0.3 and b[0][1] > y0-0.3 and b[1][0] < x1+0.3 and b[1][1] < y1+0.3); need = "Fold" not in f.name and "map" not in f.name; print(f"  {f.name:42s} {len(g.objects):6d} objects {'' if inside else 'reaches past the outline'}{' EMPTY' if not len(g.objects) else ''}"); bad += (not len(g.objects)) or (need and not inside)
print("  result:", "OK" if not bad else f"{bad} problems"); sys.exit(int(bad > 0))
