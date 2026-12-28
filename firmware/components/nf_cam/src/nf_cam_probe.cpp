// The oscilloscope we do not have on a 10 mm board: two pulse counters look at the camera's own clocks.
#include "driver/pulse_cnt.h"
#include "driver/gpio.h"
#include "esp_check.h"
#include "esp_rom_gpio.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nf_cam.h"
#include "nf_cam_internal.h"

namespace nf::cam {
namespace {

// Counts rising edges on `edge` for `ms`, only while `gate` is high (gate < 0: always). -1 on error.
int64_t countEdges(int edge, int gate, int ms, int64_t& us) {
  pcnt_unit_config_t uc = {};
  uc.high_limit = 32767; uc.low_limit = -1;
  uc.flags.accum_count = 1;
  pcnt_unit_handle_t u = nullptr;
  if (pcnt_new_unit(&uc, &u) != ESP_OK) return -1;
  pcnt_chan_config_t cc = {};
  cc.edge_gpio_num = edge; cc.level_gpio_num = gate;
  pcnt_channel_handle_t ch = nullptr;
  int total = -1;
  if (pcnt_new_channel(u, &cc, &ch) == ESP_OK) {
    pcnt_channel_set_edge_action(ch, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_HOLD);
    pcnt_channel_set_level_action(ch, PCNT_CHANNEL_LEVEL_ACTION_KEEP,
                                  gate < 0 ? PCNT_CHANNEL_LEVEL_ACTION_KEEP : PCNT_CHANNEL_LEVEL_ACTION_HOLD);
    pcnt_unit_add_watch_point(u, 32767);
    pcnt_unit_enable(u);
    pcnt_unit_clear_count(u);
    const int64_t t0 = esp_timer_get_time();
    pcnt_unit_start(u);
    vTaskDelay(pdMS_TO_TICKS(ms));
    pcnt_unit_stop(u);
    us = esp_timer_get_time() - t0;
    pcnt_unit_get_count(u, &total);
    pcnt_unit_disable(u);
    pcnt_unit_remove_watch_point(u, 32767);
    pcnt_del_channel(ch);
  }
  pcnt_del_unit(u);
  return total;
}

}  // namespace

esp_err_t measure(bool right, Measured& m) {
  m = {};
  Claim job;
  stop();
  if (internalRunning()) return ESP_ERR_INVALID_STATE;
  const int pclk = internalPin(right, 0), lvld = internalPin(right, 1), fvld = internalPin(right, 2), mclk = internalPin(right, 3);
  int64_t us = 1;
  gpio_input_enable(gpio_num_t(mclk));                       // read back the pad, so a shorted MCLK shows
  const int64_t mc = countEdges(mclk, -1, 20, us);
  m.mclk_mhz = mc < 0 ? 0 : float(mc) / float(us);
  if (!internalOk(right)) { internalRestorePins(); return ESP_ERR_NOT_FOUND; }
  ESP_RETURN_ON_ERROR(internalStream(right, true), "cam", "stream on");
  vTaskDelay(pdMS_TO_TICKS(60));
  const int64_t pc = countEdges(pclk, -1, 100, us);
  m.pclk_mhz = float(pc) / float(us);
  const int64_t frames = countEdges(fvld, -1, 500, us);
  m.fps = frames * 1e6f / float(us);
  int64_t u1 = 1, u2 = 1;
  const int64_t gated = countEdges(pclk, lvld, 200, u1), lines = countEdges(lvld, -1, 200, u2);
  if (lines > 0) m.pclk_per_line = int(float(gated) / u1 / (float(lines) / u2) + 0.5f);
  if (m.fps > 1 && lines > 0) m.lines_per_frame = int(lines * 1e6f / float(u2) / m.fps + 0.5f);
  const int64_t in_frame = countEdges(pclk, fvld, 200, us);
  if (m.pclk_mhz > 0) m.fvld_high_pct = 100.f * float(in_frame) / float(us) / m.pclk_mhz;
  internalRestorePins();
  return internalStream(right, false);
}

}  // namespace nf::cam
