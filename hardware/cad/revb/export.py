"""Near Far Rev B: files to build from. Called by python -m revb.build export
step/   every part where it sits in the assembly            stl/   printed parts in print orientation, bed at z = 0
3mf/    print plates (plain: one object per part)           lens/  shape of the prescription lens for the optician"""
import math
import os

import cadquery as cq
import numpy as np
import trimesh

from nearfar.geom import mir, place, temple_loc
from . import model as M
from . import outline as O
from .pb import B4

FLIP = cq.Location(cq.Vector(), cq.Vector(1, 0, 0), 180)            # visible face down
YP, YM = cq.Location(cq.Vector(), cq.Vector(0, 1, 0), 90), cq.Location(cq.Vector(), cq.Vector(0, 1, 0), -90)
PLATES = {"1_frame_flat_lens": ["front", "rear_plate", "nose_piece_L", "nose_piece_R", "camera_pod_L", "camera_pod_R", "temple_shell_L", "temple_shell_R", "temple_lid_L", "temple_lid_R"],
          "2_ear_tips_tpu": ["ear_tip_L", "ear_tip_R"], "3_lens_patterns_clear": ["lens_pattern_L", "lens_pattern_R"],
          "4_front_for_ordinary_lens": ["front_base4", "rear_plate_base4"], "5_nose_piece_L_high_bridge": ["nose_piece_high_L", "nose_piece_high_R"]}
NOTE = {"front": "visible face on the bed", "front_base4": "visible face on the bed", "rear_plate": "eye side on the bed, rings up", "rear_plate_base4": "eye side on the bed, rings up",
        "nose_piece": "joint face on the bed", "nose_piece_high": "joint face on the bed", "camera_pod": "joint face on the bed", "temple_shell": "outer face on the bed", "temple_lid": "outer face on the bed",
        "ear_tip": "flat", "lens_pattern": "flat, cross up"}


def bed(s):
    b = s.val().BoundingBox(0.001)
    return s.translate((-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))


def printed(p, d):
    """name -> solid in print orientation"""
    q = type(p)(**B4)
    out = {"front": place(d["front"][0], FLIP), "rear_plate": d["rear_plate"][0], "front_base4": place(M.front(q), FLIP), "rear_plate_base4": M.plate(q)}
    hi = M.nose_piece(p, p.nose_L)
    for sd in "LR":
        for k in ("nose_piece_", "camera_pod_"):
            out[k + sd] = place(d[k + sd][0], FLIP)
        out["nose_piece_high_" + sd] = place(hi if sd == "L" else mir(hi), FLIP)
    inv = temple_loc(M.temple_params(p)).inverse
    for sd, side in (("L", 1), ("R", -1)):
        sh, ld, tip = (place(q, inv) for q in M.temple(p, side))                       # back into temple space, modelled as left parts
        for nm, q, turn in (("temple_shell_", sh, YP), ("temple_lid_", ld, YM), ("ear_tip_", tip, YP)):
            q = place(q, turn)
            out[nm + sd] = q if sd == "L" else q.mirror("XZ")
    pat = M.pattern(p)
    out["lens_pattern_L"], out["lens_pattern_R"] = pat, mir(pat)
    return {k: bed(v) for k, v in out.items()}


def tess(s, tol=0.01, ang=0.12):
    v, f = [], []
    for q in s.solids().vals():
        a, b = q.tessellate(tol, ang)
        n = len(v)
        v += [(c.x, c.y, c.z) for c in a]
        f += [(i + n, j + n, k + n) for i, j, k in b]
    m = trimesh.Trimesh(np.array(v), np.array(f), process=True)
    m.merge_vertices(digits_vertex=5)
    return m


def dxf(path, rings):
    with open(path, "w") as f:
        f.write("0\nSECTION\n2\nENTITIES\n")
        for layer, pts, closed in rings:
            f.write("0\nLWPOLYLINE\n8\n%s\n90\n%d\n70\n%d\n" % (layer, len(pts), 1 if closed else 0))
            for x, y in pts:
                f.write("10\n%.4f\n20\n%.4f\n" % (x, y))
        f.write("0\nENDSEC\n0\nEOF\n")


