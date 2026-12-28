#!/usr/bin/env python3
"""Regenerates every mechanical file. python3 build.py [parts] [optic] [lens] [assembly] [web] [plates] [table] (default: all)
  stl/ step/      printable parts in print orientation (z = 0 is the bed), _L and _R where a part has two hands
  optic/          the Alvarez plate, surfaces A and B, exact STEP and fine STL
  lens/           cover windows (DXF, SVG, STEP) and the border artwork for the UV printer (SVG, PDF), 1:1
  assembly/       near_far_assembly.step, near_far_exploded.step, meshes for the renders, exploded offsets
  web/            parts.json, light meshes for a browser viewer
  3mf/            print plates, one material each
  hardware.csv    screws, rods, springs, magnets and other bought parts"""
import csv
import json
import os
import shutil
import sys

import cadquery as cq
import numpy as np
import trimesh

import check
from params import DEFAULT, P, SURFACE_B
from nearfar import bought, camera, dock, fixtures, head, optics, parts
from nearfar.geom import lean_loc, mir, place, temple_loc

HERE = os.path.dirname(os.path.abspath(__file__))
COL = {"ASA": (0.05, 0.05, 0.05), "PA-CF": (0.10, 0.10, 0.10), "TPU": (0.12, 0.12, 0.12), "PMMA": (0.75, 0.85, 0.90, 0.35), "steel": (0.70, 0.70, 0.72), "flex": (0.10, 0.10, 0.09), "FR4": (0.09, 0.09, 0.08),
       "module": (0.20, 0.20, 0.20), "acrylic": (0.20, 0.03, 0.05, 0.8), "led": (0.9, 0.9, 0.85), "ic": (0.12, 0.12, 0.12), "cell": (0.62, 0.63, 0.65), "board": (0.06, 0.06, 0.06), "PETG": (1.0, 0.36, 0.05), "PLA": (0.85, 0.84, 0.80), "gloss": (0.01, 0.01, 0.01)}


def d(*a):
    q = os.path.join(HERE, *a)
    os.makedirs(q, exist_ok=True)
    return q


def _v(a, b, x):
    """Exploded offset helper: head-frame vector."""
    return np.array([a, b, x], float)


# exploded view: (offset for the left side in the head frame). The right side mirrors x.
EXPLODE = {
    "front_bezel": _v(0, 0, 64), "plate_front": _v(0, 0, 44), "carriage": _v(0, 0, 36), "spring": _v(0, 0, 36), "magnet": _v(0, 0, 30), "rod_upper": _v(0, 0, 50), "rod_lower": _v(0, 0, 50),
    "slider_adapter": _v(0, 30, 36), "slider_nut": _v(0, 34, 36), "slider": _v(0, 34, 36), "slider_tray": _v(0, 34, 24),
    "plate_rear": _v(0, 0, 18), "temple_key": _v(26, 0, 34), "tof": _v(0, 0, 20), "tof_stiffener": _v(0, 0, 8), "hall": _v(0, 0, 14), "flex_flat": _v(0, 0, 10), "flex_bend": _v(0, 0, 10), "flex_tail_left": _v(0, 0, 10), "flex_tail_right": _v(0, 0, 10), "flex_camera_flap": _v(0, 0, 10), "flex_parts": _v(0, 0, 10), "flex_flap_parts": _v(0, 0, 10), "flex_tail_parts": _v(0, 0, 10), "flex_camera_stiffener": _v(0, 0, 10),
    "led_a": _v(0, 0, 4), "led_b": _v(0, 0, 4), "front_body": _v(0, 0, 0), "screw_bezel": _v(0, 0, -16),
    "camera": _v(0, -4, -14), "ir_filter": _v(0, -4, -24), "camera_mount": _v(0, -8, -30), "screw_camera": _v(0, -8, -44), "cover_window": _v(0, 0, 84), "border_print": _v(0, 0, 84), "nose_pad_S": _v(0, -4, -16),
    "temple_left_shell": _v(42, 0, -34), "temple_right_shell": _v(42, 0, -34), "core": _v(20, 0, -34), "cell": _v(20, 0, -34), "temple_left_lid": _v(-2, 0, -34), "temple_right_lid": _v(-2, 0, -34), "screw_lid": _v(-14, 0, -34), "screw_key": _v(10, 0, 0),
    "ear_tip_short": _v(42, 0, -58),
}


