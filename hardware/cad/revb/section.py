"""Section through the left lens stack, horizontal and vertical. python -m revb.section -> revb/out/section.png"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .build import OUT, parts
from .check import tess
from .pb import B

COL = {"front": "#1d1d1f", "rear_plate": "#4a4f57", "lens_L": "#7fb7d9", "cell_L": "#7fc79a", "nose_piece_L": "#8a6d3b", "camera_pod_L": "#b08d4f", "camera_L": "#c0392b", "port_window": "#333", "depth_sensor": "#c0392b"}


def cut(m, origin, normal, ax1, ax2):
    s = m.section(plane_origin=origin, plane_normal=normal)
    if s is None:
        return []
    out = []
    for e in s.discrete:
        out.append(np.array([[q[ax1], q[ax2]] for q in e]))
    return out


def main():
    p = B()
    d = parts(p)
    ms = {k: tess(d[k][0], 0.005, 0.08) for k in COL if k in d}
    fig, axs = plt.subplots(2, 1, figsize=(11, 6.2), gridspec_kw=dict(height_ratios=[1, 1.05]))
    for ax, (origin, normal, a1, a2, title, xl) in zip(axs, (((0, p.cy, 0), (0, 1, 0), 0, 2, "Horizontal cut through the middle of the left lens, seen from above (mm). Eye below, world above", (-2, 72)),
                                                          ((p.E, 0, 0), (1, 0, 0), 1, 2, "Vertical cut through the pupil line, seen from the wearer's left (mm). Eye below, world above", (-27, 24)))):
        for k, m in ms.items():
            for ring in cut(m, origin, normal, a1, a2):
                ax.fill(ring[:, 0], ring[:, 1], color=COL[k], alpha=0.85, lw=0)
        ax.axhline(p.z_rear, color="#999", lw=0.5, ls="--")
        ax.axhline(p.z_front, color="#999", lw=0.5, ls="--")
        ax.text(xl[1] - 0.3, p.z_front + 0.15, "front face, %.1f mm" % p.depth, ha="right", fontsize=7, color="#666")
        ax.text(xl[1] - 0.3, p.z_rear - 0.5, "eye side", ha="right", fontsize=7, color="#666")
        ax.set_xlim(*xl)
        ax.set_ylim(p.z_rear - 6.5, p.z_front + 1.2)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=9, loc="left")
        ax.tick_params(labelsize=7)
    h = [plt.Rectangle((0, 0), 1, 1, color=COL[k]) for k in ("front", "rear_plate", "lens_L", "cell_L", "camera_L", "nose_piece_L", "camera_pod_L")]
    axs[0].legend(h, ["front", "rear plate with ring", "prescription lens", "liquid crystal cell", "camera", "nose piece", "camera cover"], fontsize=7, ncol=4, loc="lower center", bbox_to_anchor=(0.42, 0), frameon=False)
    plt.tight_layout()
    fig.savefig(os.path.join(OUT, "section.png"), dpi=150)


if __name__ == "__main__":
    main()
