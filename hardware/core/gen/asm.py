#!/usr/bin/env python3
"""Assembly drawings that can be read: both faces, large, with every reference and a pin 1 mark. usage: asm.py core|front -> build/<name>_assembly.pdf"""
import sys, json, math, pathlib, importlib.util, html
import cairosvg
HERE = pathlib.Path(__file__).resolve().parent; HW = HERE.parents[1]; N = sys.argv[1]; R = HW/N; d = json.load(open(R/"build/geo_final.json")); sys.path.insert(0, str(HERE))
sp = importlib.util.spec_from_file_location("bparts", R/"gen/parts.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); P = m.P
INK, SOFT, PAD, PAPER = "#1d1d1b", "#8b8a84", "#d9b45b", "#ffffff"; W, H = 420, 297; pages = []; clip = 0
PADS = {}
for p in d["pads"]: PADS.setdefault(p["ref"], []).append(p)
def txt(x, y, t, h, a=0, anchor="middle", fill=INK, bold=False): return f'<text x="{x:.3f}" y="{y:.3f}" font-family="JetBrains Mono, DejaVu Sans Mono" font-size="{h/0.73:.3f}" text-anchor="{anchor}" fill="{fill}"{" font-weight=\'700\'" if bold else ""}{f" transform=\'rotate({a:.1f} {x:.3f} {y:.3f})\'" if a else ""}>{html.escape(t)}</text>'
PX = lambda r: P.get(r, {"nobom": 1})                    # fiducials are on the board only
def view(side, box, s, px, py, title, frame=False, refs=None):
    """board window box = x0, y0, x1, y1 (board mm) drawn at scale s with its top left corner at px, py. The bottom is drawn as you see it: mirrored"""
    global clip
    x0, y0, x1, y1 = box; mir = side == "B"; T = lambda q: (px+((x1-q[0]) if mir else (q[0]-x0))*s, py+(q[1]-y0)*s); o = []; clip += 1; hit = lambda q: x0-0.2 <= q[0] <= x1+0.2 and y0-0.2 <= q[1] <= y1+0.2
    poly = lambda pts, **k: '<path d="M'+" L".join("%.3f %.3f" % T(q) for q in pts)+' Z" '+" ".join(f'{a.replace("_", "-")}="{v}"' for a, v in k.items())+'/>'
    for e in d["edge"]:
        for a in e["poly"]: o.append(poly(a[0], fill=INK, stroke=INK, stroke_width=0.12))
    for f in d["fps"]:
        if f["side"] != side or not hit(f["pos"]) or (refs and f["ref"] not in refs): continue
        r = f["ref"]; ps = PADS.get(r, []); c = f["court"][0][0] if f["court"] else None
        for p in ps:
            if p["num"] or PX(r).get("nobom"): o.append(poly(p["poly"][0][0], fill=PAD, stroke="none"))
        if c is None: continue
        q = [T(v) for v in c]; o.append(poly(c, fill="none" if PX(r).get("dnp") else "#ffffff", fill_opacity=0.55, stroke=INK, stroke_width=0.14, **({"stroke_dasharray": "0.8 0.6"} if PX(r).get("dnp") else {})))
        e = max(zip(q, q[1:]+q[:1]), key=lambda t: math.dist(*t)); L = math.dist(*e); B = min(math.dist(a, b) for a, b in zip(q, q[1:]+q[:1]) if math.dist(a, b) > 0.05); an = math.degrees(math.atan2(e[1][1]-e[0][1], e[1][0]-e[0][0])); an = (an+90) % 180-90; an = 90 if abs(an+90) < 1 else an
        cx, cy = sum(v[0] for v in q)/len(q), sum(v[1] for v in q)/len(q); h = min(B*0.55, L*0.8/(len(r)*0.82), 4.2)
        if B > 12: an = 0
        k = math.radians(an); o.append(txt(cx-math.sin(k)*h*0.5*0+(-math.sin(k))*h*0, cy, r, h, an).replace(f'y="{cy:.3f}"', f'y="{cy:.3f}" dy="{h*0.5:.3f}"'))
        if len(ps) > 2 or r[0] == "D":
            one = [p for p in ps if p["num"] in ("1", "A1")]
            if one: v = T(one[0]["pos"]); w = max(0.35, min(0.9, 0.13*s)); o.append(f'<circle cx="{v[0]:.3f}" cy="{v[1]:.3f}" r="{w:.2f}" fill="#d2452d"/>')
    w, h = (x1-x0)*s, (y1-y0)*s; g = f'<clipPath id="c{clip}"><rect x="{px}" y="{py}" width="{w}" height="{h}"/></clipPath><g clip-path="url(#c{clip})">'+"\n".join(o)+"</g>"
    if frame: g += f'<rect x="{px}" y="{py}" width="{w}" height="{h}" fill="none" stroke="{SOFT}" stroke-width="0.15"/>'
    return g+txt(px, py-2.5, title, 2.6, anchor="start", bold=True)
B_ = N.split("_")[0].upper(); REV = "B" if N.endswith("_revb") else "A"
MARK = lambda x, y, z: f'<g transform="translate({x} {y}) scale({z/48})" fill="none" stroke="{INK}"><path d="M12 3H45V45H3V12Z" stroke-width="2.5"/><path d="M17 37V13H27L32 18V22L27 27H17M23 27L30 34V37" stroke-width="3.5"/></g>'
def page(body, sub, k, n): pages.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="{PAPER}"/>{body}{MARK(14, H-26, 12)}{txt(30, H-20.5, f"NEAR FAR {B_}  REV {REV}", 3.4, anchor="start", bold=True)}{txt(30, H-15, sub, 2.4, anchor="start", fill=SOFT)}{txt(W-14, H-15, f"{k} / {n}", 2.4, anchor="end", fill=SOFT)}</svg>')
NOTE = "Assembly drawing. Red dot = pin 1 or cathode. Dashed = do not fit. Gold = lands."
if N == "core":
    s = 9.4; x = (W-29*s)/2
    page(view("F", (-0.1, -0.1, 29.1, 10.5), s, x, 22, "TOP  medial face, towards the head")+view("B", (-0.1, -0.1, 29.1, 10.5), s, x, 140, "BOTTOM  lateral face, seen from that side"), NOTE+" Scale 9.4 : 1", 1, 1)
elif N == "front_revb":
    s = 1.85; bx = (-98, -21, 111, 9)
    page(view("F", bx, s, 16, 32, "TOP  front face, away from the wearer")+view("B", bx, s, 16, 145, "BOTTOM  rear face, seen from that side"), NOTE+" Scale 1.85 : 1", 1, 3)
    z = 9.0
    page(view("F", (-5.6, -17.4, 5.6, -9.4), z, 14, 20, "Bridge, depth sensor", True)+view("F", (45.4, -18, 50.6, -15.8), z, 130, 20, "Left brow", True)+view("F", (58.4, -18, 63.2, -13), z, 195, 20, "Left corner", True)+view("F", (-97.2, -16.8, -76.2, -1.2), z, 14, 115, "Right tail, J1", True)+view("F", (88.0, -13.0, 110.2, 2.2), 6.0, 225, 115, "Left tail, cell and fuse (6 : 1)", True), NOTE+" Front face, scale 9 : 1", 2, 3)
    page(view("B", (-69.6, -6.6, -59, 4.6), z, 14, 20, "Camera connector right, J2", True)+view("B", (59, -6.6, 69.6, 4.6), z, 118, 20, "Camera connector left, J3", True)+view("B", (-14.2, -5.6, -9, 7.6), z, 222, 20, "LED branch right", True)+view("B", (9, -5.6, 14.2, 7.6), z, 280, 20, "LED branch left", True)
         +view("B", (-39.6, -17, -29.4, -14.6), z, 14, 160, "Contacts of the right cell, J4", True)+view("B", (29.4, -17, 39.6, -14.6), z, 118, 160, "Contacts of the left cell, J5", True), NOTE+" Rear face, scale 9 : 1", 3, 3)
else:
    s = 1.85; bx = (-98, -24.5, 111, 19)
    page(view("F", bx, s, 16, 28, "TOP  front face, away from the wearer")+view("B", bx, s, 16, 145, "BOTTOM  rear face, seen from that side"), NOTE+" Scale 1.85 : 1", 1, 3)
    z = 9.0
    page(view("F", (-5.6, -19.2, 9.6, -8.6), z, 14, 20, "Bridge, depth sensor", True)+view("F", (-26.4, -19.4, -21.6, -16.7), z, 170, 20, "Hall sensor right", True)+view("F", (21.6, -19.4, 26.4, -16.7), z, 230, 20, "Hall sensor left", True)+view("F", (59.4, -20.7, 63.4, -18.2), z, 170, 58, "At the left motor pads", True)
         +view("F", (-61, -18.4, -53.6, -3.2), z, 292, 20, "End piece right", True)+view("F", (-97.3, -18.6, -82.6, -7.4), z, 14, 135, "Right tail, J1", True)+view("F", (88.0, -15.0, 110.2, 0.2), 6.0, 155, 135, "Left tail, cell and fuse (6 : 1)", True)+view("F", (53.4, -14, 61, -3), z, 345-52, 170, "End piece left", True), NOTE+" Front face, scale 9 : 1", 2, 3)
    page(view("B", (-61, 8.3, -52, 18.6), z, 14, 20, "Camera connector right, J2", True)+view("B", (52, 8.3, 61, 18.6), z, 100, 20, "Camera connector left, J3", True)+view("B", (-15.8, -4.0, -8.8, 11.4), z, 186, 20, "Tongue right, IR LEDs", True)+view("B", (8.8, -4.0, 15.8, 11.4), z, 262, 20, "Tongue left, IR LEDs", True)
         +view("F", (-15.8, -4.0, -8.8, 11.4), z*0.62, 340, 20, "Front, right", True)+view("F", (8.8, -4.0, 15.8, 11.4), z*0.62, 340, 130, "Front, left", True), NOTE+" Rear face, scale 9 : 1. Small views: LED resistors on the front face, 5.6 : 1", 3, 3)
out = R/f"build/NearFar_{B_}_Rev{REV}_assembly.pdf"; tmp = []
for i, p in enumerate(pages): t = f"/tmp/w/asm_{N}_{i}.pdf"; cairosvg.svg2pdf(bytestring=p.encode(), write_to=t); tmp.append(t); cairosvg.svg2png(bytestring=p.encode(), write_to=t.replace(".pdf", ".png"), output_width=2000)
import subprocess; subprocess.run(["pdfunite", *tmp, str(out)] if len(tmp) > 1 else ["cp", tmp[0], str(out)], check=True); print(out, len(pages), "pages")
