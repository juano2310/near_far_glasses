#!/usr/bin/env python3
"""Smallest solder mask web per side. Openings = pad shape (expansion 0) + the gang windows. Pads inside one window count as one opening.
usage: check_mask.py geo.json [limit 0.22]"""
import sys, json
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
def run(geo, limit=0.22, out=print):
    d = json.load(open(geo)); bad = 0; res = {}
    for side in ("F", "B"):
        o = [(p["ref"]+"."+(p["num"] or "-"), Polygon(p.get("mask", p["poly"])[0][0])) for p in d["pads"] if side+".Mask" in p["layers"]]
        o += [(w["ref"]+".window", Polygon(w["poly"][0][0])) for w in d.get("maskwin", []) if w["layer"] == side+".Mask" and w["poly"]]
        u = unary_union([g for _, g in o]); G = list(u.geoms) if hasattr(u, "geoms") else [u]; names = []
        for g in G: names.append(", ".join(sorted({n for n, q in o if q.intersects(g)}, key=len)[:2]))
        T = STRtree(G); L = []
        for i, g in enumerate(G):
            for j in T.query(g.buffer(0.45)):
                if j > i: L.append((round(g.distance(G[j]), 4), names[i], names[j]))
        L.sort(); low = [q for q in L if q[0] < limit-1e-4]; bad += len(low); res[side] = L[0] if L else None
        out(f"{side}.Mask: {len(o)} openings, smallest webs: " + "; ".join(f"{a:.3f} mm {b} | {c}" for a, b, c in L[:4]) + (f"  -> {len(low)} BELOW {limit}" if low else f"  -> all at or above {limit} mm"))
    return bad, res
if __name__ == "__main__": sys.exit(run(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.22)[0] > 0)
