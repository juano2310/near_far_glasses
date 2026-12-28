#!/usr/bin/env python3
"""Writes nf.pretty for FRONT Rev B"""
import pathlib
from parts import P
from nffp import make
make(pathlib.Path(__file__).resolve().parents[1]/"nf.pretty", sorted({p["fp"] for p in P.values()}|{"FID_0.5"}))
