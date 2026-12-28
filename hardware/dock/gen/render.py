#!/usr/bin/env python3
"""Board pictures from the plotted layers: black mask, ENIG, white legend. Writes ../preview/dock_front.png, dock_back.png."""
import subprocess, pathlib, io, tempfile, sys
from PIL import Image, ImageOps, ImageDraw
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent; B = str(ROOT/"dock.kicad_pcb"); PX = 40  # px per mm
def layer(l, mirror=False, holes=0):
    with tempfile.TemporaryDirectory() as d:
        o = f"{d}/a.svg"
        subprocess.run(["kicad-cli", "pcb", "export", "svg", "--black-and-white", "--page-size-mode", "0", "--exclude-drawing-sheet", "--drill-shape-opt", str(holes), "-l", l, "-o", o] + ["-t", "x"][:0] + [B], check=True, capture_output=True)
        png = subprocess.run(["rsvg-convert", "-d", str(25.4*PX), "-p", str(25.4*PX), "--background-color", "white", o], capture_output=True, check=True).stdout
        im = Image.open(io.BytesIO(png)).convert("L")
        sx = im.width/297.0
    return im, sx
def crop(im, sx, x0=99, y0=99, w=17, h=27.5): return im.crop((int(x0*sx), int(y0*sx), int((x0+w)*sx), int((y0+h)*sx)))
Image.MAX_IMAGE_PIXELS = None
def outline():
    im, s = layer("Edge.Cuts"); im = crop(im, s); a = im.point(lambda v: 0 if v < 128 else 255)
    ImageDraw.floodfill(a, (2, 2), 128); return np.array(a) != 128
inside = outline()
def view(side):
    A = {k: np.array(crop(*layer(f"{side}.{k}"))) < 128 for k in ("Cu", "Mask", "SilkS")}
    h, w = inside.shape; out = np.zeros((h, w, 3), np.uint8); out[:] = (0x0a, 0x0a, 0x09)
    out[inside] = (24, 24, 23); out[inside & A["Cu"]] = (36, 36, 34)
    out[inside & A["Mask"] & ~A["Cu"]] = (70, 62, 44); out[inside & A["Mask"] & A["Cu"]] = (214, 178, 106)
    out[inside & A["SilkS"] & ~A["Mask"]] = (0xf2, 0xf1, 0xec)
    im = Image.fromarray(out); d = ImageDraw.Draw(im)
    for x, y, rx, ry, plated in holes(): 
        c = tuple(int((v-99)*im.width/17) for v in (x-rx, y-ry, x+rx, y+ry)); d.rounded_rectangle(c, radius=min(c[2]-c[0], c[3]-c[1])//2, fill=(8, 8, 8))
    return ImageOps.mirror(im) if side == "B" else im
def holes():
    import re
    t = (ROOT/"gen/holes.json"); import json; return json.loads(t.read_text())
if __name__ == "__main__":
    (ROOT/"preview").mkdir(exist_ok=True)
    f, b = view("F"), view("B"); f.save(ROOT/"preview/dock_front.png"); b.save(ROOT/"preview/dock_back.png")
    s = Image.new("RGB", (f.width*2+40, f.height), (0x0a, 0x0a, 0x09)); s.paste(f, (0, 0)); s.paste(b, (f.width+40, 0)); s.save(ROOT/"preview/dock_both.png"); print(s.size)
