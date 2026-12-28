#!/usr/bin/python3.12
"""Fill zones, run DRC, compare the board with the schematic netlist."""
import pcbnew, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; F = str(ROOT/"dock.kicad_pcb")
b = pcbnew.LoadBoard(F); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); pcbnew.SaveBoard(F, b)
pcbnew.WriteDRCReport(b, str(ROOT/"fab/drc.txt"), pcbnew.EDA_UNITS_MILLIMETRES, True)
rep = (ROOT/"fab/drc.txt").read_text(); print(rep[:int(sys.argv[1]) if len(sys.argv) > 1 else 5000])
net = (ROOT/"fab/dock.net").read_text(); net = net[net.index("(nets"):]; sch = {}
for blk in re.split(r'\(net \(code', net)[1:]:
    n = re.search(r'\(name "([^"]+)"', blk).group(1)
    for r, p in re.findall(r'\(ref "([^"]+)"\) \(pin "([^"]+)"', blk): sch[(r, p)] = n
brd = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in b.GetFootprints() for p in f.Pads() if p.GetNumber()}
diff = [(k, sch.get(k), brd.get(k)) for k in sorted(set(sch) | set(brd)) if sch.get(k) != brd.get(k)]
un = b.GetConnectivity().GetUnconnectedCount(False)
msg = f"schematic pins {len(sch)}, board pads {len(brd)}, mismatches {len(diff)}, unrouted {un}, tracks {len([t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T])}, vias {len([t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T])}"
print(msg); print(*diff, sep="\n"); (ROOT/"fab/netlist_check.txt").write_text(msg+"\n"+"\n".join(map(str, diff)))