def offset(name):
    k = max((q for q in EXPLODE if name.startswith(q)), key=len, default=None)
    return EXPLODE[k] if k else np.zeros(3)


def save(s, name, fold="", tol=0.008, ang=0.12):
    cq.exporters.export(s, os.path.join(d("step"), name + ".step"))
    cq.exporters.export(s, os.path.join(d("stl"), name + ".stl"), tolerance=tol, angularTolerance=ang)
    m = trimesh.load(os.path.join(d("stl"), name + ".stl"))
    v = sum(q.Volume() for q in s.solids().vals())
    ok = m.is_watertight and m.body_count == 1 and m.volume > 0 and abs(v / m.volume - 1) < 0.01          # solid and mesh agree
    if not ok:
        raise RuntimeError("%s: watertight %s, bodies %d, volume %.1f solid, %.1f mesh" % (name, m.is_watertight, m.body_count, v, m.volume))
    return m


def build_parts(p):
    for k in ("stl", "step"):
        shutil.rmtree(os.path.join(HERE, k), ignore_errors=True)
    rows = []
    for q in parts.printed(p):
        s = q.make()
        for sd in {"LR": "LR", "L": "L", "R": "R", "C": "C"}[q.sides]:
            n = q.name + ("_" + sd if q.sides == "LR" else "")
            m = save(parts.on_bed(s, q.bed, sd == "R"), n)
            rows.append((n, q.mat, q.group, q.note, [round(float(v), 1) for v in np.ptp(m.bounds, axis=0)], round(m.volume / 1000, 2)))
            print("%-22s %-6s %-6s %s  %.2f cm3" % (n, q.mat, q.group, rows[-1][4], rows[-1][5]), flush=True)
    json.dump(rows, open(os.path.join(d("reports"), "parts.json"), "w"), indent=1)


def build_optic(p):
    o = d("optic")
    for nm, q in (("A", (0.0, 0.0, 0.0)), ("B", SURFACE_B)):
        pq = P(**{**p.__dict__.get("_kw", {}), "pl_q": q})
        s = optics.plate(pq)
        cq.exporters.export(s, os.path.join(o, "alvarez_plate_%s.step" % nm))
        m = optics.mesh(pq, 0.2)
        m.export(os.path.join(o, "alvarez_plate_%s.stl" % nm))
        assert m.is_watertight
        print("optic", nm, len(m.faces), "faces, volume %.1f mm3" % m.volume)


