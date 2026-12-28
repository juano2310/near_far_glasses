// Near Far: small decisions that have to be right and that neither a simulator nor an emulator reaches by itself: what safe
// mode may still try, who may stay on the radio, when a calibration is given up, whether the lens still owes an answer.
// No platform code, so test_core.cpp runs them.
#pragma once
#include <atomic>
#include <cstdint>

namespace nf {

// Safe mode tries each of its few actions once per run of crashes. This lives in RTC memory, which survives the crash that an
// attempt may end in, so there are no initialisers here: a constructor would forget everything at every start.
struct OnceEach {
  uint32_t tried, done;
  void clear() { tried = done = 0; }
  bool begin(uint32_t bit) { if (tried & bit) return false; tried |= bit; return true; }
  void end(uint32_t bit) { done |= bit; }
  bool interrupted(uint32_t bit) const { return (tried & ~done & bit) != 0; }
};

// Bluetooth has one connection, so a stranger must not keep it. While the pairing window is open everybody may try. After
// that an unbonded peer goes as soon as its attempt is over, or after 35 s: the stack reports a pairing timeout at 30 s, but
// it does not hang up.
constexpr int64_t kStrangerUs = 35000000;
inline bool hangUp(bool trusted, bool window_open, bool attempt_over, int64_t connected_us) {
  return !trusted && !window_open && (attempt_over || connected_us > kStrangerUs);
}

// A calibration holds the lens and keeps the glasses awake. If the wearer walks away from it, it ends: 90 s in one look, or
// 20 s without an eye to look with.
class CalWatch {
 public:
  bool expired(int64_t t, bool running, int point, bool eyes) {
    if (!running) { at_ = -1; return false; }
    if (point != at_) { at_ = point; t_point_ = t_eyes_ = t; }
    if (eyes) t_eyes_ = t;
    return t - t_point_ > 90000000 || t - t_eyes_ > 20000000;
  }
 private:
  int at_ = -1; int64_t t_point_ = 0, t_eyes_ = 0;
};

// The focus controller announces a new power once and then believes the lens is there. Said while the sliders home or
// stand by, or while somebody else has the lens, nobody acts on it. This remembers that, so that it is said again.
class LensDebt {
 public:
  void owe() { owed_ = true; }                 // any task: the lens may not be where the controller believes it is
  // One call per decision. changed: the controller has a new answer. ready: the sliders can move. mine: the automatic (or
  // the far lock) has the lens. True = send it now, then report with sent()
  bool due(bool changed, bool ready, bool mine) {
    if (changed || (ready && !was_ready_)) owed_ = true;
    was_ready_ = ready;
    return owed_ && mine && (ready || changed);
  }
  void sent(bool ok) { owed_ = !ok; }
 private:
  std::atomic<bool> owed_{false}; bool was_ready_ = false;
};

// Pictures and replies share one queue that never waits. Pictures leave this much of it to the replies.
constexpr uint32_t kReplyRoom = 4200;          // four full frames: the longest reply
inline bool pictureFits(uint32_t free_bytes, uint32_t frame) { return free_bytes >= frame + kReplyRoom; }

}  // namespace nf
