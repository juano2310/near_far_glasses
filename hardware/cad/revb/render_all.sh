#!/bin/bash
# All pictures of Rev B. ./revb/render_all.sh [width] [samples]   (run in hardware/cad; about 2 to 4 minutes each on two cores)
cd "$(dirname "$0")/.."
W=${1:-1400}; S=${2:-128}
mkdir -p revb/renders
for job in ${JOBS:-hero:black worn:black rear:bone exploded:bone hero:bone front:bone side:black}; do
  v=${job%%:*}; c=${job##*:}
  out=revb/renders/${v}_${c}.png
  GUIDE=/tmp/nf_guide_b blender -b -P revb/render.py -- $v $W $S $c $PWD/$out > /tmp/render_b_$v.log 2>&1 || { tail -5 /tmp/render_b_$v.log; continue; }
  python3 denoise.py $out /tmp/nf_guide_b/Normal_0001.exr /tmp/nf_guide_b/Position_0001.exr || echo "denoise failed: $v"
  echo "$job $(date +%H:%M:%S)"
done
