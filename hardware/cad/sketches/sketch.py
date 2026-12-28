"""Front silhouettes at true scale with a face outline (mm). Fixed facts drawn under each: carriage sweep, slider, camera, depth sensor."""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from params import DEFAULT as p

BG, INK, MUT, GLOSS, MATT = "#f2f1ec", "#0a0a09", "#8c8a83", "#1b1b1a", "#3a3a38"


def rc(x0, x1, y0, y1, tl, tr, br, bl):
    """Rectangle with 45 degree cuts, seen for the left eye (x to the wearer's left)."""
    return [(x0 + tl, y1), (x1 - tr, y1), (x1, y1 - tr), (x1, y0 + br), (x1 - br, y0), (x0 + bl, y0), (x0, y0 + bl), (x0, y1 - tl)]


def draw(ax, q, **k):
    for s in (1, -1):
        a = np.array(q + [q[0]], float)
        a[:, 0] *= s
        ax.fill(a[:, 0], a[:, 1], **k)


def face(ax):
    t = np.linspace(0, 2 * np.pi, 200)
    y = np.linspace(75, -105, 200)
    w = np.where(y > 5, 72 * np.sqrt(np.clip(1 - ((y - 5) / 92) ** 2, 0, 1)), 72 * (1 - np.clip((5 - y) / 125, 0, 1) ** 2.6) ** 0.62)
    for s in (1, -1):
        ax.plot(s * w, y, color=MUT, lw=0.8)
        ax.plot(s * np.array([4.5, 4, 5.5, 9, 13, 17, 15, 9]), [12, 0, -10, -22, -32, -40, -46, -47], color=MUT, lw=0.7)
        ax.plot(s * 31.5 + 15 * np.cos(t), 6.0 * np.sin(t) * np.where(np.sin(t) > 0, 1, 0.8), color=MUT, lw=0.6)
        ax.plot(s * 31.5 + 5.8 * np.cos(t), 5.8 * np.sin(t), color=MUT, lw=0.6)
        ax.plot(s * np.array([14, 28, 44, 52]), [21, 27, 26, 20], color=MUT, lw=0.8)
        ax.plot(s * np.array([73, 79, 80, 77, 73]), [8, 10, -5, -28, -38], color=MUT, lw=0.8)
    ax.plot([-22, -10, 0, 10, 22], [-66, -64.5, -65.5, -64.5, -66], color=MUT, lw=0.8)


def facts(ax):
    a = p.se(p.bond + p.ring, 200, 31.5)
    b = p.se(p.bond + p.ring, 200, 31.5 - 3.3)
    o = np.array([(17.8 * np.sign(np.cos(t)) * abs(np.cos(t)) ** (2 / 2.4), 13.4 * np.sign(np.sin(t)) * abs(np.sin(t)) ** (2 / 2.4)) for t in np.linspace(0, 2 * np.pi, 200)])
    for s in (1, -1):
        ax.fill(s * (31.5 + o[:, 0]), o[:, 1], color="#c9d2d4", lw=0)


def one(ax, name, outer, brow, lens, tof, note):
    face(ax)
    draw(ax, outer, color=MATT, lw=0)
    if brow:
        draw(ax, brow, color="#2b2b29", lw=0)
    draw(ax, lens, color=GLOSS, lw=0)
    draw(ax, lens, fill=False, edgecolor="#6a6964", lw=0.7)
    facts(ax)
    ax.fill(*zip(*tof), color="#0c0c0b")
    ax.plot(*zip(*(tof + [tof[0]])), color="#6a6964", lw=0.7)
    ax.set_xlim(-92, 92)
    ax.set_ylim(-60, 48)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(-90, 44, name, fontsize=9, family="monospace", color=INK, va="top")
    ax.text(-90, -58, note, fontsize=7, family="monospace", color=INK, va="bottom")


fig, axs = plt.subplots(3, 1, figsize=(8.6, 15.2), facecolor=BG)
tof = lambda w, h, c, y=11.8: [(w / 2, y + h / 2 - c), (w / 2 - c, y + h / 2), (-w / 2 + c, y + h / 2), (-w / 2, y + h / 2 - c), (-w / 2, y - h / 2 + c), (-w / 2 + c, y - h / 2), (w / 2 - c, y - h / 2), (w / 2, y - h / 2 + c)]
c = 6.0
o1 = [(0, 25), (71.3, 25), (72.3, 24), (72.3, 11.2), (71.3, 10.2), (66.2, 10.2), (60.5, 4.5), (60.5, -12), (53, -19.5), (53, -20.5), (17.4, -20.5), (1.0, -4), (0, -4)]
one(axs[0], "S1  CHIP: equal 6 mm cuts, brow, rim all round", o1, [(0, 25), (71.3, 25), (72.3, 24), (72.3, 17), (0, 17)], rc(9, 57, -17, 16, c, c, c, c), tof(11.2, 8.4, 1.5), "lens 48 x 33, cut 6 all round. Lower nasal corner leaves 0.8 mm of rim: does not build.")
o2 = [(0, 25), (71.3, 25), (72.3, 24), (72.3, 11.2), (71.3, 10.2), (64.4, 10.2), (60.5, 6.3), (60.5, -11.8), (52, -20.3), (16.9, -20.3), (0.9, -4.3), (0, -4.3)]
one(axs[1], "S2  BROWLINE: square under the brow, cut below", o2, [(0, 25), (71.3, 25), (72.3, 24), (72.3, 17), (0, 17)], rc(9.5, 57, -16.8, 16.4, 2.2, 2.2, 6.6, 8.8), tof(11.2, 8.4, 1.5), "lens 47.5 x 33.2, cuts 2.2 / 6.6 / 8.8 (1 : 3 : 4). Rim 3.0 to 3.5 mm. Even nose cut.")
o3 = [(0, 25), (71.3, 25), (72.3, 24), (72.3, 11.2), (71.3, 10.2), (64.4, 10.2), (60.5, 6.3), (60.5, -11.8), (52, -20.3), (16.9, -20.3), (0.9, -4.3), (0, -4.3)]
one(axs[2], "S3  VISOR: one window over both eyes", o3, [(0, 25), (71.3, 25), (72.3, 24), (72.3, 17.4), (0, 17.4)], [(0, 17), (57, 17), (57, -10.2), (50.4, -16.8), (18.3, -16.8), (4.6, -3.1), (4.6, -0.6), (0, -0.6)], tof(11.2, 8.4, 1.5), "one 114 mm window, 6 g. Depth sensor behind it: crosstalk. Reads as a ski visor.")
plt.tight_layout()
plt.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "silhouettes.png"), dpi=110, facecolor=BG)
