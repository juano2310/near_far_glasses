#!/usr/bin/env python3
"""Talks to the emulator build in binary frames, using the client printed in docs/protocol.md, and checks what comes back.

  qemu_frames.py <build_fake dir> <report file> [eye picture.png]
"""
import os
import re
import struct
import subprocess
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))
doc = open(os.path.join(here, "../../docs/protocol.md"), encoding="utf-8").read()
code = re.search(r"```python\n(import struct.*?)\nif __name__", doc, re.S).group(1)
ns = {}
exec(code, ns)                                         # our own document, not input from outside

build, report = os.path.abspath(sys.argv[1]), sys.argv[2]
cmd = ["qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "2M", "-drive", f"file={build}/qemu_flash.bin,if=mtd,format=raw",
       "-drive", f"file={build}/qemu_efuse.bin,if=none,format=raw,id=efuse", "-global", "driver=nvram.esp32s3.efuse,property=drive,value=efuse",
       "-serial", "mon:stdio", "-no-reboot", "-icount", "shift=2,sleep=off"]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
os.set_blocking(p.stdout.fileno(), False)
raw = 0


def chunks(limit):
    global raw
    end = time.time() + limit
    while time.time() < end and p.poll() is None:
        b = p.stdout.read()
        if b:
            raw += len(b)
            yield b
        else:
            time.sleep(0.01)


def say(line):
    p.stdin.write(line.encode() + b"\n")               # LF: a program is talking, so frames come back
    p.stdin.flush()


boot = b""
for b in chunks(60):
    boot += b
    if b"light interlock" in boot:
        break
say("ver")
say("fake phone")
say("stream eye both 5 4")
say("stream depth")
say("stream tele 30")
say("get")
n, replies, tele, depth, pic, done, last, gaps, text = {}, [], [], [], {}, {}, None, 0, ""
for m in ns["frames"](chunks(45)):
    ver, typ, seq, t = struct.unpack_from("<BBHI", m)
    n[typ] = n.get(typ, 0) + 1
    if last is not None and (seq - last) & 0xFFFF != 1:
        gaps += 1
    last = seq
    if typ == 1:
        tele.append(ns["telemetry"](m))
    elif typ == 2:
        eye, scale, w, h, valid, gl = struct.unpack_from("<6B", m, 8)
        px, py = struct.unpack_from("<2h", m, 14)
        off, tot = struct.unpack_from("<2H", m, 28)
        q = pic.setdefault(eye, bytearray(tot))
        q[off:off + len(m) - 32] = m[32:]
        if off + len(m) - 32 == tot:
            done[eye] = (bytes(q), w, h, valid, gl, px / 10, py / 10, scale)
    elif typ == 3:
        depth.append(struct.unpack_from("<128H", m, 12))
    elif typ == 6:
        text += m[9:].decode()
        if len(m) < 1024:
            replies.append((m[8], text))
            text = ""
    if len(tele) > 60 and len(done) == 2 and len(depth) > 5 and len(replies) >= 6:
        break
# L8: commands while pictures stream as fast as they come. This emulator's line has no speed limit, so the queue never fills
# up: it shows that commands are answered, and test_core.cpp shows that the room for replies is kept
say("stream eye both 30 2")
helps, asked, part, end = [], 0, "", time.time() + 90
for m in ns["frames"](chunks(90)):
    if m[1] == 6:
        part += m[9:].decode()
        if len(m) < 1024:
            if asked:
                helps.append(part)
            part = ""
            if asked == 8:
                break
            say("help")
            asked += 1
    if time.time() > end:
        break
p.kill()

out = []
ok = True


def check(what, good, detail=""):
    global ok
    ok &= bool(good)
    out.append(f"{'ok  ' if good else 'FAIL'}  {what}  {detail}")


check("every reply arrived, all positive", len(replies) >= 6 and all(r[0] for r in replies), f"{len(replies)} replies, `get` is {len(replies[-1][1])} characters")
check("telemetry decodes", len(tele) > 60, f"{len(tele)} messages of 50 bytes")
phone = [t for t in tele if t["event"] == 1][-10:]
d = [t["add"] / 1000 for t in phone]
check("demand on the phone, 0.35 m = 2.86 D", phone and all(2.4 < x < 3.3 for x in d), "last ten: " + " ".join(f"{x:.2f}" for x in d))
check("both eyes tracked", phone and phone[-1]["eyes"] == 3, "(the light flag stays 0 here: QEMU's RMT never finishes a looped burst)")
check("depth grids", len(depth) > 5, f"{len(depth)} grids, nearest {min(v for v in depth[-1] if v)} mm")
for e, name in ((0, "left"), (1, "right")):
    q = done.get(e)
    check(f"{name} eye picture complete", q and len(q[0]) == q[1] * q[2], q and f"{q[1]} x {q[2]}, tracked {bool(q[3])}, {q[4]} glints, pupil at {q[5]:.1f}, {q[6]:.1f}")
check("no frame lost or damaged after the switch to frames", gaps == 0, f"{gaps} gaps in the sequence, {raw} bytes, types {dict(sorted(n.items()))}")
whole = [h for h in helps if h.startswith("help") and h.rstrip().splitlines()[-1].startswith("fake")]
check("commands are answered whole while pictures stream", len(whole) == 8, f"{len(whole)} of 8 `help` texts of {len(whole[0]) if whole else 0} characters")
open(report, "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
if len(sys.argv) > 3 and len(done) == 2:
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (2 * 480 + 20, 360), (0, 0, 0))
    for e, x in ((1, 0), (0, 500)):                    # as a person facing the wearer sees them
        d8, w, h, valid, gl, px, py, s = done[e]
        g = Image.frombytes("L", (w, h), d8).resize((480, 360), Image.BICUBIC).convert("RGB")
        dr = ImageDraw.Draw(g)
        if valid:
            k = 480 / 320
            dr.line([px * k - 12, py * k, px * k + 12, py * k], fill=(255, 110, 0), width=2)
            dr.line([px * k, py * k - 12, px * k, py * k + 12], fill=(255, 110, 0), width=2)
        im.paste(g, (x, 0))
    im.save(sys.argv[3])
sys.exit(0 if ok else 1)
