#!/usr/bin/env python3
"""Draws the three boards in one ink from their KiCad files, into img/board_*.webp. Needs KiCad 7's kicad-cli, Playwright, Chrome and Pillow."""
import subprocess, re, pathlib, tempfile, io
from PIL import Image
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; HW = HERE.parent / 'hardware'; INK = '#f2f1ec'
tmp = pathlib.Path(tempfile.mkdtemp())
def layer(board, name, mirror):
    o = tmp / 'x.svg'
    r = subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '-l', name, '--black-and-white', '--page-size-mode', '2', '--exclude-drawing-sheet', '--drill-shape-opt', '0', '-o', str(o)] + (['--mirror'] if mirror else []) + [str(board)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    s = o.read_text(); vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    s = s[s.index('</desc>') + 7:s.rindex('</svg>')]
    return re.sub(r'<g [^>]*>\s*</g>', '', s).replace('#000000', INK), vb
def draw(page, board, side, out, width, edge):
    m = side == 'B'; e, vb = layer(board, 'Edge.Cuts', m)
    g = ''.join(f'<g opacity="{o}">{layer(board, f"{side}.{n}", m)[0]}</g>' for n, o in (('Cu', .2), ('Mask', .92), ('Silkscreen', 1)))
    e = re.sub(r'stroke-width:0\.0?[1-9]\d*', f'stroke-width:{edge}', e); p = edge
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" viewBox="{-p} {-p} {vb[2]+2*p} {vb[3]+2*p}">{g}{e}</svg>'
    h = round(width * (vb[3] + 2*p) / (vb[2] + 2*p)); page.set_viewport_size({'width': width, 'height': h})
    page.set_content(f'<body style="margin:0;background:transparent">{svg}</body>')
    im = Image.open(io.BytesIO(page.screenshot(omit_background=True))); im = im.crop(im.getbbox()); f = HERE / 'img' / out
    im.save(f, lossless=True, method=6); print(out, im.size, f.stat().st_size // 1024, 'kB')
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome'); g = b.new_page()
    draw(g, HW/'core/core.kicad_pcb', 'F', 'board_core_medial.webp', 1600, .08)
    draw(g, HW/'core/core.kicad_pcb', 'B', 'board_core_lateral.webp', 1600, .08)
    draw(g, HW/'front/front.kicad_pcb', 'F', 'board_front.webp', 2400, .3)
    draw(g, HW/'dock/dock.kicad_pcb', 'F', 'board_dock.webp', 640, .1)
