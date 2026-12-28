"""python3 board_parts.py : reads the routed KiCad boards (read only) and writes nearfar/board_parts.json, the body of every part
and stiffener with its height. bought.py puts them into the assembly, check.py checks them. Run it again after a board changes.
Outlines are compared with ../boards.json at the same time."""
import glob
import json
import os
import shutil
import sys
import tempfile

import cadquery as cq
import pcbnew
from shapely import affinity
from shapely.geometry import Polygon, box as sbox

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.join(HERE, "..")
ROOM = 0.05                                                # solder and tolerance, added to every height
# Highest value of the data sheet where it exceeds the nominal 3D model, mm
TALL = {"C_0402": 0.70, "C_0603": 1.0, "PTC_1206": 1.2, "C_0201": 0.36, "R_0201": 0.30, "R_0402": 0.40, "LGA56_7x7": 1.11, "SW_EVQP7A": 1.35, "DFN8_2x3": 1.0, "QFN16_3x3_EP1.7": 1.0}
STEP = {"LGA56_7x7": "ESP32-S3-PICO-1", "QFN16_3x3_EP1.7": "QFN16_3x3", "DRV5032_X2SON": "X2SON4_1.1x1.4", "SW_EVQP7A": "EVQ-P7A01P", "CAM_505550-2420": "505550-2420"}
BARE = ("TP_", "WIRE_PADS", "USB_PADS", "MOTOR_PADS", "FID_")      # copper only; the wires on them are 0.8 mm at most
_size = {}


def size(fp, q):
    """Body (x0, y0, x1, y1, height) in the axes of the footprint: from hardware/3d, else from the fab layer."""
    if fp not in _size:
        hit = [f for f in glob.glob(os.path.join(HW, "3d", "*.step")) if os.path.basename(f)[:-5].lower() in (fp.lower(), STEP.get(fp, "-").lower())]
        if hit:
            b = cq.importers.importStep(hit[0]).val().BoundingBox()
            _size[fp] = (b.xmin, b.ymin, b.xmax, b.ymax, max(b.zmax, TALL.get(fp, 0)))
        else:
            r = q.GetFpPadsLocalBbox()
            v = [r.GetLeft() / 1e6, -r.GetBottom() / 1e6, r.GetRight() / 1e6, -r.GetTop() / 1e6]
            _size[fp] = (*v, 0.8 if fp.startswith(BARE) else TALL.get(fp, 1.0))
            if not fp.startswith(BARE):
                print("   no 3D model, pads used:", fp, [round(x, 2) for x in _size[fp]])
    return _size[fp]


def board(path):
    with tempfile.TemporaryDirectory() as d:               # KiCad likes to write next to the file: work on a copy
        f = shutil.copy(path, d)
        b = pcbnew.LoadBoard(f)
        s = pcbnew.SHAPE_POLY_SET()
        assert b.GetBoardPolygonOutlines(s) and s.OutlineCount() == 1
        c = s.Outline(0)
        o = [(c.CPoint(k).x / 1e6 - 100, 100 - c.CPoint(k).y / 1e6) for k in range(c.PointCount())]
        out = []
        for q in sorted(b.GetFootprints(), key=lambda q: q.GetReference()):
            fp = str(q.GetFPID().GetLibItemName())
            x0, y0, x1, y1, h = size(fp, q)
            g = sbox(x0, y0, x1, y1)
            back = q.IsFlipped()
            if back:
                g = affinity.scale(g, 1, -1, origin=(0, 0))                       # KiCad turns a part over about its x axis
            g = affinity.translate(affinity.rotate(g, q.GetOrientationDegrees(), origin=(0, 0)), q.GetPosition().x / 1e6 - 100, 100 - q.GetPosition().y / 1e6)
            pads = Polygon([(-1, -1), (1, -1), (1, 1), (-1, 1)])
            r = q.GetBoundingBox(False, False)
            pads = sbox(r.GetLeft() / 1e6 - 100, 100 - r.GetBottom() / 1e6, r.GetRight() / 1e6 - 100, 100 - r.GetTop() / 1e6)
            if g.intersection(pads).area < 0.8 * g.area:
                print("   body off its footprint?", q.GetReference(), fp, round(g.intersection(pads).area / g.area, 2))
            out.append({"ref": q.GetReference(), "fp": fp, "face": "B" if back else "F", "bare": fp.startswith(BARE), "h": round(h + ROOM, 3), "poly": [[round(a, 3), round(c, 3)] for a, c in list(g.exterior.coords)[:-1]]})
        return o, out


J = json.load(open(os.path.join(HW, "boards.json")))
R = {}
o, R["FRONT"] = board(os.path.join(HW, "front", "front.kicad_pcb"))
left = Polygon(o).intersection(sbox(0, -60, 130, 60))
d = left.symmetric_difference(Polygon(J["FRONT"]["outline_left"])).area
print("FRONT outline against boards.json: %.3f mm2 differ, %d parts" % (d, len(R["FRONT"])))
bad = d > 0.5
R["stiffeners"] = json.load(open(os.path.join(HW, "front", "build", "stiffeners.json")))["stiffeners"]
o, R["CORE"] = board(os.path.join(HW, "core", "core.kicad_pcb"))
for q in R["CORE"]:                                        # board frame of boards.json: y down from the top edge
    q["poly"] = [[x, round(-y, 3)] for x, y in q["poly"]]
b = Polygon(o).bounds
print("CORE outline %.2f x %.2f mm, boards.json %.2f x %.2f, %d parts" % (b[2] - b[0], b[3] - b[1], *J["CORE"]["outline"][2], len(R["CORE"])))
bad |= abs(b[2] - b[0] - J["CORE"]["outline"][2][0]) > 0.05 or abs(b[3] - b[1] - J["CORE"]["outline"][2][1]) > 0.05
json.dump(R, open(os.path.join(HERE, "nearfar", "board_parts.json"), "w"), separators=(",", ":"))
for k, lim in (("F", J["CORE"]["max_h_medial"]), ("B", J["CORE"]["max_h_lateral"])):
    t = max((q for q in R["CORE"] if q["face"] == k and not q["bare"] and q["ref"] != "J1"), key=lambda q: q["h"])
    print("CORE %s: tallest %s %s %.2f mm, room %.2f" % ("medial" if k == "F" else "lateral", t["ref"], t["fp"], t["h"], lim))
sys.exit(bool(bad))