def build_assembly(p):
    o = d("assembly")
    md = d("assembly", "mesh")
    TL, LL = lean_loc(p) * temple_loc(p), lean_loc(p)
    A, X = cq.Assembly(name="near_far"), cq.Assembly(name="near_far_exploded")
    meta = {}

    def add(name, s, space, sides, mat):
        s = place(s, TL if space == "T" else LL)
        for sd in {"LR": "LR", "L": "L", "R": "R", "C": "C"}[sides]:
            n = name + ("_" + sd if sides == "LR" else "")
            w = mir(s) if sd == "R" else s
            off = offset(name) * (np.array([-1, 1, 1]) if sd == "R" else 1)
            c = COL.get(mat, (0.5, 0.5, 0.5))
            obj = w.val() if w.solids().size() == 1 else cq.Compound.makeCompound(w.solids().vals())
            A.add(obj, name=n, color=cq.Color(*c))
            X.add(obj, name=n, color=cq.Color(*c), loc=cq.Location(cq.Vector(*map(float, off))))
            if not name.startswith("plate_"):
                cq.exporters.export(w, os.path.join(md, n + ".stl"), tolerance=0.02, angularTolerance=0.15)
            meta[n] = {"mat": mat, "off": [float(v) for v in off]}

    for q in parts.printed(p):
        if q.group == "frame":
            add(q.name, q.make(), q.space, q.sides, q.mat)
    for n, (s, sp, mass, mat, sides, g) in parts.bought_parts(p).items():
        add(n, s, sp, sides, mat)
    for n, loc in (("plate_rear", optics.rear_loc(p)), ("plate_front", optics.front_loc(p))):       # fine meshes for the renders
        m = optics.mesh(p, 0.4)
        m.apply_transform(np.vstack([check.T(LL * loc), [0, 0, 0, 1]]))
        m.export(os.path.join(md, n + "_L.stl"))
        m.vertices[:, 0] *= -1
        m.invert()
        m.export(os.path.join(md, n + "_R.stl"))
    from shapely.geometry import Polygon
    from nearfar.geom import prism
    add("border_print", prism(Polygon(p.lens(-0.05)).difference(Polygon(p.aperture(0, 128))), p.z_ln + 0.01, p.z_ln + 0.045), "F", "LR", "gloss")
    head.bust(p.pd).export(os.path.join(md, "head.stl"))
    A.export(os.path.join(o, "near_far_assembly.step"))
    X.export(os.path.join(o, "near_far_exploded.step"))
    # dock on the right temple, and the two fixtures, as assemblies of their own
    D = cq.Assembly(name="near_far_dock")
    for n, s, c in (("dock_clip", dock.clip(p), "ASA"), ("dock_cover", dock.cover(p), "ASA"), ("dock_latch", dock.latch(p), "PETG"), ("dock_board", dock.board(p), "board"), ("temple_right_shell", parts.temples.shell(p, -1), "ASA"), ("temple_right_lid", parts.temples.lid(p, -1), "ASA"), ("core", bought.core(p), "board")):
        w = mir(place(s, TL))
        D.add(w.val(), name=n, color=cq.Color(*COL[c]))
        if n.startswith("dock"):
            cq.exporters.export(w, os.path.join(md, n + ".stl"), tolerance=0.02, angularTolerance=0.15)
            meta[n] = {"mat": c, "off": [0, 0, 0], "set": "dock"}
    D.export(os.path.join(o, "dock_assembly.step"))
    F = cq.Assembly(name="vergence_phantom")
    t, cb = fixtures.eye_turret(p), fixtures.cabochon().translate((0, 0, p.eye_rot - fixtures.CAB_H))
    bs = fixtures.phantom_base(p)
    F.add(bs.val(), name="phantom_base", color=cq.Color(*COL["PLA"]))
    cq.exporters.export(bs, os.path.join(md, "phantom_base.stl"), tolerance=0.02, angularTolerance=0.15)
    meta["phantom_base"] = {"mat": "PLA", "off": [0, 0, 0], "set": "phantom"}
    for sd, k in ((1, "L"), (-1, "R")):
        for n, s, c in (("phantom_eye_", t, "PLA"), ("cabochon_", cb, "PMMA")):
            w = place(s, fixtures.turret_loc(p, sd, 2.5))
            F.add(w.val(), name=n + k, color=cq.Color(*COL[c]))
            cq.exporters.export(w, os.path.join(md, n + k + ".stl"), tolerance=0.02, angularTolerance=0.15)
            meta[n + k] = {"mat": c if n[0] == "p" else "glass", "off": [0, 0, 0], "set": "phantom"}
    F.export(os.path.join(o, "vergence_phantom.step"))
    G = cq.Assembly(name="bench_rig")
    for n, s, c in (("rig_face", fixtures.rig_face(p), "PLA"), ("rig_base", fixtures.rig_base(p), "PLA"), ("rig_eye", place(t, fixtures.turret_loc(p, 1, 0)), "PLA"), ("rig_cabochon", place(cb, fixtures.turret_loc(p, 1, 0)), "PMMA"), ("rig_camera_mount", camera.mount(p), "ASA"), ("rig_camera", camera.module(p), "module")):
        G.add(s.val(), name=n, color=cq.Color(*COL[c]))
        cq.exporters.export(s, os.path.join(md, n + ".stl"), tolerance=0.02, angularTolerance=0.15)
        meta[n] = {"mat": c if n != "rig_cabochon" else "glass", "off": [0, 0, 0], "set": "rig"}
    G.export(os.path.join(o, "bench_rig.step"))
    json.dump(meta, open(os.path.join(o, "mesh", "meta.json"), "w"), indent=1)
    print("assembly", len(meta), "bodies")


