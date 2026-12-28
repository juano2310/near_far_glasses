#!/usr/bin/env python3
"""Writes nf.pretty for CORE"""
import pathlib
from nffp import make
from parts import P
make(pathlib.Path(__file__).resolve().parents[1]/"nf.pretty", sorted({p["fp"] for p in P.values()}|{"FID_0.5"}))
