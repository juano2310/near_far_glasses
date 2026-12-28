#!/usr/bin/env python3
"""The page's still picture of the simulated eyes, from the simulator. Run after `make -C sim picture`. The pictures of the glasses come from
the page's own 3D shot: site/tools/stills.py."""
import pathlib
from PIL import Image, ImageDraw
R = pathlib.Path(__file__).resolve().parent.parent; I = R / 'site/img'
eyes = R / 'sim/build/eyes.txt'
if eyes.exists():
    im = Image.new('RGB', (980, 360), (10, 10, 9)); x = 0
    for l in open(eyes):
        n, ok, px, py, *_ = l.split(); a = Image.open(eyes.parent / f'{n}.pgm').resize((480, 360), Image.BICUBIC).convert('RGB'); d = ImageDraw.Draw(a); u, v = (float(px)+.5)*1.5, (float(py)+.5)*1.5
        if ok == '1': d.line([(u-12, v), (u+12, v)], fill=(255, 106, 61), width=2); d.line([(u, v-12), (u, v+12)], fill=(255, 106, 61), width=2)
        im.paste(a, (x, 0)); x += 500
    im.save(I / 'eyes_revb.webp', quality=92, method=6)
