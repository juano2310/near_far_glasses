#!/usr/bin/python3.12
"""Load, fill the zones, save, twice: KiCad 7 settles thermal spokes only on a board that came from a file"""
import sys, pcbnew
for i in range(2):
    b = pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[1])
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); print("open connections as saved:", b.GetConnectivity().GetUnconnectedCount(False))
