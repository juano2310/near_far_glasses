// The text side of the protocol: one line in, one reply out. The same table serves USB, BLE and the emulator's UART.
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "app.h"
#include "board.h"
#include "board_pins.h"
#include "esp_app_desc.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nf_cam.h"
#include "nf_ir.h"
#include "nf_link.h"
#include "nf_motor.h"
#include "nf_tof.h"
#include "sdkconfig.h"
#include "settings.h"
#if CONFIG_NF_FAKE_SENSORS
#include "nf_fake.h"
static constexpr bool kFake = true;
#else
static constexpr bool kFake = false;
#endif

namespace app {
namespace {

using namespace nf;

struct Out {                                       // collects one reply
  char b[3600]; size_t n = 0; bool ok = true;
  void put(const char* fmt, ...) __attribute__((format(printf, 2, 3))) {
    va_list a; va_start(a, fmt);
    const int k = vsnprintf(b + n, sizeof b - n, fmt, a);
    va_end(a);
    if (k > 0) n = n + size_t(k) < sizeof b ? n + size_t(k) : sizeof b - 1;
  }
  void fail(const char* why) { ok = false; put("%s", why); }
};
struct Args {
  int n = 0; char* v[8] = {}; link::Port from;
  const char* s(int i) const { return i < n ? v[i] : ""; }
  bool is(int i, const char* t) const { return i < n && !strcasecmp(v[i], t); }
  bool num(int i, float& f) const { if (i >= n) return false; char* e; f = strtof(v[i], &e); return e != v[i] && !*e && std::isfinite(f); }
  float num(int i, float def, float lo, float hi) const { float f; if (!num(i, f)) f = def; return f < lo ? lo : f > hi ? hi : f; }
};
const char* const kEye[] = {"left", "right"};
int eyeArg(const Args& a, int i) { return a.is(i, "l") || a.is(i, "left") ? 0 : a.is(i, "r") || a.is(i, "right") ? 1 : -1; }

void applyEffects(uint8_t fx) {
  if (fx & kCam) {
    cam::Tune t;
    t.mclk_mhz = uint8_t(cfg.cam_mclk); t.low_nibble_first = cfg.cam_nib; t.pclk_inv = cfg.cam_pinv;
    t.sync = cam::Sync(cfg.cam_sync); t.ae = cam::Ae(cfg.cam_ae);
    t.exp_lines = uint16_t(cfg.cam_exp); t.exp_max = uint16_t(cfg.cam_expmax); t.again = uint8_t(cfg.cam_gain); t.ae_target = uint8_t(cfg.cam_target);
    cam::setTune(t);
  }
  if (fx & kTof) { tof::setOrient(uint8_t(cfg.tof_orient)); if (powerState() == PowerState::kActive) tof::setRate(uint8_t(cfg.tof_hz)); }
  if (fx & kMotor) { motor::configure(axisConfig(false), axisConfig(true)); motor::home(); }
  if (fx & kFocus) pipelineRefresh();
  ir::setDuty(cfg.ir_duty);
}

// ---------------------------------------------------------------- handlers

void cVer(const Args&, Out& o) {
  const esp_app_desc_t* d = esp_app_get_description();
  o.put("Near Far %s, built %s %s, IDF %s\npins from %s%s%s", d->version, d->date, d->time, d->idf_ver, PIN_MAP_SOURCE,
        kFake ? "\nFAKE SENSORS BUILD: not for glasses" : "", board::emulated() ? "\nrunning in an emulator" : "");
}

void cStatus(const Args&, Out& o) {
  const GazeState g = gazeNow(); const FusionOut f = fusionNow(); const FocusOut c = focusNow();
  const PipelineStats s = pipelineStats(); const cam::Stats cs = cam::stats(); const motor::Status m = motor::status(); const tof::Status t = tof::status();
  static const char* const ev[] = {"lost", "fixation", "saccade", "blink"}; static const char* const src[] = {"none", "vergence", "depth", "both", "hold"};
  static const char* const fs[] = {"hold", "pending", "snap", "trim", "safe"}; static const char* const lm[] = {"auto", "far", "hold", "manual"};
  o.put("%s, lens %s, battery %.2f V (%s), up %lld s\n", powerName(powerState()), lm[int(lensMode())], double(batteryNow()), docked() ? "on the dock" : board::chargeName(board::charge()), esp_timer_get_time() / 1000000);
  o.put("eyes    %s, %.0f of %.0f frames/s used, tracked %lu / %lu, %.1f + %.1f ms per frame\n", ev[int(g.event)], double(s.fps), double(cs.fps), (unsigned long)s.tracked[0], (unsigned long)s.tracked[1], double((s.track_us[0] + s.track_us[1]) / 2000), double(s.fuse_us / 1000));
  o.put("gaze    %+.1f, %+.1f deg, cell %.1f, %.1f, vergence %.2f D\n", double(g.az), double(g.el), double(g.col), double(g.row), double(g.p_verg));
  o.put("demand  %.2f D from %s (depth %.2f D), bias %+.2f D\n", double(f.add_d), src[f.source < 5 ? f.source : 0], double(f.p_tof), double(f.slip_bias));
  o.put("focus   %s, %.2f D, %lu moves, photon to command %.1f ms\n", fs[int(c.state)], double(c.lens_d), (unsigned long)c.moves, double(s.latency_us / 1000));
#if CONFIG_NF_FRAME_REVB
  o.put("lens    %s%s, %lu switches\n", motor::nearOn() ? "near" : "far", lensByHand() ? " by hand" : "", (unsigned long)m.steps[0]);
#else
  o.put("lens    right %+.2f mm, left %+.2f mm\n", double(m.mm[0]), double(m.mm[1]));
#endif
  o.put("depth   %.1f Hz, %u zones, %lu errors\n", double(t.hz), t.zones_ok, (unsigned long)t.errors);
  o.put("light   %s at %.0f %%, interlock %s\n", ir::fault() != ir::Fault::kNone ? "FAULT" : ir::lit() ? "on" : ir::enabled() ? "armed" : "off", double(ir::duty()), interlock() == Interlock::kPass ? "proven" : interlock() == Interlock::kFail ? "FAILED" : "not proven");
  o.put("step isr %.1f us max", m.isr_max_cycles / 240.0);
}

void cTasks(const Args&, Out& o) {
  const UBaseType_t cap = uxTaskGetNumberOfTasks() + 4;
  TaskStatus_t* t = static_cast<TaskStatus_t*>(malloc(cap * sizeof(TaskStatus_t)));
  if (!t) return o.fail("no memory");
  configRUN_TIME_COUNTER_TYPE total = 0;
  const UBaseType_t n = uxTaskGetSystemState(t, cap, &total);
  o.put("task             core prio  stack left  cpu\n");
  for (UBaseType_t i = 0; i < n; ++i)
    o.put("%-16s %4s %4u %8lu  %5.1f %%\n", t[i].pcTaskName, t[i].xCoreID == 0 ? "0" : t[i].xCoreID == 1 ? "1" : "-", unsigned(t[i].uxCurrentPriority), (unsigned long)t[i].usStackHighWaterMark, total ? 100.0 * double(t[i].ulRunTimeCounter) / double(total) : 0);
  free(t);
  o.put("eye pictures: %u of 2 in internal RAM. Tracker state: 2 x %u bytes\n", cam::stats().internal_buffers, unsigned(sizeof(EyeTracker)));
  o.put("heap: %u internal, %u psram, largest internal block %u", unsigned(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)), unsigned(heap_caps_get_free_size(MALLOC_CAP_SPIRAM)), unsigned(heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL)));
}

