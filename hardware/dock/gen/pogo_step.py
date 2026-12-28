#!/usr/bin/env python3
"""STEP model of the Mill-Max 0906-2 spring contact, from the datasheet dimensions (free height)."""
import cadquery as cq, pathlib
b = cq.Workplane("XY").circle(1.499/2).extrude(2.286)
p = cq.Workplane("XY").workplane(offset=2.286).circle(1.067/2).extrude(5.004-2.286-0.3)
tip = cq.Workplane("XY").workplane(offset=4.704).circle(1.067/2).workplane(offset=0.3).circle(0.25).loft()
t = cq.Workplane("XY").circle(0.432/2).extrude(-1.753)
cq.exporters.export(b.union(p).union(tip).union(t), str(pathlib.Path(__file__).resolve().parent.parent/"3d"/"pogo_0906-2.step"))
