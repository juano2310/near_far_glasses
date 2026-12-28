#!/bin/bash
# Rebuild everything: footprints, schematic, board, checks, fabrication files. KiCad 7.0.11.
set -e
cd "$(dirname "$0")"; R=$(cd .. && pwd); export KICAD7_FOOTPRINT_DIR=/usr/share/kicad/footprints KICAD7_3DMODEL_DIR=/usr/share/kicad/3dmodels
python3 silk_glyphs.py >/dev/null; python3 pogo_step.py; python3 gen_fp.py; python3 gen_sch.py
kicad-cli sch export netlist -o "$R/fab/dock.net" "$R/dock.kicad_sch" >/dev/null; kicad-cli sch export pdf -o "$R/dock_schematic.pdf" "$R/dock.kicad_sch" >/dev/null
cp dock.kicad_pro.template "$R/dock.kicad_pro"
/usr/bin/python3.12 gen_board.py; /usr/bin/python3.12 finish_board.py 600
rm -rf "$R/fab/gerbers"; mkdir -p "$R/fab/gerbers"
kicad-cli pcb export gerbers -o "$R/fab/gerbers/" -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts --subtract-soldermask "$R/dock.kicad_pcb" >/dev/null
kicad-cli pcb export drill -o "$R/fab/gerbers/" --format excellon --excellon-units mm --excellon-separate-th --generate-map --map-format gerberx2 "$R/dock.kicad_pcb" >/dev/null
kicad-cli pcb export pos -o "$R/fab/dock_centroid_raw.csv" --format csv --units mm --side both "$R/dock.kicad_pcb" >/dev/null
kicad-cli pcb export step --subst-models -f --user-origin 100x100mm -o "$R/dock.step" "$R/dock.kicad_pcb" 2>&1 | grep -i -E "warn|error|done" || true
python3 make_bom.py
(cd "$R/fab" && rm -f near_far_dock_gerbers.zip && zip -qr near_far_dock_gerbers.zip gerbers)
python3 render.py >/dev/null; (xvfb-run -a python3 render3d.py 2>/dev/null || python3 render3d.py) >/dev/null
echo done
