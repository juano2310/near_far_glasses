#!/usr/bin/env python3
"""Puts the web site together in _site: the pages from site/ with their addresses filled in, and the files to download.
    python3 tools/build_site.py [--site-url https://.../] [--repo https://github.com/...] [-o _site]
Needs nothing but Python. The GitHub workflow "Pages" runs it on every change."""
import argparse, pathlib, re, shutil, sys, zipfile
R = pathlib.Path(__file__).resolve().parent.parent
a = argparse.ArgumentParser(); a.add_argument('--site-url', default='https://juano2310.github.io/near_far_glasses/'); a.add_argument('--repo', default='https://github.com/juano2310/near_far_glasses'); a.add_argument('-o', '--out', default=str(R / '_site'))
a = a.parse_args(); O = pathlib.Path(a.out); url = a.site_url.rstrip('/')+'/'
if O.exists(): shutil.rmtree(O)
O.mkdir(parents=True); (O / 'files').mkdir(); (O / '.nojekyll').touch()
for d in ('fonts', 'img', 'data', 'vendor'): shutil.copytree(R / 'site' / d, O / d)
for f in ('tokens.css', 'rd.css', 'page.css', 'page.js', 'stage.js', 'parts.js', 'eyes.js', 'site.css', 'viewer.js', 'chart.js', 'favicon.svg', 'live/worker.js', 'live/live.wasm'): (O / f).parent.mkdir(exist_ok=True); shutil.copy(R / 'site' / f, O / f)
(O / 'vendor/three.entry.js').unlink()                                 # only for building vendor/three.js
for f in ('index.html', 'rev-a.html', '404.html'): (O / f).write_text((R / 'site' / f).read_text(encoding='utf-8').replace('%SITE_URL%', url).replace('%REPO%', a.repo), encoding='utf-8')
def pack(name, folder, pairs):
    with zipfile.ZipFile(O / 'files' / name, 'w', zipfile.ZIP_DEFLATED) as z:
        for src, dst in pairs:
            i = zipfile.ZipInfo(f'{folder}/{dst}', (2026, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; i.external_attr = 0o644 << 16; z.writestr(i, src.read_bytes())
cad, fw = R / 'hardware/cad/revb/out', R / 'firmware/release/revb'
pack('near-far-print-files.zip', 'near-far-print-files', [(f, f'plates/{f.name}') for f in sorted((cad / '3mf').glob('*.3mf'))]+[(f, f'parts/{f.name}') for f in sorted((cad / 'stl').glob('*.stl'))]+[(R / 'docs/rev_b.md', 'read_me.md')])
pack('near-far-firmware.zip', 'near-far-firmware', [(f, f.name) for f in sorted(fw.iterdir()) if f.suffix in ('.bin', '.ps1', '.txt')])
shutil.copy(cad / 'lens/lens_order_sheet.pdf', O / 'files/near-far-lens-order-sheet.pdf')
shutil.copy(R / 'hardware/front_revb/fab/NearFar_FRONT_RevB.zip', O / 'files/near-far-flex-board.zip'); shutil.copy(R / 'hardware/core/fab/NearFar_CORE_RevA.zip', O / 'files/near-far-main-board.zip')
# every address on the pages must lead somewhere
bad = []
for p in O.glob('*.html'):
    s = p.read_text(encoding='utf-8'); ids = set(re.findall(r'\bid="([^"]+)"', s))
    for k, u in re.findall(r'(href|src|content)="([^"]+)"', s):
        if u.startswith(url): u = u[len(url):] or './'
        elif k == 'content' and '%' not in u or re.match(r'https?:', u): continue
        if '%SITE_URL%' in u or '%REPO%' in u: bad.append((p.name, u)); continue
        f, _, h = u.partition('#')
        if f in ('', './') and h and h not in ids and p.name == 'index.html': bad.append((p.name, u))
        if f and '%' not in f and not (O / f).exists(): bad.append((p.name, u))
for p in O.glob('*.js'):                                               # and every file a script asks for must be there
    for u in re.findall(r"'((?:\./|img/|data/|vendor/|live/)[\w./-]+\.\w+)'", p.read_text(encoding='utf-8')):
        if not (O / u).exists(): bad.append((p.name, u))
if bad: print('Broken addresses:', *bad, sep='\n  '); sys.exit(1)
print('Built', O, f'{sum(f.stat().st_size for f in O.rglob("*") if f.is_file())/1e6:.1f} MB')