def lens_files(p, out):
    """Shape of both lenses as seen from the FRONT (the wearer's right lens is on the left), 1:1, in mm."""
    os.makedirs(out, exist_ok=True)
    L = O.lens(p)
    pts = [(x, y) for x, y in list(L.exterior.coords)[:-1]]
    rings, svg = [], []
    for sd in "RL":
        # the model's left lens is at +X. Seen from the front the wearer's right lens is on the left: draw R at -x, L at +x
        q = [(-x if sd == "R" else x, y) for x, y in pts]
        rings.append(("LENS_" + sd, q, True))
        ox = (-p.oc[0] if sd == "R" else p.oc[0])
        rings.append(("OC_" + sd, [(ox - 3, p.oc[1]), (ox + 3, p.oc[1])], False))
        rings.append(("OC_" + sd, [(ox, p.oc[1] - 3), (ox, p.oc[1] + 3)], False))
    dxf(os.path.join(out, "lens_shape_front_view.dxf"), rings)
    x0, x1 = -p.ln_x0 - p.ln_A - 5, p.ln_x0 + p.ln_A + 5
    y0, y1 = p.ln_top - p.ln_B - 5, p.ln_top + 5
    body = ""
    for layer, q, closed in rings:
        dd = "M" + " L".join("%.3f %.3f" % (x - x0, y1 - y) for x, y in q) + ("Z" if closed else "")
        body += '<path d="%s" fill="none" stroke="#000" stroke-width="0.15"/>' % dd
    open(os.path.join(out, "lens_shape_front_view.svg"), "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f">%s</svg>' % (x1 - x0, y1 - y0, x1 - x0, y1 - y0, body))
    return rings


def order_sheet(p, rings, path):
    """One page for the optician, lenses drawn 1:1 on Letter paper."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    Wp, Hp = 279.4, 215.9                                     # Letter, landscape, mm
    fig = plt.figure(figsize=(Wp / 25.4, Hp / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-Wp / 2, Wp / 2)
    ax.set_ylim(-Hp / 2 - 20, Hp / 2 - 20)
    ax.set_aspect("equal")
    ax.axis("off")
    oy = 42.0
    bx = O.lens(p).bounds
    A, Bh = bx[2] - bx[0], bx[3] - bx[1]
    for layer, q, closed in rings:
        q = q + q[:1] if closed else q
        ax.plot([x for x, y in q], [y + oy for x, y in q], color="k", lw=0.8 if closed else 0.5)
    yb, yt = p.ln_top - p.ln_B + oy, p.ln_top + oy
    for sg, name in ((-1, "R (right eye)"), (1, "L (left eye)")):
        xa, xb = sg * bx[0], sg * bx[2]
        ax.annotate("", (xa, yb - 6), (xb, yb - 6), arrowprops=dict(arrowstyle="<->", lw=0.5))
        ax.text((xa + xb) / 2, yb - 9.5, "A %.1f" % A, ha="center", fontsize=8)
        ax.annotate("", (xb + sg * 5, yb), (xb + sg * 5, yt), arrowprops=dict(arrowstyle="<->", lw=0.5))
        ax.text(xb + sg * 7, (yb + yt) / 2, "B %.1f" % Bh, ha="left" if sg > 0 else "right", va="center", fontsize=8)
        ax.text(sg * p.cx, yt + 3, name, ha="center", fontsize=9, weight="bold")
        ax.text(sg * (p.ln_x0 + 8), yt - 6, "nasal", ha="center", fontsize=6.5, color="#555")
        ax.annotate("", (sg * p.oc[0], yb), (sg * p.oc[0], p.oc[1] + oy), arrowprops=dict(arrowstyle="<->", lw=0.4, color="#555"))
        ax.text(sg * p.oc[0] + 1.2, (yb + p.oc[1] + oy) / 2 - 2, "%.1f" % (p.oc[1] - (p.ln_top - p.ln_B)), fontsize=6.5, color="#555")
    ax.annotate("", (-bx[0], yt + 9), (bx[0], yt + 9), arrowprops=dict(arrowstyle="<->", lw=0.5))
    ax.text(0, yt + 10.5, "%.1f" % (2 * bx[0]), ha="center", fontsize=8)
    ax.annotate("", (-p.oc[0], yb - 16), (p.oc[0], yb - 16), arrowprops=dict(arrowstyle="<->", lw=0.5))
    ax.text(0, yb - 20, "optical centres %.1f apart (%.1f / %.1f from the middle)" % (2 * p.oc[0], p.oc[0], p.oc[0]), ha="center", fontsize=8)
    ax.plot([-50, 50], [-Hp / 2 - 20 + 12, -Hp / 2 - 20 + 12], color="k", lw=0.8)
    for x in (-50, 0, 50):
        ax.plot([x, x], [-Hp / 2 - 20 + 10.5, -Hp / 2 - 20 + 13.5], color="k", lw=0.8)
    ax.text(0, -Hp / 2 - 20 + 15, "check the print: this line is 100 mm", ha="center", fontsize=7)
    ax.text(-Wp / 2 + 14, Hp / 2 - 20 - 14, "NEAR FAR  Rev B   |   prescription lenses, one pair   |   drawn 1:1, seen from the front", fontsize=11, weight="bold")
    rows = ["Shape: edge to the enclosed pattern (or lens_shape_front_view.dxf). Box %.1f x %.1f mm, %.1f mm between the lenses. Never larger than the pattern; up to 0.1 mm smaller is fine." % (A, Bh, 2 * bx[0]),
            "Edge: flat, as for a rimless mount. No bevel, no groove. Light safety chamfer front and back.",
            "Front base curve: %.2f (or the flattest you can supply, and tell me which). Centre thickness %.1f mm." % (p.bc, p.ct),
            "Material: polycarbonate or Trivex, single vision, hard coat, anti-reflection, UV block.",
            "Prescription: from the current prescription sheet (sphere, cylinder, axis per eye). No add: the frame switches the near power.",
            "Optical centre: %.1f mm from the middle per eye, %.1f mm above the lowest point of the lens." % (p.oc[0], p.oc[1] - (p.ln_top - p.ln_B)),
            "Mark each lens R or L on the protective film. The long 45 degree cut is the lower nasal corner."]
    for i, r in enumerate(rows):
        ax.text(-Wp / 2 + 14, -22 - i * 7.2, "%d.  %s" % (i + 1, r), fontsize=8.2)
    fig.savefig(path)
    plt.close(fig)


def run(p, d, OUT):
    for fold in ("step", "stl", "3mf", "lens"):
        o = os.path.join(OUT, fold)
        os.makedirs(o, exist_ok=True)
        for f in os.listdir(o):
            os.remove(os.path.join(o, f))
    for k, v in d.items():
        cq.exporters.export(v[0], os.path.join(OUT, "step", k + ".step"))
    cq.exporters.export(M.pattern(p), os.path.join(OUT, "step", "lens_pattern_L.step"))
    pr = printed(p, d)
    rep = {}
    for k, s in pr.items():
        m = tess(s)
        m.export(os.path.join(OUT, "stl", k + ".stl"))
        rep[k] = dict(size=[round(float(v), 1) for v in np.ptp(m.bounds, axis=0)], watertight=bool(m.is_watertight), bodies=int(m.body_count), volume_cm3=round(float(m.volume) / 1000, 2),
                      on_bed=NOTE[k.rsplit("_", 1)[0] if k[-2:] in ("_L", "_R") else k])
    W, H, gap = 285.0, 285.0, 6.0
    for nm, names in PLATES.items():
        ms = []
        for n in names:
            m = trimesh.load(os.path.join(OUT, "stl", n + ".stl"))
            m.merge_vertices()
            if np.ptp(m.bounds, axis=0)[1] > np.ptp(m.bounds, axis=0)[0]:
                m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
            m.apply_translation(-m.bounds[0])
            ms.append((n, m))
        ms.sort(key=lambda t: -np.ptp(t[1].bounds, axis=0)[1])
        x = y = row = 0.0
        sc = trimesh.Scene()
        for n, m in ms:
            w, h = np.ptp(m.bounds, axis=0)[:2]
            if x + w > W:
                x, y, row = 0.0, y + row + gap, 0.0
            m.apply_translation([x, y, 0])
            x += w + gap
            row = max(row, h)
            sc.add_geometry(m, geom_name=n, node_name="part_" + n)
        if y + row > H:
            raise RuntimeError(nm + " does not fit the bed")
        b = sc.bounds
        for g in sc.geometry.values():
            g.apply_translation([150 - (b[0][0] + b[1][0]) / 2, 150 - (b[0][1] + b[1][1]) / 2, 0])
        sc.export(os.path.join(OUT, "3mf", nm + ".3mf"))
        rep["plate " + nm] = dict(parts=len(ms), size=[round(float(v)) for v in sc.extents[:2]])
    rings = lens_files(p, os.path.join(OUT, "lens"))
    order_sheet(p, rings, os.path.join(OUT, "lens", "lens_order_sheet.pdf"))
    import json
    json.dump(rep, open(os.path.join(OUT, "export.json"), "w"), indent=1)
    for k, v in rep.items():
        print(k, v)
