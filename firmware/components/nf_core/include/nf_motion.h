// Near Far: one lens slider. Trapezoid step generator for a timer ISR (integer maths only), backlash take-up,
// homing on a slow hall switch, soft limits, stall suspicion.
//   ISR, tick_hz:     Pulse p = axis.tick();  set DIR first, then pulse STCK if p.step
//   Task, ~100 Hz:    axis.poll(now_us, hall_active);
//   Anyone:           axis.moveTo(mm)
#pragma once
#include <atomic>
#include <cstdint>

namespace nf {

struct AxisCfg {
  // Mechanics. The slider's pitch and gear are unknown until measured, so everything derives from these.
  float full_steps = 20, gear = 20, pitch_mm = 0.5f;   // per motor rev, reduction, mm per screw rev
  uint8_t micro = 8;                                   // 8, 16, 64, 256 (STSPIN220 mode strap)
  uint32_t tick_hz = 20000;
  float pps_max = 1000, pps_start = 150;               // full steps/s: cruise, and the speed it can start from
  float pps_s = 12000;                                 // full steps/s^2
  float backlash_mm = 0.06f;
  float min_mm = -0.30f, max_mm = 3.30f;               // soft limits. 0 = far (0 D), + = nasal = near
  float hall_mm = 0.85f;                               // where the hall switches ON, coming from near: active below (hardware/cad/reports/hall.json)
  float hall_hyst_mm = 0.35f;                          // it lets go 0.25 mm higher; with margin, for the stall check
  float home_pps_fast = 700, home_mm_s = 0.5f;        // search speed, and the creep over the edge
  float home_travel_mm = 9.0f;                         // give up after this
  float hall_wait_ms = 80;                             // longest hall sample period, with margin
  bool  invert = false;                                // flips DIR
  float ustep_mm() const { return pitch_mm / (full_steps * gear * micro); }
};

enum class AxisState : uint8_t { kUnhomed = 0, kReady = 1, kMoving = 2, kHoming = 3, kFault = 4 };

class Axis {
 public:
  struct Pulse { bool step, dir; };
  explicit Axis(const AxisCfg& c = AxisCfg()) { configure(c); }
  void configure(const AxisCfg& c);         // stops, forgets the home position
  const AxisCfg& cfg() const { return c_; }

  Pulse tick();                             // ISR context. No floats, no division, no locks

  void moveTo(float mm);                    // clamped to the soft limits; before and during homing it is remembered
  void moveSteps(int32_t usteps);           // same in microsteps
  void jog(int32_t usteps);                 // relative, works before homing (service only)
  void home();                              // finds the hall edge; ends where moveTo last asked for (0 at first)
  void stop();                              // ramps down and stays there
  void poll(int64_t t_us, bool hall_active);
  void setPosition(float mm);               // declares where the carriage is

  AxisState state() const;
  bool  ready() const { return homed_; }
  bool  busy() const { return h_ != H::kIdle || v_ != 0 || pos_ != target_.load(std::memory_order_relaxed); }
  bool  stallSuspect() const { return stall_; }
  void  clearStall() { stall_ = false; bad_since_ = 0; }
  int32_t position() const { return pos_; }          // microsteps, carriage side of the backlash
  float mm() const { return pos_ * c_.ustep_mm(); }
  float speedMmS() const;
  float moveTime(float mm) const;           // predicted seconds for a move of this length, no backlash

 private:
  enum class H : uint8_t { kIdle, kLeave, kSeek, kBack, kCreep, kRetreat, kApproach, kWait };
  void raw(int32_t t) { target_.store(t, std::memory_order_relaxed); }
  void setSpeed(float pps);
  void homed(int32_t edge);
  int32_t us(float mm) const;
  int32_t clamp(int32_t p) const { return p < lo_ ? lo_ : p > hi_ ? hi_ : p; }
  AxisCfg c_;
  std::atomic<int32_t> target_{0};
  volatile int32_t pos_ = 0;                // carriage position. Written by the ISR (and by the task while stopped)
  volatile uint32_t v_ = 0;                 // microsteps per tick, Q32
  volatile uint32_t vmax_ = 0;
  uint32_t vmin_ = 0, acc_ = 0, phase_ = 0, inv2a_ = 0;
  int32_t slack_ = 0, backlash_ = 0;        // slack_: motor steps the nut has already crossed inside the backlash, 0..backlash_
  int32_t lo_ = 0, hi_ = 0, want_ = 0;
  bool dir_ = true, homed_ = false, stall_ = false, fault_ = false;
  H h_ = H::kIdle;
  int32_t h_from_ = 0, h_edge_ = 0;
  int64_t h_t_ = 0, bad_since_ = 0;
};

// Two sharpness settings turn dioptres into slider millimetres.
struct OpticsCal {
  uint32_t magic = 0;
  float far_mm = 0, near_mm = 3.0f;         // carriage position at the two settings
  float far_d = 0, near_d = 2.5f;           // demand at the two settings (6 m = 0.17, 0.4 m = 2.5)
  static constexpr uint32_t kMagic = 0x4E464F31;   // "NFO1"
  bool  ok() const { return magic == kMagic; }
  float mm(float d) const { return far_mm + (d - far_d) * (near_mm - far_mm) / (near_d - far_d); }
  float dioptres(float mm) const { return far_d + (mm - far_mm) * (near_d - far_d) / (near_mm - far_mm); }
};

}  // namespace nf
