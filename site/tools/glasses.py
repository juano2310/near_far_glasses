#!/usr/bin/env python3
"""The glasses for the web page's 3D scene, from the CAD: every part with smooth normals where the part is smooth, and the flex board in nine
steps from flat to folded, with its components. Last step after parts.py, polish.py (Blender), ao.cpp and shade.py: see all.sh.
-> ../data/glasses.bin, ../data/glasses.json"""
import json, math, pathlib, pickle, sys
import numpy as np
from scipy.spatial import Delaunay, cKDTree
from shapely import contains_xy
from shapely.geometry import Polygon
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / 'hardware/front_revb/gen')]
import geom as G
H = pathlib.Path(__file__).resolve().parent; D = pickle.load(open(H / 'out/parts.pkl', 'rb')); Z = np.load(H / 'out/shaded.npz'); META = D['meta']; blob = bytearray(); parts = []
def put(a, t):
    while len(blob) % 4: blob.append(0)
    o = len(blob); a = np.ascontiguousarray(a, t); blob.extend(a.tobytes()); return [o, int(a.size)]
def smooth(v, f, deg, extra=None):
    """corner normals: faces round a corner that turn less than `deg` against each other share one. extra: numbers per face (colours) that keep corners apart"""
    v = np.round(v, 3); _, i = np.unique(v, axis=0, return_inverse=True); w = np.zeros((i.max()+1, 3)); w[i.ravel()] = v; f = i.ravel()[f]; v = w
    e1, e2 = v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]; n = np.cross(e1, e2); a = np.linalg.norm(n, axis=1); ok = a > 1e-9; f, n, a = f[ok], n[ok], a[ok]; x = extra[ok] if extra is not None else np.zeros((len(f), 0)); u = n/a[:, None]
    ring = [[] for _ in v]; [ring[c].append(k) for k, t in enumerate(f) for c in t]
    c = math.cos(math.radians(deg)); P, N, I, X = [], [], [], []; seen = {}
    for k, t in enumerate(f):
        for q in t:
            m = [j for j in ring[q] if u[j]@u[k] > c]; s = n[m].sum(0); s /= np.linalg.norm(s); key = (q, *np.round(s*60).astype(int), *np.round(x[k]*200).astype(int))
            if key not in seen: seen[key] = len(P); P.append(v[q]); N.append(s); X.append(x[k])
            I.append(seen[key])
    return np.array(P), np.array(N), np.array(I), np.array(X)
def pack(p, n, i, uv=None, c=None):
    n4 = np.zeros((len(n), 4), np.int8); n4[:, :3] = np.round(n*127); p4 = np.zeros((len(p), 4), np.int16); p4[:, :3] = np.round(p*200); r = dict(p=put(p4, '<i2'), n=put(n4, 'i1'), i=put(i, '<u2' if len(p) < 65536 else '<u4'))
    if len(p) >= 65536: r['big'] = 1
    if uv is not None: r['uv'] = put(np.round(np.clip(uv, 0, 1)*65535), '<u2')
    if c is not None: c = c.copy(); c[:, :3] = np.sqrt(np.clip(c[:, :3], 0, 1)); r['c'] = put(np.round(c*255), 'u1')          # colours: square root of linear light, then metal
    return r
# how far each kind of part moves when the glasses come apart (x is outwards), and what it belongs to in the list on the page
EX = {'front': (0, 0, 46), 'port_window': (0, 0, 58), 'lens': (0, 0, 24), 'cell': (0, 0, 5), 'rear_plate': (0, 0, -38), 'nose_piece': (0, -3, -58), 'nose_pad': (0, -3, -72), 'camera': (4, -4, -50), 'camera_glass': (4, -4, -50), 'camera_pod': (8, -7, -74), 'pin': (0, 26, -20),
      'temple_shell': (24, 0, -62), 'core': (4, 0, -62), 'cell_pack': (4, 0, -62), 'cell_parts': (4, 0, -62), 'temple_lid': (-32, -12, -62), 'ear_tip': (24, 0, -86)}