void cGet(const Args& a, Out& o) {
  int n; const Param* p = params(n);
  if (a.n == 1) {
    for (int i = 0; i < n; ++i) o.put("%s = %g%s\n", p[i].name, double(value(p[i])), value(p[i]) == p[i].def ? "" : " *");
    o.put("* changed. `get <name>` explains one");
    return;
  }
  const Param* q = findParam(a.v[1]);
  if (!q) return o.fail("no such setting");
  o.put("%s = %g (%g to %g, default %g): %s%s", q->name, double(value(*q)), double(q->min), double(q->max), double(q->def), q->help, q->effect & kReboot ? ". Needs `save` and `reboot`" : "");
}
void cSet(const Args& a, Out& o) {
  float v;
  if (a.n != 3 || !a.num(2, v)) return o.fail("set <name> <number>");
  const Param* q = findParam(a.v[1]);
  if (!q) return o.fail("no such setting");
  if (!setParam(*q, v)) { o.ok = false; o.put("%s takes %g to %g", q->name, double(q->min), double(q->max)); return; }
  applyEffects(q->effect);
  o.put("%s = %g, `save` keeps it", q->name, double(value(*q)));
  if (q->effect & kMotor) {
    const AxisCfg x = axisConfig(false);
    const float top = 0.98f * float(x.tick_hz) / x.micro;             // the step timer runs at 20 kHz, whatever the slider could do
    if (x.pps_max > top) o.put("\nlimited to %.0f full steps/s by 1/%u steps", double(top), x.micro);
  }
}
void cSave(const Args&, Out& o) { const esp_err_t e = saveSettings(); if (e != ESP_OK) o.fail(esp_err_to_name(e)); else o.put("saved"); }
void cDefaults(const Args& a, Out& o) {
  const bool all = a.is(1, "all");
  if (factoryReset(all) != ESP_OK) return o.fail("flash error");
  applyEffects(kCam | kTof | kMotor | kFocus);
  o.put("settings back to default%s", all ? ", calibrations erased" : ", calibrations kept");
}

