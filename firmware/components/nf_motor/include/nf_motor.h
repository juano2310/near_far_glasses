// Near Far: two STSPIN220 drivers and two 5 mm geared steppers. The motion law lives in nf_core (nf_motion.h); this
// file owns the pins, the step timer, the drivers' power-up sequence, coil release and the fault line.
#pragma once
#include <cstdint>
#include "esp_err.h"
#include "nf_motion.h"
#include "sdkconfig.h"

namespace nf::motor {

enum Side : uint8_t { kRight = 0, kLeft = 1 };        // same order as Telemetry::pos_um

struct Config {
  int8_t stck[2], dir[2], hall[2];                    // [right, left]
  int8_t stby, en_flt;
  AxisCfg axis[2];
  uint32_t release_ms = 120;                          // coils off this long after the last step. The screw holds itself
  uint32_t wave_hz = 1000;                            // Rev B: square wave at the liquid crystal cells
  bool hall_active_low = true;                        // DRV5032FA: output low when it sees the magnet
};

enum class Power : uint8_t { kStandby = 0, kReleased = 1, kDriving = 2, kFault = 3 };

struct Status {
  Power power;
  AxisState axis[2];
  bool stall[2], hall[2];
  float mm[2];
  uint32_t faults;                                    // times a driver pulled EN/FAULT low, however short
  uint32_t steps[2];
  uint32_t isr_max_cycles;
};

esp_err_t init(const Config& c);                      // drivers stay in standby
esp_err_t wake();                                     // standby -> mode latch -> released
void sleep();                                         // parks on an electrical zero, then standby
bool moveTo(Side s, float mm);
bool moveBoth(float right_mm, float left_mm);
bool jog(Side s, int32_t usteps);
bool home(int side = -1);                             // -1 = both
void stop();
void setPosition(Side s, float mm);
esp_err_t configure(const AxisCfg& right, const AxisCfg& left);   // forgets home
Axis& axis(Side s);
bool ready();                                         // both homed, no fault
bool busy();
Status status();
void clearFault();
void poll();                                          // 100 Hz, from one task
void panicOff();
#if CONFIG_NF_FRAME_REVB
bool nearOn();                                        // the cells are driven
esp_err_t setWave(uint32_t hz);
#endif
bool hallRaw(Side s);
#if CONFIG_NF_FAKE_SENSORS
void setFakeHall(bool (*f)(int side, float mm_true));
void fakeSlip(int side, float mm);                    // the pretend carriage jumps, the step count does not know
void fakeFault();                                     // one short dip of EN/FAULT
#endif

}  // namespace nf::motor
