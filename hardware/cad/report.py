"""reports/check.md: the tolerance and clearance report in readable form, from the JSON files that check.py, hall_check.py and
optics_check.py write."""
import json
import os

from params import DEFAULT as p

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
J = lambda n: json.load(open(os.path.join(D, n))) if os.path.exists(os.path.join(D, n)) else None
R, F, H = J("check.json"), J("check_fits.json"), J("hall.json")
o = []
w = o.append


def table(head, rows):
    w("| " + " | ".join(head) + " |")
    w("|" + "---|" * len(head))
    for r in rows:
        w("| " + " | ".join(str(v) for v in r) + " |")
    w("")


nm = lambda s: s.replace("_", " ")
w("# Clearance, tolerance and mass report\n")
w("Made by `check.py` and `report.py` from the solids (mesh error 0.01 mm). The flex and CORE carry every part of the routed KiCad boards with its height (`board_parts.py`). Bought parts are placeholders with the outside size of their drawings; the slider is an assumption until it is measured. Nothing here has been printed yet.\n")
w("## Size\n")
table(("", "mm"), [(k, " x ".join(map(str, v)) if isinstance(v, list) else v) for k, v in R["size"].items()])
w("## Interference\n")
w("Boolean overlap between every pair of parts, at travel -0.3, 0, 0.8, 1.65, 2.5 and 3.3 mm, and with both camera trims. Limit 0.02 mm3.\n")
w("**Unwanted overlaps: %d.**%s\n" % (len(R["interference"]), "" if not R["interference"] else " " + str(R["interference"])))
w("Overlaps that are meant to be there:\n")
seen = {}
for a, b, v, why in R["wanted"]:
    seen.setdefault((a.rsplit("_L", 1)[0], b.rsplit("_L", 1)[0], why), v)
table(("part", "part", "mm3", "reason"), [(nm(a), nm(b), v, why) for (a, b, why), v in seen.items()])
w("Smallest gaps between a moving and a fixed part, over the whole travel:\n")
table(("gap, mm", "part", "part", "at"), [(g, nm(a), nm(b), st) for g, a, b, st in R["moving_gaps"] if g < 0.6 and "spring" not in a + b][:14])
w("Static fits under 0.15 mm (faces that rest on each other are left out):\n")
table(("gap, mm", "part", "part"), [(g, nm(a), nm(b)) for g, a, b, st in R["gaps"] if 0.005 < g < 0.15 and "spring" not in a + b][:24])
w("## Fields of view\n")
table(("field", "result"), [(k, "clear" if not v else "touches " + ", ".join("%s %s" % (nm(a), b) for a, b in v.items())) for k, v in R["views"].items()])
w("\nRoom kept for a new routing of FRONT. Nothing may stand in it:\n")
table(("room", "result"), [(k, "free" if not v else "taken by " + ", ".join("%s %s" % (nm(a), b) for a, b in v.items())) for k, v in R["rooms"].items()])
w("Numbers after a part name are mm3 of that part inside the field. The full 87 degree field of the camera is wider than the eye and is listed for information: it sees the lens plates and a corner of the body, not a fault.\n")
w("Margin between the optical opening and the edge of the lens plates, mm: " + ", ".join("%s: %s" % kv for kv in R["window_margin"].items()) + "\n")
w("## Can it be put together\n")
w("Each part is moved back along its assembly path in steps; the table gives the largest overlap on the way.\n")
table(("path", "largest overlap, mm3", "between"), [(k, v["worst_overlap_mm3"], nm(v["pair"] or "")) for k, v in R["paths"].items()])
w("Overlaps up to a few mm3 at the hooks, the snaps of the lids and the TPU pegs are plastic that gives way.\n")
w("## Rods, threads, shrinkage, print plates\n")
w("Way of each guide rod along x before something stops it (rods cut to +0 / -0.2 mm):\n")
table(("rod", "free, mm", "stopped by"), [(k, v["free_mm"] if v["free_mm"] is not None else "NOTHING within 3", nm(v["stopped_by"] or "-")) for k, v in R["rods"].items()])
w("Thread in plastic, point included: " + ", ".join("%s %.1f mm" % (nm(k), v) for k, v in R["threads"].items()) + ".\n")
w("Bought optics in printed seats that shrink. Overlap, mm3:\n")
table(("fit", "overlap"), [(k, v["overlap_mm3"]) for k, v in R["shrink"].items()])
w("Parts on the build list of each 3MF, which is what a slicer places:\n")
table(("plate", "wanted", "placed"), [(k, v["wanted"], v["placed"]) for k, v in R["plates3mf"].items()])
w("## Fit on the head\n")
w("Keys in three sizes. Same body, same temples. The width between the temples is taken at the rear end of the lids; the head should be 4 to 8 mm wider, so that they press lightly.\n")
table(("key, degrees of splay", "between the temples, mm", "head breadth above the ears, mm", "overlaps"), [(k, v["inner_width"], {"4": "up to 150", "6": "150 to 157", "7": "over 157"}.get(k, "-"), ", ".join("%s %s" % q for q in v["overlaps"].items()) or "none") for k, v in R["heads"].items()])
w("Head surface from the means of the NIOSH survey (nearfar/head.py). The sellion is assumed 7 mm in front of the cornea.\n")
ks = list(R["fit"])
table(("part",) + tuple(x for k in ks for x in (k + ": gap, mm", "overlap, mm3")), [(nm(b),) + tuple(x for k in ks for x in (R["fit"][k][b]["gap"], R["fit"][k][b]["overlap"])) for b in R["fit"][ks[0]] if R["fit"][ks[1]][b]["gap"] < 11.9])
w("A gap of 12 means 12 mm or more. The lids and ear tips are meant to touch: they press lightly above the ears. With a bridge 4 mm higher than average the body would touch the nose, so the glasses then sit 2 to 3 mm further out on the pads: use pad L, or move `y_apex` and `pd`.\n")
w("## Printed parts\n")
table(("part", "material", "size, mm", "cm3", "closed, one body", "wall, 1st percentile", "share under 0.8 mm", "overhang over 45 deg, mm2", "has to carry itself for, mm (at height)"),
      [(nm(n), v["material"], " x ".join(map(str, v["size"])), v["volume_cm3"], "yes" if v["watertight"] and v["bodies"] == 1 else "NO", v["walls"]["p01"], "%.0f %%" % (100 * v["walls"]["share_below_0.8"]), v["overhang"]["area"], "%.1f (%.1f)" % (v["reach"]["mm"], v["reach"]["at_height"]) if v["reach"]["mm"] > 0.35 else "-") for n, v in R["printed"].items()])