void cStream(const Args& a, Out& o) {
  static int every = 0, scale = 4, mask = 3; static bool depth = false;
  if (a.is(1, "eye")) {
    if (a.is(2, "off")) every = 0;
    else {
      mask = a.is(2, "l") ? 1 : a.is(2, "r") ? 2 : 3;
      const float fps = a.num(3, 5, 0.2f, 30);
      every = int(30 / fps + 0.5f); if (every < 1) every = 1;
      scale = int(a.num(4, 4, 2, 4)) == 2 ? 2 : 4;
    }
  } else if (a.is(1, "depth")) depth = !a.is(2, "off");
  else if (a.is(1, "tele")) { const float hz = a.num(2, 30, 1, 60); cfg.tele_div = int(60 / hz + 0.5f); }
  else if (a.is(1, "off")) { every = 0; depth = false; }
  else return o.fail("stream eye l|r|both|off [fps] [2|4], stream depth [off], stream tele <hz>, stream off");
  setStreams(every, scale, mask, depth);
  if ((every || depth) && powerState() != PowerState::kActive) powerWake("stream");
  o.put("eye pictures %s, depth %s, telemetry %ld Hz", every ? "on" : "off", depth ? "on" : "off", long(60 / cfg.tele_div));
}

void cMode(const Args& a, Out& o) {
  if (a.is(1, "auto")) setLensMode(LensMode::kAuto);
  else if (a.is(1, "far")) setLensMode(LensMode::kFar);
  else if (a.is(1, "hold")) setLensMode(LensMode::kHold);
  else if (a.is(1, "ours") || a.is(1, "list")) { cfg.list_mode = a.is(1, "list"); pipelineRefresh(); }
  else return o.fail("mode auto|far|hold, mode ours|list");
  o.put("ok");
}
#if CONFIG_NF_FRAME_REVB
void cFlip(const Args&, Out& o) { lensFlip(); o.put("%s", lensNear() ? "near" : "far"); }
#endif
void cLens(const Args& a, Out& o) {
  float v, w;
  if (a.is(1, "mm")) {
    if (!a.num(2, v)) return o.fail("lens mm <right> [left]");
    if (!a.num(3, w)) w = v;
    if (!lensToMm(v, w)) return o.fail("not homed");
  } else if (a.num(1, v)) { if (!lensTo(v)) return o.fail("not homed"); }
  else return o.fail("lens <dioptres>, lens mm <right> [left]. `mode auto` gives the lens back to the eyes");
  vTaskDelay(pdMS_TO_TICKS(20));
  while (motor::busy()) vTaskDelay(pdMS_TO_TICKS(5));
  const motor::Status m = motor::status();
  o.put("right %+.3f mm, left %+.3f mm", double(m.mm[0]), double(m.mm[1]));
}

[[maybe_unused]] void waitHome() { for (int i = 0; i < 1200; ++i) { vTaskDelay(pdMS_TO_TICKS(10)); const motor::Status m = motor::status(); if (m.power == motor::Power::kFault || (m.axis[0] != AxisState::kHoming && m.axis[1] != AxisState::kHoming)) break; } }
#if CONFIG_NF_FRAME_REVB
void cMotor(const Args& a, Out& o) {
  static const char* const pn[] = {"standby", "far, no current", "near, wave on", "FAULT"};
  if (a.is(1, "wake")) motor::wake();
  else if (a.is(1, "sleep")) motor::sleep();
  else if (a.is(1, "stop")) motor::stop();
  else if (a.is(1, "clear")) motor::clearFault();
  else if (a.n > 1) return o.fail("motor wake|sleep|stop|clear");
  const motor::Status m = motor::status();
  o.put("lens driver %s, %lu Hz, %lu switches, %lu faults\n", pn[int(m.power)], (unsigned long)cfg.lc_hz, (unsigned long)m.steps[0], (unsigned long)m.faults);
}
#else
void cMotor(const Args& a, Out& o) {
  static const char* const an[] = {"not homed", "homed", "moving", "homing", "FAULT"}; static const char* const pn[] = {"standby", "coils off", "coils on", "FAULT"};
  if (a.is(1, "home")) {
    motor::wake();
    if (!motor::home(a.n > 2 ? (eyeArg(a, 2) == 1 ? 0 : 1) : -1)) return o.fail("driver fault: `motor clear`");
    waitHome();
  } else if (a.is(1, "jog")) {
    const int e = eyeArg(a, 2); float k;
    if (e < 0 || !a.num(3, k) || std::fabs(k) > 100000) return o.fail("motor jog l|r <microsteps>. Works before homing, no limits: watch the carriage");
    motor::wake();
    if (!motor::jog(e ? motor::kRight : motor::kLeft, int32_t(k))) return o.fail("driver fault: `motor clear`");
    while (motor::busy()) vTaskDelay(pdMS_TO_TICKS(5));
  } else if (a.is(1, "wake")) motor::wake();
  else if (a.is(1, "sleep")) motor::sleep();
  else if (a.is(1, "stop")) motor::stop();
  else if (a.is(1, "clear")) motor::clearFault();
  else if (a.n > 1) return o.fail("motor home [l|r], motor jog l|r <n>, motor wake|sleep|stop|clear");
  const motor::Status m = motor::status();
  o.put("drivers %s, %lu faults\n", pn[int(m.power)], (unsigned long)m.faults);
  for (int i = 0; i < 2; ++i) o.put("%-5s %s, %+.3f mm, %lu steps since start, hall %s%s\n", kEye[!i], an[int(m.axis[i])], double(m.mm[i]), (unsigned long)m.steps[i], m.hall[i] ? "sees magnet" : "clear", m.stall[i] ? ", STALL suspected" : "");
}
#endif

