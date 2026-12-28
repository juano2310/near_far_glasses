#!/bin/bash
# schematic -> netlist -> footprints -> board -> DRC
set -eo pipefail; cd "$(dirname "$0")"; C=../../core/gen
python3 gen_sch.py; kicad-cli sch export netlist -o ../build/front.net ../front.kicad_sch >/dev/null; python3 gen_fp.py; ./prev.sh $1; /usr/bin/python3.12 $C/drc.py ../front.kicad_pcb ../build/drc.txt
