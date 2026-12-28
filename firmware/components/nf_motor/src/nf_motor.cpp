#include "nf_motor.h"
#include <atomic>
#include <cstdlib>
#include "driver/gpio.h"
#include "driver/gptimer.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_cpu.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "sdkconfig.h"
#include "soc/gpio_struct.h"

namespace nf::motor {
namespace {

const char* TAG = "motor";

struct Bits { uint32_t lo = 0, hi = 0; };              // one GPIO as masks for the two output banks
inline Bits bits(int g) { return g < 32 ? Bits{1u << g, 0} : Bits{0, 1u << (g - 32)}; }

struct Driver {
  Config c;
  Axis ax[2];
  Bits stck[2], dir[2];
  int8_t dir_now[2] = {-1, -1};
  volatile int32_t raw[2] = {};                        // pulses since the drivers left standby: their electrical angle
  volatile uint32_t steps[2] = {};
  volatile uint32_t isr_max = 0;
  gptimer_handle_t timer = nullptr;
  SemaphoreHandle_t lock = nullptr;
  bool ticking = false;
  Power power = Power::kStandby;
  uint32_t faults = 0;
  int strikes = 0;
  volatile bool armed = false, tripped = false;        // EN/FAULT fell while the coils should have been on
  int64_t idle_since = 0, en_at = 0, retry_at = 0, last_fault = 0;
#if CONFIG_NF_FAKE_SENSORS
  bool (*fake_hall)(int, float) = nullptr;
  float true0[2] = {1.2f, 0.7f};                       // where the pretend carriages sit at power-up, mm
  int32_t true_steps[2] = {}, true_raw[2] = {};
#endif
};
Driver s;

struct Lock { Lock() { xSemaphoreTake(s.lock, portMAX_DELAY); } ~Lock() { xSemaphoreGive(s.lock); } };

inline void IRAM_ATTR setBits(Bits b) { if (b.lo) GPIO.out_w1ts = b.lo; if (b.hi) GPIO.out1_w1ts.val = b.hi; }
inline void IRAM_ATTR clrBits(Bits b) { if (b.lo) GPIO.out_w1tc = b.lo; if (b.hi) GPIO.out1_w1tc.val = b.hi; }
constexpr uint32_t kDirCycles = 48, kPulseCycles = 84;  // at 240 MHz: 200 ns and 350 ns. Longer when the CPU runs slower
static_assert(kDirCycles * 1000 / 240 >= 100 && kPulseCycles * 1000 / 240 >= 300);
inline void IRAM_ATTR spin(uint32_t cycles) { const uint32_t t = esp_cpu_get_cycle_count(); while (esp_cpu_get_cycle_count() - t < cycles) {} }

// 20 kHz while something moves, off otherwise. STSPIN220 wants 100 ns of DIR set-up and hold, and its recommended
// operating conditions ask for 300 ns of any logic pulse (tINw), which is more than the 100 ns of the STCK timing table.
bool IRAM_ATTR onTick(gptimer_handle_t, const gptimer_alarm_event_data_t*, void*) {
  const uint32_t t0 = esp_cpu_get_cycle_count();
  Bits pulse; bool turned = false;
  for (int i = 0; i < 2; ++i) {
    const Axis::Pulse p = s.ax[i].tick();
    if (!p.step) continue;
    if (s.dir_now[i] != int8_t(p.dir)) { if (p.dir) setBits(s.dir[i]); else clrBits(s.dir[i]); s.dir_now[i] = p.dir; turned = true; }
    pulse.lo |= s.stck[i].lo; pulse.hi |= s.stck[i].hi;
    s.raw[i] = s.raw[i] + (p.dir ? 1 : -1);
    s.steps[i] = s.steps[i] + 1;
  }
  if (pulse.lo | pulse.hi) {
    if (turned) spin(kDirCycles);
    setBits(pulse); spin(kPulseCycles); clrBits(pulse);
  }
  const uint32_t dt = esp_cpu_get_cycle_count() - t0;
  if (dt > s.isr_max) s.isr_max = dt;
  return false;
}

// A driver that sees too much current holds the line low for about 0.15 ms and then tries again. The 100 Hz poll would miss
// a single event, and with it the steps that were lost.
void IRAM_ATTR onFaultEdge(void*) { if (s.armed) s.tripped = true; }

void tickOn(bool on) {
  if (on == s.ticking) return;
  s.ticking = on;
  if (on) gptimer_start(s.timer); else gptimer_stop(s.timer);
}
void coils(bool on) { gpio_set_level(gpio_num_t(s.c.en_flt), on); }     // open drain: 1 lets go, 0 turns the bridges off

bool homingAny() { return s.ax[0].state() == AxisState::kHoming || s.ax[1].state() == AxisState::kHoming; }
bool busyAny() { return s.ax[0].busy() || s.ax[1].busy() || homingAny(); }

// Energise, let the current build and the rotor settle on its tooth, then start stepping.
bool drive() {
  if (s.power == Power::kFault || s.power == Power::kStandby) return false;
  if (s.power == Power::kReleased) {
    coils(true);
    esp_rom_delay_us(500);                             // 10 k and 10 nF on the line: it is up after 0.1 ms
    s.tripped = false; s.armed = true;
    s.en_at = esp_timer_get_time();
    s.power = Power::kDriving;
  }
  s.idle_since = 0;
  tickOn(true);
  return true;
}

void release() {
  tickOn(false);
  s.armed = false;                                     // first, or the edge we make ourselves counts as a fault
  coils(false);
  if (s.power == Power::kDriving) s.power = Power::kReleased;
}

esp_err_t timerInit() {
  gptimer_config_t tc = {};
  tc.clk_src = GPTIMER_CLK_SRC_DEFAULT;
  tc.direction = GPTIMER_COUNT_UP;
  tc.resolution_hz = 1000000;
  tc.intr_priority = 3;                                // above the camera's level 2, so a step is never late by a frame
  ESP_RETURN_ON_ERROR(gptimer_new_timer(&tc, &s.timer), TAG, "timer");
  gptimer_event_callbacks_t cb = {};
  cb.on_alarm = onTick;
  ESP_RETURN_ON_ERROR(gptimer_register_event_callbacks(s.timer, &cb, nullptr), TAG, "callback");
  gptimer_alarm_config_t al = {};
  al.alarm_count = 1000000 / s.c.axis[0].tick_hz;
  al.flags.auto_reload_on_alarm = true;
  ESP_RETURN_ON_ERROR(gptimer_set_alarm_action(s.timer, &al), TAG, "alarm");
  return gptimer_enable(s.timer);
}

struct InitCall { esp_err_t r; SemaphoreHandle_t done; };
void initOnCore1(void* p) {                            // the interrupt lands on the core that installs it
  InitCall* c = static_cast<InitCall*>(p);
  c->r = timerInit();
  xSemaphoreGive(c->done);
  vTaskDelete(nullptr);
}

}  // namespace

esp_err_t init(const Config& c) {
  if (s.timer) return ESP_ERR_INVALID_STATE;
  s.c = c;
  s.lock = xSemaphoreCreateMutex();
  if (!s.lock) return ESP_ERR_NO_MEM;
  gpio_config_t out = {};
  out.mode = GPIO_MODE_OUTPUT;
  out.pin_bit_mask = 1ULL << c.stby;
  for (int i = 0; i < 2; ++i) {
    s.stck[i] = bits(c.stck[i]); s.dir[i] = bits(c.dir[i]);
    out.pin_bit_mask |= 1ULL << c.stck[i] | 1ULL << c.dir[i];
    s.ax[i].configure(c.axis[i]);
  }
  gpio_set_level(gpio_num_t(c.stby), 0);
  gpio_set_level(gpio_num_t(c.en_flt), 0);
  ESP_RETURN_ON_ERROR(gpio_config(&out), TAG, "outputs");
  gpio_config_t od = {};
  od.mode = GPIO_MODE_INPUT_OUTPUT_OD;                 // driven low = off, let go = on, read low while let go = fault
  od.pin_bit_mask = 1ULL << c.en_flt;
  od.pull_up_en = GPIO_PULLUP_ENABLE;
  ESP_RETURN_ON_ERROR(gpio_config(&od), TAG, "en/fault");
  gpio_set_intr_type(gpio_num_t(c.en_flt), GPIO_INTR_NEGEDGE);
  ESP_RETURN_ON_ERROR(gpio_isr_handler_add(gpio_num_t(c.en_flt), onFaultEdge, nullptr), TAG, "fault isr");
  gpio_config_t in = {};
  in.mode = GPIO_MODE_INPUT;
  in.pin_bit_mask = 1ULL << c.hall[0] | 1ULL << c.hall[1];
  in.pull_up_en = GPIO_PULLUP_ENABLE;                  // an unplugged flex reads "no magnet", and homing then times out
  ESP_RETURN_ON_ERROR(gpio_config(&in), TAG, "hall");
  InitCall ic = {ESP_FAIL, xSemaphoreCreateBinary()};
  if (!ic.done) return ESP_ERR_NO_MEM;
  xTaskCreatePinnedToCore(initOnCore1, "motor_init", 3072, &ic, 10, nullptr, 1);
  xSemaphoreTake(ic.done, portMAX_DELAY);
  vSemaphoreDelete(ic.done);
  return ic.r;
}

esp_err_t wake() {
  if (!s.timer) return ESP_ERR_INVALID_STATE;
  Lock l;
  if (s.power != Power::kStandby) return ESP_OK;
  // MODE1 = MODE2 = high on the board. The levels of DIR and STCK at the rising edge of STBY pick the step size:
  // (DIR, STCK) = (0,1) 1/8, (1,1) 1/16, (1,0) 1/64, (0,0) 1/256. Datasheet: 1 us before the edge, 100 us after it.
  const int m = s.ax[0].cfg().micro;
  const bool dir = m == 16 || m == 64, stck = m == 8 || m == 16;
  if (m != 8 && m != 16 && m != 64 && m != 256) return ESP_ERR_INVALID_ARG;
  coils(false);
  gpio_set_level(gpio_num_t(s.c.stby), 0);
  for (int i = 0; i < 2; ++i) { gpio_set_level(gpio_num_t(s.c.dir[i]), dir); gpio_set_level(gpio_num_t(s.c.stck[i]), stck); }
  vTaskDelay(pdMS_TO_TICKS(2));
  gpio_set_level(gpio_num_t(s.c.stby), 1);
  esp_rom_delay_us(150);
  for (int i = 0; i < 2; ++i) { gpio_set_level(gpio_num_t(s.c.stck[i]), 0); s.dir_now[i] = -1; s.raw[i] = 0; }   // a falling STCK is not a step
#if CONFIG_NF_FAKE_SENSORS
  for (int32_t& r : s.true_raw) r = 0;                 // the count starts again, the carriage does not jump
#endif
  s.power = Power::kReleased;
  s.strikes = 0;
  return ESP_OK;
}

void sleep() {
  if (!s.timer) return;
  { Lock l; for (Axis& a : s.ax) a.stop(); }
  for (int i = 0; i < 100 && busy(); ++i) vTaskDelay(pdMS_TO_TICKS(5));
  // Leaving standby puts the STSPIN220 back at electrical zero. Park there now, or the carriages would jump by up to
  // two full steps at the next wake and the home position would be a lie. Same direction as the last move, no backlash.
  const int32_t turn = 4 * s.ax[0].cfg().micro;
  bool go = false;
  if (s.power == Power::kReleased || s.power == Power::kDriving) {
    Lock l;
    for (int i = 0; i < 2; ++i) {
      const bool fwd = s.dir_now[i] != 0;
      const int32_t r = ((s.raw[i] % turn) + turn) % turn;
      const int32_t k = r == 0 ? 0 : fwd ? turn - r : r;
      // raw counts DIR, the axis counts mm: they differ in sign when the axis is inverted
      const int32_t sign = (fwd ? 1 : -1) * (s.ax[i].cfg().invert ? -1 : 1);
      if (k) { s.ax[i].jog(sign * k); go = true; }
    }
    if (go) go = drive();
  }
  for (int i = 0; go && i < 60 && busy(); ++i) vTaskDelay(pdMS_TO_TICKS(5));
  Lock l;
  release();
  gpio_set_level(gpio_num_t(s.c.stby), 0);
  if (s.power != Power::kFault) s.power = Power::kStandby;
}

bool moveTo(Side i, float mm) {
  if (!s.timer) return false;
  Lock l;
  if (!s.ax[i].ready()) return false;
  s.ax[i].moveTo(mm);
  return drive();
}
bool moveBoth(float r, float lf) {
  if (!s.timer) return false;
  Lock l;
  if (!s.ax[0].ready() || !s.ax[1].ready()) return false;
  s.ax[0].moveTo(r); s.ax[1].moveTo(lf);
  return drive();
}
bool jog(Side i, int32_t u) { if (!s.timer) return false; Lock l; s.ax[i].jog(u); return drive(); }
bool home(int side) {
  if (!s.timer) return false;
  Lock l;
  if (s.power != Power::kReleased && s.power != Power::kDriving) return false;
  for (int i = 0; i < 2; ++i) if (side < 0 || side == i) s.ax[i].home();
  return drive();
}
void stop() { if (!s.timer) return; Lock l; for (Axis& a : s.ax) a.stop(); }
void setPosition(Side i, float mm) { if (!s.timer) return; Lock l; s.ax[i].setPosition(mm); }
Axis& axis(Side i) { return s.ax[i]; }
bool ready() { return s.power != Power::kFault && s.power != Power::kStandby && s.ax[0].ready() && s.ax[1].ready(); }
bool busy() { return busyAny(); }

esp_err_t configure(const AxisCfg& r, const AxisCfg& lf) {
  if (!s.timer) return ESP_ERR_INVALID_STATE;
  const bool relatch = r.micro != s.ax[0].cfg().micro;
  if (relatch) sleep();
  {
    Lock l;
    release();
    s.ax[0].configure(r);
    AxisCfg k = lf; k.micro = r.micro; k.tick_hz = r.tick_hz;      // one STBY line, one timer
    s.ax[1].configure(k);
  }
  return relatch ? wake() : ESP_OK;
}

bool hallRaw(Side i) {
#if CONFIG_NF_FAKE_SENSORS
  if (s.fake_hall) return s.fake_hall(i, s.true0[i] + float((s.ax[i].cfg().invert ? -1 : 1) * s.true_steps[i]) * s.ax[i].cfg().ustep_mm());
#endif
  return bool(gpio_get_level(gpio_num_t(s.c.hall[i]))) != s.c.hall_active_low;
}
#if CONFIG_NF_FAKE_SENSORS
void setFakeHall(bool (*f)(int, float)) { s.fake_hall = f; }
void fakeSlip(int side, float mm) { s.true0[side] += mm; }
void fakeFault() { onFaultEdge(nullptr); }
#endif

void poll() {
  if (!s.timer) return;
  Lock l;
  const int64_t now = esp_timer_get_time();
#if CONFIG_NF_FAKE_SENSORS
  for (int i = 0; i < 2; ++i) { const int32_t r = s.raw[i]; if (s.power != Power::kStandby) s.true_steps[i] += r - s.true_raw[i]; s.true_raw[i] = r; }
#endif
  for (int i = 0; i < 2; ++i) s.ax[i].poll(now, hallRaw(Side(i)));

#if CONFIG_NF_FAKE_SENSORS
  constexpr bool pulled = false;                       // QEMU has no pads to read back
#else
  const bool pulled = !gpio_get_level(gpio_num_t(s.c.en_flt));
#endif
  const bool tripped = s.tripped;
  if (s.power == Power::kDriving && (tripped || (now - s.en_at > 5000 && pulled))) {
    // Over-current or over-temperature: the driver pulls the line down by itself and has already let go of the coils.
    release();
    ++s.faults;
    s.strikes = now - s.last_fault < 10000000 ? s.strikes + 1 : 1;
    s.last_fault = now;
    s.ax[0].configure(s.ax[0].cfg()); s.ax[1].configure(s.ax[1].cfg());       // steps were lost: not homed any more
    if (s.strikes >= 3) { s.power = Power::kFault; gpio_set_level(gpio_num_t(s.c.stby), 0); }
    ESP_LOGE(TAG, "driver fault %d%s", s.strikes, s.power == Power::kFault ? ", giving up until `motor clear`" : "");
    return;
  }
  if (busyAny()) { s.idle_since = 0; if (!s.ticking) drive(); return; }
  if (!s.ticking && s.power != Power::kDriving) return;
  if (!s.idle_since) s.idle_since = now;
  if (now - s.idle_since > int64_t(s.c.release_ms) * 1000) release();
}

Status status() {
  Status r = {};
  r.power = s.power; r.faults = s.faults; r.isr_max_cycles = s.isr_max;
  for (int i = 0; i < 2; ++i) {
    r.axis[i] = s.ax[i].state(); r.stall[i] = s.ax[i].stallSuspect(); r.mm[i] = s.ax[i].mm(); r.steps[i] = s.steps[i];
    if (s.timer) r.hall[i] = hallRaw(Side(i));
  }
  return r;
}

void clearFault() {
  { Lock l; if (s.power == Power::kFault) s.power = Power::kStandby; s.strikes = 0; for (Axis& a : s.ax) a.clearStall(); }
  wake();
}

void IRAM_ATTR panicOff() {
  if (s.c.stby > 0) { const Bits b = bits(s.c.stby), e = bits(s.c.en_flt); clrBits(e); clrBits(b); }
}

}  // namespace nf::motor
