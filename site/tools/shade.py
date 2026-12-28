#!/usr/bin/env python3
"""Step 3: normals (rounded edges are smooth, flat faces stay flat) and the shading picture.   out/polished.npz -> out/shaded.npz, ../img/parts_ao.webp"""
import math, pathlib, struct, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter
H = pathlib.Path(__file__).resolve().parent; O = H/'out'; Z = np.load(O/'polished.npz'); N = 2048; RAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 192
names = [k[:-2] for k in Z.files if k.endswith('.f')]; res = {}; blob = [struct.pack('<i', len(names))]
def normals(v, f, r, tight=math.cos(math.radians(13)), wide=math.cos(math.radians(52))):
    n = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]); a = np.linalg.norm(n, axis=1); u = n/np.maximum(a, 1e-12)[:, None]; ring = [[] for _ in v]
    for k, t in enumerate(f):
        if a[k] > 1e-10:
            for q in t: ring[q].append(k)
    ring = [np.array(q, int) for q in ring]; out = np.empty((len(f), 3, 3)); ang = np.empty((len(f), 3))
    for i in range(3): p, q = v[f[:, (i+1) % 3]]-v[f[:, i]], v[f[:, (i+2) % 3]]-v[f[:, i]]; ang[:, i] = np.arccos(np.clip((p*q).sum(1)/np.maximum(np.linalg.norm(p, axis=1)*np.linalg.norm(q, axis=1), 1e-12), -1, 1))
    for k, t in enumerate(f):
        for c, q in enumerate(t):
            m = ring[q]
            if not len(m): out[k, c] = u[k]; continue
            d = u[m]@u[k]; ok = d > np.where((r[m] == 1) | (r[k] == 1), wide, tight); s = n[m[ok]].sum(0); l = np.linalg.norm(s); out[k, c] = s/l if l > 1e-9 else u[k]
    return out
for o in names:
    v, f, uv, r = (Z[o+s] for s in ('.v', '.f', '.uv', '.r')); v = v.astype(float); n = normals(v, f, r); p = v[f]
    blob += [struct.pack('<i', len(f)), p.astype('<f4').tobytes(), n.astype('<f4').tobytes(), uv.astype('<f4').tobytes()]
    a = np.concatenate([p.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2)], 1); key = np.concatenate([np.round(a[:, :3]*200), np.round(a[:, 3:6]*60), np.round(a[:, 6:]*8192)], 1).astype(np.int64); _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); res[o+'.a'] = a[i].astype(np.float32); res[o+'.i'] = inv.ravel().astype(np.int32)
(O/'ao.bin').write_bytes(b''.join(blob)); np.savez_compressed(O/'shaded.npz', **res); print('points', sum(len(v) for k, v in res.items() if k.endswith('.a')), 'triangles', sum(len(v)//3 for k, v in res.items() if k.endswith('.i')))
subprocess.run([str(O/'ao'), str(O/'ao.bin'), str(O/'ao.raw'), str(N), str(RAYS), '16'], check=True)
im = Image.fromarray(np.frombuffer((O/'ao.raw').read_bytes(), np.uint8).reshape(N, N)).transpose(Image.FLIP_TOP_BOTTOM); im = im.filter(ImageFilter.GaussianBlur(.7)); im.save(H.parent/'img/parts_ao.webp', quality=80, method=6); im.save(O/'ao.png'); print((H.parent/'img/parts_ao.webp').stat().st_size//1000, 'kB')
