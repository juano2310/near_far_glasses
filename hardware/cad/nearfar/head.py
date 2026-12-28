"""Head, nose and eyes as closed meshes in the head frame, from survey means. Only for fit checks and pictures.

NIOSH head-and-face survey (Zhuang and Bradtmiller, table 8, male / female means, mm): head breadth 153 / 146.8, bizygomatic
143.5 / 135.1, minimum frontal 105.5 / 102.9, subnasale-sellion 52.0 / 48.2, nose protrusion 21.1 / 19.8, nose breadth
36.6 / 33.2, nasal root breadth 16.6 / 16.3, pupillary distance 64.5 / 61.9. The model uses the mean of both.
The place of the sellion in front of the cornea (7 mm) is an assumption: it varies by several millimetres between people."""
import numpy as np
import trimesh

SELL = dict(y=2.0, z=7.0)          # sellion, relative to the corneal plane
SLOPE = (30.0 - 7.0) / 42.0        # nose ridge: pronasale 30 mm forward, 42 mm below the sellion


def ridge(y, k=0.0):
    """z of the nose ridge. k moves the whole nose forward (high bridge) or back."""
    y = np.asarray(y, float)
    z = np.where(y > SELL["y"], SELL["z"] + 0.012 * (y - SELL["y"]) ** 2, SELL["z"] + SLOPE * (SELL["y"] - y))
    tip = -40.0
    z = np.where(y < tip, SELL["z"] + SLOPE * (SELL["y"] - tip) - (tip - y) * 2.4, z)
    return z + k


def half_width(t):
    """Half width of the nose, t behind the ridge. 8.2 mm at 8 mm: nasal root breadth 16.5 mm."""
    t = np.maximum(t, 0)
    return np.where(t < 1.6, 3.0 * np.sqrt(np.clip(t / 1.6, 0, 1)) * 1.21, 3.63 + 0.715 * (t - 1.6))


def face_z(x, y):
    """Face without the nose, as a height field z(x, y)."""
    ax = np.abs(x)
    q = np.clip((y - 12) / 28, 0, 1)
    b = 71.0 + 4.0 * q * q * (3 - 2 * q) - 0.12 * np.clip(-y - 5, 0, 90)            # half breadth: 71 at the temples, 75 above the ears
    a = 95.0 + np.where(y > 8, 6.0 * np.clip((y - 8) / 10, 0, 1), 0) - 6.0 * np.exp(-((y + 0) / 11.0) ** 2) + np.clip(-y - 20, 0, 40) * 0.10
    p = 2.3
    r = np.clip(1 - (ax / b) ** p, 0, None)
    return a * r ** (1 / p) - 92.0


def surface(k=0.0, step=1.0):
    """Closed mesh: front height field with nose, back shell."""
    x = np.arange(-74, 74.01, step)
    y = np.arange(-60, 60.01, step)
    X, Y = np.meshgrid(x, y)
    Z = face_z(X, Y)
    R = ridge(Y, k)
    # nose: invert the half width, z = ridge - t(|x|)
    ax = np.abs(X)
    t = np.where(ax < 3.63, 1.6 * (ax / 3.63) ** 2, 1.6 + (ax - 3.63) / 0.715)
    N = R - t
    N = np.where((Y < 9) & (Y > -52), N, -99)
    s = 3.0                                                                        # soft blend into the cheeks
    h = np.clip(0.5 + 0.5 * (N - Z) / s, 0, 1)
    Z = Z * (1 - h) + N * h + s * h * (1 - h)
    back = np.full_like(Z, -130.0)
    n, m = X.shape
    v = np.vstack([np.column_stack([X.ravel(), Y.ravel(), Z.ravel()]), np.column_stack([X.ravel(), Y.ravel(), back.ravel()])])
    i = np.arange(n * m).reshape(n, m)
    q = lambda a, b, c, d: np.vstack([np.column_stack([a, b, c]), np.column_stack([a, c, d])])
    f = [q(i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel())]
    o = n * m
    f.append(q(i[:-1, :-1].ravel() + o, i[1:, :-1].ravel() + o, i[1:, 1:].ravel() + o, i[:-1, 1:].ravel() + o))
    for e in (i[0], i[-1][::-1], i[:, 0][::-1], i[:, -1]):
        f.append(q(e[1:], e[:-1], e[:-1] + o, e[1:] + o))
    ms = trimesh.Trimesh(v, np.vstack(f), process=True)
    trimesh.repair.fix_normals(ms)
    return ms


