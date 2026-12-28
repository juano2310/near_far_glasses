// Near Far: VL53L5CX on the bridge. 8 x 8 zones at 15 Hz, two targets per zone, nearest first.
#pragma once
#include <cstdint>
#include "driver/i2c_master.h"
#include "esp_err.h"
#include "nf_fusion.h"
#include "sdkconfig.h"

namespace nf::tof {

struct Config {
  i2c_master_bus_handle_t bus;
  int8_t lpn, intr;
  uint16_t khz = 400;            // the bus is shared with a 400 kHz camera, so 400 even though the sensor takes 1000
  uint8_t hz = 15;
  uint8_t sharpener = 20;        // per cent. Cuts the halo a near phone throws over its neighbour cells
  uint8_t orient = 0;            // see mapCell()
};

enum class State : uint8_t { kAbsent = 0, kLoading = 1, kRanging = 2, kPaused = 3, kError = 4 };

struct Status {
  State state;
  uint32_t frames, errors, restarts, late;     // late = INT did not come and polling found the frame
  float hz;
  int64_t t_last;
  uint16_t load_ms;                            // how long the sensor's own firmware took to upload
  uint8_t zones_ok;                            // zones with a usable target in the last frame
};

esp_err_t init(const Config& c);               // starts a task on core 0; the 84 kB upload runs there
bool latest(TofFrame& f);                      // newest frame. False until there is one
uint32_t sequence();
void setRate(uint8_t hz);                      // 0 = pause, sensor asleep
void setOrient(uint8_t o);
esp_err_t silence(const Config& c);            // instead of init(), for safe mode: stops a sensor that a crash left ranging. Up to 1.5 s
Status status();

// Orientation: bit 0 swaps rows and columns, then bit 1 mirrors columns, then bit 2 mirrors rows.
// 0 is ST's nominal mounting (UM2884 figure 3): zone 0 looks at the top right of the scene, and the index runs
// leftwards. Seen by the wearer that is row 0 = up, column 0 = right, which is what fusion wants.
inline int mapCell(int zone, uint8_t orient) {
  int r = zone >> 3, c = zone & 7;
  if (orient & 1) { const int t = r; r = c; c = t; }
  if (orient & 2) c = 7 - c;
  if (orient & 4) r = 7 - r;
  return r * 8 + c;
}

#if CONFIG_NF_FAKE_SENSORS
// Fills raw results as the sensor would send them: distance and status per zone and target, zone order as the chip's.
using FakeSource = bool (*)(int16_t mm[64][2], uint8_t status[64][2], uint8_t count[64]);
void setFakeSource(FakeSource f);
#endif

}  // namespace nf::tof
