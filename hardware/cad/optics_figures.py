"""Figures for docs/optics.md: unwanted cylinder over the gaze field, and power against travel. One ink on paper."""
import math
import os
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap

import optics_check as o
from params import DEFAULT as p, SURFACE_B

warnings.filterwarnings("ignore")
IMG = os.path.join(o.DOC, "img")
os.makedirs(IMG, exist_ok=True)
BG, INK, MUT, LINE = "#f2f1ec", "#0a0a09", "#6a6862", "#c9c7bf"
plt.rcParams.update({"font.family": "monospace", "font.size": 7, "axes.edgecolor": LINE, "axes.labelcolor": MUT, "xtick.color": MUT, "ytick.color": MUT, "axes.linewidth": 0.6, "svg.fonttype": "path"})
LEV = [0, 0.12, 0.25, 0.5, 1.0, 2.0, 6.0]
RAMP = ["#ebe9e2", "#d9d6cc", "#bfbbaf", "#9c988c", "#726e64", "#45423b"]

fig, ax = plt.subplots(2, 3, figsize=(7.4, 4.9), facecolor=BG, sharex=True, sharey=True)
ex, ey = np.arange(-30, 30.1, 1.5), np.arange(-24, 24.1, 1.5)
for i, (nm, q) in enumerate((("SURFACE A", (0, 0, 0)), ("SURFACE B", SURFACE_B))):
    o.Q[:] = q
    for j, (t, tr) in enumerate(o.POSES):
        C = np.full((len(ey), len(ex)), np.nan)
        for a, y in enumerate(ey):
            for b, x in enumerate(ex):
                u = o.gaze_xy(x, y)
                if o.through(*u, tr):
                    C[a, b] = o.local_power(*u, tr)[1]
        k = ax[i][j]
        k.set_facecolor(BG)
        k.contourf(ex, ey, C, levels=LEV, cmap=ListedColormap(RAMP), norm=BoundaryNorm(LEV, 6))
        c = k.contour(ex, ey, C, levels=LEV[1:-1], colors=INK, linewidths=0.45)
        k.clabel(c, fmt="%g", fontsize=5.5, inline_spacing=2)
        k.set_title("%s  %s" % (nm, t.upper()), fontsize=6.5, color=INK, loc="left")
        k.set_aspect("equal")
        k.set_xticks([-20, 0, 20])
        k.set_yticks([-20, 0, 20])
        k.tick_params(length=2, width=0.5)
        for s in ("top", "right"):
            k.spines[s].set_visible(False)
        if i == 1:
            k.set_xlabel("gaze, degrees: nose  <  0  >  temple", fontsize=6)
        if j == 0:
            k.set_ylabel("gaze up / down", fontsize=6)
fig.suptitle("Unwanted cylinder in dioptres over the gaze field, left eye (ray trace)", x=0.02, ha="left", fontsize=8, color=INK)
fig.tight_layout(rect=(0, 0, 1, 0.96), h_pad=2.2)
for f in ("svg", "png"):
    fig.savefig(os.path.join(IMG, "alvarez_cylinder." + f), dpi=200, facecolor=BG)
print("ok")
