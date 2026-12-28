#!/usr/bin/env python3
"""Where does the camera connector land, and can ONE fold in a flex that lies flat at z = 13.06 reach it?
Head frame, left side (mirror x for the right). psi = extra roll of the module about its optical axis; psi = 0 is the SPEC pose."""
import numpy as np
P = np.array([45.5, -13.8, 11.0]); T = np.array([31.5, 0, -3.6])
d = (T-P)/np.linalg.norm(T-P); n = -d                     # n: from the eye out through the back of the module
u = np.array([-n[1], n[0], 0]); u /= np.linalg.norm(u)      # intersection of the module plane and the frame plane
tilt = np.degrees(np.arccos(n[2])); f0 = np.array([u[1], -u[0], 0])   # in the frame plane, across the fold, temporal-down
w = f0*np.cos(np.radians(tilt)) - np.array([0, 0, 1])*np.sin(np.radians(tilt))   # f0 after folding rearwards
PUPIL_TO_FLEX = 3.16   # along the optical axis, pupil to the middle of the flex, at a mated height of 0.80 mm (Molex 505550 with 505551)
ZF = 13.06
def pose(psi):
    a = np.radians(psi); t = np.cos(a)*u+np.sin(a)*w; l = -np.sin(a)*u+np.cos(a)*w
    C = P+PUPIL_TO_FLEX*n+10.0*t
    s = (ZF-C[2])/np.sin(np.radians(tilt)); F = C-s*w
    need = 3.85*np.cos(a)+1.75*np.sin(a)+1.1
    tf = np.cos(a)*u+np.sin(a)*f0; lf = -np.sin(a)*u+np.cos(a)*f0; Cf = F+s*f0
    corner = min((C+sl*3.75*l+st*2.25*t-1.1*n)[2] for sl in (-1, 1) for st in (-1, 1))
    return dict(psi=psi, C=C, s=s, need=need, F=F, C_flat=Cf, tail_flat_deg=np.degrees(np.arctan2(tf[1], tf[0])), zmin=corner, t=t, l=l, tf=tf, lf=lf)
if __name__ == "__main__":
    print("tilt", round(tilt, 2), "u", u.round(4), "f0", f0.round(4), "w", w.round(4))
    for p in (0, 20, 30, 32, 35, 45):
        r = pose(p); print(p, "C3D", r["C"].round(2), "fold->C", round(r["s"], 2), "needs", round(r["need"], 2), "fold pt", r["F"].round(2), "C flat", r["C_flat"].round(2), "tail deg", round(r["tail_flat_deg"], 1), "zmin", round(r["zmin"], 2))