w("Walls under 0.8 mm are deliberate: carriage lip 0.4, tray floor 0.6, bezel ledge 0.45, skin behind the mark and the pilot holes 0.5 to 0.6. The last column is the longest way, inside one layer, from a point with nothing below it to the next supported point: the width of a ledge, the length of a tongue, half the span of a bridge. **The ledge for the windows in front_bezel needs a support** (PRINT.md); the others are bridges of a few layers: the filled mark, the drive fin, the window of the camera mount, the hood over the USB-C shell. The button of the right temple prints on six webs that are cut afterwards.\n")
m = R["mass"]
w("## Mass and balance\n")
g = {}
for n, k, mt, v in m["rows"]:
    b = n[:-2] if n.endswith(("_L", "_R")) else n
    q = g.setdefault(b, [0, 0.0, mt, k])
    q[0] += 1
    q[1] += v
table(("part", "count", "g, all", "material", "source"), [(nm(b), q[0], round(q[1], 2), q[2], {"printed": "volume x density", "bought": "data sheet, listing or volume", "allowance": "allowance"}[q[3]]) for b, q in sorted(g.items(), key=lambda t: -t[1][1])])
w("**Total %.1f g.** Centre of gravity in the head frame: x %.1f, y %.1f, z %.1f mm (z = 0 is the cornea).\n" % (m["total"], *m["cg"]))
w("Nose %.0f g, ears %.0f g together (level head, support at the pads and at the bend of the ear tips). The pads lean on the flanks of the nose, only %.2f of their normal points upwards, so each presses with more than half the weight: %s N and **%s kPa** on %.0f mm2 with a friction of 0.3 (%s kPa with 0.6, %s kPa without friction). About 4.3 kPa closes the small vessels of the skin, so expect marks after an hour. Glasses under 30 g feel light; this prototype is about twice that and front-heavy.\n" % (m["nose"], m["ears"], m["pads"]["normal_up"], m["pads"]["force_N"]["0.3"], m["pads"]["kPa"]["0.3"], m["pads"]["area_mm2"], m["pads"]["kPa"]["0.6"], m["pads"]["kPa"]["0"]))
if H:
    w("## Homing magnet\n")
    w("Field at the Hall sensor (2 x 1 mm N52, %.2f mm away): " % H["gap_mm"] + ", ".join("%s mm: %s mT" % kv for kv in H["field_mT"].items()) + ".")
    w("Coming from near, the output of a typical DRV5032FA (operates at 3 mT) switches ON at **%.2f mm** of travel, over the spread of the part (4.8 to 1.5 mT) between %.2f and %.2f mm. Going to near it lets go at %.2f mm (%.2f to %.2f). Beyond 1.9 mm the field reaches %.2f mT at most, too little to switch on again (1.5 mT). 0.1 mm more air moves the point by %.2f mm. Stray field of the motor is not included; the point is measured on every unit.\n" % (H["switches at travel, operate typ"], H["switches at travel, operate max"], H["switches at travel, operate min"], H["switches at travel, release typ"], H["switches at travel, release max"], H["switches at travel, release min"], H["highest field beyond 1.9 mm, mT"], H["per 0.1 mm of extra gap"]))
if F:
    w("## Other faces\n")
    table(("fit", "changed parameters", "width, mm", "unwanted overlaps"), [(k, ", ".join("%s %s" % kv for kv in v["parameters"].items()), v["width"], len(v["unwanted_overlaps"])) for k, v in F.items()])
    w("The flex is a rigid pattern for PD 63. Within PD 60 to 66 the standard size works: the lens centres are then off by 1.5 mm at most, 0.4 prism dioptres per eye at 2.5 D. Outside that the FRONT flex needs a new outline too.\n")
open(os.path.join(D, "check.md"), "w").write("\n".join(o))
print("reports/check.md", len(o), "lines")
