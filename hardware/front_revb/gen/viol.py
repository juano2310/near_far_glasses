#!/usr/bin/env python3
"""Short form of a KiCad DRC report: one line per kind of violation and pair of nets, with the place in the frame of the head"""
import re, sys, collections
t = open(sys.argv[1]).read(); D = collections.OrderedDict()
for blk in re.split(r"\n(?=\[)", t)[1:]:
    h = blk.split("\n")[0]; k = re.match(r"\[(\w+)\]", h)[1]; a = re.search(r"actual ([\d.]+)", h); a = float(a[1]) if a else -1
    it = re.findall(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): ([^\n]*)", blk); nets = tuple(sorted({(re.search(r"\[([^\]]*)\]", i[2]) or [0, i[2][:40]])[1].split("/")[-1] for i in it})); pos = [(float(i[0])-100, 100-float(i[1])) for i in it]
    D.setdefault((k,)+nets, []).append((a, pos[0] if pos else (0, 0)))
for k, v in sorted(D.items(), key=lambda q: (q[0][0], -len(q[1]))):
    xs = [p[1][0] for p in v]; ys = [p[1][1] for p in v]; w = min(v)
    print(f"{k[0]:22s}{len(v):4d}  worst {w[0]:6.3f} at ({w[1][0]:.2f},{w[1][1]:.2f})  x {min(xs):.1f}..{max(xs):.1f} y {min(ys):.1f}..{max(ys):.1f}  {' | '.join(k[1:])}")
