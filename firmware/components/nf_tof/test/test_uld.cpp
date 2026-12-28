// ST's driver against a sensor that stops answering, and our short stop sequence against ST's long one. On the host, with a
// pretend sensor behind the four platform calls.   g++ -Istub -I../uld -I../src test_uld.cpp ../uld/vl53l5cx_api.cpp
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include "vl53l5cx_api.h"
#include "silence.h"

namespace {
struct Chip {
  bool there = true, answers = true, ranging = false;
  uint8_t page = 0, mode = 4, r14 = 0, r15 = 0;
  long waited_ms = 0, calls = 0;
  std::string writes;                       // what page 0 was told, in order
} c;
int failed = 0, checks = 0;
void check(bool ok, const char* what, double seen) { ++checks; failed += !ok; printf("%s  %s  [%g]\n", ok ? "ok  " : "FAIL", what, seen); }
}  // namespace

uint8_t RdMulti(VL53L5CX_Platform*, uint16_t reg, uint8_t* v, uint32_t n) {
  ++c.calls;
  if (!c.there) return 1;
  memset(v, 0, n);
  if (c.page || !c.answers) return 0;
  if (reg == 0x0000) v[0] = 0xF0;
  if (reg == 0x0001) v[0] = 0x02;
  if (reg == 0x0006) v[0] = uint8_t((c.r14 == 1 && c.r15 == 0x16 ? 0x80 : 0) | (c.mode == 4 ? 1 : 0));   // bit 7: processor stopped, bit 0: awake
  if (reg == 0x0009) v[0] = c.mode;
  return 0;
}
uint8_t WrMulti(VL53L5CX_Platform*, uint16_t reg, uint8_t* v, uint32_t n) {
  ++c.calls;
  if (!c.there) return 1;
  if (reg == 0x7fff) { c.page = v[0]; return 0; }
  if (c.page || n != 1) return 0;
  char b[16]; snprintf(b, sizeof b, "%02X=%02X ", reg, v[0]); c.writes += b;
  if (reg == 0x14) { c.r14 = v[0]; if (v[0] == 1 && c.r15 == 0x16) c.ranging = false; }
  if (reg == 0x15) c.r15 = v[0];
  if (reg == 0x09) c.mode = v[0];
  return 0;
}
uint8_t RdByte(VL53L5CX_Platform* p, uint16_t reg, uint8_t* v) { return RdMulti(p, reg, v, 1); }
uint8_t WrByte(VL53L5CX_Platform* p, uint16_t reg, uint8_t v) { return WrMulti(p, reg, &v, 1); }
uint8_t WaitMs(VL53L5CX_Platform*, uint32_t t) { c.waited_ms += t; if (c.waited_ms > 600000) { printf("FAIL  still waiting after ten minutes\n"); std::exit(1); } return 0; }
void SwapBuffer(uint8_t*, uint16_t) {}

int main() {
  static VL53L5CX_Configuration d;
  // H7: every one of these used to wait for ever
  for (bool there : {true, false}) {
    c = Chip(); c.answers = false; c.there = there; c.ranging = true;
    bool bad = vl53l5cx_init(&d) != 0;
    check(bad && c.waited_ms < 60000, there ? "H7 init of a mute sensor ends in an error, after s" : "H7 init with a broken bus ends in an error, after s", c.waited_ms / 1000.);
    c.waited_ms = 0; bad = vl53l5cx_stop_ranging(&d) != 0;
    check(bad && c.waited_ms < 6000, "H7 and so does stopping it, after s", c.waited_ms / 1000.);
    c.waited_ms = 0; bad = vl53l5cx_set_power_mode(&d, VL53L5CX_POWER_MODE_SLEEP) != 0;
    check(bad && c.waited_ms < 6000, "H7 and sending it to sleep, after s", c.waited_ms / 1000.);
  }
  // H4: the short sequence tells the sensor the same as ST's two functions, in the same order
  c = Chip(); c.ranging = true; c.page = 2;
  vl53l5cx_stop_ranging(&d); vl53l5cx_set_power_mode(&d, VL53L5CX_POWER_MODE_SLEEP);
  const std::string st = c.writes; const bool st_ok = !c.ranging && c.mode == 2;
  VL53L5CX_Platform p = {};
  c = Chip(); c.ranging = true; c.page = 2;
  nf::tof::Silenced r = nf::tof::silenceSensor(&p);
  check(st_ok && c.writes == st, "H4 our stop writes what ST's writes", double(c.writes.size() / 6));
  if (c.writes != st) printf("  ST   %s\n  ours %s\n", st.c_str(), c.writes.c_str());
  check(r.found && r.stopped && r.asleep && !c.ranging && c.mode == 2 && c.page == 2, "H4 the sensor has stopped and sleeps, on the page the driver expects", c.waited_ms);
  c = Chip(); c.answers = false;
  r = nf::tof::silenceSensor(&p);
  check(!r.found && c.waited_ms < 100, "H4 something else on the bus is left alone, in ms", c.waited_ms);
  c = Chip(); c.there = false;
  r = nf::tof::silenceSensor(&p);
  check(!r.found && c.waited_ms < 100, "H4 a missing sensor costs no time, in ms", c.waited_ms);
  printf("%d of %d checks passed\n", checks - failed, checks);
  return failed != 0;
}
