#!/usr/bin/env bash
# live.cpp + the firmware's nf_core -> live.wasm. Needs zig (pip install ziglang).
set -e; cd "$(dirname "$0")"; F=../../firmware/components
python3 -m ziglang c++ -target wasm32-wasi -mexec-model=reactor -O3 -msimd128 -ffast-math -std=c++17 -fno-exceptions -fno-rtti -DNF_FRAME_REVB \
  -I../../sim -I$F/nf_core/include -I$F/nf_cam/include live.cpp $F/nf_core/src/nf_eye.cpp $F/nf_core/src/nf_calib.cpp $F/nf_core/src/nf_gaze.cpp -s -o live.wasm "$@"
ls -l live.wasm
