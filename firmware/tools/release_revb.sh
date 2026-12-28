#!/bin/bash
# The same as release.sh, for the thin frame (Rev B): everything goes to firmware/release/revb.
#   . <idf>/export.sh, then  tools/release_revb.sh      NF_INCREMENTAL=1 keeps the build directories
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"; out="${NF_OUT:-/tmp/nf_build_b}"; rel="$here/release/revb"
ver=$(sed -n 's/^set(PROJECT_VER "\(.*\)")/\1/p' "$here/CMakeLists.txt"); name="near_far_revb_v$ver"
mkdir -p "$out" "$rel"
echo "== host checks, with the camera position of the thin frame"
g++ -O2 -std=c++17 -Wall -Wextra -I"$here/../sim" -I"$here/components/nf_core/include" -I"$here/components/nf_core/src" -I"$here/components/nf_cam/include" \
  "$here/components/nf_core/test/test_core.cpp" "$here"/components/nf_core/src/*.cpp -lz -o "$out/test_core"
(cd "$out" && ./test_core) > "$out/h1.log"; tail -1 "$out/h1.log"
g++ -O2 -std=c++17 -DNF_FRAME_REVB -I"$here/../sim" "$here/tools/gen_fake_eyes.cpp" -lz -o "$out/gen_fake_eyes"
mkdir -p "$here/components/nf_fake/revb"; "$out/gen_fake_eyes" "$here/components/nf_fake/revb/fake_eyes.bin"
build() {
  idf.py -C "$here" -B "$out/$1" -D SDKCONFIG="$out/$1/sdkconfig" -D SDKCONFIG_DEFAULTS="$2" reconfigure > "$out/$1.conf.log" 2>&1
  ninja -C "$out/$1" -j"${NF_JOBS:-2}" > "$out/$1.build.log" 2>&1 || { grep -E "error|undefined" "$out/$1.build.log" | head -20; exit 1; }
  if sed 's/\x1b\[[0-9;]*[mK]//g' "$out/$1.build.log" | grep -E "$here/(main|components)/.*warning:"; then echo "warnings in our code"; exit 1; fi
}
[ -n "${NF_INCREMENTAL:-}" ] || rm -rf "$out/revb" "$out/revbfake"
echo "== builds"; build revb "sdkconfig.defaults;sdkconfig.revb"; build revbfake "sdkconfig.defaults;sdkconfig.revb;sdkconfig.fake"
rm -f "$rel"/*.bin; b="$out/revb"
(cd "$b" && python3 -m esptool --chip esp32s3 merge_bin -o "$rel/${name}_merged.bin" @flash_args > /dev/null)
cp "$b/near_far.bin" "$rel/${name}_app.bin"; (cd "$rel" && sha256sum *.bin > SHA256SUMS.txt)
sed "s/near_far_v[0-9.]*[0-9]_/${name}_/g" "$here/release/flash.ps1" > "$rel/flash.ps1"
q="python3 $here/tools/qemu_run.py"
echo "== emulator: release image, nothing connected"
NF_REBOOT=1 $q "$b" "$out/q1.log" 120 "@test: .*(failed|all good):ver" "@^running in:status" "@step isr:motor" "@^lens driver:get near.cm" "@^near.cm:set near.cm 90" "@^near.cm|error:set lc.hz 500" "@^lc.hz:motor" "@^lens driver:quit"
echo "== emulator: pretend wearer"
NF_ICOUNT=1 $q "$out/revbfake" "$out/q2.log" 400 "@light interlock:fake cal" "@^solved|^failed:status" "@step isr:fake phone" "@^phone:hall watch 2" "@changes:status" "@step isr:fake wall" "@^wall:hall watch 2" \
  "@changes:status" "@step isr:fake monitor" "@^monitor:hall watch 2" "@changes:status" "@step isr:flip" "@^near|^far:hall watch 2" "@changes:status" "@step isr:fake wall" "@^wall:hall watch 2" \
  "@changes:status" "@step isr:fake phone" "@^phone:hall watch 2" "@changes:fake unplug l" "@^phone:hall watch 2" "@changes:status" "@step isr:fake unplug none" "@^phone:selftest full" "@all good|[0-9] failed:quit"
{ echo "NEAR FAR firmware v$ver for the thin frame (Rev B), emulator evidence, $(date +%F). Made by tools/release_revb.sh"
  echo "QEMU has no LCD_CAM, I2C, ADC, radio or GPIO read-back, and nothing here has run on a board. Anything that depends on them is NOT shown."
  echo; echo "######## 1. RELEASE IMAGE, nothing connected"; cat "$out/q1.log"
  echo; echo "######## 2. EMULATOR BUILD, pretend wearer: phone 0.35 m, wall 4 m, monitor 0.7 m, a click, one camera gone"; cat "$out/q2.log"
  echo; echo "######## 3. HOST: nf_core"; cat "$out/h1.log"; } > "$rel/qemu_boot.log"
echo "== done: $rel"