PLATES = {
    "plate_1_front_ASA_black": ["front_body", "front_bezel", "slider_tray_L", "slider_tray_R", "temple_left_shell", "temple_left_lid", "temple_right_shell", "temple_right_lid"],
    "plate_2_fine_ASA_black_0.2_nozzle": ["carriage_L", "carriage_R", "slider_adapter_L", "slider_adapter_R", "camera_mount_L", "camera_mount_R", "camera_mount_trim_m3_L", "camera_mount_trim_m3_R", "camera_mount_trim_p3_L", "camera_mount_trim_p3_R"],
    "plate_3_keys_PA-CF": ["temple_key_L", "temple_key_R", "temple_key_splay_6_L", "temple_key_splay_6_R", "temple_key_splay_7_L", "temple_key_splay_7_R"],
    "plate_4_soft_TPU": ["nose_pad_S_L", "nose_pad_S_R", "nose_pad_L_L", "nose_pad_L_R", "ear_tip_short_L", "ear_tip_short_R", "ear_tip_long_L", "ear_tip_long_R"],
    "plate_5_dock_ASA_black": ["dock_clip", "dock_cover"],
    "plate_6_latch_PETG_orange": ["dock_latch"],
    "plate_7_fixtures_PLA": ["phantom_base", "phantom_eye", "phantom_eye", "rig_base", "rig_face", "travel_gauge", "plate_dummy", "plate_dummy", "plate_dummy", "plate_dummy"],
}


