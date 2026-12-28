#!/usr/bin/env python3
"""The still pictures of the page (img/still-*.webp, img/og.jpg), taken from the page's own 3D shot. For people without WebGL or with reduced
motion, and for links. Needs playwright, Chrome and Pillow.   python3 site/tools/stills.py [path to chrome]"""
import functools, http.server, io, pathlib, sys, threading
from PIL import Image
from playwright.sync_api import sync_playwright
S = pathlib.Path(__file__).resolve().parent.parent
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(S))); threading.Thread(target=srv.serve_forever, daemon=True).start()
JOBS = [('still-iris.webp', 1600, 1000, 'a=iris&x=-.3&y=.06&d=600'), ('still-both.webp', 1600, 1000, 'a=both&x=-.45&y=-.1&d=420'), ('still-gaze.webp', 1600, 1000, 'a=gaze&d=350&x=.1'), ('still-wear.webp', 1600, 1000, 'a=wear&d=350'),
        ('still-apart.webp', 1600, 1000, 'a=apart'), ('still-flex.webp', 1600, 1000, 'a=flex'), ('og.jpg', 1200, 630, 'a=both&x=-.2&y=-.02&d=420&at=.12,.10&k=.92&og')]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=sys.argv[1] if len(sys.argv) > 1 else '/usr/bin/google-chrome', args=['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    for name, w, h, q in JOBS:
        g = b.new_page(viewport={'width': w, 'height': h}); g.on('pageerror', lambda e: print('ERR', e)); g.goto(f'http://127.0.0.1:{srv.server_port}/tools/still.html?{q}'); g.wait_for_function("document.title==='done'", timeout=120000)
        im = Image.open(io.BytesIO(g.screenshot(timeout=120000))).convert('RGB'); im.save(S / 'img' / name, quality=84, **({'method': 6} if name.endswith('webp') else {'optimize': True, 'subsampling': 0})); print(name, (S / 'img' / name).stat().st_size // 1000, 'kB'); g.close()
    b.close()
