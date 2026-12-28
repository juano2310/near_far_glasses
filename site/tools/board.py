#!/usr/bin/env python3
"""The surface of the main board for the 3D scene, from its KiCad layers: black mask, copper shining through, gold pads, white print.
Component side above, the other side below, both as seen from the component side.      -> ../img/core.webp"""
import io, pathlib, sys
from PIL import Image
H = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent)); B = H.parents[1] / 'hardware/core/core.kicad_pcb'
import importlib.util, re, subprocess, tempfile
from playwright.sync_api import sync_playwright
def layer(n):
    o = pathlib.Path(tempfile.mkdtemp()) / 'x.svg'; subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '-l', n, '--black-and-white', '--page-size-mode', '2', '--exclude-drawing-sheet', '--drill-shape-opt', '0', '-o', str(o), str(B)], check=True, capture_output=True); s = o.read_text(); vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]; return s[s.index('</desc>')+7:s.rindex('</svg>')], vb
W = 1856; w, h = 29.0, 10.4; out = Image.new('RGB', (W, 2*round(W*h/w)))
with sync_playwright() as p:
    g = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']).new_page(); y = 0
    for s in 'FB':
        L = {k: layer(f'{s}.{k}')[0] for k in ('Cu', 'Mask', 'Silkscreen')}; hh = round(W*h/w); g.set_viewport_size({'width': W, 'height': hh}); ink = lambda k, c: L[k].replace('#000000', c); e, vb = layer('Edge.Cuts'); x0, y0 = (vb[2]-w)/2, (vb[3]-h)/2
        g.set_content(f'<body style="margin:0"><svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{hh}" viewBox="{x0} {y0} {w} {h}"><defs><mask id="m" maskUnits="userSpaceOnUse" x="-5" y="-5" width="60" height="60"><g>{ink("Mask", "#ffffff")}</g></mask></defs><rect x="-5" y="-5" width="60" height="60" fill="#080a09"/><g opacity=".55">{ink("Cu", "#1d2320")}</g><g mask="url(#m)"><rect x="-5" y="-5" width="60" height="60" fill="#15120c"/>{ink("Cu", "#e2b26a")}</g>{ink("Silkscreen", "#dcdad2")}</svg>')
        out.paste(Image.open(io.BytesIO(g.screenshot())).convert('RGB'), (0, y)); y += hh; print(s, vb)
out.save(H.parent / 'img/core.webp', quality=86, method=6); print((H.parent / 'img/core.webp').stat().st_size//1000, 'kB', out.size)
