"""Layer stack for the .kicad_pcb file (KiCad 7 has no Python call for it): put(path, layers, finish)"""
import re
def cu(n, t): return f'(layer "{n}" (type "copper") (thickness {t}))'
def di(i, kind, t, mat="FR4", er=4.2, tan=0.02): return f'(layer "dielectric {i}" (type "{kind}") (thickness {t}) (material "{mat}") (epsilon_r {er}) (loss_tangent {tan}))'
def around(body, colour="Black", mask=0.01, silk="White", material=None, er=3.8):
    m = f' (material "{material}") (epsilon_r {er}) (loss_tangent 0.02)' if material else ""
    return [f'(layer "F.SilkS" (type "Top Silk Screen") (color "{silk}"))', '(layer "F.Paste" (type "Top Solder Paste"))', f'(layer "F.Mask" (type "Top Solder Mask") (color "{colour}") (thickness {mask}){m})']+body+\
           [f'(layer "B.Mask" (type "Bottom Solder Mask") (color "{colour}") (thickness {mask}){m})', '(layer "B.Paste" (type "Bottom Solder Paste"))', f'(layer "B.SilkS" (type "Bottom Silk Screen") (color "{silk}"))']
CORE = around([cu("F.Cu", 0.028), di(1, "prepreg", 0.1), cu("In1.Cu", 0.0175), di(2, "core", 0.13), cu("In2.Cu", 0.0175), di(3, "prepreg", 0.17), cu("In3.Cu", 0.0175), di(4, "core", 0.13), cu("In4.Cu", 0.0175), di(5, "prepreg", 0.1), cu("B.Cu", 0.028)], mask=0.015)
FRONT = around([cu("F.Cu", 0.018), di(1, "core", 0.025, "Polyimide", 3.4, 0.004), cu("B.Cu", 0.018)], mask=0.0275, material="Polyimide coverlay, photo-imageable mask at the parts", er=3.4)
def total(L): return round(sum(float(v) for l in L for v in re.findall(r"\(thickness ([\d.]+)\)", l)), 4)
def put(path, layers, finish="ENIG", constraints=True):
    t = open(path).read(); t = re.sub(r"\n    \(stackup\n.*?\n    \)\n", "\n", t, flags=re.S)
    s = "\n    (stackup\n"+"\n".join("      "+l for l in layers)+f'\n      (copper_finish "{finish}")\n      (dielectric_constraints {"yes" if constraints else "no"})\n    )'
    assert "(setup" in t; t = t.replace("(setup", "(setup"+s, 1); t = re.sub(r"\(general\n    \(thickness [\d.]+\)", f"(general\n    (thickness {total(layers)})", t); open(path, "w").write(t); return total(layers)
if __name__ == "__main__": print("CORE", total(CORE), "FRONT", total(FRONT))