def build_lens(p):
    """Cover window for the laser and border artwork for the UV printer, all 1:1 in millimetres."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    o = d("lens")
    for sd in ("L", "R"):
        k = 1 if sd == "L" else -1
        cut = [(k * (x - p.E), y) for x, y in p.lens(0.0)]                                   # seen from the front, origin = eye centre
        ap = [(k * (x - p.E), y) for x, y in p.aperture(0.0, 256)]
        w = cq.Workplane("XY").polyline(cut).close()
        cq.exporters.exportDXF(w, os.path.join(o, "cover_window_%s.dxf" % sd))
        cq.exporters.export(cq.Workplane("XY").polyline(cut).close().extrude(p.ln_t), os.path.join(o, "cover_window_%s.step" % sd))
        x0, x1 = min(x for x, y in cut), max(x for x, y in cut)
        y0, y1 = min(y for x, y in cut), max(y for x, y in cut)
        m = 5.0
        W, H = x1 - x0 + 2 * m, y1 - y0 + 2 * m
        path = lambda q, fx: "M" + " L".join("%.4f %.4f" % (fx(x), y1 + m - y) for x, y in q) + " Z"
        front = lambda x: x - x0 + m
        back = lambda x: W - (x - x0 + m)                                                    # seen from the inner face, the side that is printed
        head = '<svg xmlns="http://www.w3.org/2000/svg" width="%.3fmm" height="%.3fmm" viewBox="0 0 %.3f %.3f">' % (W, H, W, H)
        ticks = "".join('<path d="M%.3f %.3fh%.3f M%.3f %.3fv%.3f"/>' % (a, b, c, a, b, e) for a, b, c, e in ((1, 1, 2.5, 2.5), (W - 1, 1, -2.5, 2.5), (1, H - 1, 2.5, -2.5), (W - 1, H - 1, -2.5, -2.5)))
        open(os.path.join(o, "cover_window_%s.svg" % sd), "w").write(head + '<title>Cover window %s, cut line, seen from the front, 1:1</title><path d="%s" fill="none" stroke="#ff0000" stroke-width="0.05"/></svg>' % (sd, path(cut, front)))
        big = check_offset(cut, 0.4)                                                          # 0.4 mm bleed over the edge
        open(os.path.join(o, "border_%s_inner_face.svg" % sd), "w").write(head + '<title>Border artwork %s, as printed on the inner face, 1:1</title><path fill-rule="evenodd" fill="#000000" d="%s %s"/><g fill="none" stroke="#000000" stroke-width="0.1">%s<path d="%s" stroke="#888888" stroke-width="0.05"/></g></svg>' % (sd, path(big, back), path(ap, back), ticks, path(cut, back)))
        fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W)
        ax.set_ylim(H, 0)
        ax.axis("off")
        v, c = [], []
        for q in (big, ap[::-1]):
            z = [(back(x), y1 + m - y) for x, y in q]
            v += z + [z[0]]
            c += [Path.MOVETO] + [Path.LINETO] * (len(z) - 1) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(v, c), facecolor="black", lw=0))
        z = [(back(x), y1 + m - y) for x, y in cut]
        ax.plot(*zip(*(z + [z[0]])), color="0.55", lw=0.15)
        for a, b, e, f in ((1, 1, 2.5, 2.5), (W - 1, 1, -2.5, 2.5), (1, H - 1, 2.5, -2.5), (W - 1, H - 1, -2.5, -2.5)):
            ax.plot([a, a + e], [b, b], "k", lw=0.3)
            ax.plot([a, a], [b, b + f], "k", lw=0.3)
        fig.savefig(os.path.join(o, "border_%s_inner_face.pdf" % sd))
        plt.close(fig)
    print("lens", round(x1 - x0, 2), "x", round(y1 - y0, 2), "mm, artwork page %.2f x %.2f mm" % (W, H))


def check_offset(q, a):
    from shapely.geometry import Polygon
    return list(Polygon(q).buffer(a, join_style=2).exterior.coords)[:-1]


GROUP = {"ASA": "body", "PA-CF": "body", "TPU": "soft", "PMMA": "lens", "gloss": "gloss", "steel": "metal", "flex": "board", "FR4": "board", "board": "board", "ic": "board", "led": "led", "module": "camera", "acrylic": "filter", "cell": "cell", "PETG": "orange"}


def build_web(p):
    """web/parts.json: one light mesh per part for a browser viewer. Positions int16 in 0.01 mm, indices uint16, both base64."""
    import base64
    TL, LL = lean_loc(p) * temple_loc(p), lean_loc(p)
    out, tri = [], 0
    items = [(q.name, q.make(), q.space, q.sides, q.mat, 1 if q.name in ("carriage", "slider_adapter") else 0) for q in parts.printed(p) if q.group == "frame"]
    items += [(n, s, sp, sides, mat, g) for n, (s, sp, m, mat, sides, g) in parts.bought_parts(p).items()]
    from shapely.geometry import Polygon
    from nearfar.geom import prism
    items.append(("border_print", prism(Polygon(p.lens(-0.05)).difference(Polygon(p.aperture(0, 72))), p.z_ln + 0.01, p.z_ln + 0.045), "F", "LR", "gloss", 0))
    for n, s, sp, sides, mat, g in items:
        w = place(s, TL if sp == "T" else LL)
        fine = {"plate_rear": (0.06, 0.5), "plate_front": (0.06, 0.5), "front_body": (0.05, 0.45), "front_bezel": (0.05, 0.45)}.get(n, (0.05, 0.6))
        m = check.tess(w, *fine)
        for sd in {"LR": "LR", "L": "L", "R": "R", "C": "C"}[sides]:
            k = -1 if sd == "R" else 1
            v = np.round(m.vertices * [k, 1, 1] * 100).astype("<i2")
            f = m.faces[:, ::k].astype("<u2")
            assert len(v) < 65536
            e = {"name": n + ("_" + sd if sides == "LR" else ""), "side": sd, "group": GROUP[mat], "explode": [round(float(a), 1) for a in offset(n) * [k, 1, 1]], "v": base64.b64encode(v.tobytes()).decode(), "i": base64.b64encode(f.tobytes()).decode()}
            if g == 1:
                e["travel"] = {"axis": [-k, 0, 0], "min": p.tr_far, "max": p.tr_near, "dioptres_per_mm": 0.846}
            if n == "spring":
                e["spring"] = {"fixed_x": round(k * (p.E + p.rod_top[0] + 1.6), 2), "moving_x": round(k * (p.E + p.bush_n - p.bush_w / 2 - 0.02), 2), "axis": [-k, 0, 0]}
            out.append(e)
            tri += len(f)
    J = {"units": "mm", "scale": 0.01, "frame": "head frame: x = wearer's left, y = up, z = forward, origin midway between the corneas", "travel_note": "add axis * t to every part that has travel, t from min (far, -0.29 D) to max (near, +2.76 D); the spring stretches between fixed_x and moving_x", "explode_note": "add explode * k, k from 0 to 1",
         "groups": {"body": "matt black print", "soft": "black TPU", "lens": "clear PMMA", "gloss": "gloss black print on the inner face of the windows", "metal": "steel", "board": "black boards and parts", "led": "IR LED", "camera": "camera module", "filter": "IR-pass filter", "cell": "LiPo cell", "orange": "orange PETG"}, "parts": out}
    f = os.path.join(d("web"), "parts.json")
    json.dump(J, open(f, "w"), separators=(",", ":"))
    print("web", len(out), "parts,", tri, "triangles, %.2f MB" % (os.path.getsize(f) / 1e6))


def build_plates():
    """Plain 3MF, one object per part, laid out inside 285 x 285 mm around (150, 150): both nozzles of the H2D reach 300 x 320, and
    a brim needs room."""
    o = d("3mf")
    for f in os.listdir(o):
        os.remove(os.path.join(o, f))
    W, H, gap = 285.0, 285.0, 6.0
    for nm, names in PLATES.items():
        ms = []
        for i, n in enumerate(names):
            m = trimesh.load(os.path.join(HERE, "stl", n + ".stl"))
            m.merge_vertices()
            if np.ptp(m.bounds, axis=0)[1] > np.ptp(m.bounds, axis=0)[0]:
                m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
            m.apply_translation(-m.bounds[0])
            ms.append((n if names.count(n) == 1 else "%s_%d" % (n, i), m))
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
            sc.add_geometry(m, geom_name=n, node_name="part_" + n)          # the 3MF writer drops nodes called camera*
        if y + row > H:
            raise RuntimeError(nm + " does not fit")
        b = sc.bounds
        for g in sc.geometry.values():
            g.apply_translation([150 - (b[0][0] + b[1][0]) / 2, 150 - (b[0][1] + b[1][1]) / 2, 0])
        path = os.path.join(o, nm + ".3mf")
        sc.export(path)
        n = plate_items(path)
        if sorted(n) != sorted(k for k, _ in ms):
            raise RuntimeError("%s: %d parts wanted, the slicer would place %d" % (nm, len(ms), len(n)))
        print(nm, len(ms), "parts,", len(n), "on the build list,", [round(float(v)) for v in sc.extents[:2]], "mm")


def plate_items(path):
    """Names of what a slicer places: the <item> entries of the build list, followed down to objects with a mesh."""
    import re
    import zipfile
    x = zipfile.ZipFile(path).read("3D/3dmodel.model").decode()
    ob = {}
    for m in re.finditer(r"<object ([^>]*)>(.*?)</object>", x, re.S):
        at = dict(re.findall(r'(\w+)="([^"]*)"', m[1]))
        ob[at["id"]] = (at.get("name", ""), "<triangle " in m[2], re.findall(r'<component [^>]*objectid="(\d+)"', m[2]))

    def leaves(i):
        n, mesh, sub = ob[i]
        return ([n] if mesh else []) + [v for s in sub for v in leaves(s)]
    return [v for b in re.findall(r"<build[^>]*>(.*?)</build>", x, re.S) for t in re.findall(r"<item [^>]*>", b) for v in leaves(re.search(r'objectid="(\d+)"', t)[1])]


HARDWARE = [
    # item, size, standard or source, quantity, where, remark
    ("Countersunk screw M1.6 x 6", "M1.6 x 6, head 3.0 mm", "ISO 7046 / DIN 965, black steel", 3, "bezel to body: bridge (1), beside the nose pads (2)", "from the eye side into the plastic bosses of the bezel"),
    ("Countersunk screw M1.6 x 8", "M1.6 x 8", "ISO 7046 / DIN 965, black steel", 2, "camera mounts", "goes through the body into the bezel and holds all three"),
    ("Countersunk screw M1.6 x 5", "M1.6 x 5", "ISO 7046 / DIN 965, black steel", 2, "temple lids", "also locks the ear tips"),
    ("Countersunk screw M1.6 x 4", "M1.6 x 4", "ISO 7046 / DIN 965, black steel", 4, "temple keys", "1.7 mm of thread in the shell; the tongue is glued as well"),
    ("Countersunk screw M1.6 x 6 (dock)", "M1.6 x 6", "ISO 7046 / DIN 965, black steel", 4, "dock cover (2), latch (2)", ""),
    ("Guide rod, upper", "1.0 x 40 mm, +0 / -0.2, h6 or better, ends deburred", "stainless rod 1.4301 or music wire", 2, "front", "cut from stock, polish with 2000 grit"),
    ("Guide rod, lower", "1.0 x 14 mm, +0 / -0.2", "same stock", 2, "front", "cut the phantom pins (2 x 12 mm) from the same rod"),
    ("Compression spring", "wire 0.2, outside 2.0, free length 13 mm (cut from 15 or 20)", "stainless, about 0.2 N/mm", 2, "on the upper rod, nose side", "only with a geared slider: takes out screw backlash, pushes to far (0.2 to 0.9 N). Leave it out with a gearless slider, which would stall near +3 mm; firmware setting mot.backl does the job then"),
    ("Disc magnet", "2 x 1 mm, N52, axial", "", 2, "carriage arm", "either pole forward: the Hall sensor is omnipolar"),
    ("Planetary slider", "5 mm motor, 8 mm stroke, 30.4 to 30.9 mm long, 3.5 g", "commodity part, measure first", 2, "brow", "a gearless 5 mm slider fits the same tray if it is not longer than 31.2 mm: 0.5 mm pitch only, and without the spring"),
    ("Alvarez plate", "optic/alvarez_plate_A.step or _B.step", "diamond-turned PMMA", 4, "front", "one part, used four times"),
    ("Cover window", "lens/cover_window_L.dxf and _R.dxf, 1.0 mm", "clear cast PMMA, laser cut", 2, "bezel", "gloss black border UV printed on the inner face: lens/border_*.svg; AR-coated PMMA as an option"),
    ("IR-pass filter 850 nm", "5.0 x 5.0 mm, 0.5 to 0.8 mm thick", "cut from acrylic or film", 2, "camera mount", ""),
    ("LiPo cell 501235", "5.0 x 12 x 35 mm, about 200 mAh, protected", "", 2, "temples", "match the voltages before the first connection"),
    ("HM01B0-MNA-00FT870", "camera module", "Himax", 2, "camera mounts", "peel the Poron pad off the back"),
    ("Foam tape", "0.5 mm, 3 mm wide", "", 1, "behind the camera heads, beside the cells", "about 100 mm"),
    ("Double-sided tape", "0.05 to 0.1 mm", "tesa 4972 or similar", 1, "slider trays, flex, tilted ToF seat", "about 200 mm"),
    ("UV adhesive for PMMA", "low shrink, medium viscosity, softens at 80 C or in isopropanol", "", 1, "plates in body and carriage, rod ends", "5 dots per plate, one per rod seat. One that can be released, for the first unit: the flex lies under the rear plates"),
    ("Two-part epoxy", "30 minute", "", 1, "slider tab in the adapter, temple keys, magnets", "5 minute epoxy is shorter than the alignment of the lens"),
    ("Silicone, neutral cure", "", "", 1, "leads of the cells", "strain relief, one dot per solder joint"),
    ("Protection film", "clear PET, 0.1 mm, cut to 33 x 23 mm, rounded", "screen protector film", 2, "flat face of the rear plate, inside the opening of the body", "holds splinters: the plate stands 14 mm from the eye"),
    ("Clear UV resin", "", "", 1, "LED windows", "one drop each, flush"),
    ("Glass cabochon", "round, flat back, clear, 14 mm, 4.9 mm high (7.45 mm dome radius)", "craft supply", 3, "phantom (2), bench rig (1)", "a human cornea has about 7.8 mm"),
    ("Paper iris", "13 mm disc, dark grey, with a 4 mm black pupil", "laser print", 3, "behind the cabochons", ""),
    ("IR LED VSMY1850X01, loose", "0805, 850 nm", "Vishay", 2, "bench rig", "besides the four on the flex"),
    ("Resistor 220 ohm, wired", "0.1 W or more", "", 2, "bench rig", "one per LED"),
    ("Thin wire", "0.1 mm2 or enamelled 0.2 mm", "", 1, "bench rig, cells", "about 1 m"),
]


def build_table():
    with open(os.path.join(HERE, "hardware.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["item", "size", "standard_or_source", "quantity", "where", "remark"])
        w.writerows(HARDWARE)
    print("hardware.csv", len(HARDWARE), "lines")


if __name__ == "__main__":
    todo = sys.argv[1:] or ["parts", "optic", "lens", "assembly", "web", "plates", "table"]
    p = DEFAULT
    if "parts" in todo:
        build_parts(p)
    if "optic" in todo:
        build_optic(p)
    if "lens" in todo:
        build_lens(p)
    if "assembly" in todo:
        build_assembly(p)
    if "web" in todo:
        build_web(p)
    if "plates" in todo:
        build_plates()
    if "table" in todo:
        build_table()
