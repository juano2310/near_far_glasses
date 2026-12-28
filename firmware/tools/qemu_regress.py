#!/usr/bin/env python3
"""Regression checks for the review findings, on the emulator build (CONFIG_NF_FAKE_SENSORS). Names are those of
docs/reviews/firmware_review.md. Every case boots its own emulator, orders a fault and looks at what the glasses do.

  qemu_regress.py <build_fake dir> <report file> [case ...]
Exit code 1 when a check fails.
"""
import os
import re
import subprocess
import sys
import threading
import time

build, report = os.path.abspath(sys.argv[1]), sys.argv[2]
only = sys.argv[3:]
here = os.path.dirname(os.path.abspath(__file__))
flash = os.path.join(build, "qemu_regress.bin")
lines_out, failed = [], 0


class Glasses:
    """One emulator. The clock counts instructions, so times are the same in every run."""
    name = ""

    def __init__(self, fresh=True):
        if fresh:
            subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3", "merge_bin", "-o", flash, "--fill-flash-size", "8MB", "@flash_args"],
                           cwd=build, check=True, stdout=subprocess.DEVNULL)
        cmd = ["qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "2M", "-drive", f"file={flash},if=mtd,format=raw",
               "-drive", f"file={build}/qemu_efuse.bin,if=none,format=raw,id=efuse", "-global", "driver=nvram.esp32s3.efuse,property=drive,value=efuse",
               "-serial", "mon:stdio", "-no-reboot", "-icount", "shift=2,sleep=off"]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.log, self.lock, self.at = [], threading.Lock(), 0
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buf = b""
        while True:
            b = self.p.stdout.read1(4096)
            if not b:
                return
            buf += b
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                with self.lock:
                    self.log.append(line.decode("utf-8", "replace").replace("\r", "").replace("\0", ""))

    def wait(self, pattern, limit=60):
        """The next line that matches, or None."""
        rx, end = re.compile(pattern), time.time() + limit
        while time.time() < end and self.p.poll() is None:
            with self.lock:
                for i in range(self.at, len(self.log)):
                    if rx.search(self.log[i]):
                        self.at = i + 1
                        return self.log[i]
                self.at = len(self.log)
            time.sleep(0.02)
        return None

    def ask(self, command, answer, limit=60):
        with self.lock:
            self.at = len(self.log)
        try:
            self.p.stdin.write(command.encode() + b"\r")
            self.p.stdin.flush()
        except OSError:                                # it crashed, and -no-reboot ended the emulator
            return None
        return self.wait(answer, limit)

    def rest(self, seconds):
        """Seconds on the emulated clock: `hall watch` answers after that time."""
        return self.ask(f"hall watch {seconds}", r"\d+ changes", 30 + 6 * seconds)

    def lens(self):
        m = re.search(r"right ([-+.\d]+) mm, left ([-+.\d]+) mm", self.ask("status", r"^lens ") or "")
        return (float(m[1]), float(m[2])) if m else (99, 99)

    def count(self, pattern):
        with self.lock:
            return sum(1 for x in self.log if re.search(pattern, x))

    def close(self):
        crash = [x for x in self.log if re.search(r"assert failed|Guru Meditation|abort\(\) was", x)]
        check(not crash, f"{self.name}: no crash", crash[0][:110] if crash else "") if crash else None
        self.p.kill()
        self.p.wait()


def check(ok, what, seen=""):
    global failed
    failed += not ok
    lines_out.append(f"{'ok  ' if ok else 'FAIL'}  {what}  [{seen}]")
    print(lines_out[-1], flush=True)


def near(lens, mm, tol=0.12):
    return all(abs(x - mm) < tol for x in lens)


def awake(scene="phone", **k):
    g = Glasses(**k)
    g.wait("light interlock works")
    g.ask(f"fake {scene}", f"^{scene}")
    return g


def reading():
    """Homed, and looking at the phone at 0.35 m."""
    g = awake()
    g.rest(12)
    return g


def c1_h1():
    g = reading()
    check(near(g.lens(), 3.0), "H1 after homing the lens goes to where the eyes already look", g.lens())
    g.ask("fake click", "pressed")
    g.rest(5)
    check(near(g.lens(), 0.0), "C1 one click while reading: the lens ends at far, not where the nod began", g.lens())
    g.ask("fake click", "pressed")
    g.rest(5)
    check(near(g.lens(), 3.0), "H1 the second click gives the lens back to the eyes at once", g.lens())
    g.ask("lens 1.25", "^right")
    g.ask("mode auto", "^ok")
    g.rest(4)
    check(near(g.lens(), 3.0), "H1 the same after `lens`", g.lens())
    g.close()


