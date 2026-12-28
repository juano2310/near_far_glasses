// Near Far, Rev B: a liquid crystal lens instead of two sliders, on the same CORE board. Same interface as nf_motor.cpp, so the
// rest of the firmware does not know the difference: a position above half the add is "near", everything else is "far".
//
// The cell wants a square wave without a DC part, a few volts, a few hundred hertz. The right STSPIN220 makes it: its bridge A
// (MR_A1, MR_A2 on the flex) feeds both cells in parallel through series resistors. In 1/8 step mode one electrical turn is 32
// steps, and with a load that never reaches the current limit the bridge is either full plus or full minus the battery voltage.
// So STCK at 32 kHz gives 1 kHz. LEDC makes STCK, no interrupt and no CPU.
//   Off = standby: outputs open, 80 nA, and the bleeder on the flex empties the cell.
//   Standby also puts the driver back at its first step, so every "near" starts the same way.
// NOT KNOWN YET: the voltage the real cell needs. This gives 3.3 to 4.2 V. A cell that needs more needs another driver.
#include "nf_motor.h"
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_rom_gpio.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "sdkconfig.h"
#include "soc/gpio_sig_map.h"
#include "soc/gpio_struct.h"

namespace nf::motor {
namespace {
const char* TAG = "lens";
constexpr float kNearMm = 0.6f;                        // half a dioptre on the default optics scale
constexpr int kStepsPerTurn = 32;
constexpr ledc_mode_t kMode = LEDC_LOW_SPEED_MODE;
constexpr ledc_timer_t kTimer = LEDC_TIMER_1;
constexpr ledc_channel_t kChan = LEDC_CHANNEL_1;

struct Driver {
  Config c;
  Axis ax[2];                                          // only a place to keep and report the position
  SemaphoreHandle_t lock = nullptr;
  Power power = Power::kStandby;
  bool init = false, near = false, want = false;
  volatile bool armed = false, tripped = false;
  uint32_t hz = 1000, faults = 0, flips = 0;
  int strikes = 0;
  int64_t on_at = 0, last_fault = 0, retry_at = 0;
};
Driver s;
struct Lock { Lock() { xSemaphoreTake(s.lock, portMAX_DELAY); } ~Lock() { xSemaphoreGive(s.lock); } };

void IRAM_ATTR onFaultEdge(void*) { if (s.armed) s.tripped = true; }

void off() {
  s.armed = false;                                     // first, or the edge we make ourselves counts as a fault
  gpio_set_level(gpio_num_t(s.c.en_flt), 0);           // bridges open
  gpio_set_level(gpio_num_t(s.c.stby), 0);
  ledc_stop(kMode, kChan, 1);                          // STCK rests high, DIR low: that pair picks 1/8 step at the next start
  s.near = false;
  if (s.power == Power::kDriving) s.power = Power::kReleased;
}
void on() {                                            // about 0.2 ms
  gpio_set_level(gpio_num_t(s.c.stby), 1);             // DIR = 0, STCK = 1 have been there since the last off()
  esp_rom_delay_us(120);                               // datasheet: hold them for 100 us
  ledc_set_duty(kMode, kChan, 1 << 5);
  ledc_update_duty(kMode, kChan);
  s.tripped = false; s.armed = true;
  gpio_set_level(gpio_num_t(s.c.en_flt), 1);           // open drain: let go
  s.on_at = esp_timer_get_time();
  s.near = true;
  s.power = Power::kDriving;
}
bool apply(bool near) {
  s.want = near;
  if (s.power == Power::kFault || s.power == Power::kStandby) return false;
  if (near != s.near) { near ? on() : off(); ++s.flips; }
  return true;
}
esp_err_t timer(uint32_t hz) {
  ledc_timer_config_t t = {};
  t.speed_mode = kMode; t.timer_num = kTimer; t.duty_resolution = LEDC_TIMER_6_BIT; t.freq_hz = hz * kStepsPerTurn;
  t.clk_cfg = LEDC_USE_XTAL_CLK;                       // does not care about the CPU clock
  return ledc_timer_config(&t);
}
}  // namespace

esp_err_t init(const Config& c) {
  if (s.init) return ESP_ERR_INVALID_STATE;
  s.c = c;
  s.lock = xSemaphoreCreateMutex();
  if (!s.lock) return ESP_ERR_NO_MEM;
  gpio_config_t out = {};
  out.mode = GPIO_MODE_OUTPUT;
  out.pin_bit_mask = 1ULL << c.stby | 1ULL << c.dir[0] | 1ULL << c.dir[1] | 1ULL << c.stck[1];
  gpio_set_level(gpio_num_t(c.stby), 0);
  gpio_set_level(gpio_num_t(c.en_flt), 0);
  for (int i = 0; i < 2; ++i) gpio_set_level(gpio_num_t(c.dir[i]), 0);
  gpio_set_level(gpio_num_t(c.stck[1]), 1);            // the left driver shares STBY and EN. Its outputs go nowhere on this flex
  ESP_RETURN_ON_ERROR(gpio_config(&out), TAG, "outputs");
  gpio_config_t od = {};
  od.mode = GPIO_MODE_INPUT_OUTPUT_OD;
  od.pin_bit_mask = 1ULL << c.en_flt;
  od.pull_up_en = GPIO_PULLUP_ENABLE;
  ESP_RETURN_ON_ERROR(gpio_config(&od), TAG, "en/fault");
  gpio_set_intr_type(gpio_num_t(c.en_flt), GPIO_INTR_NEGEDGE);
  ESP_RETURN_ON_ERROR(gpio_isr_handler_add(gpio_num_t(c.en_flt), onFaultEdge, nullptr), TAG, "fault isr");
  if (c.wave_hz) s.hz = c.wave_hz;
  ESP_RETURN_ON_ERROR(timer(s.hz), TAG, "ledc timer");
  ledc_channel_config_t ch = {};
  ch.gpio_num = c.stck[0]; ch.speed_mode = kMode; ch.channel = kChan; ch.timer_sel = kTimer; ch.duty = 0;
  ESP_RETURN_ON_ERROR(ledc_channel_config(&ch), TAG, "ledc channel");
  ledc_stop(kMode, kChan, 1);
  for (int i = 0; i < 2; ++i) { s.ax[i].configure(c.axis[i]); s.ax[i].setPosition(0); }
  s.init = true;
  return ESP_OK;
}

esp_err_t wake() {
  if (!s.init) return ESP_ERR_INVALID_STATE;
  Lock l;
  if (s.power == Power::kStandby) { s.power = Power::kReleased; s.strikes = 0; apply(s.want); }
  return ESP_OK;
}
void sleep() {                                         // far, and the driver in standby
  if (!s.init) return;
  Lock l;
  off();
  s.want = false;
  for (Axis& a : s.ax) a.setPosition(0);
  if (s.power != Power::kFault) s.power = Power::kStandby;
}

bool moveBoth(float r, float lf) {
  if (!s.init) return false;
  Lock l;
  const bool ok = apply(0.5f * (r + lf) > kNearMm);
  if (ok) { s.ax[0].setPosition(r); s.ax[1].setPosition(lf); }
  return ok;
}
bool moveTo(Side, float mm) { return moveBoth(mm, mm); }     // both eyes hang on one bridge
bool jog(Side, int32_t) { return false; }
bool home(int) { return s.init && s.power != Power::kFault && s.power != Power::kStandby; }
void stop() { if (!s.init) return; Lock l; off(); }           // before a restart: far
void setPosition(Side i, float mm) { s.ax[i].setPosition(mm); }
Axis& axis(Side i) { return s.ax[i]; }
bool ready() { return s.init && s.power != Power::kFault && s.power != Power::kStandby; }
bool busy() { return false; }
bool nearOn() { return s.near; }
esp_err_t configure(const AxisCfg&, const AxisCfg&) { return s.init ? ESP_OK : ESP_ERR_INVALID_STATE; }
esp_err_t setWave(uint32_t hz) {
  if (!s.init || hz < 50 || hz > 4000) return ESP_ERR_INVALID_ARG;
  Lock l;
  if (hz == s.hz) return ESP_OK;                       // every `set` comes through here
  s.hz = hz;
  return timer(hz);                                    // not ledc_set_freq(): it reads the clock choice back and aborts when that is 0
}
bool hallRaw(Side) { return !s.near; }                        // there is no switch. "At far" is what the callers want to know
#if CONFIG_NF_FAKE_SENSORS
void setFakeHall(bool (*)(int, float)) {}
void fakeSlip(int, float) {}
void fakeFault() { onFaultEdge(nullptr); }
#endif

void poll() {
  if (!s.init) return;
  Lock l;
  const int64_t now = esp_timer_get_time();
#if CONFIG_NF_FAKE_SENSORS
  constexpr bool pulled = false;                       // QEMU has no pads to read back
#else
  const bool pulled = !gpio_get_level(gpio_num_t(s.c.en_flt));
#endif
  if (s.power == Power::kDriving && (s.tripped || (now - s.on_at > 5000 && pulled))) {
    off();                                             // a short in a cell or in the flex. Far is the safe side
    ++s.faults;
    s.strikes = now - s.last_fault < 10000000 ? s.strikes + 1 : 1;
    s.last_fault = now;
    if (s.strikes >= 3) s.power = Power::kFault; else s.retry_at = now + 500000;
    ESP_LOGE(TAG, "driver fault %d%s", s.strikes, s.power == Power::kFault ? ", stays at far until `motor clear`" : "");
  }
  if (s.retry_at && now > s.retry_at) { s.retry_at = 0; if (s.power == Power::kReleased) apply(s.want); }
}

Status status() {
  Status r = {};
  r.power = s.power; r.faults = s.faults;
  for (int i = 0; i < 2; ++i) {
    r.axis[i] = s.power == Power::kFault ? AxisState::kFault : AxisState::kReady;
    r.mm[i] = s.near ? s.ax[i].mm() : 0; r.steps[i] = s.flips; r.hall[i] = !s.near;
  }
  return r;
}
void clearFault() {
  { Lock l; if (s.power == Power::kFault) s.power = Power::kStandby; s.strikes = 0; }
  wake();
}
void IRAM_ATTR panicOff() {
  if (s.c.stby > 0) { GPIO.out_w1tc = 1u << s.c.en_flt; GPIO.out_w1tc = 1u << s.c.stby; }        // both below 32
}
}  // namespace nf::motor
