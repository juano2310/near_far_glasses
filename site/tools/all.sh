#!/bin/bash
# Everything of the page's 3D glasses, from the CAD and the KiCad boards. About five minutes on two cores.
set -e; cd "$(dirname "$0")"; (cd ../../hardware/cad && python3 -m revb.build mesh); g++ -O3 -march=native -ffast-math -std=c++20 -pthread ao.cpp -o out/ao 2>/dev/null || { mkdir -p out; g++ -O3 -march=native -ffast-math -std=c++20 -pthread ao.cpp -o out/ao; }
python3 parts.py; blender -b -P polish.py; python3 shade.py; python3 glasses.py; python3 board.py; python3 copper.py
