# Near Far: talking to the glasses

One protocol for USB and Bluetooth. The glasses send binary frames, you send lines of text. This page is enough to write a client; the reference code is `firmware/components/nf_core/{include/nf_proto.h, src/nf_proto.cpp}`, the commands live in `firmware/main/commands.cpp`.

## Transport

| Port | Device to host | Host to device |
|---|---|---|
| USB (Serial/JTAG of the ESP32-S3, any baud rate) | frames, one after the other | text lines, ended by `\n` |
| Bluetooth LE, service `4e460001-4e65-6172-2046-617200000000`. The characteristics only differ in the fourth byte, written `..02` to `..04` here | notify `..03`: telemetry, log, replies. Notify `..04`: eye pictures and depth. The byte stream may be cut anywhere, so feed both into a decoder of their own | write `..02`: the same text lines |

`text` switches a port to plain text for a person at a terminal, `text off` goes back to frames. Bluetooth needs a bonded peer (`ble pair` over USB opens pairing for a minute).

## Frame

```
COBS( message | CRC16 low byte | CRC16 high byte ) 0x00
```

- **COBS**: no zero byte inside a frame, so `0x00` always means "end". After a lost byte, skip to the next `0x00` and go on.
- **CRC16-CCITT-FALSE**: polynomial 0x1021, start 0xFFFF, no reflection, no final XOR. Check value for `123456789` is 0x29B1. It covers the message, not the COBS bytes.
- A message is at most 1024 bytes. All numbers are little-endian, structures are packed.
- Drop a frame whose CRC is wrong, whose type you do not know, or whose version is newer than yours. **A message may grow at its end** within a version: use the length you know and ignore the rest.

Every message starts with the same 8 bytes:

| Offset | Type | Name | |
|---|---|---|---|
| 0 | u8 | version | 1 |
| 1 | u8 | type | below |
| 2 | u16 | seq | counts all frames, wraps. A gap means frames were dropped |
| 4 | u32 | t_ms | ms since start |

## Messages

### 0x01 telemetry, 50 bytes
| Offset | Type | Name | Unit |
|---|---|---|---|
| 8, 10 | i16 | az, el | 0.01 deg, + = wearer's left, + = up |
| 12, 14 | i16 | col, row | gaze on the depth grid, 0.01 cell. Integers are cell centres. Column 0 is the wearer's right, row 0 the top |
| 16 | i16 | p_verg | vergence with the learned bias removed, 0.001 D |
| 18 | i16 | p_tof | depth used, 0.001 D. -1 = none |
| 20 | i16 | add | focus demand, 0.001 D |
| 22 | i16 | lens | lens power commanded, 0.001 D |
| 24 | u16 | sigma | uncertainty of `add`, 0.001 D |
| 26 | i16 | bias | vergence bias learned from the depth sensor, 0.001 D |
| 28, 30 | i16 | pos | carriage position right, left, um |
| 32, 34, 36 | i16 | slip | frame against head since calibration, um: x to the wearer's left, y up, z forward |
| 38 | u8 | event | 0 lost, 1 fixation, 2 saccade, 3 blink |
| 39 | u8 | eyes | bit 0 left, bit 1 right tracked |
| 40 | u8 | source | 0 none, 1 vergence, 2 depth, 3 both, 4 hold |
| 41 | u8 | focus | 0 hold, 1 pending, 2 snap, 3 trim, 4 safe (gliding to far) |
| 42, 43 | u8 | conf | tracker confidence left, right, 0..255 |
| 44 | u8 | axis | low nibble right, high nibble left. Bits 0..2: 0 not homed, 1 ready, 2 moving, 3 homing, 4 fault. Bit 3: stall suspected |
| 45 | u8 | flags | 1 light on, 2 charging, 4 eyes calibrated, 8 optics calibrated, 16 list mode, 32 battery low |
| 46 | u16 | vbat | mV |
| 48 | u8 | cell | depth cell in use, row x 8 + col. 255 = none |
| 49 | u8 | fps | eye pictures per second, both eyes |

### 0x02 eye picture, 32 bytes and pixels
| Offset | Type | Name | |
|---|---|---|---|
| 8 | u8 | eye | 0 left, 1 right |
| 9 | u8 | scale | camera pixels per sent pixel, 2 or 4 |
| 10, 11 | u8 | w, h | size as sent |
| 12, 13 | u8 | valid, glints | tracker result |
| 14, 16 | i16 | px, py | pupil centre, 0.1 camera pixel, raw picture coordinates |
| 18, 20 | i16 | gx, gy | mid-point of the two glints |
| 22, 24 | u16 | major, minor | pupil semi-axes, 0.1 pixel |
| 26 | i16 | angle | of the major axis, 0.001 rad, from +x towards +y (down) |
| 28 | u16 | offset | position of the first pixel in this part |
| 30 | u16 | total | w x h |
| 32.. | u8 | pixels | grey, row by row |

A picture comes in parts. Clear the buffer at `offset` 0, copy each part to its offset, show the picture when `offset` + length reaches `total`. Pictures are raw: the scene is turned, see `roll_deg` in `sim/eye_render.h`.

