// Stops a VL53L5CX that nobody is driving any more. Only ST's platform calls, so that test/test_uld.cpp can compare the
// writes with those of ST's vl53l5cx_stop_ranging() and vl53l5cx_set_power_mode(SLEEP).
#pragma once
#include "platform.h"

namespace nf::tof {

struct Silenced { bool found, stopped, asleep; };

inline Silenced silenceSensor(VL53L5CX_Platform* p) {
  Silenced r = {};
  uint8_t id = 0, st = 0;
  uint8_t bad = WrByte(p, 0x7fff, 0x00) | RdByte(p, 0x0000, &id);
  if (bad || id != 0xF0) return r;
  r.found = true;
  bad |= WrByte(p, 0x15, 0x16) | WrByte(p, 0x14, 0x01);         // provoke a stop of its processor and wait for bit 7, 1 s at most
  for (int i = 0; i < 100 && !bad && !(st & 0x80); ++i) { bad |= RdByte(p, 0x06, &st); WaitMs(p, 10); }
  r.stopped = (st & 0x80) != 0;
  bad |= WrByte(p, 0x14, 0x00) | WrByte(p, 0x15, 0x00) | WrByte(p, 0x09, 0x04);
  bad |= WrByte(p, 0x09, 0x02);                                 // low power idle, 45 uA. Also when it was not ranging at all
  WaitMs(p, 20);
  bad |= WrByte(p, 0x7fff, 0x02);
  r.asleep = !bad;
  return r;
}

}  // namespace nf::tof
