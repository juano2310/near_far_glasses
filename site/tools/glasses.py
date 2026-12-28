#!/usr/bin/env python3
"""The glasses for the web page's 3D scene, from the CAD: every part with smooth normals where the part is smooth, and the flex board in nine
steps from flat to folded. Run after `python3 -m revb.build mesh` in hardware/cad.      -> ../data/glasses.bin, ../data/glasses.json"""
import json, math, pathlib, sys
import numpy as np
from scipy.spatial import Delaunay
from shapely import contains_xy
from shapely.geometry import Polygon
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / 'hardware/front_revb/gen')]
import geom as G
J = json.load(open(R / 'hardware/cad/revb/out/mesh.json')); blob = bytearray(); parts = []
def put(a, t):
    while len(blob) % 4: blob.append(0)
    o = len(blob); a = np.ascontiguousarray(a, t); blob.extend(a.tobytes()); return [o, int(a.size)]
def smooth(v, f, deg):
    """corner normals: faces round a corner that turn less than `deg` against each other share one"""
    v = np.round(v, 3); _, i = np.unique(v, axis=0, return_inverse=True); w = np.zeros((i.max()+1, 3)); w[i.ravel()] = v; f = i.ravel()[f]; v = w
    e1, e2 = v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]; n = np.cross(e1, e2); a = np.linalg.norm(n, axis=1); ok = a > 1e-9; f, n, a = f[ok], n[ok], a[ok]; u = n/a[:, None]
    ring = [[] for _ in v]; [ring[c].append(k) for k, t in enumerate(f) for c in t]
    c = math.cos(math.radians(deg)); P, N, I = [], [], []; seen = {}
    for k, t in enumerate(f):
        for q in t:
            m = [j for j in ring[q] if u[j]@u[k] > c]; s = n[m].sum(0); s /= np.linalg.norm(s); key = (q, *np.round(s*60).astype(int))
            if key not in seen: seen[key] = len(P); P.append(v[q]); N.append(s)
            I.append(seen[key])
    return np.array(P), np.array(N), np.array(I)
CREASE = {'lens': 30, 'cell': 30, 'metal': 40, 'soft': 40}
for q in J['parts']:
    if q['name'].startswith('flap_'): continue
    p, n, i = smooth(np.array(q['v'], float), np.array(q['f']), CREASE.get(q['group'], 34)); assert len(p) < 65536
    n4 = np.zeros((len(n), 4), np.int8); n4[:, :3] = np.round(n*127); p4 = np.zeros((len(p), 4), np.int16); p4[:, :3] = np.round(p*200)
    parts.append(dict(name=q['name'], group='sensor' if q['name'] == 'depth_sensor' else 'camera' if q['name'].startswith('camera_') and q['group'] == 'chip' else q['group'], explode=q['ex'], p=put(p4, '<i2'), n=put(n4, 'i1'), i=put(i, '<u2')))
# ---- the flex board: the same folds as hardware/front_revb, each opened to a share t of its angle
def path(pts, lens, d, t):                                        # walk a polyline whose turns are scaled by t
    h0 = math.atan2(pts[1][1]-pts[0][1], pts[1][0]-pts[0][0]); x, z = pts[0]; k = 0; h = h0; first = 0
    for a, b, l in zip(pts, pts[1:], lens):
        g = math.atan2(b[1]-a[1], b[0]-a[0]); h = g*t+first; s = min(d, l); x += math.cos(h)*s; z += math.sin(h)*s; d -= s
        if d <= 0: break
    if d > 0: x += math.cos(h)*d; z += math.sin(h)*d
    return x, z
def bend(p, t):
    s = 1 if p[0] >= 0 else -1; x, y = abs(p[0]), p[1]; w = G.where(p)
    if w == 'tail':
        bp = list(G.BP); lens = [b-a for a, b in zip(G.BL, G.BL[1:])]; end = (bp[-1][0]+G.TDS[0]*50, bp[-1][1]+G.TDS[2]*50)
        X, Z = path(bp+[end], lens+[1e3], x-G.XB, t); return s*X, y, Z
    if w == 'camera':
        X, Y = x-G.F[0], y-G.F[1]; u = X*G.U[0]+Y*G.U[1]; k = X*G.F0[0]+Y*G.F0[1]; r, z, a, n = G.KA, 0., 0., 24
        for i in range(n):
            q = (i+.5)*(k-G.KA)/n; a = t*min(q/G.RC, G.TILT); r += math.cos(a)*(k-G.KA)/n; z -= math.sin(a)*(k-G.KA)/n
        return s*(G.F[0]+u*G.U[0]+r*G.F0[0]), G.F[1]+u*G.U[1]+r*G.F0[1], G.ZF+z
    if w == 'branch':
        P = [(-a, b) for a, b in G.STEP]; L = [math.dist(a, b) for a, b in zip(P, P[1:])]; Y, Z = path(P+[(P[-1][0]+50, P[-1][1])], L+[1e3], G.STEP[0][0]-y, t); return p[0], -Y, Z
    return p[0], y, G.ZF
A = Polygon(G.polygon()); E = A.exterior; n = int(E.length/0.5); rim = [(q.x, q.y) for q in (E.interpolate(i/n, normalized=True) for i in range(n))]
x0, y0, x1, y1 = A.bounds; xs, ys = np.meshgrid(np.arange(x0, x1, .7), np.arange(y0, y1, .9)); ok = contains_xy(A.buffer(-.35), xs, ys)
flat = np.array(rim+list(zip(xs[ok], ys[ok]))); T = Delaunay(flat).simplices; c = flat[T].mean(1); T = T[contains_xy(A, c[:, 0], c[:, 1])]
a, b, c = flat[T[:, 0]], flat[T[:, 1]], flat[T[:, 2]]; u, v = b-a, c-a; flip = u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0] < 0; T[flip] = T[flip][:, ::-1]
K = 9; steps = np.array([[bend(tuple(q), k/(K-1)) for q in flat] for k in range(K)])
err = np.abs(steps[-1]-np.array([G.bend(tuple(q))[0] for q in flat])).max(); print('folded, against the board checks: off by at most %.3f mm' % err); assert err < .15
flex = dict(count=len(flat), steps=K, bounds=[x0, y0, x1, y1], explode=[0, 0, -10], p=put(np.round(steps*100), '<i2'), xy=put(np.round(flat*100), '<i2'), i=put(T, '<u2'))
out = R / 'site/data'; (out / 'glasses.bin').write_bytes(blob); json.dump(dict(lean=J['meta']['lean'], lean_z=J['meta']['lean_z'], pd=J['meta']['pd'], scale=200, parts=parts, flex=flex), open(out / 'glasses.json', 'w'), separators=(',', ':'))
print(len(parts), 'parts', len(blob)//1000, 'kB', len(flat), 'flex points', x0, y0, x1, y1)
