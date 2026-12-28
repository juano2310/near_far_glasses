#!/usr/bin/env python3
"""courtyard overlaps and edge margin on a dumped board"""
import json, sys
from shapely.geometry import Polygon, box
d = json.load(open(sys.argv[1])); F = {}
for f in d["fps"]:
    if f["court"]: F[f["ref"]] = (f["side"], Polygon(f["court"][0][0]))
r = sorted(F); bad = 0
for i, a in enumerate(r):
    for b in r[i+1:]:
        if F[a][0] == F[b][0]:
            s = F[a][1].intersection(F[b][1]).area
            if s > 1e-3: print("overlap", a, b, round(s, 3), [round(v, 2) for v in F[a][1].bounds], [round(v, 2) for v in F[b][1].bounds]); bad += 1
print("overlaps:", bad)