def h4():
    g = reading()
    a = g.lens()
    g.ask("fake crash 3", "noted")
    g.close()
    g = Glasses(fresh=False)
    check(g.wait("SAFE MODE", 40) is not None, "H4 three resets in a row start safe mode", f"lens was at {a[0]:.1f} mm")
    s = g.wait("depth sensor: ", 40) or "nothing"
    check("stopped" in s, "H4 the depth sensor is told to stop", s[-40:])
    s = g.wait("lenses: ", 90) or "nothing"
    check("right at far, left at far" in s, "H4 both lenses are homed, one after the other, and parked at far", s[-50:])
    check(near(g.lens(), 0.0), "H4 and stay there", g.lens())
    s = g.ask("status", "^light") or ""
    check("off" in s, "H4 no light", s)
    s = g.ask("cam", "frames/s") or ""
    check(s.startswith("0.0 frames/s"), "H4 no cameras, and the eye task survives without them", s)
    g.ask("fake click", "pressed")
    g.rest(3)
    check(near(g.lens(), 0.0) and not g.count("assert|Guru|abort"), "H4 a click does nothing, nothing crashes", g.lens())
    s = g.ask("active", "afresh|waking") or ""
    check("afresh" in s and not g.wait("this never comes", 3), "H4 `active` restarts instead of waking glasses without cameras", s)
    g.close()
    for tried, done, want in ((3, 1, "last try ended in a reset"), (3, 3, "done after the reset before")):
        g = Glasses()
        g.wait("light interlock works")
        g.ask(f"fake crash 4 {tried} {done}", "noted")
        g.close()
        g = Glasses(fresh=False)
        s = g.wait("lenses: ", 40) or "nothing"
        check(want in s and not g.count("homing"), f"H4 a second start in safe mode does not try again: {want}", s[-60:])
        g.close()


def h6():
    g = awake("wall")
    g.ask("fake sulk l", "silent")
    g.rest(4)
    s = g.ask("cam", "restarts for one eye") or ""
    n0 = int((re.search(r"(\d+) restarts", s) or [0, 0])[1])
    a = int((re.search(r"tracked (\d+)", g.ask("status", "^eyes") or "") or [0, 0])[1])
    g.rest(1)
    b = int((re.search(r"tracked (\d+)", g.ask("status", "^eyes") or "") or [0, 0])[1])
    check(n0 >= 1 and b > a + 15, "H6 one eye that went silent comes back by a restart", f"{n0} restart, {b - a} pictures in the next second")
    g.close()


def h9():
    g = awake("wall")
    g.rest(9)
    g.ask("cal eye", "point 1|collecting|waiting")
    g.ask("fake closed", "^closed")
    s = g.wait("calibration given up", 150)
    check(s is not None, "H9 a calibration without eyes ends by itself", (s or "still running")[:60])
    check(g.wait("idle: no eyes", 150) is not None, "H9 and the glasses idle afterwards", "")
    check(near(g.lens(), 0.0), "H9 with the lens at far", g.lens())
    g.close()


def m1():
    g = awake("wall")
    g.rest(2)
    ok = True
    for apart in (10, 30, 50, 70, 90):                 # the second has to begin while the first still has the light on
        s = g.ask(f"fake race {apart}", "race: ") or "nothing"
        ok = ok and "light armed" in s and not s.startswith("error")
    check(ok and not g.count("light interlock FAILED"), "M1 two light tests at once do not condemn good hardware", s)
    g.close()


def m5():
    g = awake("wall")
    g.rest(10)
    a = g.lens()
    g.ask("fake slip r 2", "slipped")
    s = g.wait("homing again|homing", 60)
    g.rest(12)
    m = g.ask("motor", "^right") or ""
    check("sees magnet" in m and near(g.lens(), 0.05), "M5 2 mm of lost steps at far are noticed and homed away", f"{a} then {m[:60]}")
    g.close()