void cHall(const Args& a, Out& o) {
  const int64_t end = esp_timer_get_time() + int64_t(a.num(2, 10, 1, 60) * 1e6f);
  if (!a.is(1, "watch")) { o.put("right %s, left %s", motor::hallRaw(motor::kRight) ? "sees magnet" : "clear", motor::hallRaw(motor::kLeft) ? "sees magnet" : "clear"); return; }
  int last = -1, changes = -1;
  while (esp_timer_get_time() < end) {
    const int s = motor::hallRaw(motor::kRight) | motor::hallRaw(motor::kLeft) << 1;
    if (s != last) { ++changes; last = s; ESP_LOGI("hall", "right %s   left %s", s & 1 ? "MAGNET" : "clear ", s & 2 ? "MAGNET" : "clear "); }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
  o.put("%d changes", changes);
}

void art(const cam::Frame& f, Out& o) {              // a picture for people without a viewer, 64 x 24
  static const char ramp[] = " .:-=+*#%@";
  for (int r = 0; r < 24; ++r) {
    for (int c = 0; c < 64; ++c) {
      uint32_t s = 0;
      for (int y = 0; y < 10; y += 3) for (int x = 0; x < 5; ++x) s += f.px[(r * 10 + y) * cam::kImgW + c * 5 + x];
      const uint32_t v = s / 20;
      o.put("%c", ramp[v * 9 / 255]);
    }
    o.put("\n");
  }
}
void cCam(const Args& a, Out& o) {
  const int e = eyeArg(a, 2);
  if (a.is(1, "grab")) {
    if (e < 0) return o.fail("cam grab l|r");
    powerHold(true);
    if (powerState() != PowerState::kActive) powerWake("grab");
    static bool art_on; art_on = link::isText(a.from);
    // The eye task owns the frames. Ask it for one picture and take the numbers from the statistics
    if (!art_on) { setStreams(1, 2, 1 << e, false); vTaskDelay(pdMS_TO_TICKS(150)); setStreams(0, 4, 3, false); }
    else {
      cam::Frame f; bool got = false;
      // The eye task waits for the same pictures. A queue serves the highest priority first, so go above it for a moment
      const UBaseType_t mine = uxTaskPriorityGet(nullptr);
      vTaskPrioritySet(nullptr, 16);
      for (int i = 0; i < 40 && !got; ++i) if (cam::take(f, 100)) { if (f.right == bool(e)) { art(f, o); got = true; } cam::give(f); }
      vTaskPrioritySet(nullptr, mine);
      if (!got) { powerHold(false); return o.fail("no frame"); }
    }
    powerHold(false);
    const cam::Stats s = cam::stats();
    o.put("%s: %lu frames, mean %.0f, exposure %u lines, gain %ux", kEye[e], (unsigned long)s.eye[e].frames, double(s.eye[e].mean), s.eye[e].exp_lines, 1u << s.eye[e].gain);
  } else if (a.is(1, "measure")) {
    if (e < 0) return o.fail("cam measure l|r");
    powerHold(true);
    cam::Measured m; const esp_err_t r = cam::measure(e, m);
    powerHold(false);
    o.put("MCLK %.2f MHz (want %d)\n", double(m.mclk_mhz), cam::tune().mclk_mhz);
    if (r != ESP_OK) o.fail(r == ESP_ERR_NOT_FOUND ? "camera does not answer on I2C" : esp_err_to_name(r));
    else o.put("PCLK %.2f MHz (want %.0f), %d per line (want %d)\nframes %.2f per second (want 60.1), %d lines (want %d), FVLD high %.0f %% (want 94)", double(m.pclk_mhz), cam::tune().mclk_mhz / 2.0, m.pclk_per_line, cam::kWinW * 2, double(m.fps), m.lines_per_frame, cam::kWinH, double(m.fvld_high_pct));
    if (powerState() == PowerState::kActive) cam::start(60);
  } else if (a.is(1, "tune")) {
    if (e < 0) return o.fail("cam tune l|r, with the camera looking at something sharp");
    cam::TuneResult r;
    powerHold(true);
    const esp_err_t q = cam::autotune(e, r);
    powerHold(false);
    if (q != ESP_OK) return o.fail("camera not present");
    o.put("roughness        high first   low first\nPCLK as is     %10lu  %10lu\nPCLK inverted  %10lu  %10lu\n", (unsigned long)r.rough[0][0], (unsigned long)r.rough[0][1], (unsigned long)r.rough[1][0], (unsigned long)r.rough[1][1]);
    if (r.ok) { cfg.cam_nib = r.low_first; cfg.cam_pinv = r.pclk_inv; o.put("%s nibble first, PCLK %s, margin %.1f. `save` keeps it", r.low_first ? "low" : "high", r.pclk_inv ? "inverted" : "as is", double(r.margin)); }
    else o.fail("no clear winner: point the camera at a sharp, well lit scene");
    if (powerState() == PowerState::kActive) cam::start(60);
  } else if (a.is(1, "orient")) {
    if (e < 0) return o.fail("cam orient l|r, worn, with that eye open");
    powerHold(true);
    if (powerState() != PowerState::kActive) powerWake("orient");
    float s[8]; int best; bool sure;
    const bool got = eyeOrient(e, s, best, sure);
    powerHold(false);
    if (!got) return o.fail("no pictures of an eye");
    o.put("fit by orientation:");
    for (float v : s) o.put(" %.2f", double(v));
    if (!sure) { o.ok = false; o.put("\nno clear winner. Look straight ahead with the eye wide open"); return; }
    (e ? cfg.cam_or_r : cfg.cam_or_l) = best;
    pipelineRefresh();
    o.put("\n%s eye: orientation %d. `save` keeps it", kEye[e], best);
  } else if (a.is(1, "pattern")) {
    const esp_err_t r = cam::setTestPattern(uint8_t(a.num(2, 1, 0, 2)));
    if (r != ESP_OK) return o.fail("no camera");
    o.put("test pattern %s", a.is(2, "0") ? "off" : a.is(2, "2") ? "walking one" : "colour bar");
  } else if (a.is(1, "reg")) {
    float ad = 0, v = -1; uint8_t got = 0;
    if (e < 0 || a.n < 4) return o.fail("cam reg l|r <address> [value], hex with 0x");
    ad = float(strtol(a.v[3], nullptr, 0)); if (a.n > 4) v = float(strtol(a.v[4], nullptr, 0));
    const esp_err_t r = cam::reg(e, uint16_t(ad), int(v), got);
    if (r != ESP_OK) return o.fail(esp_err_to_name(r));
    o.put("0x%04X = 0x%02X", unsigned(ad), got);
  } else if (a.is(1, "probe")) { if (cam::reprobe() != ESP_OK) return o.fail("no camera answers"); o.put("left %s, right %s", cam::present(false) ? "ok" : "absent", cam::present(true) ? "ok" : "absent"); }
  else if (a.n > 1) o.fail("cam [grab|measure|tune|orient|reg] l|r, cam pattern 0|1|2, cam probe");
  else {
    const cam::Stats s = cam::stats();
    o.put("%.1f frames/s, period %ld us, phase %+ld us, %lu skipped, %lu resyncs, %lu restarts for one eye\n", double(s.fps), long(s.period_us), long(s.phase_us), (unsigned long)s.skipped, (unsigned long)s.resyncs, (unsigned long)s.kicks);
    for (int i = 0; i < 2; ++i) { const cam::EyeStats& q = s.eye[i]; o.put("%-5s id %04X, %lu frames, %lu short, %lu silent, %lu overrun, last %lu of %d chunks, mean %.0f, %u lines, %ux\n", kEye[i], q.model, (unsigned long)q.frames, (unsigned long)q.shorts, (unsigned long)q.timeouts, (unsigned long)q.overruns, (unsigned long)q.last_chunks, cam::kChunksPerFrame, double(q.mean), q.exp_lines, 1u << q.gain); }
  }
}

void cIr(const Args& a, Out& o) {
  float v;
  if (a.is(1, "duty") && a.num(2, v)) { const Param* q = findParam("ir.duty"); if (!setParam(*q, v)) return o.fail("5 to 60"); ir::setDuty(cfg.ir_duty); }
  else if (a.is(1, "off")) ir::enable(false);
  else if (a.is(1, "on")) { ir::enable(true); if (!ir::enabled()) return o.fail("refused: a fault is latched. `ir clear` after finding out why"); }
  else if (a.is(1, "clear")) { ir::clearFault(); ir::enable(powerState() == PowerState::kActive); }
  else if (a.is(1, "test")) {                         // LEDs without a camera, for a phone camera or a photodiode. Not on a face
    const int64_t end = esp_timer_get_time() + int64_t(a.num(2, 3, 0.1f, 10) * 1e6f);
    {
      cam::Claim job;                                  // or power control would start the cameras again
      cam::stop();
      ir::enable(true);
      while (esp_timer_get_time() < end) { ir::burst(20000000); vTaskDelay(pdMS_TO_TICKS(16)); }
      ir::enable(false);
    }
    if (powerState() == PowerState::kActive) { ir::enable(true); cam::start(60); }
  } else if (a.is(1, "interlock")) {
    float x, y, z; const Interlock r = irInterlockTest(&x, &y, &z);
    o.ok = r != Interlock::kFail;
    o.put("%s. Picture lit %.0f, dark %.0f, pin stuck high %.0f", r == Interlock::kPass ? "works" : r == Interlock::kFail ? "FAILED, do not wear" : "not proven", double(x), double(y), double(z));
    return;
  } else if (a.n > 1) return o.fail("ir duty <5..60>, ir on|off|clear, ir test [seconds], ir interlock");
  o.put("%s, duty %.0f %%, fault %d", ir::enabled() ? "on while a camera exposes" : "off", double(ir::duty()), int(ir::fault()));
}

void cTof(const Args& a, Out& o) {
  if (a.n > 1 && !a.is(1, "once")) return o.fail("tof [once]");
  if (a.is(1, "once") && powerState() == PowerState::kActive) { const uint32_t s = tof::sequence(); for (int i = 0; i < 60 && tof::sequence() == s; ++i) vTaskDelay(pdMS_TO_TICKS(10)); }
  TofFrame f;
  const tof::Status s = tof::status();
  static const char* const tn[] = {"no answer at 0x29", "loading", "ranging", "paused", "error"};
  if (!tof::latest(f)) { o.ok = false; o.put("no frame: %s", tn[int(s.state)]); return; }
  o.put("mm, as the wearer sees it: up is up, right is right. ~ = half sure, nearest target first\n");
  for (int r = 0; r < 8; ++r) { for (int c = 7; c >= 0; --c) { const int i = r * 8 + c; if (f.ok[i][0]) o.put("%5u%c", f.mm[i][0], f.ok[i][0] == 2 ? '~' : ' '); else o.put("    . "); } o.put("\n"); }
  o.put("%s, %.1f Hz, %lu frames, %lu errors, %lu without INT, firmware upload %u ms", tn[int(s.state)], double(s.hz), (unsigned long)s.frames, (unsigned long)s.errors, (unsigned long)s.late, s.load_ms);
}

void cCal(const Args& a, Out& o) {
  float v;
  if (a.is(1, "eye")) {
    if (a.is(2, "next") || a.is(2, "capture")) { if (!calEyeCapture()) return o.fail("not running"); }
    else if (a.is(2, "stop") || a.is(2, "abort")) calAbort();
    else if (a.is(2, "clear")) { gaze_cal = {}; saveGaze(); pipelineRefresh(); }
    else if (a.n == 2 || a.num(2, v)) { if (!calEyeStart(a.num(2, 3, 2, 100))) return o.fail("the far mark must be 2 m away or more"); }
    else return o.fail("cal eye [metres to the far mark], cal eye next|stop|clear");
    char b[200]; calStatus(b, sizeof b); o.put("%s", b);
  } else if (a.is(1, "far") || a.is(1, "near")) {
    const bool near = a.is(1, "near");
    const float d = a.num(2, near ? 2.5f : 0.17f, 0, 5);
    if (!calOptics(near, d)) return o.fail("refused: not homed, or the two settings are less than 1 D or 0.8 mm apart");
    o.put("%s set at %.2f D. %s", near ? "near" : "far", double(d), optics_cal.ok() ? "Optics calibration stored" : "Now the other one");
  } else {
    char b[200]; calStatus(b, sizeof b);
    o.put("%s\noptics: %.2f D at %+.2f mm, %.2f D at %+.2f mm%s", b, double(optics_cal.far_d), double(optics_cal.far_mm), double(optics_cal.near_d), double(optics_cal.near_mm), optics_cal.ok() ? "" : " (design values, never calibrated)");
    if (a.n > 1) o.ok = false;
  }
}

void cBle(const Args& a, Out& o) {
  if (a.is(1, "pair")) { if (a.from == link::kBle) return o.fail("only over USB, or with the button"); link::blePairing(60); }
  else if (a.is(1, "forget")) link::bleForget();
  else if (a.n > 1) return o.fail("ble pair, ble forget");
  const link::BleStatus b = link::ble();
  o.put("%s, %s, %u bonds, MTU %u, interval %.2f ms, pairing %s, %lu frames dropped", b.up ? "up" : "off", b.connected ? (b.bonded ? "bonded peer connected" : "stranger connected, locked out") : "nobody connected", b.bonds, b.mtu, b.itvl_us10 / 100.0, b.pairing_open ? "OPEN" : "closed", (unsigned long)link::dropped(link::kBle));
}

void cBat(const Args& a, Out& o) {
  float v;
  if (a.is(1, "cal") && a.num(2, v)) {
    const float raw = board::batteryRaw();
    if (raw < 0.5f || v < 3 || v > 4.4f) return o.fail("need 3 to 4.4 V from a meter, and a reading at the pin");
    if (!setParam(*findParam("bat.div"), v / raw)) return o.fail("that ratio cannot be right");
    saveSettings();
  }
  o.put("%.3f V at the cell, %.3f V at the pin, %d %%, %s", double(board::battery()), double(board::batteryRaw()), board::batteryPercent(board::battery()), board::chargeName(board::charge()));
}

void cSelftest(const Args& a, Out& o) { powerHold(true); o.ok = selftest(o.b, sizeof o.b, a.is(1, "full")); o.n = strlen(o.b); powerHold(false); }
void cBench(const Args&, Out& o) { powerHold(true); o.ok = bench(o.b, sizeof o.b); o.n = strlen(o.b); powerHold(false); }
void cPins(const Args&, Out& o) { board::printPins(); o.put("from %s", PIN_MAP_SOURCE); }
void cActive(const Args&, Out& o) {
  if (powerState() == PowerState::kSafe) { powerRestart(); o.put("starting afresh"); return; }
  powerWake("command"); o.put("waking");
}
void cHold(const Args& a, Out& o) { static bool on = false; if (on == a.is(1, "off")) { on = !on; powerHold(on); } if (!a.is(1, "off")) powerWake("hold"); o.put("idling %s", a.is(1, "off") ? "allowed" : "stopped until `hold off`"); }
void cSleep(const Args&, Out& o) { powerSleep(); o.put("going to sleep, the button wakes"); }
void cReboot(const Args&, Out&) { link::flush(100); motor::sleep(); esp_restart(); }
void cText(const Args& a, Out& o) { link::setText(a.from, !a.is(1, "off")); o.put("%s", a.is(1, "off") ? "frames" : "plain text"); }
void cLog(const Args& a, Out& o) { const int l = int(a.num(1, 3, 0, 4)); esp_log_level_set("*", esp_log_level_t(l)); o.put("log level %d", l); }
#if CONFIG_NF_FAKE_SENSORS
void cFake(const Args& a, Out& o) {
  if (a.is(1, "cal")) {                              // the pretend wearer goes through the five looks, like a person would
    if (!calEyeStart(3)) return o.fail("refused");
    static const char* const at[] = {"cal1", "cal2", "cal3", "cal4", "cal5"};
    for (int k = 0, t = 0; k < 5 && calRunning() && t < 3000; ++k) {
      fake::play(at[k]);
      while (calRunning() && calPoint() == k && t++ < 3000) vTaskDelay(pdMS_TO_TICKS(10));
    }
    fake::script(true);
    char b[200]; calStatus(b, sizeof b); o.put("%s", b); o.ok = gaze_cal.ok();
    return;
  }
  // Faults to order, for tools/qemu_regress.py
  float v;
  if (a.is(1, "click")) { board::fakePress(int(a.num(2, 100, 10, 10000))); o.put("pressed"); return; }
  // For the next start: so many resets in a row, and what safe mode had begun and finished by then. By way of the flash,
  // because QEMU's step timer does not survive a reset, and the test starts a new emulator instead
  if (a.is(1, "crash")) {
    board::fakeCrashes(int(a.num(2, 3, 0, 9)), uint32_t(a.num(3, 0, 0, 255)), uint32_t(a.num(4, 0, 0, 255)));
    o.put("noted for the next start"); return;
  }
  if (a.is(1, "slip")) { const int e = eyeArg(a, 2); if (e < 0 || !a.num(3, v)) return o.fail("fake slip l|r <mm>"); motor::fakeSlip(e ? motor::kRight : motor::kLeft, v); o.put("slipped"); return; }
  if (a.is(1, "fault")) { motor::fakeFault(); o.put("a dip on EN/FAULT"); return; }
  if (a.is(1, "sulk")) { cam::fakeSulk(eyeArg(a, 2)); o.put("silent until restarted"); return; }
  if (a.is(1, "race")) {                             // two interlock tests at once, so many ms apart
    static std::atomic<int> second, apart; second = -1; apart = int(a.num(2, 50, 1, 1000));
    auto other = [](void*) { float x, y, z; vTaskDelay(pdMS_TO_TICKS(int(apart))); second = int(irInterlockTest(&x, &y, &z)); vTaskDelete(nullptr); };
    xTaskCreatePinnedToCore(other, "race", 4096, nullptr, 6, nullptr, 0);
    float x, y, z; const int first = int(irInterlockTest(&x, &y, &z));
    while (second < 0) vTaskDelay(pdMS_TO_TICKS(10));
    o.ok = first != int(Interlock::kFail) && second != int(Interlock::kFail);
    o.put("race: %d and %d, light %s", first, int(second), ir::enabled() ? "armed" : "off"); return;
  }
  o.ok = fake::command(a.s(1), a.s(2), o.b, sizeof o.b); o.n = strlen(o.b); }
#endif
void cHelp(const Args& a, Out& o);

struct Cmd { const char* name; void (*fn)(const Args&, Out&); const char* help; };
const Cmd kCmds[] = {
    {"help", cHelp, "this list"},
    {"ver", cVer, "firmware version"},
    {"status", cStatus, "what the glasses are doing now"},
    {"selftest", cSelftest, "[full] checks every part. full also homes and moves the lenses"},
    {"get", cGet, "[name] settings"},
    {"set", cSet, "<name> <value> takes effect at once"},
    {"save", cSave, "keeps the settings"},
    {"defaults", cDefaults, "[all] factory settings. all: calibrations too"},
    {"stream", cStream, "eye l|r|both [fps] [2|4] | depth | tele <hz> | off"},
    {"mode", cMode, "auto|far|hold who drives the lens, ours|list which fusion rule"},
    {"lens", cLens, "<dioptres> or mm <right> [left]"},
#if CONFIG_NF_FRAME_REVB
    {"flip", cFlip, "near to far or back by hand, until you look into another zone"},
#endif
    {"cal", cCal, "eye [m] | eye next|stop | far [D] | near [D]"},
    {"cam", cCam, "camera bench: grab, measure, tune, orient, reg l|r, pattern, probe"},
    {"ir", cIr, "light: duty, on, off, clear, test, interlock"},
    {"tof", cTof, "[once] depth map"},
    {"motor", cMotor, "home, jog l|r <n>, wake, sleep, stop, clear"},
    {"hall", cHall, "[watch [s]] homing switches"},
    {"bat", cBat, "[cal <volts>]"},
    {"ble", cBle, "[pair|forget]"},
    {"bench", cBench, "what each step from pixels to lens costs on this CPU"},
    {"tasks", cTasks, "CPU, stacks and heap"},
    {"pins", cPins, "GPIO map"},
    {"active", cActive, "wake up from idle or safe mode"},
    {"hold", cHold, "[off] no idling, for bench work"},
    {"sleep", cSleep, "deep sleep"},
    {"reboot", cReboot, ""},
    {"text", cText, "[off] plain text on this port instead of frames"},
    {"log", cLog, "<0..4>"},
#if CONFIG_NF_FAKE_SENSORS
    {"fake", cFake, "<scene> | play | cal | list | unplug l|r|none | irstuck on|off | click [ms] | crash [resets [tried [done]]] | slip l|r <mm> | fault | sulk l|r | race [ms]"},
#endif
};
void cHelp(const Args&, Out& o) { for (const Cmd& c : kCmds) o.put("%-9s %s\n", c.name, c.help); }

}  // namespace

