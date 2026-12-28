#include "nf_tof.h"
#include <atomic>
#include <cstring>
#include "driver/gpio.h"
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "silence.h"
#include "vl53l5cx_api.h"

namespace nf::tof {
namespace {

[[maybe_unused]] const char* TAG = "tof";

struct Driver {
  Config c;
  VL53L5CX_Configuration* dev = nullptr;
  VL53L5CX_ResultsData* res = nullptr;
  TaskHandle_t task = nullptr;
  SemaphoreHandle_t lock = nullptr;
  TofFrame frame;
  std::atomic<uint32_t> seq{0};
  std::atomic<uint8_t> want_hz{15};
  std::atomic<int64_t> t_int{0};
  Status st = {};
  bool asleep = false;
#if CONFIG_NF_FAKE_SENSORS
  FakeSource fake = nullptr;
#endif
};
Driver s;

void IRAM_ATTR onInt(void*) {
  s.t_int.store(esp_timer_get_time());
  BaseType_t hp = pdFALSE;
  vTaskNotifyGiveFromISR(s.task, &hp);
  if (hp) portYIELD_FROM_ISR();
}

// Range status, UM2884 section 5.5: 5 = 100 % valid, 9 = valid with a large pulse (often two merged targets), 6 = the
// wrap-around check was not done. Everything else is noise and is dropped.
uint8_t grade(uint8_t status) { return status == 5 ? 1 : status == 9 || status == 6 ? 2 : 0; }

void publish(int64_t t) {
  TofFrame f;
  f.t_us = t;
  uint8_t good = 0;
  for (int z = 0; z < 64; ++z) {
    const int k = mapCell(z, s.c.orient);
    const uint8_t n = s.res->nb_target_detected[z];
    int out = 0;
    for (int i = 0; i < int(VL53L5CX_NB_TARGET_PER_ZONE) && i < n; ++i) {
      const int j = z * int(VL53L5CX_NB_TARGET_PER_ZONE) + i;
      const int16_t mm = s.res->distance_mm[j];
      const uint8_t g = grade(s.res->target_status[j]);
      if (!g || mm < 20 || mm > 4500) continue;
      f.mm[k][out] = uint16_t(mm); f.ok[k][out] = g; ++out;
    }
    good = uint8_t(good + (out > 0));
  }
  xSemaphoreTake(s.lock, portMAX_DELAY);
  s.frame = f;
  xSemaphoreGive(s.lock);
  s.seq.fetch_add(1);
  if (s.st.t_last) { const float hz = 1e6f / float(t - s.st.t_last); s.st.hz = s.st.hz > 0 ? 0.8f * s.st.hz + 0.2f * hz : hz; }
  s.st.t_last = t; s.st.zones_ok = good; ++s.st.frames;
}

#if CONFIG_NF_FAKE_SENSORS
void taskMain(void*) {
  static int16_t mm[64][2]; static uint8_t st[64][2], n[64];
  TickType_t tick = xTaskGetTickCount();
  s.st.state = State::kRanging;
  for (;;) {
    const uint8_t hz = s.want_hz;
    s.st.state = hz ? State::kRanging : State::kPaused;
    vTaskDelayUntil(&tick, pdMS_TO_TICKS(1000 / (hz ? hz : 5)));
    if (!hz || !s.fake || !s.fake(mm, st, n)) continue;
    for (int z = 0; z < 64; ++z) {
      s.res->nb_target_detected[z] = n[z];
      for (int i = 0; i < 2; ++i) { s.res->distance_mm[z * 2 + i] = mm[z][i]; s.res->target_status[z * 2 + i] = st[z][i]; }
    }
    publish(esp_timer_get_time());
  }
}
#else
bool load() {
  s.st.state = State::kLoading;
  gpio_set_level(gpio_num_t(s.c.lpn), 0);
  vTaskDelay(pdMS_TO_TICKS(10));
  gpio_set_level(gpio_num_t(s.c.lpn), 1);
  vTaskDelay(pdMS_TO_TICKS(10));
  uint8_t alive = 0;
  if (vl53l5cx_is_alive(s.dev, &alive) || !alive) { s.st.state = State::kAbsent; return false; }
  const int64_t t0 = esp_timer_get_time();
  if (const uint8_t e = vl53l5cx_init(s.dev)) { ESP_LOGE(TAG, "firmware upload failed (%u)", e); s.st.state = State::kError; return false; }
  s.st.load_ms = uint16_t((esp_timer_get_time() - t0) / 1000);
  ESP_LOGI(TAG, "VL53L5CX ready, firmware upload %u ms", s.st.load_ms);
  s.asleep = false;
  return true;
}

bool startRanging(uint8_t hz) {
  uint8_t e = 0;
  if (s.asleep) { e |= vl53l5cx_set_power_mode(s.dev, VL53L5CX_POWER_MODE_WAKEUP); s.asleep = false; }
  e |= vl53l5cx_set_resolution(s.dev, VL53L5CX_RESOLUTION_8X8);
  e |= vl53l5cx_set_ranging_frequency_hz(s.dev, hz > 15 ? 15 : hz);
  e |= vl53l5cx_set_target_order(s.dev, VL53L5CX_TARGET_ORDER_CLOSEST);
  e |= vl53l5cx_set_sharpener_percent(s.dev, s.c.sharpener);
  // Continuous at full rate: best range and ambient immunity. Below that, short autonomous bursts to save power.
  e |= vl53l5cx_set_ranging_mode(s.dev, hz >= 10 ? VL53L5CX_RANGING_MODE_CONTINUOUS : VL53L5CX_RANGING_MODE_AUTONOMOUS);
  if (hz < 10) e |= vl53l5cx_set_integration_time_ms(s.dev, 10);
  e |= vl53l5cx_start_ranging(s.dev);
  if (e) { s.st.state = State::kError; return false; }
  s.st.state = State::kRanging;
  s.st.hz = 0; s.st.t_last = 0;
  return true;
}

void stopRanging(bool to_sleep) {
  vl53l5cx_stop_ranging(s.dev);
  if (to_sleep) { vl53l5cx_set_power_mode(s.dev, VL53L5CX_POWER_MODE_SLEEP); s.asleep = true; }
  s.st.state = State::kPaused;
}

void taskMain(void*) {
  int wait_s = 1;
  for (;;) {
    while (!load()) {                              // absent: look again, less and less often
      vTaskDelay(pdMS_TO_TICKS(wait_s * 1000));
      if (wait_s < 32) wait_s *= 2;
      ++s.st.restarts;
    }
    wait_s = 1;
    int hz = -1;                                   // nothing decided yet
    int miss = 0;
    for (;;) {
      const uint8_t want = s.want_hz;
      if (want != hz) {
        if (hz > 0) stopRanging(want == 0);
        else if (!want) {                          // told to pause while the upload ran: idle takes 1.3 mA, asleep 45 uA
          vl53l5cx_set_power_mode(s.dev, VL53L5CX_POWER_MODE_SLEEP); s.asleep = true; s.st.state = State::kPaused;
        }
        hz = want;
        if (hz && !startRanging(uint8_t(hz))) break;
        miss = 0;
      }
      if (!hz) { vTaskDelay(pdMS_TO_TICKS(50)); continue; }
      const bool irq = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1500 / hz)) > 0;
      uint8_t ready = 0;
      uint8_t e = vl53l5cx_check_data_ready(s.dev, &ready);
      if (!e && ready) {
        const int64_t t = irq ? s.t_int.load() : esp_timer_get_time();
        if (!irq) ++s.st.late;
        e = vl53l5cx_get_ranging_data(s.dev, s.res);
        if (!e) { publish(t - 500000 / hz); miss = 0; continue; }        // the middle of the integration
      }
      s.st.errors = s.dev->platform.errors;
      if (++miss > 8) { ESP_LOGW(TAG, "sensor went silent, starting over"); s.st.state = State::kError; break; }
    }
    ++s.st.restarts;
  }
}
#endif

}  // namespace

