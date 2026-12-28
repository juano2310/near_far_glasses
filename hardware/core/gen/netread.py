"""Read a KiCad netlist (s-expression) into {net: {(ref, pin)}} and {ref: {...}}"""
import re
def read(path):
    t = open(path).read(); comps = {}; nets = {}
    c = t[t.index("(components"):t.index("(libparts")]
    for blk in re.split(r'\n\s*\(comp ', c)[1:]:
        ref = re.search(r'\(ref "([^"]+)"', blk).group(1)
        comps[ref] = dict(value=re.search(r'\(value "([^"]*)"', blk).group(1), fp=(re.search(r'\(footprint "([^"]*)"', blk) or [0, ""])[1])
    n = t[t.index("(nets"):]
    for blk in re.split(r'\n\s*\(net ', n)[1:]:
        name = re.search(r'\(name "([^"]*)"', blk).group(1)
        nets[name] = set(re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', blk))
    return nets, comps
