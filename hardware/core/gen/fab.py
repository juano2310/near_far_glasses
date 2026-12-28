#!/usr/bin/env python3
"""Fabrication package of one board: gerbers, drill, centroid, BOM (csv + xlsx, PCBWay columns), drawings, checks, zip.
usage: fab.py core|front"""
import sys, csv, json, subprocess, pathlib, shutil, zipfile, importlib.util, re
from collections import OrderedDict
from openpyxl import Workbook; from openpyxl.styles import Font, Alignment, Border, Side; from openpyxl.utils import get_column_letter
HERE = pathlib.Path(__file__).resolve().parent; HW = HERE.parents[1]; N = sys.argv[1]; R = HW/N; F = R/"fab"; B_ = N.split("_")[0]; PCB = R/f"{B_}.kicad_pcb"; NAME = f"NearFar_{B_.upper()}_Rev{chr(66) if N.endswith(chr(98)) else chr(65)}"      # front_revb: the flex of the thin frame
def run(*a): subprocess.run([str(x) for x in a], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
sp = importlib.util.spec_from_file_location("bparts", R/"gen/parts.py"); m = importlib.util.module_from_spec(sp); sys.path.insert(0, str(HERE)); sp.loader.exec_module(m); P = m.P
ox, oy = (100, 110.4) if N == "core" else (100, 100)                    # centroid origin: lower left corner of CORE; head frame origin of FRONT
shutil.rmtree(F, ignore_errors=True); G = F/"gerbers"; G.mkdir(parents=True)
L = {"core": "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts,User.1", "front": "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts,User.1,User.2,User.3,User.4"}[B_]
run("kicad-cli", "pcb", "export", "gerbers", "-o", f"{G}/", "-l", L, "--subtract-soldermask", PCB)
run("kicad-cli", "pcb", "export", "drill", "-o", f"{G}/", "--format", "excellon", "--excellon-units", "mm", "--generate-map", "--map-format", "gerberx2", PCB)
subprocess.run([sys.executable, str(HERE/"asm.py"), N], check=True, stdout=subprocess.DEVNULL); shutil.copy(R/f"build/{NAME}_assembly.pdf", F/f"{NAME}_assembly.pdf")
run("kicad-cli", "sch", "export", "pdf", "-o", F/f"{NAME}_schematic.pdf", R/f"{B_}.kicad_sch")
run("kicad-cli", "pcb", "export", "pos", "-o", F/"raw.csv", "--format", "csv", "--units", "mm", "--side", "both", PCB)
raw = [r for r in csv.DictReader(open(F/"raw.csv")) if r["Ref"] in P and not P[r["Ref"]].get("nobom") and not P[r["Ref"]].get("dnp")]; (F/"raw.csv").unlink(); nat = lambda s: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]
with open(F/f"{NAME}_centroid.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X (mm)", "Mid Y (mm)", "Layer", "Rotation", "Comment", "Package"])
    for r in sorted(raw, key=lambda r: nat(r["Ref"])): w.writerow([r["Ref"], f'{float(r["PosX"])-ox:.3f}', f'{float(r["PosY"])+oy:.3f}', {"top": "Top", "bottom": "Bottom"}[r["Side"]], f'{float(r["Rot"])%360:.1f}', r["Val"], P[r["Ref"]]["package"]])