### 0x03 depth grid, 332 bytes
| Offset | Type | Name | |
|---|---|---|---|
| 8, 10 | i16 | col, row | gaze, 0.01 cell |
| 12 | u16[64][2] | mm | two targets per cell, nearest first. Index = row x 8 + col |
| 268 | u8[64] | ok | low nibble target 0, high nibble target 1. 0 none, 1 sure, 2 half sure |

### 0x04 log line, 9 bytes and text
Offset 8, u8 level: 0 error, 1 warning, 2 info, 3 debug. Then UTF-8 without a terminator.

### 0x05 calibration, 17 bytes
| Offset | Type | Name | |
|---|---|---|---|
| 8 | u8 | kind | 0 eyes, 1 optics |
| 9, 10 | u8 | point, points | current look (from 1) and how many |
| 11 | u8 | progress | 0..100 |
| 12 | u8 | state | 0 idle, 1 collecting, 2 look done, 3 solved, 4 failed |
| 13 | u16 | rms_cdeg | gaze residual, 0.01 deg |
| 15 | u16 | rms_mD | vergence residual, 0.001 D |

### 0x06 reply, 9 bytes and text
Offset 8, u8 ok. Then text, possibly several lines. Every command gets exactly one reply. A message of exactly 1024 bytes means that the text goes on in the next reply frame.

## Commands

One line, words separated by spaces, case does not matter. `<x>` is a value, `[x]` may be left out, `a|b` is a choice.

```
line     = command { " " word } "\n"
number   = decimal, or 0x.. for camera registers
```

| Line | Does |
|---|---|
| `help`, `ver`, `status` | list of commands, version, what the glasses are doing |
| `selftest [full]` | checks every part. `full` also homes and moves the lenses |
| `get [name]`, `set <name> <value>`, `save`, `defaults [all]` | settings. `set` acts at once, `save` keeps it. `defaults all` also erases the calibrations |
| `stream eye l\|r\|both [fps] [2\|4]`, `stream eye off` | eye pictures, last word is the scale |
| `stream depth [off]`, `stream tele <hz>`, `stream off` | depth grid, telemetry rate, both picture streams off |
| `mode auto\|far\|hold` | who drives the lens: the eyes, nobody (far), nobody (stay) |
| `mode ours\|list` | fusion rule: ours, or the rule of the V2 list |
| `lens <dioptres>`, `lens mm <right> [left]` | moves the lens by hand. `mode auto` gives it back |
| `cal eye [metres]` | five looks. The first one at a mark 3 m away, or the distance given |
| `cal eye next\|stop\|clear` | take this look now, give up, forget the calibration. It also gives up by itself after 90 s in one look, or 20 s without a tracked eye |
| `cal far [D]`, `cal near [D]` | the lens is sharp now for this demand (0.17 and 2.5 D if left out). The pair is stored |
| `cam orient l\|r` | finds which way round the picture is, worn and with the eye open |
| `cam grab\|measure\|tune l\|r`, `cam pattern 0\|1\|2`, `cam reg l\|r <address> [value]`, `cam probe` | camera bench |
| `ir on\|off\|clear`, `ir duty <5..60>`, `ir test [s]`, `ir interlock` | eye light |
| `tof [once]` | depth map as text |
| `motor home [l\|r]`, `motor jog l\|r <microsteps>`, `motor wake\|sleep\|stop\|clear`, `hall [watch [s]]` | sliders and homing switches |
| `bat [cal <volts>]`, `ble [pair\|forget]`, `hold [off]`, `active`, `sleep`, `reboot` | power and radio. In safe mode `active` restarts the glasses |
| `bench`, `tasks`, `pins`, `log <0..4>`, `text [off]` | development |

`get` lists every setting with its value, `get <name>` adds range, default and meaning. The names are in `firmware/main/settings.cpp`.

## Smallest client

```python
import struct

def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc

def frames(chunks):
    """Bytes in any cut, checked messages out."""
    buf = bytearray()
    for chunk in chunks:
        for b in chunk:
            if b:
                buf.append(b)
                continue
            msg, i = bytearray(), 0
            while i < len(buf):
                n = buf[i]
                msg += buf[i + 1:i + n]
                i += n
                if n < 255 and i < len(buf):
                    msg.append(0)
            if i == len(buf) and len(msg) >= 10 and crc16(msg[:-2]) == msg[-2] | msg[-1] << 8:
                yield bytes(msg[:-2])
            buf.clear()

def telemetry(m):
    v = struct.unpack_from("<BBHI 8h H h 2h 3h 8B H 2B", m)
    return dict(zip("version type seq t_ms az el col row p_verg p_tof add lens sigma bias pos_r pos_l slip_x slip_y slip_z "
                    "event eyes source focus conf_l conf_r axis flags vbat cell fps".split(), v))

if __name__ == "__main__":
    import sys, serial                      # pip install pyserial
    port = serial.Serial(sys.argv[1], timeout=0.1)
    port.write(b"stream tele 30\n")
    for m in frames(iter(lambda: port.read(256), None)):
        if m[1] == 1:
            t = telemetry(m)
            print(f"{t['add'] / 1000:5.2f} D  event {t['event']}  source {t['source']}")
        elif m[1] in (4, 6):
            print(m[9:].decode("utf-8", "replace"))
```
