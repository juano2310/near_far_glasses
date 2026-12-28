"""python3 denoise.py <view.png> <guide_normal.exr> <guide_position.exr>
This Blender build has no denoiser. Averages each pixel with neighbours on the same surface: normals and positions of the
render keep gaps and edges, the picture itself (lightly filtered) keeps shadows and reflections."""
import struct
import sys

import cv2
import numpy as np

R = 5                                                        # radius, pixels


def exr(path):
    """Uncompressed 32 bit scan line EXR -> H x W x channels, channels in alphabetical order."""
    b = open(path, "rb").read()
    i, at = 8, {}
    while b[i]:
        k = b.index(b"\0", i)
        t = b.index(b"\0", k + 1)
        size = struct.unpack_from("<i", b, t + 1)[0]
        at[b[i:k].decode()] = b[t + 5:t + 5 + size]
        i = t + 5 + size
    assert at["compression"] == b"\0", "write the guides without compression"
    x0, y0, x1, y1 = struct.unpack("<4i", at["dataWindow"])
    W, H = x1 - x0 + 1, y1 - y0 + 1
    c, names = at["channels"], []
    j = 0
    while c[j]:
        k = c.index(b"\0", j)
        assert struct.unpack_from("<i", c, k + 1)[0] == 2, "32 bit float expected"
        names.append(c[j:k].decode())
        j = k + 17
    row = np.frombuffer(b, np.dtype([("h", "<2i4"), ("v", "<f4", (len(names), W))]), H, i + 1 + 8 * H)
    out = np.empty((H, W, len(names)), np.float32)
    out[row["h"][:, 0] - y0] = row["v"].transpose(0, 2, 1)
    keep = [m for m, k in enumerate(names) if not k.endswith("A")]
    return out[..., keep][..., :3]


f, fn, fp = sys.argv[1:4]
im = cv2.imread(f)
n, q = exr(fn), exr(fp)
assert n.shape[:2] == q.shape[:2] == im.shape[:2], (n.shape, q.shape, im.shape)
q = np.nan_to_num(np.clip(q, -1e3, 1e3))
g = cv2.fastNlMeansDenoisingColored(im, None, 4, 4, 5, 15)
lum = cv2.GaussianBlur(cv2.cvtColor(g, cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(np.float32)
h = 5.0 + 6.0 * np.clip((100 - lum) / 40, 0, 1)              # dark parts carry more grain
g = cv2.GaussianBlur(g, (0, 0), 0.8).astype(np.float32)
src = im.astype(np.float32)
num, den = np.zeros_like(src), np.zeros(src.shape[:2], np.float32)
H, W = den.shape
for dy in range(-R, R + 1):
    for dx in range(-R, R + 1):
        if dx * dx + dy * dy > R * R + 1:
            continue
        y0, y1, x0, x1 = max(0, -dy), min(H, H - dy), max(0, -dx), min(W, W - dx)
        a, b = (slice(y0, y1), slice(x0, x1)), (slice(y0 + dy, y1 + dy), slice(x0 + dx, x1 + dx))
        dn = n[a] - n[b]
        dq = np.abs(((q[b] - q[a]) * n[a]).sum(-1))          # distance from the tangent plane, 1 = 100 mm
        dc = g[a] - g[b]
        w = np.exp(-(dn * dn).sum(-1) / 0.02 - (dq / 0.003) ** 2 - (dc * dc).sum(-1) / 3 / (2 * h[a] ** 2))
        num[a] += src[b] * w[..., None]
        den[a] += w
cv2.imwrite(f, np.clip(num / den[..., None] + 0.5, 0, 255).astype(np.uint8))
