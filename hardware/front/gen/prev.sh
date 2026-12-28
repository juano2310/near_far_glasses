#!/bin/bash
cd "$(dirname "$0")"; C=../../core/gen; /usr/bin/python3.12 gen_board.py && /usr/bin/python3.12 slivers.py ../front.kicad_pcb && /usr/bin/python3.12 $C/dump.py ../front.kicad_pcb ../build/geo.json && for m in F B; do python3 $C/view.py ../build/geo.json /tmp/w/f$m.png $m ${1:-18}; done
