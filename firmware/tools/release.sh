#!/bin/bash
# Builds everything in firmware/release: images, checksums, size report and the emulator evidence.
#   . <idf>/export.sh  (or an equivalent environment), then  tools/release.sh
#   NF_INCREMENTAL=1 keeps the build directories, NF_OUT moves them (default /tmp/nf_build)
# Needs QEMU esp_develop_9.2.2_20260417 or newer, a host g++ with zlib, and Pillow for the picture.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
out="${NF_OUT:-/tmp/nf_build}"
rel="$here/release"
ver=$(sed -n 's/^set(PROJECT_VER "\(.*\)")/\1/p' "$here/CMakeLists.txt")
name="near_far_v$ver"
jobs="${NF_JOBS:-2}"
mkdir -p "$out" "$rel"

echo "== host checks: the maths, the rules, ST's driver against a mute sensor, the hall switch against the CAD"
bad=0
g++ -O2 -std=c++17 -Wall -Wextra -I"$here/../sim" -I"$here/components/nf_core/include" -I"$here/components/nf_core/src" -I"$here/components/nf_cam/include" \
  "$here/components/nf_core/test/test_core.cpp" "$here"/components/nf_core/src/*.cpp -lz -o "$out/test_core"
(cd "$out" && ./test_core) > "$out/h1.log" || bad=1
g++ -O1 -std=c++17 -w -I"$here/components/nf_tof/test/stub" -I"$here/components/nf_tof/uld" -I"$here/components/nf_tof/src" \
  "$here/components/nf_tof/test/test_uld.cpp" "$here/components/nf_tof/uld/vl53l5cx_api.cpp" -o "$out/test_uld"
"$out/test_uld" > "$out/h2.log" || bad=1
np=""                                  # the CAD's parameters need numpy, and IDF's own Python has none
for py in python3 /usr/local/bin/python3 /usr/bin/python3; do "$py" -c "import numpy" 2> /dev/null && { np=$py; break; }; done
if [ -n "$np" ]; then "$np" "$here/tools/check_hall.py" >> "$out/h2.log" || bad=1
else echo "skip  C2 hall.r and hall.l against the CAD: no Python with numpy here" >> "$out/h2.log"; fi
tail -1 "$out/h1.log"; tail -2 "$out/h2.log"

echo "== eye pictures for the emulator build, from the simulator as it is now"
g++ -O2 -std=c++17 -I"$here/../sim" "$here/tools/gen_fake_eyes.cpp" -lz -o "$out/gen_fake_eyes"
"$out/gen_fake_eyes" "$here/components/nf_fake/fake_eyes.bin"

build() {   # name, defaults
  idf.py -C "$here" -B "$out/$1" -D SDKCONFIG="$out/$1/sdkconfig" -D SDKCONFIG_DEFAULTS="$2" reconfigure > "$out/$1.conf.log" 2>&1
  ninja -C "$out/$1" -j"$jobs" > "$out/$1.build.log" 2>&1 || { grep -E "error|undefined" "$out/$1.build.log" | head -20; exit 1; }
  # our files must be free of warnings. IDF's own are not our business
  if sed 's/\x1b\[[0-9;]*[mK]//g' "$out/$1.build.log" | grep -E "^$here/(main|components)/.*warning:"; then echo "warnings in our code"; exit 1; fi
}
[ -n "${NF_INCREMENTAL:-}" ] || rm -rf "$out/release" "$out/fake"
echo "== release build";  build release "sdkconfig.defaults"
echo "== emulator build"; build fake "sdkconfig.defaults;sdkconfig.fake"

echo "== images"
rm -f "$rel"/*.bin
sed -i "s/near_far_v[0-9.]*[0-9]_/${name}_/g" "$rel/flash.ps1"
b="$out/release"
(cd "$b" && python3 -m esptool --chip esp32s3 merge_bin -o "$rel/${name}_merged.bin" @flash_args > /dev/null)
cp "$b/near_far.bin" "$rel/${name}_app.bin"
cp "$b/bootloader/bootloader.bin" "$rel/bootloader.bin"
cp "$b/partition_table/partition-table.bin" "$rel/partition-table.bin"
cp "$b/ota_data_initial.bin" "$rel/ota_data_initial.bin"
(cd "$rel" && sha256sum *.bin > SHA256SUMS.txt)

echo "== emulator: the release image, nothing connected"
log="$rel/qemu_boot.log"
q="python3 $here/tools/qemu_run.py"
NF_REBOOT=1 $q "$b" "$out/q1.log" 120 "@test: .*(failed|all good):ver" "@^running in:status" "@step isr:cam" "@^right id:cam measure l" \
  "@does not answer:motor home" "@^error:ir on" "@fault|duty:tof once" "@no frame:get cam.exp" "@^cam.exp:set cam.exp 9999" "@takes:frobnicate" \
  "@^error:set pd 60" "@save. keeps:save" "@^saved:tasks" "@^heap:reboot" "@test: .*(failed|all good):get pd" "@^pd =:quit"
echo "== emulator: pretend wearer, the whole chain"
NF_ICOUNT=1 $q "$out/fake" "$out/q2.log" 400 "@light interlock:fake cal" "@^solved|^failed:fake phone" "@^phone:hall watch 3" \
  "@changes:cam grab r" "@^right.*mean:tof once" "@^ranging:status" "@step isr:fake wall" "@^wall:hall watch 3" "@changes:status" "@step isr:fake monitor" "@^monitor:hall watch 3" \
  "@changes:status" "@step isr:fake unplug l" "@monitor:hall watch 3" "@changes:status" "@step isr:fake unplug none" "@monitor:mode far" "@^ok:hall watch 1" \
  "@changes:lens 1.25" "@^right .*left:mode auto" "@^ok:ir duty 90" "@5 to 60:fake irstuck on" "@monitor:ir interlock" "@do not wear:ir on" "@refused:fake irstuck off" \
  "@monitor:ir clear" "@duty:ir interlock" "@^works:bench" "@^together:selftest full" "@all good|[0-9] failed:tasks" "@^heap:set idle.s 3" \
  "@^idle.s:fake closed" "@^closed:hall watch 9" "@changes:status" "@step isr:motor" "@^left .*hall:fake phone" "@^phone:hall watch 4" "@changes:status" \
  "@step isr:motor" "@^left .*hall:quit"
echo "== emulator: binary frames"
python3 "$here/tools/qemu_frames.py" "$out/fake" "$out/q3.log" "$rel/qemu_eyes.png" || bad=1
echo "== emulator: regression checks"
python3 "$here/tools/qemu_regress.py" "$out/fake" "$out/q4.log" || bad=1
{
  echo "NEAR FAR firmware v$ver, emulator evidence, $(date +%F). Made by tools/release.sh. QEMU: $(qemu-system-xtensa --version | head -1)"
  echo "QEMU has no LCD_CAM, I2C, ADC, radio or GPIO read-back. Anything that depends on them is NOT shown here."
  echo; echo "######## 1. RELEASE IMAGE ($(cut -c1-16 < <(sha256sum "$rel/${name}_app.bin"))...), nothing connected: starts, names what is missing, answers, keeps settings over a restart"
  cat "$out/q1.log"
  echo; echo "######## 2. EMULATOR BUILD (CONFIG_NF_FAKE_SENSORS), pretend wearer. Clock: 4 ns per instruction"
  cat "$out/q2.log"
  echo; echo "######## 3. EMULATOR BUILD, binary protocol, decoded with the client printed in docs/protocol.md"
  cat "$out/q3.log"
  echo; echo "######## 4. EMULATOR BUILD, faults to order. Names as in docs/reviews/firmware_review.md"
  cat "$out/q4.log"
  echo; echo "######## 5. HOST: nf_core and the exposure loop, then ST's driver and the hall switch"
  cat "$out/h1.log" "$out/h2.log"
} > "$log"

echo "== sizes"
python3 "$here/tools/size_report.py" "$b" "$out/q1.log" "$out/q2.log" "$rel" > "$rel/size_report.txt"
sed -n '1,25p' "$rel/size_report.txt"
[ "$bad" = 0 ] || { echo "== done, but a check FAILED: see $log"; exit 1; }
echo "== done: $rel"
