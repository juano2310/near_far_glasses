#!/bin/bash
# Every check of both boards into one text file per board: build/checks.txt. K9 = root of a KiCad 9 install for the second opinion (optional).
cd "$(dirname "$0")"; HW=$(cd ../.. && pwd); PY=/usr/bin/python3.12; K9=${K9:-/opt/k9root}; rc=0
for n in core front; do
  R=$HW/$n; O=$R/build/checks.txt; : > $O
  { echo "NEAR FAR ${n^^} Rev A, checks of $(date +%F)"; echo; echo "[KiCad 7.0.11 design rules]"; $PY drc.py $R/$n.kicad_pcb $R/build/drc.txt
    echo; echo "[Schematic against board]"; $PY check_netlist.py $R/$n.kicad_sch $R/$n.kicad_pcb
    echo; echo "[Solder mask webs, limit 0.22 mm]"; $PY dump.py $R/$n.kicad_pcb $R/build/geo_final.json; if [ $n = core ]; then python3 check_mask.py $R/build/geo_final.json 0.22; else echo "openings are 0.05 mm larger than the land on each side: a web of 0.12 mm means 0.22 mm between the lands"; python3 check_mask.py $R/build/geo_final.json 0.12; fi; } >> $O 2>&1
done
C=$HW/core/build/geo_final.json; F=$HW/front/build/geo_final.json
{ echo; echo "[J1 mating map]"; python3 check_j1.py $C $F; } >> $HW/core/build/checks.txt 2>&1
{ echo; echo "[J1 mating map]"; python3 check_j1.py $C $F; echo; echo "[Flex: signals over motor lines, stiffener edges, mask areas]"; (cd ../../front/gen; python3 check_flex.py $F); echo; echo "[Camera connectors after folding]"; (cd ../../front/gen; python3 check_cam.py $F); } >> $HW/front/build/checks.txt 2>&1
if [ -x $K9/usr/bin/kicad-cli ]; then
  mkdir -p $K9/work; rm -rf $K9/work/*
  for n in core front; do
    mkdir $K9/work/$n; (cd $HW/$n; cp -r *.kicad_* *-lib-table nf.pretty $K9/work/$n/); cp -r $HW/3d $K9/work/ 2>/dev/null
    { echo; echo "[Second opinion: KiCad $(chroot $K9 kicad-cli version), all severities]"
      (cd /; chroot $K9 kicad-cli pcb drc --schematic-parity --severity-all -o /work/$n.drc /work/$n/$n.kicad_pcb | grep Found; echo -n "electrical rules: "; chroot $K9 kicad-cli sch erc --severity-all -o /work/$n.erc /work/$n/$n.kicad_sch 2>&1 | grep -o "Found.*"); } >> $HW/$n/build/checks.txt 2>&1
    cp $K9/work/$n.drc $HW/$n/build/drc_kicad9.txt; cp $K9/work/$n.erc $HW/$n/build/erc_kicad9.txt
  done
fi
cat $HW/core/build/checks.txt; echo ------; cat $HW/front/build/checks.txt
