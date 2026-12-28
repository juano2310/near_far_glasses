#!/usr/bin/env python3
"""size_report.py <release build> <release log> <emulator log> <release dir>: where flash and RAM go."""
import json
import os
import re
import subprocess
import sys

b, log1, log2, rel = sys.argv[1:5]


def size(*a):
    return subprocess.run([sys.executable, "-m", "esp_idf_size", *a, os.path.join(b, "near_far.map")], capture_output=True, text=True, check=True).stdout


s = json.loads(size("--format", "json"))
app = os.path.getsize(os.path.join(b, "near_far.bin"))
slot = 0x300000
dram = s.get("used_dram", 0) or s.get("dram_data", 0) + s.get("dram_bss", 0)
print("NEAR FAR firmware, size report (release build, -O2)\n")
print(f"app image          {app:9,d} bytes   {100 * app / slot:.0f} % of a 3 MB slot. Two slots, 8 MB flash")
for f in sorted(os.listdir(rel)):
    if f.endswith(".bin"):
        print(f"  {f:34s} {os.path.getsize(os.path.join(rel, f)):9,d}")
print(f"\ninternal SRAM, static")
print(f"  code in RAM (.text)          {s.get('diram_text', s.get('iram_text', 0)):9,d}")
print(f"  initialised data (.data)     {s.get('diram_data', s.get('dram_data', 0)):9,d}")
print(f"  zeroed data (.bss)           {s.get('diram_bss', s.get('dram_bss', 0)):9,d}")
print(f"  left for the heap            {s.get('diram_remain', 0):9,d}   plus about 53 kB of start-up memory")
trk = re.search(r"Tracker state: 2 x (\d+)", open(log1, encoding="utf-8").read())
print("""
internal SRAM, taken at run time
  eye pictures, 2 x 320 x 240      153,600
  DMA ring, 6 chunks of 4 rows      15,552
  trackers                         """ + (f"{2 * int(trk.group(1)):7,d}" if trk else "?") + """
  task stacks                       about 41 kB, plus the radio
  Bluetooth controller and host     NOT MEASURED: QEMU has no radio. It starts first and takes what it needs. The camera
                                    driver keeps 100 kB free for what starts later, and otherwise puts an eye picture
                                    into PSRAM. `tasks` says where they are
PSRAM, 2 MB: link queues, reply buffer, sent pictures: about 60 kB used
""")
for nm, f in (("release image, no BLE in the emulator", log1), ("emulator build", log2)):
    t = open(f, encoding="utf-8").read()
    m = re.findall(r"^heap: (\d+) internal, (\d+) psram, largest internal block (\d+)", t, re.M)
    w = re.findall(r"memory +(\d+) kB internal free, (\d+) kB lowest", t)
    if m:
        print(f"free at run time, {nm}: {int(m[-1][0]):,d} internal (lowest {w[-1][1]} kB), {int(m[-1][1]):,d} PSRAM, largest internal block {int(m[-1][2]):,d}")
print("\nour components and the largest others\n")
t = size("--archives", "--format", "text")
rows = [r for r in t.splitlines() if r.strip()]
i = next(k for k, r in enumerate(rows) if "Archive File" in r)
print(rows[i])
for r in rows[i + 1:]:
    if re.search(r"libnf_|libmain\.a", r):
        print(r)
print("  ...")
for r in rows[i + 1:i + 16]:
    if not re.search(r"libnf_|libmain\.a", r):
        print(r)
