#!/usr/bin/python3.12
"""KiCad 7 DRC with the project's rules: drc.py board.kicad_pcb report.txt"""
import sys, pcbnew, re, collections
b = pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
ok = pcbnew.WriteDRCReport(b, sys.argv[2], pcbnew.EDA_UNITS_MILLIMETRES, True); t = open(sys.argv[2]).read()
c = collections.Counter(re.findall(r"^\[(\w+)\]", t, re.M)); print(dict(c)); print(re.findall(r"\*\* Found.*", t))