CUST = {"core": [["BT1", 1, "", "501235 class LiPo cell, about 200 mAh, with protection board", "Right cell, soldered by hand after the board tests", "wires", "Wire", "Match both cells within 20 mV"]],
  "front": [["J2, J3 (mate)", 2, "Himax", "HM01B0-MNA-00FT870", "Camera module with 24-pin plug", "plug-in", "Module", "Plugged in by hand. Buy one first and try it in a loose 505550-2420"],
    ["J4, J5", 2, "", "5 mm two-phase stepper slider, 8 mm stroke", "Lens drive, 4 wires each: A1 A2 B1 B2", "wires", "Wire", "With planetary gearbox: about 1.2 s and more for a full refocus. Without gearbox: about 0.2 s (calculated)"],
    ["BT1", 1, "", "501235 class LiPo cell, about 200 mAh, with protection board", "Left cell, soldered by hand", "wires", "Wire", "Match both cells within 20 mV"]],
  "front_revb": [["J2, J3 (mate)", 2, "Himax", "HM01B0-MNA-00FT870", "Camera module with 24-pin plug", "plug-in", "Module", "Plugged in by hand. Buy one first and try it in a loose 505550-2420"],
    ["J4, J5", 2, "", "Liquid crystal cell, +1.00 D when switched on", "Two wires each, soldered by hand", "wires", "Wire", "Not chosen yet. The board works without it"],
    ["BT1", 1, "", "501235 class LiPo cell, about 200 mAh, with protection board", "Left cell, soldered by hand", "wires", "Wire", "Match both cells within 20 mV"]]}
g = OrderedDict()
for ref, p in P.items():
    if p.get("nobom"): continue
    e = g.setdefault(p["mpn"] or "DNP "+p["value"], dict(refs=[], p=p)); e["refs"].append(ref)
head = ["Item #", "*Designator", "*Qty", "Manufacturer", "*Mfg Part #", "Description / Value", "*Package/Footprint", "Type", "Your Instructions / Notes"]        # PCBWay's template, as on DOCK
rows = []
for i, (mpn, e) in enumerate(g.items(), 1):
    p = e["p"]; dnp = bool(p.get("dnp")); note = "DO NOT FIT" if dnp else p.get("note", ""); rows.append([i, ", ".join(sorted(e["refs"], key=nat)), 0 if dnp else len(e["refs"]), p["manufacturer"], "" if dnp else mpn, p["description"], p["package"], "SMD", note])
with open(F/f"{NAME}_BOM.csv", "w", newline="") as f: w = csv.writer(f); w.writerow(head); w.writerows(rows)
wb = Workbook(); ws = wb.active; ws.title = f"{N.upper()} BOM"; ws.append(head)
for r in rows: ws.append(r)
if CUST[N]:                                                              # only in the workbook: the csv stays a plain list for the machine
    ws.append([]); ws.append(["", "SUPPLIED BY CUSTOMER: not part of this order, do not buy, do not fit"]); top = ws.max_row
    for r in CUST[N]: ws.append([""]+r)
for c in ws[1]: c.font = Font(name="Arial", bold=True, size=10); c.border = Border(bottom=Side(style="thin"))
for i, w_ in enumerate((7, 34, 6, 20, 26, 54, 20, 7, 60), 1): ws.column_dimensions[get_column_letter(i)].width = w_
for row in ws.iter_rows(min_row=2):
    for c in row: c.font = Font(name="Arial", size=10); c.alignment = Alignment(vertical="top", wrap_text=True)
if CUST[N]: ws.cell(row=top, column=2).font = Font(name="Arial", bold=True, size=10); ws.cell(row=top, column=2).alignment = Alignment(wrap_text=False)
ws.freeze_panes = "A2"; wb.save(F/f"{NAME}_BOM.xlsx")
notes = (R/"gen/Order_Notes.md").read_text()
if N == "core": v = json.load(open(R/"build/vias.json")); notes = notes.replace("@VII@", str(len(v["type7"]))).replace("@REST@", str(v["vias"]-len(v["type7"])))
(F/"Order_Notes.md").write_text(notes)
for t in ("drc.txt", "checks.txt", "drc_kicad9.txt", "erc_kicad9.txt"):
    if (R/"build"/t).exists(): shutil.copy(R/"build"/t, F/t)
z = F/f"{NAME}.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as q:
    for p in sorted(F.rglob("*")):
        if p.is_file() and p != z: q.write(p, p.relative_to(F))
print(f"{NAME}: {len(rows)} BOM lines, {sum(r[2] for r in rows)} parts to fit, centroid {len(raw)}, gerbers {len(list(G.iterdir()))}, zip {z.stat().st_size//1024} kB")
if sum(r[2] for r in rows) != len(raw): sys.exit("BOM and centroid do not agree")
