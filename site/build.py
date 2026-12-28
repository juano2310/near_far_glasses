#!/usr/bin/env python3
"""Refreshes the data the page shows from the project's own results. Run after a new simulation or CAD build."""
import csv, json, shutil, pathlib
R = pathlib.Path(__file__).resolve().parent.parent; S = R / 'site'
a = list(csv.DictReader(open(R / 'sim/results/trace_ours.csv'))); b = list(csv.DictReader(open(R / 'sim/results/trace_list.csv')))
t0, t1, step = 110.0, 134.0, 5
i0, i1 = int(t0 * 100), int(t1 * 100)
f = lambda r, k: round(float(r[k]), 3)
rows = [[round(float(a[i]['t']) - t0, 2), f(a[i], 'true_D'), f(a[i], 'lens_D'), f(b[i], 'lens_D'), a[i]['target']] for i in range(i0, min(i1, len(a)), step)]
json.dump(rows, open(S / 'data/trace.json', 'w'), separators=(',', ':'))
shutil.copy(R / 'hardware/cad/web/parts.json', S / 'data/parts.json')
print(len(rows), 'trace rows')
