#include "nf_ir.h"
#include <atomic>
#include "driver/gpio.h"
#include "driver/rmt_tx.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_rom_gpio.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "soc/gpio_sig_map.h"
#include "soc/gpio_struct.h"

namespace nf::ir {
namespace {

const char* TAG = "ir";
constexpr uint32_t kRes = 80000000, kPeriod = 1024;   // ticks
constexpr int kSyms = 4;                              // one loop = 4 PWM periods, which keeps every burst under 1023 loops
constexpr uint32_t kLoopNs = kSyms * 12800;

rmt_channel_handle_t s_ch;
rmt_encoder_handle_t s_enc;
DRAM_ATTR int s_pin = -1;
uint32_t s_sig;                                       // the RMT signal on our pad, so that holdHigh can put it back
// Two copies: the driver reads the symbols while a burst starts, so a duty change writes the idle copy
rmt_symbol_word_t s_sym[2][kSyms];
std::atomic<uint8_t> s_use{0};
std::atomic<bool> s_on{false};
std::atomic<int> s_live{0};
std::atomic<int64_t> s_end{0};                        // when the queued light runs out
std::atomic<Fault> s_fault{Fault::kNone};
float s_duty = 20;
bool s_held = false;

bool IRAM_ATTR onDone(rmt_channel_handle_t, const rmt_tx_done_event_data_t*, void*) {
  s_live.fetch_sub(1);
  return false;
}

void IRAM_ATTR pinLow() {
  if (s_pin < 0) return;
  if (s_pin < 32) GPIO.out_w1tc = 1u << s_pin; else GPIO.out1_w1tc.val = 1u << (s_pin - 32);
  GPIO.func_out_sel_cfg[s_pin].func_sel = SIG_GPIO_OUT_IDX;            // the pad leaves the RMT
}
void pinBack() { GPIO.func_out_sel_cfg[s_pin].func_sel = s_sig; }

}  // namespace

esp_err_t init(int gpio) {
  if (s_ch) return ESP_ERR_INVALID_STATE;
  rmt_tx_channel_config_t c = {};
  c.gpio_num = gpio_num_t(gpio);
  c.clk_src = RMT_CLK_SRC_APB;
  c.resolution_hz = kRes;
  c.mem_block_symbols = 48;
  c.trans_queue_depth = 3;
  esp_err_t e = rmt_new_tx_channel(&c, &s_ch);
  if (e != ESP_OK) { s_ch = nullptr; s_fault = Fault::kDriver; return e; }
  s_pin = gpio;
  s_sig = GPIO.func_out_sel_cfg[gpio].func_sel;
  gpio_input_enable(gpio_num_t(gpio));                // so that padMoving() can see the pad
  pinLow();
  rmt_copy_encoder_config_t ec = {};
  ESP_RETURN_ON_ERROR(rmt_new_copy_encoder(&ec, &s_enc), TAG, "encoder");
  rmt_tx_event_callbacks_t cb = {};
  cb.on_trans_done = onDone;
  ESP_RETURN_ON_ERROR(rmt_tx_register_event_callbacks(s_ch, &cb, nullptr), TAG, "callback");
  ESP_RETURN_ON_ERROR(rmt_enable(s_ch), TAG, "enable");
  setDuty(s_duty);
  return ESP_OK;
}

void setDuty(float pct) {
  if (!(pct > kDutyMin)) pct = kDutyMin;              // also catches NaN
  if (pct > kDutyCeiling) pct = kDutyCeiling;
  static_assert(kDutyCeiling <= kDutyMax);
  s_duty = pct;
  const uint32_t hi = uint32_t(pct * 0.01f * kPeriod + 0.5f);
  const uint8_t n = s_use.load() ^ 1;
  rmt_symbol_word_t w = {};
  w.level0 = 1; w.duration0 = hi; w.level1 = 0; w.duration1 = kPeriod - hi;
  for (rmt_symbol_word_t& y : s_sym[n]) y.val = w.val;      // whole words, so a reader never sees half a symbol
  s_use.store(n);
}
float duty() { return s_duty; }

void enable(bool on) {
  if (!s_ch || (on && s_fault != Fault::kNone)) on = false;
  s_on = on;
  if (on) pinBack(); else pinLow();
}
bool enabled() { return s_on; }
bool lit() { return s_on && esp_timer_get_time() < s_end; }
bool padMoving() {
  if (s_pin < 0) return false;
  int high = 0;
  for (int i = 0; i < 48; ++i) { high += gpio_get_level(gpio_num_t(s_pin)); esp_rom_delay_us(1); }
  return high > 0;
}

void burst(uint32_t ns) {
  if (!s_on || s_live >= 3) return;                   // never wait here: the camera task is calling
  rmt_transmit_config_t t = {};
  t.loop_count = int((ns + kLoopNs - 1) / kLoopNs);
  if (t.loop_count > 1023) t.loop_count = 1023;       // 52 ms: one hardware batch, nothing left for an ISR to continue
  t.flags.queue_nonblocking = 1;                      // eot_level stays 0: the burst ends dark
  s_live.fetch_add(1);
  if (rmt_transmit(s_ch, s_enc, s_sym[s_use], sizeof s_sym[0], &t) != ESP_OK) { s_live.fetch_sub(1); return; }
  const int64_t now = esp_timer_get_time(), from = s_end > now ? s_end.load() : now;
  s_end = from + int64_t(t.loop_count) * kLoopNs / 1000;
}

void kill(Fault f) {
  s_fault = f;
  enable(false);
  ESP_LOGE(TAG, "illumination off, fault %d", int(f));
}
Fault fault() { return s_fault; }
void clearFault() { if (s_fault != Fault::kDriver) s_fault = Fault::kNone; }

bool pinHeld() { return s_held; }
void holdHigh(bool on) {
  if (s_pin < 0) return;
  s_held = on;
  if (on) {
    gpio_set_level(gpio_num_t(s_pin), 1);
    GPIO.func_out_sel_cfg[s_pin].func_sel = SIG_GPIO_OUT_IDX;
  } else {
    pinLow();
    if (s_on) pinBack();
  }
}

void IRAM_ATTR panicOff() { pinLow(); }

}  // namespace nf::ir
