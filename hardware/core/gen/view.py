#!/usr/bin/env python3
"""Preview: view.py geo.json out.png [layers comma list | F | B | placeF | placeB] [scale] [mirror] [x0,y0,x1,y1]"""
import sys, json
from PIL import Image, ImageDraw, ImageFont
d = json.load(open(sys.argv[1])); out = sys.argv[2]; mode = sys.argv[3]; S = float(sys.argv[4]) if len(sys.argv) > 4 else 60
mir = len(sys.argv) > 5 and sys.argv[5] == "m"
xs = [p[0] for e in d["edge"] for o in e["poly"] for p in o[0]]; ys = [p[1] for e in d["edge"] for o in e["poly"] for p in o[0]]
x0, y0, x1, y1 = min(xs)-0.4, min(ys)-0.4, max(xs)+0.4, max(ys)+0.4
if len(sys.argv) > 6: x0, y0, x1, y1 = map(float, sys.argv[6].split(","))
im = Image.new("RGB", (int((x1-x0)*S), int((y1-y0)*S)), (18, 20, 23)); dr = ImageDraw.Draw(im, "RGBA")
T = lambda p: ((((x1-p[0]) if mir else (p[0]-x0))*S), (p[1]-y0)*S)
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(8, int(S*0.2)))
COL = {"F.Cu": (214, 84, 60), "In1.Cu": (120, 170, 80), "In2.Cu": (222, 190, 60), "In3.Cu": (170, 110, 220), "In4.Cu": (80, 160, 160), "B.Cu": (70, 130, 220)}
import hashlib
def ncol(n): h = hashlib.md5(n.encode()).digest(); return (90+h[0] % 166, 90+h[1] % 166, 90+h[2] % 166)
def P(poly, fill, outline=None):
    for o, holes in poly:
        if len(o) > 2: dr.polygon([T(p) for p in o], fill=fill, outline=outline)
def line(a, b, w, c):
    A, B_ = T(a), T(b); r = w*S/2; dr.line([A, B_], fill=c, width=max(1, int(round(w*S))))
    for q in (A, B_): dr.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=c)
def arcpts(a, m, b, n=16):
    import math
    ax, ay, bx, by, cx, cy = *a, *m, *b; D = 2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
    if abs(D) < 1e-9: return [a, b]
    ux = ((ax*ax+ay*ay)*(by-cy)+(bx*bx+by*by)*(cy-ay)+(cx*cx+cy*cy)*(ay-by))/D; uy = ((ax*ax+ay*ay)*(cx-bx)+(bx*bx+by*by)*(ax-cx)+(cx*cx+cy*cy)*(bx-ax))/D
    r = math.dist((ux, uy), a); t0, tm, t1 = (math.atan2(p[1]-uy, p[0]-ux) for p in (a, m, b))
    f = lambda t: (t-t0) % (2*math.pi); e = f(t1); 
    if f(tm) > e: e -= 2*math.pi
    return [(ux+r*math.cos(t0+e*i/n), uy+r*math.sin(t0+e*i/n)) for i in range(n+1)]
place = mode.startswith("place"); lay = {"F": ["F.Cu"], "B": ["B.Cu"], "placeF": ["F.Cu"], "placeB": ["B.Cu"]}.get(mode, mode.split(","))
if not place:
    for z in d["zones"]:
        if z["layer"] in lay:
            c = COL.get(z["layer"], (150, 150, 150)); hole = Image.new("L", im.size, 0); hd = ImageDraw.Draw(hole)
            for o, hs in z["poly"]:
                hd.polygon([T(p) for p in o], fill=110)
                for h in hs: hd.polygon([T(p) for p in h], fill=0)
            im.paste(Image.new("RGB", im.size, tuple(int(v*0.75) for v in c)), (0, 0), hole)
    dr = ImageDraw.Draw(im, "RGBA")
    for t in d["tracks"]:
        if t["layer"] in lay:
            c = COL[t["layer"]]+(230,); q = arcpts(t["a"], t["m"], t["b"]) if "m" in t else [t["a"], t["b"]]
            for a, b in zip(q, q[1:]): line(a, b, t["w"], c)
for q in d["pads"]:
    if any(l in q["layers"] for l in lay): P(q["poly"], (ncol(q["net"]) if place else tuple(min(255, v+25) for v in COL[[l for l in lay if l in q["layers"]][0]]))+(255,), (255, 255, 255, 90))
for v in d["vias"]:
    x, y = T(v["pos"]); r = v["d"]*S/2; h = v["h"]*S/2; dr.ellipse([x-r, y-r, x+r, y+r], fill=(190, 190, 190, 200) if not place else (90, 90, 90, 200)); dr.ellipse([x-h, y-h, x+h, y+h], fill=(18, 20, 23))
for e in d["edge"]: P(e["poly"], (240, 200, 60))
if place or mode in ("F", "B"):
    sd = "B" if mode in ("placeB", "B") else "F"
    for e in d["silk"]:
        if e["layer"][0] == sd: P(e["poly"], (245, 245, 245, 255))
    if place:
        for f in d["fps"]:
            if f["side"] == sd:
                for o, _ in f["court"]: dr.polygon([T(p) for p in o], outline=(120, 220, 160, 200))
                x, y = T(f["pos"]); dr.text((x, y), f["ref"], fill=(255, 255, 255), font=font, anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
im.save(out)
