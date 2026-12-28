#!/bin/bash
# All pictures. ./render_all.sh [width] [samples]   (about 5 to 10 minutes each on two cores)
cd "$(dirname "$0")"
W=${1:-1500}; S=${2:-72}
for v in ${VIEWS:-hero front side eye inner top exploded section worn dock phantom rig}; do
  blender -b -P render.py -- $v $W $S > /tmp/render_$v.log 2>&1 || { tail -5 /tmp/render_$v.log; continue; }
  python3 denoise.py renders/$v.png /tmp/nf_guide/Normal_0001.exr /tmp/nf_guide/Position_0001.exr || continue
  echo "$v $(date +%H:%M:%S)"
done
