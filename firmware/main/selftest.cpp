// One table a person with a soldering iron can act on: what was checked, what came back, what to look at.
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "app.h"
#include "board.h"
#include "board_pins.h"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_psram.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nf_cam.h"
#include "nf_cam_pack.h"
#include "nf_ir.h"
#include "nf_link.h"
#include "nf_motor.h"
#include "nf_tof.h"
#include "settings.h"

namespace app {
#if CONFIG_NF_FRAME_REVB
static const char* const kDriverName = "lens driver";
#else
static const char* const kDriverName = "motor drivers";
#endif
namespace {
using namespace nf;

struct Table {
  char* out; size_t cap, n = 0; int bad = 0;
  void row(int r, const char* what, const char* fix, const char* fmt, ...) __attribute__((format(printf, 5, 6))) {
    static const char* const mark[] = {"FAIL", "ok", "warn", "skip"};
    char d[96];
    va_list a; va_start(a, fmt); vsnprintf(d, sizeof d, fmt, a); va_end(a);
    if (r == 0) ++bad;
    if (n < cap) n += size_t(snprintf(out + n, cap - n, "%-4s  %-13s %-44s %s\n", mark[r], what, d, r == 1 || r == 3 ? "" : fix));
    if (n > cap) n = cap;
  }
};
enum { kFail, kOk, kWarn, kSkip };

bool packerOk() {                                      // the unpacking maths, on this CPU, both nibble orders
  alignas(4) uint8_t nib[32], a[16], b[16];
  for (int i = 0; i < 16; ++i) { const uint8_t v = uint8_t(i * 37 + 11); nib[2 * i] = v >> 4; nib[2 * i + 1] = v & 15; }
  packLine(nib, a, 16, false); packLine(nib, b, 16, true);
  for (int i = 0; i < 16; ++i) { const uint8_t v = uint8_t(i * 37 + 11); if (a[i] != v || b[i] != uint8_t(v << 4 | v >> 4)) return false; }
  return true;
}
}  // namespace

bool selftest(char* out, size_t cap, bool full) {
  Table t{out, cap};
  esp_chip_info_t ci; esp_chip_info(&ci);
  uint32_t flash = 0; esp_flash_get_size(nullptr, &flash);
  t.row(ci.model == CHIP_ESP32S3 && flash >= 8 * 1024 * 1024 ? kOk : kFail, "processor", "wrong module, or flash not seen",
        "ESP32-S3 rev %d.%d, flash %lu MB", ci.revision / 100, ci.revision % 100, (unsigned long)(flash >> 20));
  const size_t ps = esp_psram_is_initialized() ? esp_psram_get_size() : 0;
  t.row(ps ? kOk : kWarn, "psram", "expected 2 MB. Image streaming falls back to a quarter", "%u kB", unsigned(ps / 1024));
  t.row(heap_caps_get_free_size(MALLOC_CAP_INTERNAL) > 20000 ? kOk : kWarn, "memory", "internal RAM is short: `tasks` shows who has it", "%u kB internal free, %u kB lowest", unsigned(heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024),
        unsigned(heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL) / 1024));
  t.row(board::afterCrash() || board::afterBrownout() ? kWarn : kOk, "last reset", "read the log of the crash, check the supply", "%s", board::resetCause());
  t.row(packerOk() ? kOk : kFail, "nibble packer", "compiler or CPU fault", "both orders");

