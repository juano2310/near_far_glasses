// Housekeeping at 20 Hz: button, battery, power states, the light's interlock, and proof that the system is healthy.
#include <atomic>
#include <cmath>
#include "app.h"
#include "board.h"
#include "board_pins.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_pm.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nf_cam.h"
#include "nf_ir.h"
#include "nf_link.h"
#include "nf_motor.h"
#include "nf_rules.h"
#include "nf_tof.h"
#include "sdkconfig.h"
#include "settings.h"

namespace app {
namespace {

using namespace nf;
const char* TAG = "power";

std::atomic<PowerState> st{PowerState::kActive};
std::atomic<bool> sleep_req{false}, wake_req{false}, testing{false};
std::atomic<int64_t> restart_at{0};
std::atomic<int> held{0};                         // a count: the end of a `selftest` must not undo a `hold`
int64_t t_state = 0, t_eyes = 0, t_peek = 0, t_batt = 0, t_dark = 0;
float vbat = 0, bias_saved = 0;
Interlock lock_state = Interlock::kUnproven;
int64_t t_lock = -20000000;
float lock_seen[3];                               // picture level: lit, dark, pin held high
bool on_dock = false, woken = false;
esp_pm_lock_handle_t cpu_lock;
int homing_tries = 0;
int64_t t_home = 0;
uint32_t depth_seq = 0;
uint16_t depth_ref[64];

int64_t now() { return esp_timer_get_time(); }
void fullSpeed(bool on) {
  static bool is = false;
  if (!cpu_lock || is == on) return;
  if (on) esp_pm_lock_acquire(cpu_lock); else esp_pm_lock_release(cpu_lock);
  is = on;
}

void look(bool on) {                               // cameras and light, always as a pair
  if (on) { ir::setDuty(cfg.ir_duty); ir::enable(lock_state != Interlock::kFail && (cam::present(false) || cam::present(true))); cam::start(60); }
  else { cam::stop(); ir::enable(false); }
}

void toActive(const char* why) {
  if (st == PowerState::kSafe) return;
  const bool was_idle = st == PowerState::kIdle;
  st = PowerState::kActive; t_state = t_eyes = now();
  fullSpeed(true);
  look(true);
  tof::setRate(uint8_t(cfg.tof_hz));
  motor::wake();
  homing_tries = 0; t_home = 0;                    // active() homes when that is needed
  link::bleSlow(false);
  if (was_idle) ESP_LOGI(TAG, "active: %s", why);
}

// Glasses nobody looks through rest at far. The slider may need seconds, and going to standby would cut the move short.
void parkFar() {
  if (motor::ready()) {
    const float mm = optics_cal.mm(cfg.far_trim);
    motor::moveBoth(mm, mm);
    // Until it is there, 30 s at most: a slider slower than 0.7 mm/s would otherwise be cut off on its way
    for (int i = 0; i < 3000 && motor::busy(); ++i) { vTaskDelay(pdMS_TO_TICKS(10)); if (i % 50 == 0) esp_task_wdt_reset(); }
  }
  motor::sleep();
}

// Homes one slider if it has to, and leaves it at far. A search that fails ends at the far stop.
bool parkOne(motor::Side i) {
  auto rest = [i](int seconds) {
    for (int k = 0; k < seconds * 100 && motor::axis(i).busy(); ++k) { vTaskDelay(pdMS_TO_TICKS(10)); if (k % 50 == 0) esp_task_wdt_reset(); }
  };
  if (!motor::axis(i).ready()) { if (!motor::home(i)) return false; rest(60); }
  const float far = optics_cal.mm(cfg.far_trim);
  if (!motor::moveTo(i, far)) return false;
  vTaskDelay(pdMS_TO_TICKS(20));
  rest(30);
  return motor::axis(i).ready() && std::fabs(motor::axis(i).mm() - far) < 0.05f;
}

// Three resets in a row, and nothing runs any more but the link. Two things do not end with a reset, though: the depth sensor
// goes on ranging, and the lenses stay where they were, near included. Each is dealt with once per run of crashes. If that is
// what crashes, the next start knows and leaves it alone. The sliders go one after the other: half the current, in case the
// resets were brown-outs. Cameras and light are off since early(): no supply, no burst.
enum : uint32_t { kOnceDepth = 1, kOnceLens = 2 };
void safeDown() {
  OnceEach& once = board::onceEach();
  auto skipped = [&](uint32_t what, const char* name) {
    ESP_LOGW(TAG, "%s: %s", name, once.interrupted(what) ? "the last try ended in a reset, left alone" : "done after the reset before");
  };
  look(false);
  if (once.begin(kOnceDepth)) {
    tof::Config c = {};
    c.bus = board::bus0(); c.lpn = PIN_TOF_LPN; c.intr = PIN_TOF_INT;
    board::cameraPower(true);                      // the bus has its pull-ups there
    const esp_err_t e = tof::silence(c);
    board::cameraPower(false);
    once.end(kOnceDepth);
    ESP_LOGW(TAG, "depth sensor: %s", e == ESP_OK ? "stopped" : e == ESP_ERR_TIMEOUT ? "was not ranging, asleep" : "does not answer");
  } else skipped(kOnceDepth, "depth sensor");
  esp_task_wdt_reset();
  if (once.begin(kOnceLens)) {
    motor::wake();
    const bool r = parkOne(motor::kRight), l = parkOne(motor::kLeft);
    motor::sleep();
    once.end(kOnceLens);
    ESP_LOGW(TAG, "lenses: right %s, left %s", r ? "at far" : "not homed, holds", l ? "at far" : "not homed, holds");
  } else skipped(kOnceLens, "lenses");
}

void toIdle(const char* why) {
  if (st != PowerState::kActive) return;
  st = PowerState::kIdle; t_state = t_peek = now();
  look(false);
  parkFar();
  tof::setRate(on_dock ? 0 : 2);
  link::bleSlow(true);
  fullSpeed(false);
  ESP_LOGI(TAG, "idle: %s", why);
}

// Something moved in front of the glasses: worth a look at the eyes before the next scheduled one.
bool sceneChanged() {
  TofFrame f;
  if (tof::sequence() == depth_seq || !tof::latest(f)) return false;
  depth_seq = tof::sequence();
  int n = 0;
  for (int i = 0; i < 64; ++i) {
    const int a = f.ok[i][0] ? f.mm[i][0] : 4000, b = depth_ref[i] ? depth_ref[i] : 4000;
    if (abs(a - b) > 0.2f * float(b)) ++n;
    depth_ref[i] = uint16_t(a);
  }
  return n >= 10;
}

// On the dock the charger gives 200 mA and tracking takes 218: with everything running the cells would never fill. So the
// glasses rest there, unless somebody is working with them.
void dockWatch() {
  static int same = 0;
  static board::Charge last = board::Charge::kNone;
  const board::Charge c = board::charge();
  same = c == last ? same + 1 : 0; last = c;
  if (same < 20 || c == board::Charge::kUnknown) return;                    // one second of the same answer
  const bool d = c != board::Charge::kNone;
  if (d != on_dock) { on_dock = d; woken = false; ESP_LOGI(TAG, "%s", d ? "on the dock" : "off the dock"); if (!d) wake_req = true; }
}

void idle() {
  const int64_t t = now();
  if (wake_req.exchange(false)) { woken = true; toActive("asked"); return; }
  if (t - t_state > int64_t(cfg.sleep_s) * 1000000 && !link::attached()) { sleep_req = true; return; }
  if (cam::stats().running && !cam::claimed()) look(false);      // a job on the bench was still busy with them when idling began
  if (on_dock) return;                             // nobody wears them there
  if (!sceneChanged() && t - t_peek < int64_t(cfg.peek_s) * 1000000) return;
  t_peek = t;
  fullSpeed(true);                                 // a first search takes about 6 M instructions: at 80 MHz most of the peek
  look(true);                                      // about nine frames: enough to say "there are eyes"
  for (int i = 0; i < 15; ++i) { vTaskDelay(pdMS_TO_TICKS(10)); if (eyesSeen(60000)) { toActive("eyes"); return; } }
  look(false);
  fullSpeed(false);
}

void active() {
  const int64_t t = now();
  wake_req = false;
  if (eyesSeen(500000) || held || calRunning()) t_eyes = t;
  // While a calibration runs the lens is nobody's and the glasses never idle. If the wearer walks away from it, end it
  static CalWatch watch;
  if (watch.expired(t, calRunning(), calPoint(), eyesSeen(500000))) { ESP_LOGW(TAG, "eye calibration given up"); calAbort(); }
  // The light goes out by itself when frames stop. If it does not, that is a fault and not a detail
  const cam::Stats c = cam::stats();
  if (!c.running && !cam::claimed() && (cam::present(false) || cam::present(true))) look(true);      // a job had them, and is done
  if (t - c.last_frame_us > 200000 && t - t_state > 500000 && !ir::pinHeld() && ir::padMoving()) {
    if (!t_dark) t_dark = t; else if (t - t_dark > 100000) ir::kill(ir::Fault::kKilled);
  } else t_dark = 0;
  // Needs a face in front of the LEDs, so it runs as soon as an eye has been seen: within a second of putting them on
  if (lock_state == Interlock::kUnproven && eyesSeen(300000) && t - t_lock > 20000000 && !calRunning() && ir::enabled()) {
    float a, b, k;
    t_lock = t;
    irInterlockTest(&a, &b, &k);
  }
  // Believed far, but the switch has not seen the magnet for a while: steps were lost and the lens may stand at near. Of all
  // position errors this is the one that matters, so look for home again.
  const motor::Status ms = motor::status();
  bool astray = false;
  for (int i = 0; i < 2; ++i) if (ms.stall[i] && !ms.hall[i] && ms.mm[i] < motor::axis(motor::Side(i)).cfg().hall_mm) astray = true;
  if ((!motor::ready() || astray) && !motor::busy() && homing_tries < 3 && t - t_home > 1000000 && ms.power == motor::Power::kReleased) {
    t_home = t;
    if (homing_tries++) ESP_LOGW(TAG, "homing again, try %d of 3", homing_tries);
    motor::home();
  }
  // Put on the dock while active: rest after five seconds. Woken there on purpose (`active`): a minute
  if (on_dock && !held && !streaming() && !calRunning() && t - t_state > (woken ? 60000000 : 5000000)) toIdle("charging");
  else if (t - t_eyes > int64_t(cfg.idle_s) * 1000000 && !(on_dock && streaming())) toIdle("no eyes");
}

// Click: lock to far, click again: automatic. Rev B: click flips near and far by hand. Double click: calibrate. 1 to 3 s: sleep. 3 s and more: pairing.
void onButton() {
  static int64_t down = 0, up = 0;
  static int clicks = 0;
  static bool told = false;
  const int64_t t = now();
  if (board::button()) {
    if (!down) { down = t; told = false; }
    if (!told && t - down > 3000000) { told = true; link::blePairing(60); ESP_LOGI(TAG, "pairing open for 60 s"); nod(2); }
    return;
  }
  if (down) {
    const int64_t len = t - down; down = 0;
    if (len > 3000000 || len < 30000) return;
    if (len > 1000000) { sleep_req = true; return; }
    ++clicks; up = t;
    return;
  }
  if (!clicks || t - up < 350000) return;
  const int n = clicks; clicks = 0;
  if (st == PowerState::kSafe) return;               // nothing to command. Holding it for a second sleeps, and a click then starts afresh
  if (st == PowerState::kIdle) { wake_req = true; return; }
  if (n == 1) {
    if (calRunning()) { calEyeCapture(); return; }
#if CONFIG_NF_FRAME_REVB
    lensFlip();                                    // the change is its own answer, no nod
    ESP_LOGI(TAG, "lens to %s by hand", lensNear() ? "near" : "far");
#else
    setLensMode(lensMode() == LensMode::kFar ? LensMode::kAuto : LensMode::kFar);
    ESP_LOGI(TAG, "lens %s", lensMode() == LensMode::kFar ? "locked to far" : "automatic");
    if (lensMode() == LensMode::kFar) nod(1);
#endif
  } else calEyeStart(3);
}

void battery() {
  const int64_t t = now();
  if (t_batt && t - t_batt < 5000000) return;
  t_batt = t;
  const float v = board::battery();
  if (v < 1) { vbat = 0; return; }                 // no divider, no ADC, or bench supply elsewhere
  vbat = vbat > 1 ? 0.7f * vbat + 0.3f * v : v;
  static bool warned = false;
  if (vbat < cfg.bat_low && !warned) { warned = true; ESP_LOGW(TAG, "battery %.2f V", double(vbat)); }
  if (vbat > cfg.bat_low + 0.1f) warned = false;
  if (vbat < cfg.bat_off && board::charge() != board::Charge::kCharging) { ESP_LOGE(TAG, "battery empty (%.2f V)", double(vbat)); sleep_req = true; }
}

[[noreturn]] void goToSleep() {
  ESP_LOGI(TAG, "sleep. The button wakes");
  st = PowerState::kSleep;
  look(false);
  if (std::fabs(pipelineStats().bias - bias_saved) > 0.02f) saveBias(pipelineStats().bias);
  parkFar();
  tof::setRate(0);
  // Its bus hangs on the camera supply, so the depth sensor must have been told before that goes: one that keeps ranging
  // through deep sleep takes milliamps. Stopping needs a few transfers, and up to half a second at the idle rate.
  esp_task_wdt_reset();
  auto awake = [] { const tof::State s = tof::status().state; return s == tof::State::kRanging || s == tof::State::kLoading; };
  for (int i = 0; i < 400 && awake(); ++i) vTaskDelay(pdMS_TO_TICKS(10));
  esp_task_wdt_reset();
  board::cameraPower(false);
  link::flush(200);
  link::shutdown();                                // still watched: a radio that will not stop ends in a restart, not in a flat cell
  esp_task_wdt_delete(nullptr);
  board::deepSleep();
}

void task(void*) {
  esp_task_wdt_add(nullptr);
  bias_saved = loadBias();
  bool healthy = false;
  int64_t t_bias = now();
  if (st == PowerState::kSafe) safeDown();
  TickType_t tick = xTaskGetTickCount();
  for (;;) {
    esp_task_wdt_reset();
    vTaskDelayUntil(&tick, pdMS_TO_TICKS(50));
    if (restart_at && now() > restart_at) { link::flush(100); esp_restart(); }
    link::tend();
    cam::service();
    battery();
    onButton();
    dockWatch();
    if (sleep_req) goToSleep();
    switch (st.load()) {
      case PowerState::kActive: active(); break;
      case PowerState::kIdle: idle(); break;
      case PowerState::kSafe: if (now() > int64_t(cfg.sleep_s) * 1000000 && !link::attached()) sleep_req = true; break;
      default: break;
    }
    if (!healthy && now() > 60000000) {
      healthy = true;
      board::markHealthy();
      esp_ota_mark_app_valid_cancel_rollback();     // a new image that lives a minute stays
    }
    if (now() - t_bias > 600000000) {               // flash wears: every ten minutes, and only when it moved
      t_bias = now();
      const float b = pipelineStats().bias;
      if (std::fabs(b - bias_saved) > 0.05f) { saveBias(b); bias_saved = b; }
    }
  }
}

}  // namespace

// Proves the LED driver's second transistor: with the pin held high and still, the eye must go dark. A stuck pin is
// the one fault firmware cannot switch off, so the hardware that catches it gets tested while everything is fine.
Interlock irInterlockTest(float* on, float* off, float* stuck) {
  auto level = [](float& v) {                       // mean of both pictures, three fresh frames after the change
    const EyeLevels a = eyeMeans();
    for (int i = 0; i < 60; ++i) {
      vTaskDelay(pdMS_TO_TICKS(10));
      const EyeLevels b = eyeMeans();
      const cam::Stats c = cam::stats();
      const bool l = !c.eye[0].present || b.seq[0] >= a.seq[0] + 6, r = !c.eye[1].present || b.seq[1] >= a.seq[1] + 6;
      if (l && r) { const int n = c.eye[0].present + c.eye[1].present; v = ((c.eye[0].present ? b.mean[0] : 0) + (c.eye[1].present ? b.mean[1] : 0)) / float(n ? n : 1); return n > 0; }
    }
    return false;
  };
  *on = *off = *stuck = 0;
  if (!ir::enabled()) return lock_state;
  // The boot self-test, the first eye seen and a command may all want this in the same second. Two at once would light the
  // LEDs in each other's dark phase and condemn good hardware.
  if (testing.exchange(true)) return lock_state;
  cam::holdExposure(true);
  bool ok = level(*on);
  ir::enable(false);
  ok = ok && level(*off);
  ir::holdHigh(true);
#if CONFIG_NF_FAKE_SENSORS
  constexpr bool high = true;                       // QEMU has no pads to read back
#else
  const bool high = ir::padMoving();                // reads the pad: dark proves nothing unless the pin really is high
#endif
  ok = ok && level(*stuck);
  ir::holdHigh(false);
  ir::enable(true);
  cam::holdExposure(false);
  testing = false;
  lock_seen[0] = *on; lock_seen[1] = *off; lock_seen[2] = *stuck;
  const float light = *on - *off;
  if (ok && !high) { ESP_LOGE(TAG, "light interlock not proven: the pin does not go high"); return lock_state; }
  if (!ok || light < 6) { ESP_LOGW(TAG, "light interlock not proven: lit %.0f, dark %.0f. Needs a face", double(*on), double(*off)); return lock_state; }
  if (*stuck - *off > 0.25f * light) { lock_state = Interlock::kFail; ir::kill(ir::Fault::kStuckHigh); }
  else lock_state = Interlock::kPass;
  ESP_LOGI(TAG, "light interlock %s: lit %.0f, dark %.0f, pin stuck high %.0f", lock_state == Interlock::kPass ? "works" : "FAILED", double(*on), double(*off), double(*stuck));
  return lock_state;
}
Interlock interlock() { return lock_state; }
void interlockLevels(float* on, float* off, float* stuck) { *on = lock_seen[0]; *off = lock_seen[1]; *stuck = lock_seen[2]; }

esp_err_t powerStart() {
  if (board::crashStreak() >= 3) {
    st = PowerState::kSafe;
    ESP_LOGE(TAG, "SAFE MODE after %d resets in a row: light, cameras and depth sensor off, lenses to far. `active` starts afresh", board::crashStreak());
  }
#if CONFIG_PM_ENABLE
  // 240 MHz while the eyes are tracked, 80 MHz in idle. Never lower: below 80 the APB clock moves, and with it MCLK
  esp_pm_config_t pm = {.max_freq_mhz = 240, .min_freq_mhz = 80, .light_sleep_enable = false};
  if (!board::emulated() && esp_pm_configure(&pm) == ESP_OK) esp_pm_lock_create(ESP_PM_CPU_FREQ_MAX, 0, "eyes", &cpu_lock);
#endif
  if (st != PowerState::kSafe) toActive("start");
  return xTaskCreatePinnedToCore(task, "nf_sys", 5120, nullptr, 5, nullptr, 0) == pdPASS ? ESP_OK : ESP_ERR_NO_MEM;
}

PowerState powerState() { return st; }
const char* powerName(PowerState s) {
  static const char* const n[] = {"active", "idle", "sleep", "SAFE"};
  return n[int(s)];
}
void powerWake(const char*) {
  // Safe mode never started the cameras, so there is nothing to wake: only a fresh start brings them back
  if (st == PowerState::kSafe) return;
  wake_req = true; t_eyes = now();
}
void powerRestart() { board::markHealthy(); restart_at = now() + 300000; }     // after the reply has gone out
void powerSleep() { sleep_req = true; }
void powerHold(bool on) { held += on ? 1 : -1; }
float batteryNow() { return vbat; }
bool docked() { return on_dock; }

}  // namespace app
