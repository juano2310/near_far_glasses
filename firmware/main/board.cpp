#include "board.h"
#include <atomic>
#include <cmath>
#include <cstdio>
#include <initializer_list>
#include <type_traits>
#include "board_pins.h"
#include "driver/gpio.h"
#include "driver/rtc_io.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_private/periph_ctrl.h"
#include "esp_private/startup_internal.h"
#include "esp_rom_gpio.h"
#include "esp_rom_sys.h"
#include "esp_sleep.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nf_ir.h"
#include "nf_motor.h"
#include "nvs.h"
#include "settings.h"
#include "soc/gpio_sig_map.h"
#include "soc/lcd_cam_struct.h"
#include "soc/system_struct.h"
#include "xtensa/hal.h"

namespace app::board {
namespace {
const char* TAG = "board";
RTC_NOINIT_ATTR uint32_t rtc_magic, rtc_streak;
RTC_NOINIT_ATTR nf::OnceEach rtc_once;
static_assert(std::is_trivially_default_constructible_v<nf::OnceEach>);      // or the constructor would wipe it at every start
constexpr uint32_t kRtcMagic = 0x4E466261;
esp_reset_reason_t s_reset;
bool s_emu;
i2c_master_bus_handle_t s_bus[2];
adc_oneshot_unit_handle_t s_adc;
adc_cali_handle_t s_cali;
#if CONFIG_NF_FAKE_SENSORS
std::atomic<int64_t> s_press{0};
#endif

constexpr gpio_num_t pin(int p) { return gpio_num_t(p); }
void drive(int p, int level) { gpio_reset_pin(pin(p)); gpio_set_level(pin(p), level); gpio_set_direction(pin(p), GPIO_MODE_OUTPUT); }
}  // namespace

void early() {
  // The wake-up button comes out of deep sleep as an RTC pad, and stays one until told otherwise: the GPIO matrix would
  // read a constant level from it, and the button would be dead after the first sleep.
  rtc_gpio_deinit(pin(PIN_BTN));
  gpio_deep_sleep_hold_dis();
  for (int p : {PIN_STBY, PIN_EN_FLT, PIN_IR_PWM, PIN_CAM_EN, PIN_TOF_LPN, 43}) gpio_hold_dis(pin(p));
  gpio_force_unhold_all();                            // digital pads: IDF ends the hold for the next sleep, this ends the one before
  // Loads off before anything else can fail
  drive(PIN_IR_PWM, 0); drive(PIN_STBY, 0); drive(PIN_EN_FLT, 0); drive(PIN_CAM_EN, 0); drive(PIN_TOF_LPN, 0);
  // GPIO43 and 44 were UART0 for the boot ROM. The board has other plans for them, so UART0 loses its pads: TX goes
  // nowhere, RX sees a constant idle level.
  gpio_reset_pin(pin(43)); gpio_reset_pin(pin(44));
  gpio_set_direction(pin(43), GPIO_MODE_INPUT); gpio_set_direction(pin(44), GPIO_MODE_INPUT);
#if PIN_CHG_STAT >= 0
  drive(PIN_CHG_STAT, 0);                             // see charge()
#endif

  PERIPH_RCC_ATOMIC() { (void)__DECLARE_RCC_ATOMIC_ENV; SYSTEM.perip_clk_en1.lcd_cam_clk_en = 1; SYSTEM.perip_rst_en1.lcd_cam_rst = 0; }
  s_emu = LCD_CAM.lc_reg_date.val == 0;               // silicon answers with a version date
  if (!s_emu) esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ONE_INPUT, U0RXD_IN_IDX, false);

  s_reset = esp_reset_reason();
  if (rtc_magic != kRtcMagic || s_reset == ESP_RST_POWERON) { rtc_magic = kRtcMagic; rtc_streak = 0; }
  if (afterCrash() || afterBrownout()) ++rtc_streak; else if (s_reset != ESP_RST_SW) rtc_streak = 0;
  if (!rtc_streak) rtc_once.clear();
}

bool emulated() { return s_emu; }
bool afterCrash() { return s_reset == ESP_RST_PANIC || s_reset == ESP_RST_INT_WDT || s_reset == ESP_RST_TASK_WDT || s_reset == ESP_RST_WDT; }
bool afterBrownout() { return s_reset == ESP_RST_BROWNOUT; }
int crashStreak() { return int(rtc_streak); }
void markHealthy() { rtc_streak = 0; rtc_once.clear(); }
nf::OnceEach& onceEach() { return rtc_once; }
const char* resetCause() {
  switch (s_reset) {
    case ESP_RST_POWERON: return "power on";
    case ESP_RST_EXT: return "reset pin";
    case ESP_RST_SW: return "software";
    case ESP_RST_PANIC: return "PANIC";
    case ESP_RST_INT_WDT: return "INTERRUPT WATCHDOG";
    case ESP_RST_TASK_WDT: return "TASK WATCHDOG";
    case ESP_RST_WDT: return "WATCHDOG";
    case ESP_RST_DEEPSLEEP: return "woke from sleep";
    case ESP_RST_BROWNOUT: return "BROWN-OUT";
    case ESP_RST_USB: return "USB";
    default: return "unknown";
  }
}