  const float v = board::battery();
  if (board::emulated()) t.row(kSkip, "battery", "", "no ADC in the emulator");
  else t.row(v > cfg.bat_off && v < 4.35f ? (v > cfg.bat_low ? kOk : kWarn) : kFail, "battery", "check the divider, then `bat cal <volts>`", "%.2f V, %d %%, %s", double(v), board::batteryPercent(v), board::chargeName(board::charge()));

#if !CONFIG_NF_FAKE_SENSORS
  for (int b = 0; b < 2; ++b) {
    const int s = board::linesStuck(b);
    t.row(s ? kFail : kOk, b ? "i2c left" : "i2c right", "pull-ups missing, J1 not seated, or a chip without power", "SDA %s, SCL %s", s & 1 ? "LOW" : "high", s & 2 ? "LOW" : "high");
  }
#endif
  const cam::Stats cs = cam::stats();
  for (int e = 1; e >= 0; --e) {
    const cam::EyeStats& q = cs.eye[e];
    const char* name = e ? "camera right" : "camera left";
    if (!q.present) { t.row(kFail, name, "tail seated? V28 and V15 up? MCLK at the module?", "no answer at 0x24 (id 0x%04X)", q.model); continue; }
    if (!cs.running) { t.row(kWarn, name, "`active`, then again", "answers, not streaming"); continue; }
    const bool flows = q.frames > 0 && esp_timer_get_time() - cs.last_frame_us < 500000;
    t.row(!flows ? kFail : q.shorts + q.overruns + q.timeouts > q.frames / 20 ? kWarn : kOk, name, flows ? "`cam measure` and `cam tune`" : "ID is fine, so I2C and power are: check PCLK, LVLD, FVLD. `cam measure`",
          "%lu frames, %lu short, %lu late, mean %.0f", (unsigned long)q.frames, (unsigned long)q.shorts, (unsigned long)(q.overruns + q.timeouts), double(q.mean));
  }
#if !CONFIG_NF_FAKE_SENSORS
  if (cs.eye[0].present && cs.eye[1].present && cs.running)
    t.row(abs(int(cs.phase_us)) < 600 ? kOk : kFail, "camera phase", "TRIG lines? `set cam.sync 1` starts over I2C instead", "right starts %+ld us after left, frame %ld us", long(cs.phase_us), long(cs.period_us));
#endif

  if (cs.running && ir::enabled() && (cs.eye[0].present || cs.eye[1].present)) {
    float a, b, k;
    Interlock r = interlock();
    if (full || r != Interlock::kPass) r = irInterlockTest(&a, &b, &k); else interlockLevels(&a, &b, &k);
    t.row(r == Interlock::kPass ? kOk : r == Interlock::kFail ? kFail : kWarn, "ir interlock",
          r == Interlock::kFail ? "DO NOT WEAR. Charge pump: C_P short, R_B open or FET 2 shorted" : "wear the glasses or hold a hand 3 cm behind them, then again",
          "lit %.0f, dark %.0f, pin stuck high %.0f", double(a), double(b), double(k));
  } else t.row(ir::fault() != ir::Fault::kNone ? kFail : kSkip, "ir interlock", "fault latched, see the log", "needs a camera that sees the light");

  const tof::Status ts = tof::status();
  static const char* const tn[] = {"no answer at 0x29", "loading its firmware", "ranging", "paused", "error"};
  t.row(ts.state == tof::State::kRanging || ts.state == tof::State::kPaused ? (ts.late > ts.frames / 4 + 4 ? kWarn : kOk) : ts.state == tof::State::kLoading ? kWarn : kFail, "depth sensor",
        ts.state == tof::State::kRanging ? "INT line silent, polling works" : ts.state == tof::State::kLoading ? "wait 3 s, then again" : "J1 seated? LPN high? V31 at the sensor?",
        "%s, %.1f Hz, %u of 64 zones", tn[int(ts.state)], double(ts.hz), ts.zones_ok);