esp_err_t init(const Config& c) {
  if (s.task) return ESP_ERR_INVALID_STATE;
  s.c = c;
  s.want_hz = c.hz;
  s.lock = xSemaphoreCreateMutex();
  s.dev = new (std::nothrow) VL53L5CX_Configuration();
  s.res = new (std::nothrow) VL53L5CX_ResultsData();
  if (!s.lock || !s.dev || !s.res) return ESP_ERR_NO_MEM;
#if !CONFIG_NF_FAKE_SENSORS
  i2c_device_config_t d = {};
  d.dev_addr_length = I2C_ADDR_BIT_LEN_7;
  d.device_address = VL53L5CX_DEFAULT_I2C_ADDRESS >> 1;
  d.scl_speed_hz = uint32_t(c.khz) * 1000;
  const esp_err_t e = i2c_master_bus_add_device(c.bus, &d, &s.dev->platform.dev);
  if (e != ESP_OK) return e;
  gpio_config_t out = {};
  out.mode = GPIO_MODE_OUTPUT; out.pin_bit_mask = 1ULL << c.lpn;
  gpio_config(&out);
  gpio_config_t in = {};
  in.mode = GPIO_MODE_INPUT; in.pin_bit_mask = 1ULL << c.intr; in.pull_up_en = GPIO_PULLUP_ENABLE;
  in.intr_type = GPIO_INTR_NEGEDGE;
  gpio_config(&in);
#endif
  if (xTaskCreatePinnedToCore(taskMain, "nf_tof", 4096, nullptr, 12, &s.task, 0) != pdPASS) return ESP_ERR_NO_MEM;
#if !CONFIG_NF_FAKE_SENSORS
  return gpio_isr_handler_add(gpio_num_t(c.intr), onInt, nullptr);
#else
  (void)onInt;
  return ESP_OK;
#endif
}

