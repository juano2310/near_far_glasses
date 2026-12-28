"""The Alvarez plate: exact solid (the cubic is a Bezier patch of degree 3 x 2, so the STEP carries the equation itself),
fine STL, sag table."""
import cadquery as cq
import numpy as np
import trimesh
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.Geom import Geom_BezierSurface
from OCP.gp import gp_Pnt
from OCP.TColgp import TColgp_Array2OfPnt

from .geom import spl


def cubic_face(p, h=24.0):
    """Face z = t(x, y) over the square +-h, exact: polynomial coefficients to Bernstein form, degree 5 x 4 (3 x 2 without the
    quintic terms)."""
    from math import comb
    q5, q32, q14 = p.pl_q
    nx, ny = (5, 4) if any(p.pl_q) else (3, 2)
    c = np.zeros((nx + 1, ny + 1))                                  # z = sum c[i, j] x^i y^j
    c[0, 0], c[1, 0], c[3, 0], c[1, 2] = p.pl_t0, -p.pl_D, p.pl_A / 3, p.pl_A
    if nx == 5:
        c[5, 0], c[3, 2], c[1, 4] = q5, q32, q14
    # x = 2 h u - h, y = 2 h v - h

    def shift(n):
        M = np.zeros((n + 1, n + 1))                                # x^i = sum M[i, k] u^k
        for i in range(n + 1):
            for k in range(i + 1):
                M[i, k] = comb(i, k) * (2 * h) ** k * (-h) ** (i - k)
        return M

    def bern(n):
        B = np.zeros((n + 1, n + 1))                                # u^k = sum_i B[k, i] b_i
        for k in range(n + 1):
            for i in range(k, n + 1):
                B[k, i] = comb(i, k) / comb(n, k)
        return B

    Z = (shift(nx) @ bern(nx)).T @ c @ (shift(ny) @ bern(ny))
    arr = TColgp_Array2OfPnt(1, nx + 1, 1, ny + 1)
    for i in range(nx + 1):
        for j in range(ny + 1):
            arr.SetValue(i + 1, j + 1, gp_Pnt(2 * h * i / nx - h, 2 * h * j / ny - h, float(Z[i, j])))
    return cq.Face(BRepBuilderAPI_MakeFace(Geom_BezierSurface(arr), 1e-7).Face())


def plate(p, off=0.0):
    """Flat face at z = 0, cubic face towards +z. Local x is the temporal direction for the rear plate."""
    body = spl(p.se(off), 0, 6)
    parts = body.val().split(cubic_face(p)).Solids()
    return cq.Workplane(obj=min(parts, key=lambda s: s.Center().z))


def blank(p, t=None):
    """Flat dummy with the mass-relevant mean thickness, same outline and flat datum."""
    return spl(p.se(0), 0, t or p.pl_t0)


def mesh(p, step=0.25):
    """Watertight fine mesh made straight from the equation (outline within 1 um of the superellipse at the nodes)."""
    n = 512
    e = p.se(0, n)
    rings = [e * k for k in np.linspace(1, 0, int(p.pl_b / step) + 1)[:-1]]
    top = np.vstack([np.column_stack([r, p.t(r[:, 0], r[:, 1])]) for r in rings] + [[[0, 0, p.t(0, 0)]]])
    f = []
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        i = np.arange(n)
        j = (i + 1) % n
        f += [np.column_stack([a + i, a + j, b + j]), np.column_stack([a + i, b + j, b + i])]
    c = len(top) - 1
    a = (len(rings) - 1) * n
    i = np.arange(n)
    f.append(np.column_stack([a + i, a + (i + 1) % n, np.full(n, c)]))
    f = np.vstack(f)
    bot = top.copy()
    bot[:, 2] = 0
    N = len(top)
    side = np.vstack([np.column_stack([i, N + i, N + (i + 1) % n]), np.column_stack([i, N + (i + 1) % n, (i + 1) % n])])
    m = trimesh.Trimesh(np.vstack([top, bot]), np.vstack([f, f[:, ::-1] + N, side]), process=False)
    m.merge_vertices()
    if m.volume < 0:
        m.invert()
    return m


def rear_loc(p):
    """Rear plate of the left eye: flat face on the seat, cubic face forward."""
    return cq.Location(cq.Vector(p.E, 0, p.z_seat))


def front_loc(p, travel=0.0):
    """The same optic turned over about its y axis."""
    return cq.Location(cq.Vector(p.E - travel, 0, p.z_flat2), cq.Vector(0, 1, 0), 180)