  motor::Status ms = motor::status();
  if (full && ms.power != motor::Power::kFault && powerState() != PowerState::kSafe) {
    motor::wake();
    motor::home();
    for (int i = 0; i < 1000 && (motor::busy() || motor::status().axis[0] == AxisState::kHoming || motor::status().axis[1] == AxisState::kHoming); ++i) vTaskDelay(pdMS_TO_TICKS(10));
    ms = motor::status();
  }
  t.row(ms.power == motor::Power::kFault ? kFail : ms.power == motor::Power::kStandby || ms.faults ? kWarn : kOk, kDriverName, ms.power == motor::Power::kFault ? "EN/FAULT held low: short, wrong motor wiring, or no pull-up. `motor clear`" : ms.faults ? "EN/FAULT was low: VBAT at the drivers? 10 k pull-up?" : "asleep. `active` wakes them",
        "%s, %lu faults", ms.power == motor::Power::kFault ? "FAULT" : ms.power == motor::Power::kStandby ? "standby" : "awake", (unsigned long)ms.faults);
#if CONFIG_NF_FRAME_REVB
  if (full && motor::ready()) {
    const uint32_t before = ms.faults;
    const LensMode was = lensMode();
    lensTo(cfg.lc_add); vTaskDelay(pdMS_TO_TICKS(600)); lensTo(0); vTaskDelay(pdMS_TO_TICKS(50));
    setLensMode(was);
    ms = motor::status();
    t.row(ms.faults == before ? kOk : kFail, "liquid crystal", "short in a cell or in the flex. Unplug the cells and try again", "driven for 0.6 s, %lu faults. Look: near must be sharp, then far", (unsigned long)(ms.faults - before));
  } else t.row(kSkip, "liquid crystal", "`selftest full` drives it", "%s", motor::nearOn() ? "near" : "far");
#else
  static const char* const an[] = {"not homed", "homed", "moving", "homing", "FAULT"};
  for (int i = 0; i < 2; ++i) {
    const bool good = ms.axis[i] == AxisState::kReady || ms.axis[i] == AxisState::kMoving;
    t.row(good ? (ms.stall[i] ? kWarn : kOk) : full ? kFail : kWarn, i ? "slider left" : "slider right",
          full ? "magnet in the carriage? `hall watch`, then `motor jog`. Wrong way? `set mot.inv`" : "`selftest full` homes and moves",
          "%s at %+.2f mm, hall %s%s", an[int(ms.axis[i])], double(ms.mm[i]), ms.hall[i] ? "sees magnet" : "clear", ms.stall[i] ? ", STALL?" : "");
  }
  if (full && ms.axis[0] == AxisState::kReady && ms.axis[1] == AxisState::kReady) {
    // Out past the switch and back to 0.3 mm short of it: if steps were lost on the way out, the switch sees the magnet. It
    // has to come from the near side, where the output is off: from the other side the switch's hysteresis would answer
    const float want[2] = {motor::axis(motor::kRight).cfg().hall_mm, motor::axis(motor::kLeft).cfg().hall_mm};
    motor::moveBoth(want[0] + 1.3f, want[1] + 1.3f);
    while (motor::busy()) vTaskDelay(pdMS_TO_TICKS(5));
    motor::moveBoth(want[0] + 0.3f, want[1] + 0.3f);
    while (motor::busy()) vTaskDelay(pdMS_TO_TICKS(5));
    vTaskDelay(pdMS_TO_TICKS(120));
    const bool r = !motor::hallRaw(motor::kRight), l = !motor::hallRaw(motor::kLeft);
    t.row(r && l ? kOk : kFail, "steps kept", "lost steps: friction, current too low, or mot.pps too high", "right %s, left %s", r ? "clear of hall" : "on hall", l ? "clear of hall" : "on hall");
  }

#endif

  const link::BleStatus b = link::ble();
  t.row(b.up ? kOk : board::emulated() || !cfg.ble_on ? kSkip : kFail, "bluetooth", "radio did not start, see the log", "%s, %u bonds", b.up ? (b.connected ? (b.bonded ? "connected" : "stranger connected") : "advertising") : "off", b.bonds);
  t.row(gaze_cal.ok() ? kOk : kWarn, "eye cal", "`cal eye` with the glasses on", gaze_cal.ok() ? "%.2f deg, %.2f D" : "missing, nominal eye in use", double(gaze_cal.rms_cell * 5.625f), double(gaze_cal.rms_d));
  t.row(optics_cal.ok() ? kOk : kWarn, "optics cal", "`lens mm`, then `cal far` and `cal near`", optics_cal.ok() ? "%.2f mm for %.2f D" : "missing, design values in use", double(optics_cal.near_mm - optics_cal.far_mm), double(optics_cal.near_d - optics_cal.far_d));
  if (t.n < cap) snprintf(out + t.n, cap - t.n, "%s", t.bad ? "" : "all good");
  if (t.bad && t.n < cap) snprintf(out + t.n, cap - t.n, "%d failed", t.bad);
  return t.bad == 0;
}

void selftestAtBoot() {
  auto body = [](void*) {
    vTaskDelay(pdMS_TO_TICKS(4000));                    // the depth sensor needs 2 to 3 s for its firmware
    char* b = static_cast<char*>(heap_caps_malloc(3000, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (!b) b = static_cast<char*>(malloc(3000));
    if (b) {
      powerHold(true);
      selftest(b, 3000, false);
      powerHold(false);
      for (char *l = b, *e; l && *l; l = e) { e = strchr(l, '\n'); if (e) *e++ = 0; ESP_LOGI("test", "%s", l); }
      free(b);
    }
    vTaskDelete(nullptr);
  };
  xTaskCreatePinnedToCore(body, "nf_post", 5120, nullptr, 4, nullptr, 0);
}

}  // namespace app
