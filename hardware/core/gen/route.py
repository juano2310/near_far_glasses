#!/usr/bin/env python3
"""geo.json (from dump.py) -> nfroute input, run it, write build/routes.json"""
import json, sys, subprocess, pathlib, os, importlib.util
ROOT = pathlib.Path(__file__).resolve().parents[1]; B = ROOT/"build"; EXE = os.environ.get("NFROUTE", "/tmp/w/nfroute")
from place import W, H, ZONE
import planes
iters, seed = (sys.argv[1:]+["40", "1"])[:2] if len(sys.argv) < 3 else sys.argv[1:3]
d = json.load(open(B/"geo.json")); LAY = ["F.Cu", "In2.Cu", "In3.Cu", "B.Cu"]
#        cost, horizontal factor, vertical factor
COST = {"F.Cu": (1.0, 1, 1), "In2.Cu": (1.0, 1.0, 1.25), "In3.Cu": (1.1, 1.0, 1.0), "B.Cu": (1.0, 1, 1)}
def width(n):
    s = n.split("/")[-1]
    if s in ("VBAT", "VBUS", "V31", "VDD_RF"): return 0.2
    if s[:3] in ("MR_", "ML_") or s.startswith("SENSE"): return 0.2
    if s in ("V28", "V15"): return 0.15
    if s in ("GND",): return 0.15
    if s.startswith("RF"): return 0.15
    return 0.1
names = sorted({p["net"] for p in d["pads"] if p["net"] and not p["net"].startswith("unconnected")})
idx = {n: i+1 for i, n in enumerate(names)}; o = []
nx, ny = round(W/0.05)+1, round(H/0.05)+1; o.append(f"grid 0 0 {nx} {ny}")
for l in LAY: o.append("layer %s %g %g %g" % (l, *COST[l]))
for n in names: o.append(f"net n{idx[n]} {width(n)} {1 if n.split('/')[-1] in ('GND', *planes.NETS) else 0}")
r = 0.6; o.append("edge 8 " + " ".join(f"{x} {y}" for x, y in ((r*0.3, r*0.3), (r, 0), (W-r, 0), (W, r), (W, H-r), (W-r, H), (r, H), (0, H-r))))
def pp(p): return f"{len(p)} " + " ".join(f"{x} {y}" for x, y in p)
# filled and capped vias (IPC-4761 type VII) may sit in the lands of two-pole parts, switch, cell pads and test pads, never in fine-pitch lands
PM = importlib.util.module_from_spec(SP := importlib.util.spec_from_file_location("cparts", pathlib.Path(__file__).with_name("parts.py"))); SP.loader.exec_module(PM)
VIP = ("C_0201", "R_0201", "C_0402", "R_0402", "L_0402", "C_0603", "SW_EVQP7A", "WIRE_PADS_2", "TP_0.8"); npad = 0; vip = []
for p in d["pads"]:
    L = [l for l in p["layers"] if l.endswith(".Cu")]
    if not L: continue
    o.append(f"pad {idx.get(p['net'], 0)} {LAY.index(L[0])} {p['pos'][0]} {p['pos'][1]} " + pp(p["poly"][0][0]))
    if PM.P[p["ref"]]["fp"] in VIP and p["net"].split("/")[-1][:2] != "RF": vip.append(f"vip {npad}")
    npad += 1
o += vip
for t in d["tracks"]: o.append(f"seg {idx[t['net']]} {LAY.index(t['layer'])} {t['a'][0]} {t['a'][1]} {t['b'][0]} {t['b'][1]} {t['w']}")
for v in d["vias"]: o.append(f"via {idx[v['net']]} {v['pos'][0]} {v['pos'][1]}")
box = lambda a, b, c, e: f"4 {a} {b} {c} {b} {c} {e} {a} {e}"
for l in range(4): o.append(f"keep {l} 0 " + box(ZONE, 0, W, H))
ys = [p["pos"] for p in d["pads"] if p["ref"] == "J2"]; o.append("keep 0 1 " + box(min(p[0] for p in ys)-0.8, ys[0][1]-0.8, max(p[0] for p in ys)+0.8, ys[0][1]+0.8))
full = {n.split("/")[-1]: n for n in names}
for n, q in planes.NETS.items(): o.append("region %d 0 " % idx[full[n]] + pp(q))
for k in planes.FREE: o.append("keep 2 1 " + box(*k))
for k in planes.KEEP: o.append("keep 2 2 " + box(*k))
o += ["set vcost 16", "set bend 0.7", "set vpad 0.1"]
(B/"nf_in.txt").write_text("\n".join(o)+"\n")
if "-names" in sys.argv: [print(i, n) for n, i in idx.items()]
rc = 1 if "-read" in sys.argv else subprocess.run([EXE, str(B/"nf_in.txt"), str(B/"nf_out.txt"), str(iters), str(seed)]).returncode
seg, via = [], []
inv = {f"n{i}": n for n, i in idx.items()}
for l in (B/"nf_out.txt").read_text().split("\n")[1:]:
    q = l.split()
    if not q: continue
    if q[0] == "seg": seg.append([inv[q[1]], q[2]]+[round(float(v), 4) for v in q[3:]])
    else: via.append([inv[q[1]]]+[round(float(v), 4) for v in q[2:]])
json.dump(dict(seg=seg, via=via), open(B/"routes.json", "w")); print("segments", len(seg), "vias", len(via), "rc", rc); sys.exit(rc)
