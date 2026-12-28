"""Near Far Rev B: build all parts. python -m revb.build [mesh] [export]   (run in hardware/cad)
mesh: revb/out/mesh.json for the pictures. export: STEP, STL and 3MF plates in revb/out."""
import json
import os
import sys

import cadquery as cq
import numpy as np

from nearfar.geom import mir
from . import model as M
from .pb import B

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def parts(p):
    """name: (solid in the frame of the front, material group, printed?, explode direction)"""
    d = {}
    d["front"] = (M.front(p), "body", True, (0, 0, 18))
    d["rear_plate"] = (M.plate(p), "body", True, (0, 0, -18))
    d["port_window"] = (M.window(p), "window", False, (0, 0, 9))
    d["depth_sensor"] = (M.tof(p), "chip", False, (0, 0, 3))
    nose, pod, cam, fl = M.nose_piece(p), M.pod(p), M.camera(p), M.flap(p)
    pad, ln, ce, pn = M.nose_pad(p), M.lens(p), M.cell(p), M.pin(p)
    tl, tr = M.temple(p, 1), M.temple(p, -1)
    for sd, f in (("L", lambda s: s), ("R", mir)):
        d["lens_" + sd] = (f(ln), "lens", False, (0, 0, 5))
        d["cell_" + sd] = (f(ce), "cell", False, (0, 0, -7))
        d["nose_piece_" + sd] = (f(nose), "body", True, (0, 0, -34))
        d["nose_pad_" + sd] = (f(pad), "soft", False, (0, 0, -46))
        d["camera_" + sd] = (f(cam), "chip", False, (0, 0, -30))
        d["flap_" + sd] = (f(fl), "chip", False, (0, 0, -24))
        d["camera_pod_" + sd] = (f(pod), "body", True, (0, 0, -40))
        d["pin_" + sd] = (f(pn), "metal", False, (0, 20, 0))
        sh, ld, tip = tl if sd == "L" else tuple(mir(q) for q in tr)
        k = 1 if sd == "L" else -1
        d["temple_shell_" + sd] = (sh, "body", True, (12 * k, 0, -44))
        d["temple_lid_" + sd] = (ld, "body", True, (-4 * k, 0, -44))
        d["ear_tip_" + sd] = (tip, "soft", True, (12 * k, 0, -64))
    return d


def mesh(p, d):
    out = []
    for name, (s, group, printed, ex) in d.items():
        v, f = [], []
        for sol in s.solids().vals():
            vs, ts = sol.tessellate(0.03, 0.12)
            o = len(v)
            v += [(q.x, q.y, q.z) for q in vs]
            f += [(a + o, b + o, c + o) for a, b, c in ts]
        out.append(dict(name=name, group=group, ex=ex, v=np.round(np.array(v), 4).tolist(), f=f))
    os.makedirs(OUT, exist_ok=True)
    meta = dict(lean=p.lean, lean_z=p.lean_z, z_rear=p.z_rear, z_front=p.z_front, W2=p.W2, y_top=p.y_top, pd=p.pd)
    json.dump(dict(meta=meta, parts=out), open(os.path.join(OUT, "mesh.json"), "w"))
    print("mesh.json:", len(out), "parts")


if __name__ == "__main__":
    p = B()
    d = parts(p)
    if "mesh" in sys.argv or len(sys.argv) == 1:
        mesh(p, d)
    if "bust" in sys.argv:
        from nearfar import head
        m = head.bust(p.pd)
        json.dump(dict(v=np.round(m.vertices, 2).tolist(), f=m.faces.tolist()), open(os.path.join(OUT, "bust.json"), "w"))
        print("bust.json", len(m.faces), "faces")
    if "export" in sys.argv:
        from . import export
        export.run(p, d, OUT)
