#!/bin/bash
# all checks into build/checks.txt, a second opinion from KiCad 9, then the production files. Run all.sh first
cd "$(dirname "$0")"; C=../../core/gen; R=$(realpath ..); O=$R/build/checks.txt; PY=/usr/bin/python3.12; K9=${K9:-/opt/k9root}; export PYTHONPATH=$(realpath $C)
$PY $C/dump.py $R/front.kicad_pcb $R/build/geo_final.json
{ echo "NEAR FAR FRONT Rev B, checks of $(date +%F). Nothing has been built."; echo; echo "[KiCad 7 design rules]"; $PY $C/drc.py $R/front.kicad_pcb $R/build/drc.txt; echo; echo "[Schematic against board]"; $PY $C/check_netlist.py $R/front.kicad_sch $R/front.kicad_pcb
  echo; echo "[Solder mask webs, limit 0.12 mm]"; python3 $C/check_mask.py $R/build/geo_final.json 0.12; echo; echo "[J1 against CORE]"; python3 check_j1.py ../../core/build/geo_final.json $R/build/geo_final.json
  echo; echo "[Flex: cameras, hinge, stiffeners, mask]"; python3 check_flex.py $R/build/geo_final.json; echo; echo "[Folded in 3D against the frame]"; (cd ../../cad; python3 ../front_revb/gen/fold_check.py; echo "with the front for ordinary lenses:"; python3 ../front_revb/gen/fold_check.py base4 | tail -1); } > $O 2>&1
if [ -x $K9/usr/bin/kicad-cli ]; then
  mkdir -p $K9/work/frb; rm -rf $K9/work/frb/*; (cd $R; cp -r *.kicad_* *-lib-table nf.pretty $K9/work/frb/)
  { echo; echo "[Second opinion: KiCad $(chroot $K9 kicad-cli version), all severities]"; (cd /; chroot $K9 kicad-cli pcb drc --schematic-parity --severity-all -o /work/frb.drc /work/frb/front.kicad_pcb | grep Found; echo -n "electrical rules: "; chroot $K9 kicad-cli sch erc --severity-all -o /work/frb.erc /work/frb/front.kicad_sch 2>&1 | grep -o "Found.*"); } >> $O 2>&1
  cp $K9/work/frb.drc $R/build/drc_kicad9.txt; cp $K9/work/frb.erc $R/build/erc_kicad9.txt
fi
cat $O; python3 $C/fab.py front_revb; python3 $C/check_gerbers.py front_revb
