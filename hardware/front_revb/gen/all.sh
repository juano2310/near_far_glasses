#!/bin/bash
# schematic -> netlist -> footprints -> board -> design rules -> checks that only a flex needs
set -eo pipefail; cd "$(dirname "$0")"; C=../../core/gen; export PYTHONPATH=$(realpath $C); mkdir -p /tmp/w ../build
python3 gen_sch.py; kicad-cli sch export netlist -o ../build/front.net ../front.kicad_sch >/dev/null; python3 gen_fp.py
/usr/bin/python3.12 gen_board.py; /usr/bin/python3.12 ../../front/gen/slivers.py ../front.kicad_pcb; /usr/bin/python3.12 $C/dump.py ../front.kicad_pcb ../build/geo.json
/usr/bin/python3.12 $C/drc.py ../front.kicad_pcb ../build/drc.txt; python3 viol.py ../build/drc.txt | cut -c1-170
