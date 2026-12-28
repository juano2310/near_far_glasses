#!/usr/bin/env python3
"""site/data/parts_revb.json: one light mesh per part of the current frame, and the flex folded the way it sits in it, for the line drawing
on the page. Run after `python3 -m revb.build mesh` in hardware/cad."""
import base64, json, pathlib, sys
import numpy as np
from scipy.spatial import Delaunay
from shapely.geometry import Polygon
from shapely import contains_xy
R = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(R / 'hardware/front_revb/gen'), str(R / 'hardware/cad')]
import geom as G
b = lambda a, t: base64.b64encode(np.asarray(a).astype(t).tobytes()).decode()
J = json.load(open(R / 'hardware/cad/revb/out/mesh.json')); out = []
SKIP = ('flap_',)                                                      # the flex below has them
for q in J['parts']:
    if q['name'].startswith(SKIP): continue
    out.append(dict(name=q['name'], group={'chip': 'camera' if 'camera' in q['name'] else 'board', 'window': 'gloss'}.get(q['group'], q['group']), explode=q['ex'], v=b(np.round(np.array(q['v'])*100), '<i2'), i=b(q['f'], '<u2')))
# the flex: flat outline, a mesh fine enough for the folds, every point folded with the same function that the board checks use
P = Polygon(G.polygon()); E = P.exterior; n = int(E.length/0.8)
rim = [(q.x, q.y) for q in (E.interpolate(i/n, normalized=True) for i in range(n))]
x0, y0, x1, y1 = P.bounds; xs, ys = np.meshgrid(np.arange(x0, x1, 1.1), np.arange(y0, y1, 1.1)); inner = P.buffer(-0.45); ok = contains_xy(inner, xs, ys)
flat = np.array(rim+list(zip(xs[ok], ys[ok]))); T = Delaunay(flat).simplices; c = flat[T].mean(1); T = T[contains_xy(P, c[:, 0], c[:, 1])]
v = np.array([G.bend(tuple(q))[0] if q[0] >= 0 else np.array(G.bend((-q[0], q[1]))[0])*[-1, 1, 1] for q in flat])
ring = np.arange(len(rim)); seg = np.stack([ring, np.roll(ring, -1)], 1)
out.append(dict(name='flex', group='flex', explode=[0, 34, -4], v=b(np.round(v*100), '<i2'), i=b(T, '<u2'), e=b(seg, '<u2')))
J = dict(units='mm', scale=0.01, lean=J['meta']['lean'], frame="x = wearer's left, y = up, z = forward, origin midway between the corneas", parts=out)
f = R / 'site/data/parts_revb.json'; json.dump(J, open(f, 'w'), separators=(',', ':')); print(len(out), 'parts', f.stat().st_size//1000, 'kB; flex', len(v), len(T), v.min(0).round(1), v.max(0).round(1))
