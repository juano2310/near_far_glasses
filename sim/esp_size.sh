#!/bin/sh
# Cross-compiles nf_core for the ESP32-S3 the way ESP-IDF does (-O2) and reports code size and stack use.
#   sh esp_size.sh [path to xtensa-esp-elf]
T=${1:-/opt/esp/xtensa-esp-elf}; X=$T/bin/xtensa-esp32s3-elf; C=$(dirname "$0")/../firmware/components/nf_core; O=$(dirname "$0")/build/esp; mkdir -p "$O"
[ -x "$X-g++" ] || { echo "no $X-g++"; exit 1; }
for f in eye calib gaze fusion focus motion proto; do
  "$X-g++" -std=c++17 -O2 -mlongcalls -ffunction-sections -fdata-sections -fno-exceptions -fno-rtti -fno-threadsafe-statics -fstack-usage -Wall -Wextra -I"$C/include" -c "$C/src/nf_$f.cpp" -o "$O/nf_$f.o" || exit 1
done
"$X-size" -t "$O"/nf_*.o
echo; echo "largest stack frames, bytes:"; cat "$O"/nf_*.su | awk -F'\t' '{print $2, $1}' | sort -rn | head -8 | sed 's/.*nf_/  &/'
