#!/usr/bin/env python3
"""BOM (csv, xlsx, PCBWay columns) and a clean centroid file."""
import csv, pathlib
from collections import OrderedDict
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from parts import PARTS
F = pathlib.Path(__file__).resolve().parent.parent/"fab"
g = OrderedDict()
for ref, (val, fp, mfr, mpn, desc, typ, note) in PARTS.items():
    e = g.setdefault(mpn, dict(refs=[], val=val, fp=fp.split(":")[1], mfr=mfr, desc=desc, typ=typ, note=note)); e["refs"].append(ref); e["desc"] = e["desc"] or desc
head = ["Item #", "*Designator", "*Qty", "Manufacturer", "*Mfg Part #", "Description / Value", "*Package/Footprint", "Type", "Your Instructions / Notes"]
rows = [[i+1, ",".join(e["refs"]), len(e["refs"]), e["mfr"], m, e["desc"], e["fp"], e["typ"], e["note"]] for i, (m, e) in enumerate(g.items())]
with open(F/"dock_bom.csv", "w", newline="") as f: w = csv.writer(f); w.writerow(head); w.writerows(rows)
wb = Workbook(); ws = wb.active; ws.title = "DOCK BOM"; ws.append(head)
for r in rows: ws.append(r)
for c in ws[1]: c.font = Font(name="Arial", bold=True, size=10); c.border = Border(bottom=Side(style="thin"))
for i, w_ in enumerate((7, 16, 6, 20, 28, 52, 28, 12, 70), 1): ws.column_dimensions[get_column_letter(i)].width = w_
for row in ws.iter_rows(min_row=2):
    for c in row: c.font = Font(name="Arial", size=10); c.alignment = Alignment(vertical="top", wrap_text=True)
ws.freeze_panes = "A2"; wb.save(F/"dock_bom.xlsx")
raw = list(csv.DictReader(open(F/"dock_centroid_raw.csv")))
with open(F/"dock_centroid.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X (mm)", "Mid Y (mm)", "Layer", "Rotation", "Comment"])
    for r in sorted(raw, key=lambda r: r["Ref"]): w.writerow([r["Ref"], f'{float(r["PosX"])-100:.3f}', f'{float(r["PosY"])+125:.3f}', r["Side"].capitalize(), f'{float(r["Rot"]):.0f}', r["Val"]])
(F/"dock_centroid_raw.csv").unlink(); print("BOM lines", len(rows), "parts", sum(r[2] for r in rows), "| centroid", len(raw))