int linesStuck(int bus) {
  const int sda = bus ? PIN_SDA1 : PIN_SDA0, scl = bus ? PIN_SCL1 : PIN_SCL0;
  return (gpio_get_level(pin(sda)) ? 0 : 1) | (gpio_get_level(pin(scl)) ? 0 : 2);
}

esp_err_t buses() {
  for (int i = 0; i < 2; ++i) {
    i2c_master_bus_config_t c = {};
    c.i2c_port = i;
    c.sda_io_num = pin(i ? PIN_SDA1 : PIN_SDA0);
    c.scl_io_num = pin(i ? PIN_SCL1 : PIN_SCL0);
    c.clk_source = I2C_CLK_SRC_DEFAULT;
    c.glitch_ignore_cnt = 7;
    c.flags.enable_internal_pullup = true;            // weak help: the real pull-ups are on the board
    ESP_RETURN_ON_ERROR(i2c_new_master_bus(&c, &s_bus[i]), TAG, "i2c %d", i);
  }
  return ESP_OK;
}
i2c_master_bus_handle_t bus0() { return s_bus[0]; }
i2c_master_bus_handle_t bus1() { return s_bus[1]; }

void cameraPower(bool on) {
  gpio_set_level(pin(PIN_CAM_EN), on);
  esp_rom_delay_us(on ? 1500 : 0);                    // LDO start-up, then the sensor's 50 us power-on reset
}

float batteryRaw() {
  if (s_emu) return 0;
  if (!s_adc) {
    adc_oneshot_unit_init_cfg_t u = {};
    u.unit_id = ADC_UNIT_1;
    if (adc_oneshot_new_unit(&u, &s_adc) != ESP_OK) { s_adc = nullptr; return 0; }
    adc_oneshot_chan_cfg_t c = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12};
    adc_oneshot_config_channel(s_adc, adc_channel_t(PIN_VBAT_SENSE - 1), &c);
    adc_cali_curve_fitting_config_t k = {};
    k.unit_id = ADC_UNIT_1; k.chan = adc_channel_t(PIN_VBAT_SENSE - 1); k.atten = ADC_ATTEN_DB_12; k.bitwidth = ADC_BITWIDTH_12;
    if (adc_cali_create_scheme_curve_fitting(&k, &s_cali) != ESP_OK) s_cali = nullptr;
  }
  int sum = 0;
  for (int i = 0; i < 16; ++i) { int r = 0; if (adc_oneshot_read(s_adc, adc_channel_t(PIN_VBAT_SENSE - 1), &r) != ESP_OK) return 0; sum += r; }
  int mv = 0;
  if (s_cali) adc_cali_raw_to_voltage(s_cali, sum / 16, &mv); else mv = sum / 16 * 3100 / 4095;
  return mv * 0.001f;
}
float battery() { return batteryRaw() * cfg.bat_div; }

int batteryPercent(float v) {                          // LiPo at light load, knots by eye from a typical 0.2 C curve
  static const float k[][2] = {{3.27f, 0}, {3.61f, 5}, {3.69f, 10}, {3.73f, 20}, {3.77f, 30}, {3.80f, 40}, {3.84f, 50}, {3.87f, 60}, {3.95f, 70}, {4.02f, 80}, {4.11f, 90}, {4.20f, 100}};
  if (v <= k[0][0]) return 0;
  for (size_t i = 1; i < sizeof k / sizeof k[0]; ++i) if (v < k[i][0]) return int(k[i - 1][1] + (v - k[i - 1][0]) / (k[i][0] - k[i - 1][0]) * (k[i][1] - k[i - 1][1]));
  return 100;
}

Charge charge() {
#if PIN_CHG_STAT >= 0
  if (s_emu) return Charge::kUnknown;
  // The charger drives low while charging, high when done, and floats without USB. Pull it both ways and see who wins.
  // Three tasks ask. Whoever comes second gets the last answer, or the two would pull against each other's reading.
  static std::atomic<bool> asking{false};
  static std::atomic<Charge> last{Charge::kNone};
  if (asking.exchange(true)) return last;
  // "High" is the charger's own supply, 4.6 V behind 10 k. Between two looks the pad sinks that current to ground, so that it
  // does not go through the pad's protection diode into V31.
  gpio_set_direction(pin(PIN_CHG_STAT), GPIO_MODE_INPUT);
  gpio_set_pull_mode(pin(PIN_CHG_STAT), GPIO_PULLUP_ONLY); esp_rom_delay_us(20);
  const int up = gpio_get_level(pin(PIN_CHG_STAT));
  gpio_set_pull_mode(pin(PIN_CHG_STAT), GPIO_PULLDOWN_ONLY); esp_rom_delay_us(20);
  const int down = gpio_get_level(pin(PIN_CHG_STAT));
  gpio_set_pull_mode(pin(PIN_CHG_STAT), GPIO_FLOATING);
  gpio_set_level(pin(PIN_CHG_STAT), 0); gpio_set_direction(pin(PIN_CHG_STAT), GPIO_MODE_OUTPUT);
  last = up == down ? (up ? Charge::kDone : Charge::kCharging) : Charge::kNone;
  asking = false;
  return last;
#else
  return Charge::kUnknown;
#endif
}
const char* chargeName(Charge c) {
  static const char* const n[] = {"on battery", "charging", "charged", "unknown"};
  return n[int(c)];
}