def eyes(pd=63.0):
    """Eyeball (12 mm) and cornea (7.8 mm) for each side."""
    out = []
    for s in (-1, 1):
        b = trimesh.creation.icosphere(4, 12.0)
        b.apply_translation([s * pd / 2, 0, -13.2])
        c = trimesh.creation.icosphere(4, 7.8)
        c.apply_translation([s * pd / 2, 0, -7.8])
        out += [b, c]
    return out


def bust(pd=63.0, h=1.6):
    """A quiet mannequin for the pictures (smooth union of ellipsoids around the same nose). Fit checks use surface()."""
    from scipy.ndimage import gaussian_filter
    from skimage.measure import marching_cubes
    x = np.arange(-96, 96.1, h)
    y = np.arange(-150, 128, h)
    z = np.arange(-200, 40, h)
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
    X, Y, Z = (q.astype(np.float32) for q in (X, Y, Z))
    A = np.abs(X)

    def ell(c, r):
        q = np.sqrt(((X - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2)
        return (q - 1) * min(r)

    def ella(c, r):
        q = np.sqrt(((A - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2)
        return (q - 1) * min(r)

    def smin(a, b, k):
        t = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
        return b * (1 - t) + a * t - k * t * (1 - t)

    f = ell((0, 32, -92), (74, 86, 98))                              # cranium
    f = smin(f, ell((0, -34, -58), (58, 74, 60)), 26)                # face
    f = smin(f, ella((40, -26, -26), (20, 18, 18)), 18)              # cheek bones
    f = smin(f, ell((0, -92, -26), (24, 17, 24)), 20)                # chin
    f = smin(f, ella((24, 21, -9), (20, 7, 12)), 12)                 # brow ridge
    f = -smin(-f, ella((pd / 2 - 1, -1, 11), (17, 12, 16)), 9)       # eye sockets
    R = np.where(Y > SELL["y"], SELL["z"] + 0.012 * (Y - SELL["y"]) ** 2, SELL["z"] + SLOPE * (SELL["y"] - Y))
    R = np.where(Y < -40, SELL["z"] + SLOPE * (SELL["y"] + 40) - (-40 - Y) * 2.6, R)
    w = 3.63 + 0.715 * (np.maximum(R - Z, 0) - 1.6)
    n = np.maximum((A - np.minimum(w, 17.5)) * 0.8, (Z - R) * 0.85)
    n = np.maximum(n, np.maximum(Y - 14, -56 - Y))
    f = smin(f, n, 5)
    f = smin(f, ella((11, -45, 9), (6.5, 6, 9)), 5)                  # wings of the nose
    f = smin(f, ell((0, -66, 4), (21, 4.6, 9)), 6)                   # lips
    f = smin(f, ell((0, -75, 3), (17, 5.0, 9)), 5)
    f = smin(f, ella((pd / 2, 0, -13.0), (13.6, 12.6, 12.9)), 2.5)   # closed lids over the eyes
    e = np.maximum(np.abs((A - 74) + 0.32 * (Z + 98)) - 2.6, np.sqrt(((Y + 6) / 31) ** 2 + ((Z + 100) / 17) ** 2) * 17 - 17)
    f = smin(f, e, 5)                                                # ears
    f = smin(f, np.maximum(np.sqrt(X ** 2 + (Z + 96) ** 2) - 54 - 0.004 * np.clip(-100 - Y, 0, 99) ** 2, Y + 50), 26)
    f = gaussian_filter(f, 0.9)
    f[:, 0, :] = 1.0
    v, t, _, _ = marching_cubes(np.pad(f, 1, constant_values=5.0), 0.0)
    v = (v - 1) * h + [x[0], y[0], z[0]]
    m = trimesh.Trimesh(v, t[:, ::-1], process=True)
    return m