// A reset of the ESP32 does not reset the sensor, and LPn does not stop it: 95 mA until the cells are empty. Without the 84 kB
// upload, the task and the driver state, because safe mode should do as little as possible.
esp_err_t silence(const Config& c) {
#if CONFIG_NF_FAKE_SENSORS
  s.st.state = State::kPaused; (void)c;
  return ESP_OK;
#else
  if (s.task) return ESP_ERR_INVALID_STATE;
  gpio_config_t out = {};
  out.mode = GPIO_MODE_OUTPUT; out.pin_bit_mask = 1ULL << c.lpn;
  gpio_config(&out);
  gpio_set_level(gpio_num_t(c.lpn), 1);                          // it only listens with LPn high
  VL53L5CX_Platform p = {};
  i2c_device_config_t d = {};
  d.dev_addr_length = I2C_ADDR_BIT_LEN_7;
  d.device_address = VL53L5CX_DEFAULT_I2C_ADDRESS >> 1;
  d.scl_speed_hz = 400000;
  esp_err_t e = i2c_master_bus_add_device(c.bus, &d, &p.dev);
  if (e != ESP_OK) return e;
  vTaskDelay(pdMS_TO_TICKS(10));
  const Silenced r = silenceSensor(&p);
  if (r.asleep) s.st.state = State::kPaused;
  e = !r.found ? ESP_ERR_NOT_FOUND : !r.asleep ? ESP_FAIL : r.stopped ? ESP_OK : ESP_ERR_TIMEOUT;
  i2c_master_bus_rm_device(p.dev);
  return e;
#endif
}

bool latest(TofFrame& f) {
  if (!s.lock || !s.seq.load()) return false;
  xSemaphoreTake(s.lock, portMAX_DELAY);
  f = s.frame;
  xSemaphoreGive(s.lock);
  return true;
}
uint32_t sequence() { return s.seq.load(); }
void setRate(uint8_t hz) {
  s.want_hz = hz;
  if (s.task) xTaskNotifyGive(s.task);           // at 2 Hz the task would otherwise notice up to 0.75 s later
}
void setOrient(uint8_t o) { s.c.orient = o & 7; }
Status status() { return s.st; }

#if CONFIG_NF_FAKE_SENSORS
void setFakeSource(FakeSource f) { s.fake = f; }
#endif

}  // namespace nf::tof