bool button() {
  static bool set = false;
  if (!set) { gpio_set_direction(pin(PIN_BTN), GPIO_MODE_INPUT); gpio_set_pull_mode(pin(PIN_BTN), GPIO_PULLUP_ONLY); esp_rom_delay_us(20); set = true; }
#if CONFIG_NF_FAKE_SENSORS
  if (esp_timer_get_time() < s_press) return true;
#endif
  return !s_emu && gpio_get_level(pin(PIN_BTN)) == 0;
}
#if CONFIG_NF_FAKE_SENSORS
void fakeCrashes(int resets, uint32_t tried, uint32_t done) {
  nvs_handle_t h;
  if (nvs_open("fake", NVS_READWRITE, &h) != ESP_OK) return;
  nvs_set_u32(h, "crash", uint32_t(resets) | tried << 8 | done << 16);
  nvs_commit(h); nvs_close(h);
}
void fakeRestore() {
  nvs_handle_t h; uint32_t v;
  if (nvs_open("fake", NVS_READWRITE, &h) != ESP_OK) return;
  if (nvs_get_u32(h, "crash", &v) == ESP_OK) { rtc_streak = v & 255; rtc_once.tried = v >> 8 & 255; rtc_once.done = v >> 16 & 255; nvs_erase_key(h, "crash"); nvs_commit(h); }
  nvs_close(h);
}
void fakePress(int ms) { s_press = esp_timer_get_time() + ms * 1000; }
#endif

void printPins() {
  char line[100]; int n = 0, k = 0;
#define X(name, g) \
  n += snprintf(line + n, sizeof line - n, "%-10s %2d   ", name, g); \
  if (++k % 5 == 0) { ESP_LOGI("pins", "%s", line); n = 0; }
  PIN_TABLE(X)
#undef X
  if (n) ESP_LOGI("pins", "%s", line);
}

void deepSleep() {
  // The three lines that switch loads stay low and are frozen there. They are RTC pads, and those hold one by one.
  // EN_FLT is not on the list: STBY alone keeps the bridges off, and held low its 10 k pull-up would cost 0.3 mA.
  static_assert(PIN_IR_PWM < 22 && PIN_STBY < 22 && PIN_CAM_EN < 22);
  for (int p : {PIN_IR_PWM, PIN_STBY, PIN_CAM_EN}) { drive(p, 0); gpio_hold_en(pin(p)); }
  // The charger's status line goes on sinking, see charge(): docked, full and asleep its 0.1 mA is about all the board draws,
  // and V31 would creep up. A digital pad, so it takes both calls. IDF switches off all the others before it sleeps.
#if PIN_CHG_STAT >= 0
  drive(PIN_CHG_STAT, 0); gpio_hold_en(pin(PIN_CHG_STAT)); gpio_deep_sleep_hold_en();
#endif
  while (button()) vTaskDelay(pdMS_TO_TICKS(10));     // or the same press would wake us again. Sleeping, so the idle task lives
  rtc_gpio_pullup_en(pin(PIN_BTN));
  rtc_gpio_pulldown_dis(pin(PIN_BTN));
  esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);      // keeps that pull-up alive
  esp_sleep_enable_ext0_wakeup(pin(PIN_BTN), 0);
  esp_deep_sleep_start();
}

}  // namespace app::board

// C++ constructors of global objects run before the scheduler, and there the FPU is still off: the first float operation
// is a coprocessor exception and the board never starts. (QEMU found this one.) Core 0's FPU goes on before them; the
// scheduler takes over the enable bit with the first task.
ESP_SYSTEM_INIT_FN(nf_fpu_for_constructors, CORE, BIT(0), 11) { xthal_set_cpenable(1); return ESP_OK; }

// A panic, whoever caused it, must not leave coils or LEDs energised while the back trace prints.
extern "C" {
void __real_esp_panic_handler(void* info);
void IRAM_ATTR __wrap_esp_panic_handler(void* info) {
  nf::ir::panicOff();
  nf::motor::panicOff();
  __real_esp_panic_handler(info);
}
}
