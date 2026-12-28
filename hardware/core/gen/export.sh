#!/bin/bash
# 3D files, fabrication packages and, with "pictures" as argument, the ray traced previews (8 minutes). Run check_all.sh first.
set -eo pipefail; cd "$(dirname "$0")"; HW=$(cd ../.. && pwd); K9=${K9:-/opt/k9root}
kicad-cli pcb export step --subst-models -f --user-origin 100x100mm -o $HW/core/NearFar_CORE.step $HW/core/core.kicad_pcb | grep -i "error\|warn\|not found" || true
kicad-cli pcb export step --subst-models -f --user-origin 100x100mm -o $HW/front/NearFar_FRONT_flat.step $HW/front/front.kicad_pcb | grep -i "error\|warn\|not found" || true
python3 $HW/front/gen/fold_step.py 2>/dev/null
P=$HW/front/preview; S=$HW/front/NearFar_FRONT_folded.step; mkdir -p $P
python3 view_step.py $S $P/front_folded.png "-0.45,0.35,1" "0,1,0" 1.9 3200,1500 0.06 2>/dev/null; python3 view_step.py $S $P/front_folded_rear.png "0.5,0.4,-1" "0,1,0" 1.9 3200,1500 0.06 2>/dev/null
if [ "$1" = pictures ] && [ -x $K9/usr/bin/kicad-cli ]; then      # pictures with the ray tracer of KiCad 9, on the copies made by check_all.sh
  for n in ${BOARDS:-core front}; do
    mkdir -p $HW/$n/preview; cp $HW/$n/$n.kicad_pcb $K9/work/$n/; cp -r $HW/3d $K9/work/
    for s in top bottom; do (cd /; chroot $K9 kicad-cli pcb render -o /work/$n-$s.png -w $([ $n = core ] && echo 4200 || echo 6000) --height $([ $n = core ] && echo 1700 || echo 2000) --side $s --quality high --zoom $([ $n = core ] && echo 1.0 || echo 1.6) /work/$n/$n.kicad_pcb >/dev/null 2>&1); done
    python3 - $K9/work $HW/$n/preview $n <<'P'
import sys; from PIL import Image
w, o, n = sys.argv[1:]
for s in ("top", "bottom"):
    im = Image.open(f"{w}/{n}-{s}.png").convert("RGBA"); b = im.getbbox(); m = 40; b = (max(0, b[0]-m), max(0, b[1]-m), min(im.width, b[2]+m), min(im.height, b[3]+m)); bg = Image.new("RGBA", im.size, (240, 239, 235, 255)); bg.alpha_composite(im); bg.crop(b).convert("RGB").save(f"{o}/{n}_{s}.png")
P
  done
fi
for n in core front; do python3 fab.py $n; done