def m6():
    g = reading()
    for c in ("set mot.pps 150", "set mot.pps0 100"):
        g.ask(c, "keeps it|limited")
    g.rest(28)
    a = g.lens()
    g.ask("set idle.s 3", "keeps it")
    g.ask("fake closed", "^closed")
    g.wait("idle: no eyes", 200)
    check(near(a, 3.0) and near(g.lens(), 0.0), "M6 a slow slider (0.19 mm/s) reaches far before standby", f"{a} then {g.lens()}")
    g.close()


def m7():
    g = reading()
    g.ask("fake wall", "^wall")
    g.wait("this never comes", 0.6)
    s0 = g.ask("motor", "^drivers") or ""
    g.ask("fake phone", "^phone")
    hit = False
    for _ in range(40):
        g.ask("fake fault", "dip")
        if g.count("driver fault"):
            hit = True
            break
    check(hit, "M7 a short dip of EN/FAULT during a move is seen", f"{s0} then driver fault")
    g.rest(14)
    check(near(g.lens(), 3.0), "M7 the slider homes again and the lens goes back to the phone", g.lens())
    s = g.ask("motor", "^drivers") or ""
    g.ask("fake fault", "dip")
    s2 = g.ask("motor", "^drivers") or ""
    check(s == s2, "M7 our own release of the line, coils off, does not count", s2)
    g.close()


def m9():
    g = reading()
    g.ask("mode list", "^ok")
    g.rest(3)
    a = g.lens()
    g.ask("fake closed", "^closed")
    g.rest(6)
    check(a[0] > 1.5 and near(g.lens(), 0.0) and not g.count("idle: "), "M9 the list's rule returns to far without eyes too, long before idling", f"{a} then {g.lens()}")
    g.close()


def m13_h5():
    g = awake("wall")
    g.rest(3)
    s = g.ask("cam tune l", "margin|no clear winner|not present", 90) or "nothing"
    check("high nibble first" in s, "H5 `cam tune` finds the nibble order while the tracker runs", s)
    g.ask("set peek.s 1", "keeps it")
    g.ask("set idle.s 2", "keeps it")
    g.ask("fake closed", "^closed")
    g.wait("idle: no eyes", 90)
    ok = 0
    for _ in range(3):
        s = g.ask("cam tune r", "margin|no clear winner|not present", 90) or "nothing"
        ok += "high nibble first" in s
    check(ok == 3, "M13 and in idle, where a look at the eyes used to start the cameras in between", f"{ok} of 3")
    g.ask("set peek.s 30", "keeps it")
    g.rest(3)
    r = g.ask("cam", "frames/s") or ""
    check(r.startswith("0.0 frames/s"), "M13 the cameras are off again afterwards", r[:60])
    g.ask("set peek.s 1", "keeps it")
    g.ask("fake wall", "^wall")
    check(g.wait("active: eyes", 60) is not None, "M3 idle glasses wake when eyes appear", "")
    g.close()


def m14():
    g = awake("wall")
    g.ask("hold", "stopped")
    g.ask("cam grab l", "^left.*mean")
    g.ask("set idle.s 2", "keeps it")
    g.ask("fake closed", "^closed")
    g.rest(8)
    check(not g.count("idle: "), "M14 `hold` outlives a `cam grab`", g.ask("status", "active|idle"))
    g.ask("hold off", "allowed")
    check(g.wait("idle: no eyes", 60) is not None, "M14 and `hold off` ends it", "")
    g.close()


def small():
    g = awake("wall")
    s = g.ask("get focus.snap", "focus.snap = ") or ""
    check("= 32 " in s, "focus.snap is two eye pictures", s[:60])
    s = g.ask("set mot.micro 16", "limited") if g.ask("set mot.pps 2000", "keeps it") else ""
    check(s is not None and "1225" in s, "L9 a speed that the step timer cannot make is reported", s)
    g.close()


cases = dict(c1_h1=c1_h1, h4=h4, h6=h6, h9=h9, m1=m1, m5=m5, m6=m6, m7=m7, m9=m9, m13_h5=m13_h5, m14=m14, small=small)
for name, f in cases.items():
    if not only or name in only:
        Glasses.name = name
        f()
lines_out.append(f"{len(lines_out) - failed} of {len(lines_out)} checks passed")
print(lines_out[-1])
open(report, "w", encoding="utf-8").write("\n".join(lines_out) + "\n")
sys.exit(1 if failed else 0)