nf::AxisCfg axisConfig(bool left) {
  AxisCfg a;
  a.full_steps = cfg.mot_steps; a.gear = cfg.mot_gear; a.pitch_mm = cfg.mot_pitch; a.micro = uint8_t(cfg.mot_micro);
  a.pps_max = cfg.mot_pps; a.pps_start = cfg.mot_pps0; a.pps_s = cfg.mot_acc; a.backlash_mm = cfg.mot_backl;
  a.hall_mm = left ? cfg.hall_l : cfg.hall_r; a.invert = left ? cfg.inv_l : cfg.inv_r;
  return a;
}

void onLine(char* line, link::Port from) {          // command task only, so one static reply buffer is enough
  static Out* o = static_cast<Out*>(heap_caps_calloc(1, sizeof(Out), MALLOC_CAP_SPIRAM));
  if (!o) o = static_cast<Out*>(calloc(1, sizeof(Out)));
  if (!o) return;
  o->n = 0; o->ok = true; o->b[0] = 0;
  Args a; a.from = from;
  for (char* t = strtok(line, " \t"); t && a.n < 8; t = strtok(nullptr, " \t")) a.v[a.n++] = t;
  if (!a.n) return;
  for (const Cmd& c : kCmds) if (!strcasecmp(c.name, a.v[0])) { c.fn(a, *o); goto done; }
  o->ok = false; o->put("no command `%s`. `help` lists them", a.v[0]);
done:
  while (o->n && o->b[o->n - 1] == '\n') o->b[--o->n] = 0;
  link::reply(from, o->ok, o->b);
}

}  // namespace app
