#!/usr/bin/env python3
"""Turn brand type (JetBrains Mono) into polygons for the silkscreen. Output: silk_glyphs.json
{"cap": 1.0, "adv": per-char advance, "glyph": {char: [ [contour points], ... ]}}, y down, baseline at 0, cap height 1."""
import json, pathlib
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.basePen import BasePen
F = "/opt/ref/fonts/JetBrainsMono-Variable.woff2"
f = instantiateVariableFont(TTFont(F), {"wght": 700})
cap = f["OS/2"].sCapHeight; gs = f.getGlyphSet(); cm = f.getBestCmap()
class P(BasePen):
    def __init__(s, g): super().__init__(g); s.c = []
    def _moveTo(s, p): s.c.append([p])
    def _lineTo(s, p): s.c[-1].append(p)
    def _curveToOne(s, a, b, c):
        p = s.c[-1][-1]
        for i in range(1, 9):
            t = i/8; u = 1-t
            s.c[-1].append(tuple(u**3*p[k]+3*u*u*t*a[k]+3*u*t*t*b[k]+t**3*c[k] for k in (0, 1)))
    def _qCurveToOne(s, a, c):
        p = s.c[-1][-1]
        for i in range(1, 9):
            t = i/8; u = 1-t
            s.c[-1].append(tuple(u*u*p[k]+2*u*t*a[k]+t*t*c[k] for k in (0, 1)))
out = {}
for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-./·":
    p = P(gs); gs[cm[ord(ch)]].draw(p)
    out[ch] = [[(round(x/cap, 4), round(-y/cap, 4)) for x, y in c] for c in p.c]
adv = gs[cm[ord("A")]].width/cap
json.dump({"adv": round(adv, 4), "glyph": out}, open(pathlib.Path(__file__).with_name("silk_glyphs.json"), "w"))
print("advance per char at 1 mm caps:", round(adv, 3))
