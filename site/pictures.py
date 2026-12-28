#!/usr/bin/env python3
"""Pictures of the web page from the project's own renders. Run after hardware/cad/revb/render_all.sh, hardware/front_revb/gen/make_fab.sh or
`make -C sim picture`."""
import pathlib
from PIL import Image, ImageDraw
R = pathlib.Path(__file__).resolve().parent.parent; I = R / 'site/img'; cad = R / 'hardware/cad/revb/renders'
for n in ('hero_black', 'worn_black', 'exploded_bone', 'rear_bone'):
    Image.open(cad / (n + '.png')).convert('RGB').save(I / f'revb_{n}.webp', quality=93, method=6)
im = Image.open(R / 'hardware/front_revb/preview/near-far-flex-board.png').convert('RGB')
im.resize((2000, round(im.height*2000/im.width)), Image.LANCZOS).save(I / 'revb_flex.webp', quality=92, method=6)
h = Image.open(cad / 'hero_black.png').convert('RGB'); w = 1200; h = h.resize((w, round(h.height*w/h.width)), Image.LANCZOS); y = h.height-630; h.crop((0, y, w, y+630)).save(I / 'og.jpg', quality=90)
eyes = R / 'sim/build/eyes.txt'
if eyes.exists():
    im = Image.new('RGB', (980, 360), (10, 10, 9)); x = 0
    for l in open(eyes):
        n, ok, px, py, *_ = l.split(); a = Image.open(eyes.parent / f'{n}.pgm').resize((480, 360), Image.BICUBIC).convert('RGB'); d = ImageDraw.Draw(a); u, v = (float(px)+.5)*1.5, (float(py)+.5)*1.5
        if ok == '1': d.line([(u-12, v), (u+12, v)], fill=(255, 106, 61), width=2); d.line([(u, v-12), (u, v+12)], fill=(255, 106, 61), width=2)
        im.paste(a, (x, 0)); x += 500
    im.save(I / 'eyes_revb.webp', quality=92, method=6)
