#!/usr/bin/env python3
"""Boots a build in QEMU (esp32s3), types commands and saves everything the image prints.

  qemu_run.py <build dir> <log file> <max seconds> [step ...]
A step is "<seconds>:command" (host time) or "@<regex>:command": wait until new output matches, then type. The command
`quit` ends the run. Example:  "@help. lists:selftest"  "@failed|all good:quit"

The flash image is assembled in the build directory. PSRAM is 2 MB quad, as in the module.
An eFuse file stands in for what the factory burns: chip revision 0.2, a MAC and "ADC calibrated". Without the last one
IDF calibrates the ADC before app_main() and waits for ever, because QEMU has no ADC.
Environment: NF_REBOOT=1 lets the image restart instead of ending the run. NF_ICOUNT=1 makes the virtual clock count
instructions (4 ns each), so timings repeat exactly. NF_QEMU adds options.
Needs QEMU esp_develop_9.2.2_20260417 or newer (June 2024's cannot do quad PSRAM).
"""
import os
import re
import subprocess
import sys
import threading
import time

build, log, limit = os.path.abspath(sys.argv[1]), sys.argv[2], float(sys.argv[3])
steps = []
for a in sys.argv[4:]:
    if a.startswith("@"):
        k = a.rindex(":")
        steps.append((re.compile(a[1:k]), a[k + 1:]))
    else:
        t, c = a.split(":", 1)
        steps.append((float(t), c))

flash = os.path.join(build, "qemu_flash.bin")
subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3", "merge_bin", "-o", flash, "--fill-flash-size", "8MB",
                "@flash_args"], cwd=build, check=True, stdout=subprocess.DEVNULL)
efuse = bytearray(24 + 24 + 32 * 9)                    # blocks 0, 1, 2 .. 10 as read back
efuse[24:30] = bytes([0x01, 0x00, 0x46, 0x4E, 0x27, 0x34])   # MAC 34:27:4e:46:00:01, low byte first
efuse[24 + 14] = 2 << 2                                # wafer version minor
efuse[48 + 16] = 1                                     # BLK_VERSION_MAJOR 1: ADC calibration V1 present
efuse[48 + 18:48 + 32] = bytes([0x5A] * 14)            # plausible calibration words
efile = os.path.join(build, "qemu_efuse.bin")
open(efile, "wb").write(efuse.ljust(1040, b"\0"))

cmd = ["qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "2M",
       "-drive", f"file={flash},if=mtd,format=raw",
       "-drive", f"file={efile},if=none,format=raw,id=efuse", "-global", "driver=nvram.esp32s3.efuse,property=drive,value=efuse",
       "-serial", "mon:stdio"]
cmd += [] if os.environ.get("NF_REBOOT") else ["-no-reboot"]
cmd += ["-icount", "shift=2,sleep=off"] if os.environ.get("NF_ICOUNT") else []
cmd += os.environ.get("NF_QEMU", "").split()
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
t0 = time.time()
out = open(log, "w", encoding="utf-8")
out.write("$ " + " ".join(cmd).replace(build + "/", "") + "\n")
seen, lock = [], threading.Lock()


def reader():
    buf = b""
    while True:
        b = p.stdout.read1(4096)
        if not b:
            break
        buf += b
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            s = re.sub(r"\x1b\[[0-9;]*m", "", line.decode("utf-8", "replace")).replace("\r", "").replace("\0", "")
            with lock:
                seen.append(s)
            out.write(s + "\n")
            out.flush()


th = threading.Thread(target=reader, daemon=True)
th.start()
at = 0
for when, c in steps:
    ok = False
    while time.time() - t0 < limit and p.poll() is None:
        if isinstance(when, float):
            ok = time.time() - t0 >= when
        else:
            with lock:
                for i in range(at, len(seen)):
                    if when.search(seen[i]):
                        ok, at = True, i + 1
                        break
                else:
                    at = max(at, len(seen) - 1) if seen else 0
        if ok:
            break
        time.sleep(0.02)
    if not ok:
        print(f"step not reached: {getattr(when, 'pattern', when)} -> {c}", file=sys.stderr)
        break
    if c == "quit":
        limit = 0
        time.sleep(0.2)
        break
    p.stdin.write((c + "\r").encode())
    p.stdin.flush()
while time.time() - t0 < limit and p.poll() is None:
    time.sleep(0.05)
p.kill()
th.join(2)
out.close()
