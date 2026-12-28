#!/bin/bash
# schematic -> netlist -> footprints -> placed board -> geometry dump
set -e; cd "$(dirname "$0")"
python3 gen_sch.py; kicad-cli sch export netlist -o ../build/core.net ../core.kicad_sch >/dev/null; python3 gen_fp.py; /usr/bin/python3.12 gen_board.py; /usr/bin/python3.12 dump.py ../build/placed.kicad_pcb ../build/geo.json; python3 overlap.py ../build/geo.json