SCREW = {'plate': (0, 0, -64), 'nose': (0, -3, -84), 'pod': (8, -7, -92), 'lid': (-48, -12, -62)}
def base(n): return n[:-2] if n[-2:] in ('_L', '_R') else n
def ex(n): e = EX[{'core_parts': 'core', 'core_board': 'core'}.get(n, base(n))]; return [e[0]*(1 if n.endswith('_L') else -1 if n.endswith('_R') or n.startswith('core') else 0), e[1], e[2]]
twins = {base(k) for k in ('lens_L', 'cell_L', 'nose_piece_L', 'nose_pad_L', 'camera_pod_L', 'ear_tip_L', 'camera_L', 'camera_glass_L', 'pin_L')}
for q in D['parts']:
    n = q['name']; b = base(n)
    if b in twins and n.endswith('_R'): continue
    r = dict(name=n, group=q['group'], explode=ex(n) if n != 'screw' else [0, 0, 0])
    if b in twins: r['twin'] = 1
    if n+'.a' in Z.files:
        a, i = Z[n+'.a'], Z[n+'.i']; r.update(pack(a[:, :3], a[:, 3:6], i, uv=a[:, 6:8]))
        if q['group'] == 'pack': u = np.asarray(q['uv'])[cKDTree(q['v']).query(a[:, :3])[1]]; r['pr'] = put(np.round(np.clip(np.stack([np.where(a[:, 3] > 0, u[:, 0], 1-u[:, 0]), u[:, 1]], 1), 0, 1)*65535), '<u2')      # the label reads the right way from both sides
    elif q['c'] is not None: p, m, i, x = smooth(q['v'], q['f'], 36, q['c']); r.update(pack(p, m, i, c=x))
    elif q['group'] == 'pcb':                                       # its picture: component side above, the other side below; the edge takes the colour of the rim
        v, f = q['v'], q['f']; p, m, i, x = smooth(v, f, 36); uv = np.asarray(q['uv'])[cKDTree(v).query(p)[1]]; up = m[:, 0] > 0; uv = np.stack([uv[:, 0], np.where(up, .5+uv[:, 1]*.5, uv[:, 1]*.5)], 1); r.update(pack(p, m, i, uv=uv))
    else: p, m, i, x = smooth(q['v'], q['f'], 40); r.update(pack(p, m, i))
    parts.append(r)
screws = [dict(at=[round(c, 3) for c in a], dir=[round(c, 4) for c in d], explode=[SCREW[k][0]*(1 if a[0] > .5 else -1 if a[0] < -.5 else 0), *SCREW[k][1:]]) for k, a, d in D['screws']]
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
# the components: each sits on one triangle of the board and follows it
chips = []
for q in D['flex']:
    m = np.array(q['at']); e1, e2 = flat[T[:, 1]]-flat[T[:, 0]], flat[T[:, 2]]-flat[T[:, 0]]; w = m-flat[T[:, 0]]; det = e1[:, 0]*e2[:, 1]-e1[:, 1]*e2[:, 0]; s_ = (w[:, 0]*e2[:, 1]-w[:, 1]*e2[:, 0])/det; t_ = (e1[:, 0]*w[:, 1]-e1[:, 1]*w[:, 0])/det; k = int(np.argmin(np.maximum(0, -np.stack([s_, t_, 1-s_-t_])).max(0))); M = np.linalg.inv(np.stack([e1[k], e2[k]], 1))
    p, n, i, x = smooth(q['v'], q['f'], 36, q['c']); chips.append(dict(name=q['name'], tri=[int(a) for a in T[k]], st=[round(float(s_[k]), 4), round(float(t_[k]), 4)], ex=[round(float(a), 5) for a in M[:, 0]], **pack(p, n, i, c=x)))
flex = dict(count=len(flat), steps=K, bounds=[x0, y0, x1, y1], explode=[0, 0, -16], p=put(np.round(steps*100), '<i2'), xy=put(np.round(flat*100), '<i2'), i=put(T, '<u2'))
out = R / 'site/data'; (out / 'glasses.bin').write_bytes(blob); json.dump(dict(lean=META['lean'], lean_z=META['lean_z'], pd=META['pd'], scale=200, parts=parts, screws=screws, chips=chips, flex=flex), open(out / 'glasses.json', 'w'), separators=(',', ':'))
print(len(parts), 'parts', len(blob)//1000, 'kB', len(flat), 'flex points', x0, y0, x1, y1)
