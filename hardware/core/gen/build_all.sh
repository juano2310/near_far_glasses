#!/bin/bash
# CORE from nothing to fabrication files. The routing itself is stored in routes.json; "route" as argument runs the router again from routes.state
# (compile it first: g++ -O3 -march=native -std=c++17 -o /tmp/w/nfroute nfroute.cpp).
set -eo pipefail; cd "$(dirname "$0")"; PY=/usr/bin/python3.12
python3 models.py >/dev/null 2>&1; ./all.sh
if [ "$1" = route ]; then WARM=routes.state NFROUTE=${NFROUTE:-/tmp/w/nfroute} python3 route.py 7 1; cp ../build/routes.json routes.json; cp ../build/nf_out.txt.state routes.state; fi
$PY finish.py; $PY refill.py ../core.kicad_pcb
