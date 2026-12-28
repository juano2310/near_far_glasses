#!/usr/bin/python3.12
"""Schematic against board, pin by pin: exports the netlist from the .kicad_sch again and compares every pad on the .kicad_pcb.
usage: check_netlist.py name.kicad_sch name.kicad_pcb"""
import sys, subprocess, tempfile, pathlib, pcbnew
sys.path.insert(0, str(pathlib.Path(__file__).parent)); from netread import read
def run(sch, pcb, out=print):
    t = tempfile.mktemp(suffix=".net"); subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", t, sch], check=True, stdout=subprocess.DEVNULL)
    nets, comps = read(t); S = {(r, p): n for n, v in nets.items() for r, p in v}; b = pcbnew.LoadBoard(pcb); err = []; seen = set(); extra = []
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref not in comps:
            if any(q.GetNetname() for q in f.Pads()): err.append(f"{ref}: on the board with a net, not in the schematic")
            else: extra.append(ref)
            continue
        for q in f.Pads():
            n = q.GetNumber()
            if not n: continue
            k = (ref, n); seen.add(k); a = S.get(k); c = q.GetNetname()
            if a is None and n == "MP": continue
            if a != c: err.append(f"{ref}.{n}: schematic '{a}', board '{c}'")
    miss = [k for k in S if k not in seen]; err += [f"{r}.{p}: in the schematic, no pad on the board" for r, p in miss]
    err += [f"{r}: missing on the board" for r in comps if r not in {f.GetReference() for f in b.GetFootprints()}]
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); un = b.GetConnectivity().GetUnconnectedCount(False)
    out(f"{pathlib.Path(sch).name} against {pathlib.Path(pcb).name}: {len(comps)} parts, {len(nets)} nets, {len(seen)} pins compared, {len(err)} differences, {un} open connections" + (f"; board-only: {', '.join(sorted(extra))}" if extra else ""))
    for e in err[:40]: out("  "+e)
    return len(err)+un
if __name__ == "__main__": sys.exit(run(*sys.argv[1:3]) > 0)
