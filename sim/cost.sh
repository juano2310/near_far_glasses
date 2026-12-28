#!/bin/sh
# Cost per frame, in executed instructions (exact, scalar x86-64 at -O2), and an ESTIMATE of the time on an ESP32-S3.
# The estimate assumes 1.6 Xtensa instructions for each of these (no memory operands, software divide, root and sine) at
# 1.3 cycles each with the data in internal RAM. (The calibration solver uses double, which the S3 emulates: add half.) The firmware's `bench` command measures the real thing on the board.
cd "$(dirname "$0")" || exit 1; mkdir -p build; C=../firmware/components/nf_core
g++ -std=c++17 -O2 -fno-tree-vectorize -fno-tree-slp-vectorize -I$C/include -I. cost.cpp $C/src/*.cpp -o build/cost || exit 1
./build/cost write build/cost_frames.bin
printf "%-26s %14s %22s\n" "stage" "instructions" "ESTIMATE, ms at 240 MHz"
for s in "hold stage_track tracker,_same_place" "open stage_track tracker,_eye_has_moved" "shut stage_track tracker,_lid_closed" "gaze stage_gaze gaze_and_slip" "fuse stage_fuse fusion_and_focus" "tick stage_tick Axis::tick()" "calib stage_calib five-look_calibration,_once"; do
  set -- $s
  r=$(valgrind --tool=callgrind --toggle-collect=$2 --callgrind-out-file=/dev/null ./build/cost $1 build/cost_frames.bin 2>&1)
  n=$(echo "$r" | grep -E '^[0-9]+$' | head -1); t=$(echo "$r" | awk '/Collected/ {print $4}')
  awk -v a="$3" -v t="$t" -v n="$n" 'BEGIN { gsub("_", " ", a); i = t / n; printf "%-26s %14d %22.3f\n", a, i, i * 1.6 * 1.3 / 240e3 }'
done
./build/cost ram build/cost_frames.bin; rm -f build/cost_frames.bin
