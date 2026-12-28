// LCD_CAM and GDMA programming follows Espressif's esp32-camera (target/esp32s3/ll_cam.c, Apache-2.0): register values,
// reset order and the hand-made VSYNC pulse that the S3 wants after cam_start. The ring, the switching between two
// sensors and the nibble packing are ours.
#include "nf_cam.h"
#include <atomic>
#include <cmath>
#include <cstring>
#include "driver/gpio.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_private/esp_clk_tree_common.h"
#include "esp_private/gdma.h"
#include "esp_private/periph_ctrl.h"
#include "esp_rom_gpio.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "hal/dma_types.h"
#include "hm01b0.h"
#include "nf_cam_ae.h"
#include "nf_cam_internal.h"
#include "nf_cam_pack.h"
#include "sdkconfig.h"
#include "soc/gpio_pins.h"
#include "soc/gpio_sig_map.h"
#include "soc/gpio_struct.h"
#include "soc/lcd_cam_struct.h"
#include "soc/system_struct.h"

namespace nf::cam {
namespace {

const char* TAG = "cam";

constexpr uint32_t kEvChunk = 1, kEvFrameR = 2, kEvFrameL = 4, kEvCtl = 8;
constexpr int kBuffers = 2;
constexpr int kTaskPrio = 22, kTaskStack = 4096;
constexpr int kKeepFree = 100 * 1024;

struct Edge { std::atomic<int64_t> rise{0}, fall{0}; std::atomic<uint32_t> rises{0}, falls{0}; int64_t prev_rise = 0; };

struct Driver {
  Config c;
  Hm01b0 chip[2];                                  // index 0 = left, 1 = right, everywhere in this file
  bool ok[2] = {}, use[2] = {true, true};
  int told[2] = {-1, -1};
  Edge edge[2];
  EyeStats st[2];
  Stats all;

  gdma_channel_handle_t dma = nullptr;
  dma_descriptor_align4_t* desc = nullptr;
  uint8_t* ring = nullptr;
  std::atomic<uint32_t> head{0};                   // chunks finished by the DMA since the port was armed

  uint8_t* buf[kBuffers] = {};
  QueueHandle_t free_q = nullptr, ready_q = nullptr;
  TaskHandle_t task = nullptr;
  SemaphoreHandle_t lock = nullptr, idle = nullptr, inited = nullptr;
  esp_err_t init_err = ESP_OK;

  std::atomic<bool> run{false}, parked{true};
  float fps = 0;
  bool oneshot = false;
  uint32_t seq = 0;
  int64_t fps_t0 = 0; uint32_t fps_n = 0;
  int misphase = 0, stalls = 0, kicks = 0;
  std::atomic<int> claims{0};
  int fails[2] = {}; int64_t mute[2] = {};          // a camera that went silent is asked again every two seconds
  int64_t retry_at = 0;

  // exposure loop
  uint16_t want_lines[2] = {}, live_lines[2] = {};
  uint8_t want_gain[2] = {}, live_gain[2] = {};
  float level[2] = {};
  std::atomic<uint8_t> dirty{0}, settle[2] = {};
  std::atomic<bool> hold{false};

  // nibble-order test
  volatile bool roughness = false;
  uint32_t rough[2] = {};                          // [hi first, lo first]
#if CONFIG_NF_FAKE_SENSORS
  FakeSource fake = nullptr;
  std::atomic<int> sulk{-1};
#endif
};
Driver s;

using cam::lineNs;
inline int frameUs() { return kFrameLines * lineNs() / 1000; }
inline const EyePins& pins(int e) { return e ? s.c.right : s.c.left; }

// ---------------------------------------------------------------- interrupts

bool IRAM_ATTR onChunk(gdma_channel_handle_t, gdma_event_data_t*, void*) {
  s.head.fetch_add(1, std::memory_order_release);
  BaseType_t hp = pdFALSE;
  xTaskNotifyFromISR(s.task, kEvChunk, eSetBits, &hp);
  return hp == pdTRUE;
}

void IRAM_ATTR onFvld(void* arg) {
  const int e = int(intptr_t(arg));
  Edge& g = s.edge[e];
  const int64_t t = esp_timer_get_time();
  if (gpio_get_level(gpio_num_t(e ? s.c.right.fvld : s.c.left.fvld))) { g.rise.store(t); g.rises.fetch_add(1); }
  else { g.fall.store(t); g.falls.fetch_add(1); }
  BaseType_t hp = pdFALSE;
  xTaskNotifyFromISR(s.task, e ? kEvFrameR : kEvFrameL, eSetBits, &hp);
  if (hp) portYIELD_FROM_ISR();
}

// ---------------------------------------------------------------- port

#if !CONFIG_NF_FAKE_SENSORS
// Points the whole port at one camera. Eight ROM calls, about 2 us, done inside that camera's vertical gap.
void route(int e) {
  const EyePins& p = pins(e);
  for (int i = 0; i < 4; ++i) esp_rom_gpio_connect_in_signal(p.d[i], CAM_DATA_IN0_IDX + i, false);
  esp_rom_gpio_connect_in_signal(p.lvld, CAM_H_ENABLE_IDX, false);
  esp_rom_gpio_connect_in_signal(p.pclk, CAM_PCLK_IDX, s.c.tune.pclk_inv);
}

// FVLD does not reach LCD_CAM at all. The GPIO interrupt tells us that the sensor is between frames, and the port only
// wants to see VSYNC rise once after cam_start and stay high while data comes. That is what esp32-camera's
// ll_cam_do_vsync() makes out of an inverted pin, so firmware makes it here without the pin. FVLD polarity then cannot
// matter to the port, and no edge of the other camera can start a frame.
void makeVsync() {
  esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ZERO_INPUT, CAM_V_SYNC_IDX, false);
  esp_rom_delay_us(10);
  esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ONE_INPUT, CAM_V_SYNC_IDX, false);
}

void portStop() {
  LCD_CAM.cam_ctrl1.cam_start = 0;
  gdma_stop(s.dma);
}

void portArm() {
  LCD_CAM.cam_ctrl1.cam_start = 0;
  gdma_stop(s.dma);
  LCD_CAM.cam_ctrl1.cam_reset = 1;
  LCD_CAM.cam_ctrl1.cam_reset = 0;
  LCD_CAM.cam_ctrl1.cam_afifo_reset = 1;
  LCD_CAM.cam_ctrl1.cam_afifo_reset = 0;
  gdma_reset(s.dma);
  s.head.store(0, std::memory_order_release);
  LCD_CAM.cam_ctrl1.cam_rec_data_bytelen = kChunkBytes - 1;
  gdma_start(s.dma, intptr_t(s.desc));
  LCD_CAM.cam_ctrl.cam_update = 1;
  LCD_CAM.cam_ctrl1.cam_start = 1;
  makeVsync();
}
#endif

void mclkSet(int mhz) {
  // 24 MHz from the 240 MHz tap, 20 MHz from 160 MHz. Integer dividers, and the same PLL as the LED PWM.
  esp_clk_tree_enable_src(mhz == 20 ? SOC_MOD_CLK_PLL_F160M : SOC_MOD_CLK_PLL_D2, true);
  LCD_CAM.cam_ctrl.cam_clkm_div_b = 0;
  LCD_CAM.cam_ctrl.cam_clkm_div_a = 0;
  LCD_CAM.cam_ctrl.cam_clkm_div_num = mhz == 20 ? 8 : 10;
  LCD_CAM.cam_ctrl.cam_clk_sel = mhz == 20 ? 3 : 2;
  LCD_CAM.cam_ctrl.cam_update = 1;
}

esp_err_t inputPins() {
  gpio_config_t in = {};
  for (int e = 0; e < 2; ++e) {
    const EyePins& p = pins(e);
    in.pin_bit_mask |= 1ULL << p.pclk | 1ULL << p.fvld | 1ULL << p.lvld;
    for (int8_t d : p.d) in.pin_bit_mask |= 1ULL << d;
  }
  in.mode = GPIO_MODE_INPUT;
  in.pull_down_en = GPIO_PULLDOWN_ENABLE;          // sensor outputs float in standby, and with no camera fitted
  const esp_err_t r = gpio_config(&in);
  for (int e = 0; e < 2; ++e) {
    const gpio_num_t g = gpio_num_t(pins(e).fvld);
    gpio_set_intr_type(g, GPIO_INTR_ANYEDGE);
    gpio_intr_disable(g);
  }
  return r;
}

esp_err_t portInit() {
  PERIPH_RCC_ACQUIRE_ATOMIC(PERIPH_LCD_CAM_MODULE, refs) {
    (void)__DECLARE_RCC_RC_ATOMIC_ENV;
    if (refs == 0) {
      SYSTEM.perip_clk_en1.lcd_cam_clk_en = 1;
      SYSTEM.perip_rst_en1.lcd_cam_rst = 1;
      SYSTEM.perip_rst_en1.lcd_cam_rst = 0;
    }
  }
  LCD_CAM.cam_ctrl.val = 0;
  LCD_CAM.cam_ctrl.cam_vsync_filter_thres = 0;
  LCD_CAM.cam_ctrl.cam_vs_eof_en = 0;             // chunks end by byte count
  LCD_CAM.cam_ctrl1.val = 0;
  LCD_CAM.cam_ctrl1.cam_rec_data_bytelen = kChunkBytes - 1;
  LCD_CAM.cam_ctrl1.cam_vh_de_mode_en = 0;        // DE (LVLD) gates the data
  LCD_CAM.cam_rgb_yuv.val = 0;
  mclkSet(s.c.tune.mclk_mhz);

  gpio_config_t out = {};
  out.pin_bit_mask = 1ULL << s.c.mclk | 1ULL << s.c.left.trig | 1ULL << s.c.right.trig;
  out.mode = GPIO_MODE_OUTPUT;
  ESP_RETURN_ON_ERROR(gpio_config(&out), TAG, "outputs");
  gpio_set_level(gpio_num_t(s.c.left.trig), 0);
  gpio_set_level(gpio_num_t(s.c.right.trig), 0);
  esp_rom_gpio_connect_out_signal(s.c.mclk, CAM_CLK_IDX, false, false);

  ESP_RETURN_ON_ERROR(inputPins(), TAG, "inputs");
  for (int i = 4; i < 8; ++i) esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ZERO_INPUT, CAM_DATA_IN0_IDX + i, false);
  esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ONE_INPUT, CAM_V_SYNC_IDX, false);
  for (int e = 0; e < 2; ++e) {
    const gpio_num_t g = gpio_num_t(pins(e).fvld);
    ESP_RETURN_ON_ERROR(gpio_isr_handler_add(g, onFvld, reinterpret_cast<void*>(intptr_t(e))), TAG, "fvld isr");
    gpio_intr_disable(g);                          // handler_add enables it
  }

  s.ring = static_cast<uint8_t*>(heap_caps_aligned_alloc(4, kRing * kChunkBytes, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL));
  s.desc = static_cast<dma_descriptor_align4_t*>(
      heap_caps_aligned_alloc(4, kRing * sizeof(dma_descriptor_align4_t), MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL));
  ESP_RETURN_ON_FALSE(s.ring && s.desc, ESP_ERR_NO_MEM, TAG, "ring");
  memset(s.ring, 0, kRing * kChunkBytes);
  for (int i = 0; i < kRing; ++i) {
    s.desc[i] = {};
    s.desc[i].dw0.size = kChunkBytes;
    s.desc[i].dw0.owner = DMA_DESCRIPTOR_BUFFER_OWNER_DMA;
    s.desc[i].buffer = s.ring + i * kChunkBytes;
    s.desc[i].next = &s.desc[(i + 1) % kRing];
  }
  gdma_channel_alloc_config_t ac = {};
  ac.direction = GDMA_CHANNEL_DIRECTION_RX;
  ESP_RETURN_ON_ERROR(gdma_new_ahb_channel(&ac, &s.dma), TAG, "gdma");
  ESP_RETURN_ON_ERROR(gdma_connect(s.dma, GDMA_MAKE_TRIGGER(GDMA_TRIG_PERIPH_CAM, 0)), TAG, "gdma connect");
  gdma_strategy_config_t strat = {};               // no owner check: the ring runs for ever
  gdma_apply_strategy(s.dma, &strat);
  gdma_transfer_config_t tc = {};
  tc.max_data_burst_size = 16;
  gdma_config_transfer(s.dma, &tc);
  gdma_rx_event_callbacks_t cb = {};
  cb.on_recv_eof = onChunk;
  return gdma_register_rx_event_callbacks(s.dma, &cb, nullptr);
}

// ---------------------------------------------------------------- sensors

void trig(bool left, bool right) {
  const EyePins &l = s.c.left, &r = s.c.right;
  if (s.c.trig_one_write) {                        // one store, one APB cycle: both sensors see the same MCLK edge
    uint32_t set = 0, clr = 0;
    (left ? set : clr) |= 1u << (l.trig & 31);
    (right ? set : clr) |= 1u << (r.trig & 31);
    if (l.trig < 32) { GPIO.out_w1tc = clr; GPIO.out_w1ts = set; }
    else { GPIO.out1_w1tc.val = clr; GPIO.out1_w1ts.val = set; }
  } else {                                         // two banks: two stores with interrupts off, some 50 ns apart
    static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
    portENTER_CRITICAL(&mux);
    gpio_set_level(gpio_num_t(l.trig), left);
    gpio_set_level(gpio_num_t(r.trig), right);
    portEXIT_CRITICAL(&mux);
  }
}

void probeAll() {
  for (int e = 0; e < 2; ++e) {
    uint16_t m = 0;
    esp_err_t r = s.chip[e].probe(m);
    s.st[e].model = m;
    s.ok[e] = r == ESP_OK && m == 0x01B0;
    if (s.ok[e]) r = s.chip[e].configure(s.c.tune);
    s.ok[e] = s.ok[e] && r == ESP_OK;
    s.st[e].present = s.ok[e];
    s.want_lines[e] = s.live_lines[e] = s.c.tune.exp_lines;
    s.want_gain[e] = s.live_gain[e] = s.c.tune.again;
    if (s.told[e] == int(s.ok[e])) continue;         // retried every two seconds: say it once
    s.told[e] = s.ok[e];
    if (s.ok[e]) ESP_LOGI(TAG, "%s eye: HM01B0", e ? "right" : "left");
    else ESP_LOGW(TAG, "%s eye: no camera (id 0x%04X, %s)", e ? "right" : "left", m, esp_err_to_name(r));
  }
}

bool usable(int e) {
#if CONFIG_NF_FAKE_SENSORS
  return s.use[e] && s.fake;
#else
  return s.use[e] && s.ok[e];
#endif
}

void sensorsStart() {
  for (Edge& g : s.edge) { g.rises = 0; g.falls = 0; g.rise = 0; g.fall = 0; g.prev_rise = 0; }
  s.misphase = 0;
#if CONFIG_NF_FAKE_SENSORS
  s.sulk = -1;
#else
  for (int e = 0; e < 2; ++e) if (usable(e)) gpio_intr_enable(gpio_num_t(pins(e).fvld));
  if (s.oneshot || s.c.tune.sync == Sync::kTrigger) {
    trig(false, false);
    for (int e = 0; e < 2; ++e) if (usable(e)) s.chip[e].mode(Hm01b0::kTrigStream);
    if (!s.oneshot) { esp_rom_delay_us(50); trig(usable(0), usable(1)); }
  } else {
    for (int e = 0; e < 2; ++e) if (usable(e)) s.chip[e].mode(Hm01b0::kStream);     // about 0.15 ms apart
  }
#endif
}

void sensorsStop() {
#if !CONFIG_NF_FAKE_SENSORS
  trig(false, false);
  for (int e = 0; e < 2; ++e) if (s.ok[e]) s.chip[e].mode(Hm01b0::kStandby);
  for (int e = 0; e < 2; ++e) gpio_intr_disable(gpio_num_t(pins(e).fvld));
#endif
}

// ---------------------------------------------------------------- one frame

void unpackChunk(const uint8_t* nib, int chunk, uint8_t* img) {
  for (int l = 0; l < kLinesPerChunk; ++l) {
    const int y = chunk * kLinesPerChunk + l - (kWinH - kImgH) / 2;
    const uint8_t* src = nib + l * kWinW * 2 + (kWinW - kImgW);     // two pixels in = four nibble bytes
    if (s.roughness && l == 1) lineRoughness(src, kImgW, s.rough[0], s.rough[1]);
    if (img && y >= 0 && y < kImgH) packLine(src, img + y * kImgW, kImgW, s.c.tune.low_nibble_first);
  }
}

enum class Got { kFrame, kShort, kTimeout, kOverrun, kAborted };

#if CONFIG_NF_FAKE_SENSORS
float s_fake_exp = 1;
Got capture(int e, uint8_t* img, int64_t& t_first) {
  // Same ring, same packing, same frame clock. Only the DMA is replaced by the scene player.
  static int64_t next = 0;
  const int64_t now = esp_timer_get_time();
  if (next < now - 4 * frameUs()) next = now;
  t_first = next;
  next += frameUs();
  if (s.c.expose) s.c.expose(kFrameLines, s.c.arg);
  s_fake_exp = float(s.live_lines[e] << s.live_gain[e]) / 32;
  for (int k = 0; k < kChunksPerFrame; ++k) {
    if (!s.run) return Got::kAborted;
    uint8_t* slot = s.ring + (k % kRing) * kChunkBytes;
    if (e == s.sulk || !s.fake(e, s.seq, k * kLinesPerChunk, kLinesPerChunk, slot)) { vTaskDelay(pdMS_TO_TICKS(100)); return Got::kTimeout; }
    unpackChunk(slot, k, img);
  }
  const int64_t left = next - esp_timer_get_time();
  if (left > 1000) vTaskDelay(pdMS_TO_TICKS(left / 1000)); else taskYIELD();
  return Got::kFrame;
}
#else
// Sleeps until one of the wanted events, or until the deadline. False = deadline.
bool waitEv(uint32_t want, int64_t deadline) {
  uint32_t got = 0;
  for (;;) {
    const int64_t left = deadline - esp_timer_get_time();
    if (left <= 0) return false;
    xTaskNotifyWait(0, UINT32_MAX, &got, pdMS_TO_TICKS(left / 1000) + 1);
    if (got & (want | kEvCtl)) return true;
  }
}

Got capture(int e, uint8_t* img, int64_t& t_first) {
  const gpio_num_t fv = gpio_num_t(pins(e).fvld);
  Edge& g = s.edge[e];
  const uint32_t ev = e ? kEvFrameR : kEvFrameL;
  int64_t deadline = esp_timer_get_time() + 3 * frameUs() + 10000;

  // 1. Only switch while this camera is between frames. In phase, that is already true when the other one finishes.
  while (gpio_get_level(fv)) if (!s.run || !waitEv(ev, deadline)) return s.run ? Got::kTimeout : Got::kAborted;

  // 2. Take over the port. Lit rows start one exposure before the first row is read.
  route(e);
  portArm();
  const uint32_t rises = g.rises.load(), falls = g.falls.load();      // the next edges belong to our frame
  // One frame's worth of light per frame. A sensor woken by TRIG may need a frame to settle: light for two and a half
  if (s.c.expose) s.c.expose(s.oneshot ? kFrameLines * 5 / 2 : kFrameLines, s.c.arg);
  if (s.oneshot) { esp_rom_delay_us(150); trig(e == 0, e == 1); }     // 150 us: the LED driver's second gate charges

  // 3. Pack chunks as they land.
  uint32_t tail = 0;
  Got r = Got::kFrame;
  while (tail < kChunksPerFrame) {
    if (s.head.load(std::memory_order_acquire) == tail) {
      if (g.falls.load() != falls) {               // the frame ended early. Give the last bytes 0.2 ms, then give up
        esp_rom_delay_us(200);
        if (s.head.load(std::memory_order_acquire) == tail) { r = Got::kShort; break; }
        continue;
      }
      if (!s.run) { r = Got::kAborted; break; }
      if (!waitEv(kEvChunk | ev, deadline)) { r = Got::kTimeout; break; }
      continue;
    }
    if (s.head.load(std::memory_order_acquire) - tail >= kRing) { r = Got::kOverrun; break; }
    unpackChunk(s.ring + (tail % kRing) * kChunkBytes, int(tail), img);
    if (s.head.load(std::memory_order_acquire) - tail >= kRing) { r = Got::kOverrun; break; }   // overwritten meanwhile
    ++tail;
  }
  portStop();
  if (s.oneshot) trig(false, false);
  s.st[e].last_chunks = tail;
  // First row time: from the FVLD edge when we saw it, otherwise back from now.
  t_first = g.rises.load() != rises ? g.rise.load() : esp_timer_get_time() - int64_t(kWinH) * lineNs() / 1000;
  return r;
}
#endif

#if !CONFIG_NF_FAKE_SENSORS
void watchPhase() {
  const int64_t l = s.edge[0].rise, r = s.edge[1].rise;
  const int T = frameUs();
  for (Edge& g : s.edge) {                          // both free-run, so any two rises are whole periods apart
    const int64_t t = g.rise;
    if (g.prev_rise && t > g.prev_rise) {
      const int n = int((t - g.prev_rise + T / 2) / T);
      if (n > 0 && n < 5) s.all.period_us = int32_t((t - g.prev_rise) / n);
    }
    g.prev_rise = t;
  }
  if (!l || !r || s.oneshot || !usable(0) || !usable(1)) return;
  int d = int((r - l) % T);
  if (d > T / 2) d -= T;
  if (d < -T / 2) d += T;
  s.all.phase_us = d;
  if (std::abs(d) < 600) { s.misphase = 0; return; }      // the gap is 1024 us; leave 0.4 ms for the switch
  if (++s.misphase > 20 && s.all.resyncs < 5) {
    ESP_LOGW(TAG, "cameras %d us out of step, restarting both", d);
    ++s.all.resyncs;
    sensorsStop();
    vTaskDelay(pdMS_TO_TICKS(40));
    sensorsStart();
  }
}
#endif

void freeRun() {
  int e = 1;
  int bad = 0;
  int64_t slot = esp_timer_get_time();
  sensorsStart();
  while (s.run) {
    const int64_t t_now = esp_timer_get_time();
    if ((!usable(e) || t_now < s.mute[e]) && usable(e ^ 1) && t_now >= s.mute[e ^ 1]) e ^= 1;
    if (!usable(e)) {                                // nothing to look at: retry the probe every two seconds
      vTaskDelay(pdMS_TO_TICKS(50));
      s.all.fps = 0;
#if !CONFIG_NF_FAKE_SENSORS
      if (esp_timer_get_time() > s.retry_at && s.stalls < 5) {
        s.retry_at = esp_timer_get_time() + 2000000;
        ++s.stalls;
        probeAll();
        if (usable(0) || usable(1)) sensorsStart();
      }
#endif
      continue;
    }
    uint8_t* img = nullptr;
    xQueueReceive(s.free_q, &img, 0);
    int64_t t_first = 0;
    const Got r = capture(e, img, t_first);
    const bool nobuf = r == Got::kFrame && !img;
    EyeStats& st = s.st[e];
    if (r == Got::kFrame) {
      ++st.frames; bad = 0; s.stalls = 0; s.fails[e] = 0;
      s.all.last_frame_us = esp_timer_get_time();
      if (img) {
        Frame f;
        f.px = img; f.token = img; f.right = e; f.seq = s.seq;
        f.exp_lines = s.live_lines[e]; f.gain = s.live_gain[e];
        f.t_mid_us = t_first + (int64_t(kWinH / 2) * lineNs() - int64_t(f.exp_lines) * lineNs() / 2) / 1000;
        if (xQueueSend(s.ready_q, &f, 0) != pdTRUE) { xQueueSend(s.free_q, &img, 0); ++s.all.skipped; }
        img = nullptr;
      } else ++s.all.skipped;
      ++s.fps_n;
      const int64_t now = esp_timer_get_time();
      if (now - s.fps_t0 > 1000000) { s.all.fps = s.fps_n * 1e6f / float(now - s.fps_t0); s.fps_n = 0; s.fps_t0 = now; }
#if !CONFIG_NF_FAKE_SENSORS
      watchPhase();
#endif
    } else if (r != Got::kAborted) {
      if (r == Got::kShort) ++st.shorts; else if (r == Got::kOverrun) ++st.overruns; else ++st.timeouts;
      if (++s.fails[e] >= 5 && usable(e ^ 1) && s.fails[e ^ 1] == 0) {
        s.fails[e] = 4; s.mute[e] = esp_timer_get_time() + 2000000;
        // The other eye keeps `bad` at zero, so nothing below would ever wake this one again. A lost start command (busy
        // I2C, a camera that browned out) would mean one eye until the next idle. Ask it again, a few times.
        if (s.kicks < 5) {
          ++s.kicks; ++s.all.kicks;
          sensorsStop(); vTaskDelay(pdMS_TO_TICKS(40)); sensorsStart();
        }
      }
      if (++bad == 12) {                             // ~0.7 s of nothing useful: say so once, then start over
        ESP_LOGW(TAG, "%s eye: no whole frame (%lu short, %lu late, %lu silent), restarting", e ? "right" : "left",
                 (unsigned long)st.shorts, (unsigned long)st.overruns, (unsigned long)st.timeouts);
        bad = 0; s.all.fps = 0;
        sensorsStop();
        vTaskDelay(pdMS_TO_TICKS(100));
        sensorsStart();
      }
    }
    if (img) xQueueSend(s.free_q, &img, 0);
    ++s.seq;
    // A frame that found no buffer was not seen by the tracker. Offer the same eye again: with strict alternation a
    // tracker that needs two frame times would only ever get one of the two eyes.
    if (!nobuf) e ^= 1;
    if (s.oneshot && s.fps > 0) {
      slot += int64_t(1e6f / s.fps);
      // The frame edge that follows the last chunk is a notification as well, so one wait is not enough
      for (int64_t left; s.run && (left = slot - esp_timer_get_time()) > 1000;) ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(left / 1000));
      if (slot - esp_timer_get_time() < -200000) slot = esp_timer_get_time();
    }
  }
  sensorsStop();
  s.all.fps = 0;
}

void taskMain(void*) {
  // Initialised here so that the DMA and GPIO interrupts land on this core.
  s.init_err = portInit();
  vTaskDelay(pdMS_TO_TICKS(3));                    // the sensor's I2C runs from MCLK, which has only just started
  if (s.init_err == ESP_OK) probeAll();
  xSemaphoreGive(s.inited);
  for (;;) {
    s.parked = true;
    xSemaphoreGive(s.idle);
    while (!s.run) ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    s.parked = false;
    freeRun();
  }
}

}  // namespace

// ---------------------------------------------------------------- interface

esp_err_t init(const Config& c) {
  if (s.task) return ESP_ERR_INVALID_STATE;
  s.c = c;
  s.lock = xSemaphoreCreateRecursiveMutex();       // start() inside setTune() inside autotune(): one task, one job
  s.idle = xSemaphoreCreateBinary();
  s.inited = xSemaphoreCreateBinary();
  s.free_q = xQueueCreate(kBuffers, sizeof(uint8_t*));
  s.ready_q = xQueueCreate(kBuffers, sizeof(Frame));
  if (!s.lock || !s.idle || !s.inited || !s.free_q || !s.ready_q) return ESP_ERR_NO_MEM;
  for (uint8_t*& b : s.buf) {
    // Internal RAM while there is enough of it. What starts after the cameras (trackers, stacks, depth sensor, DMA ring)
    // takes about 85 kB, and it must not run dry: then the picture goes to PSRAM. That costs a millisecond or two per
    // full search and nothing while following, because the cache holds the neighbourhood of the pupil.
    const bool room = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT) > size_t(kImgW * kImgH + kKeepFree);
    if (room) b = static_cast<uint8_t*>(heap_caps_aligned_alloc(4, kImgW * kImgH, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    if (b) ++s.all.internal_buffers;
    else b = static_cast<uint8_t*>(heap_caps_aligned_alloc(4, kImgW * kImgH, MALLOC_CAP_SPIRAM));
    if (!b) return ESP_ERR_NO_MEM;
    xQueueSend(s.free_q, &b, 0);
  }
  for (int e = 0; e < 2; ++e) ESP_RETURN_ON_ERROR(s.chip[e].attach(e ? c.bus_right : c.bus_left), TAG, "i2c");
  if (xTaskCreatePinnedToCore(taskMain, "nf_cam", kTaskStack, nullptr, kTaskPrio, &s.task, 1) != pdPASS) return ESP_ERR_NO_MEM;
  xSemaphoreTake(s.inited, portMAX_DELAY);
  xSemaphoreTake(s.idle, portMAX_DELAY);
  return s.init_err;
}

bool present(bool right) {
#if CONFIG_NF_FAKE_SENSORS
  return s.fake != nullptr;
#else
  return s.ok[right];
#endif
}

Claim::Claim() { if (s.lock) { xSemaphoreTakeRecursive(s.lock, portMAX_DELAY); ++s.claims; } }
Claim::~Claim() { if (s.lock) { --s.claims; xSemaphoreGiveRecursive(s.lock); } }
bool claimed() { return s.claims > 0; }

esp_err_t start(float fps) {
  if (!s.task || s.init_err != ESP_OK) return ESP_ERR_INVALID_STATE;
  if (xSemaphoreTakeRecursive(s.lock, pdMS_TO_TICKS(300)) != pdTRUE) return ESP_ERR_TIMEOUT;
  const bool one = fps < 25 || s.c.tune.sync == Sync::kOneShot;
  if (s.run && (one != s.oneshot || fps != s.fps)) stop();
  s.oneshot = one;
  s.fps = fps;
  if (!s.run) {
    xSemaphoreTake(s.idle, 0);
    s.stalls = 0; s.kicks = 0; s.fails[0] = s.fails[1] = 0; s.mute[0] = s.mute[1] = 0; s.fps_t0 = esp_timer_get_time(); s.fps_n = 0; s.all.resyncs = 0; s.retry_at = s.fps_t0 + 2000000;
    s.run = true;
    xTaskNotify(s.task, kEvCtl, eSetBits);
  }
  xSemaphoreGiveRecursive(s.lock);
  return ESP_OK;
}

esp_err_t stop() {
  if (!s.task) return ESP_ERR_INVALID_STATE;
  if (xSemaphoreTakeRecursive(s.lock, pdMS_TO_TICKS(300)) != pdTRUE) return ESP_ERR_TIMEOUT;
  if (s.run) {
    s.run = false;
    xTaskNotify(s.task, kEvCtl, eSetBits);
    if (xSemaphoreTake(s.idle, pdMS_TO_TICKS(1000)) != pdTRUE) ESP_LOGE(TAG, "camera task did not stop");
  }
  xSemaphoreGiveRecursive(s.lock);
  return ESP_OK;
}

bool take(Frame& f, uint32_t timeout_ms) {
  // Never initialised: that is safe mode, or no memory. The eye task still lives from this wait, and a queue that does not
  // exist is an assertion in FreeRTOS, so safe mode would crash and start itself again for ever
  if (!s.ready_q) { vTaskDelay(pdMS_TO_TICKS(timeout_ms)); return false; }
  return xQueueReceive(s.ready_q, &f, pdMS_TO_TICKS(timeout_ms)) == pdTRUE;
}
void give(const Frame& f) {
  uint8_t* b = static_cast<uint8_t*>(f.token);
  if (b && s.free_q) xQueueSend(s.free_q, &b, 0);
}

Stats stats() {
  Stats r = s.all;
  for (int e = 0; e < 2; ++e) {
    r.eye[e] = s.st[e];
    r.eye[e].present = present(e);
    r.eye[e].exp_lines = s.live_lines[e]; r.eye[e].gain = s.live_gain[e]; r.eye[e].mean = s.level[e];
  }
  r.running = s.run;
  return r;
}

const Tune& tune() { return s.c.tune; }

esp_err_t setTune(const Tune& t) {
  if (!s.task) return ESP_ERR_INVALID_STATE;
  Claim job;
  const bool was = s.run;
  const float fps = s.fps;
  stop();
  const bool clk = t.mclk_mhz != s.c.tune.mclk_mhz;
  s.c.tune = t;
  if (clk) { mclkSet(t.mclk_mhz); vTaskDelay(pdMS_TO_TICKS(2)); }
  esp_err_t r = ESP_OK;
  for (int e = 0; e < 2; ++e) if (s.ok[e]) {
    const esp_err_t q = s.chip[e].configure(t);
    if (q != ESP_OK) r = q;
    s.want_lines[e] = s.live_lines[e] = t.exp_lines;
    s.want_gain[e] = s.live_gain[e] = t.again;
  }
  if (was) start(fps);
  return r;
}

esp_err_t reprobe() {
  Claim job;
  const bool was = s.run;
  const float fps = s.fps;
  stop();
  probeAll();
  if (was) start(fps);
  return s.ok[0] || s.ok[1] ? ESP_OK : ESP_ERR_NOT_FOUND;
}

void setEyes(bool l, bool r) { s.use[0] = l; s.use[1] = r; }

// ---------------------------------------------------------------- exposure

float meanLevel(const Frame& f) {
  uint32_t sum = 0, n = 0;
  for (int y = 40; y < kImgH - 40; y += 8) for (int x = 56; x < kImgW - 56; x += 8) { sum += f.px[y * kImgW + x]; ++n; }
  return float(sum) / float(n);
}

void meter(const Frame& f) {
  const int e = f.right;
  s.level[e] = meanLevel(f);
  const Tune& t = s.c.tune;
  if (t.ae != Ae::kOwn || s.hold || (s.dirty.load() & (1 << e))) return;
  if (s.settle[e]) { --s.settle[e]; return; }              // still a picture with the exposure before
  uint16_t lines = s.live_lines[e]; uint8_t g = s.live_gain[e];
  if (!aeStep(s.level[e], lines, g, t.exp_max, t.ae_target)) return;
  s.want_lines[e] = lines; s.want_gain[e] = g;
  s.dirty.fetch_or(uint8_t(1 << e));
}

void holdExposure(bool on) { s.hold = on; }
int lineNs() { return s.c.tune.mclk_mhz == 20 ? 76800 : 64000; }

void service() {
  const uint8_t d = s.dirty.load();
  for (int e = 0; e < 2; ++e) if (d & (1 << e)) {
#if !CONFIG_NF_FAKE_SENSORS
    if (s.ok[e] && s.chip[e].exposure(s.want_lines[e], s.want_gain[e]) != ESP_OK) continue;    // try again next time
#endif
    s.live_lines[e] = s.want_lines[e]; s.live_gain[e] = s.want_gain[e];
    s.settle[e] = kAeSettle;
    s.dirty.fetch_and(uint8_t(~(1 << e)));
  }
}

// ---------------------------------------------------------------- bench

esp_err_t setTestPattern(uint8_t mode) {
  esp_err_t r = ESP_ERR_NOT_FOUND;
  const uint8_t v = mode == 2 ? 0x11 : mode == 1 ? 0x01 : 0x00;
  for (int e = 0; e < 2; ++e) if (s.ok[e]) { r = s.chip[e].write(0x0601, v); if (r == ESP_OK) r = s.chip[e].write(0x0104, 1); }
  return r;
}

esp_err_t reg(bool right, uint16_t addr, int write, uint8_t& value) {
  Hm01b0& c = s.chip[right];
  if (write >= 0) { const esp_err_t r = c.write(addr, uint8_t(write)); if (r != ESP_OK) return r; }
  return c.read(addr, value);
}

esp_err_t autotune(bool right, TuneResult& r) {
  r = {};
  if (!usable(right)) return ESP_ERR_NOT_FOUND;
  Claim job;                                         // an idle look at the eyes would start the port in the middle of this
  const Tune keep = s.c.tune;
  const bool l0 = s.use[0], r0 = s.use[1];
  setEyes(!right, right);
  for (int inv = 0; inv < 2; ++inv) {
    stop();
    s.c.tune.pclk_inv = inv;
    s.rough[0] = s.rough[1] = 0;
    start(60);
    // Count whole frames, do not take them: the tracker's task waits on the same queue with a higher priority and would
    // get every single one. The numbers come from the camera task anyway.
    const uint32_t f0 = s.st[right].frames;
    s.roughness = true;
    for (int i = 0; i < 120 && s.st[right].frames - f0 < 6; ++i) vTaskDelay(pdMS_TO_TICKS(10));
    s.roughness = false;
    const uint32_t seen = s.st[right].frames - f0;
    r.rough[inv][0] = seen ? s.rough[0] / seen : 0;
    r.rough[inv][1] = seen ? s.rough[1] / seen : 0;
  }
  stop();
  uint32_t best = UINT32_MAX, second = UINT32_MAX;
  for (int i = 0; i < 2; ++i) for (int j = 0; j < 2; ++j) {
    const uint32_t v = r.rough[i][j];
    if (!v) continue;                                 // no frames, or a dead flat picture
    if (v < best) { second = best; best = v; r.pclk_inv = i; r.low_first = j; } else if (v < second) second = v;
  }
  // Both clock edges may work (that is the wish: it means there is margin), so compare the nibble orders on the best edge.
  const uint32_t other = best == UINT32_MAX ? 0 : r.rough[r.pclk_inv][!r.low_first];
  r.margin = best == UINT32_MAX || !best ? 0 : float(other) / float(best);
  r.ok = r.margin > 1.5f;
  s.c.tune = keep;
  if (r.ok) { s.c.tune.pclk_inv = r.pclk_inv; s.c.tune.low_nibble_first = r.low_first; }
  setEyes(l0, r0);
  return ESP_OK;
}

// nf_cam_probe.cpp needs these
int internalPin(bool right, int which) {
  const EyePins& p = pins(right);
  return which == 0 ? p.pclk : which == 1 ? p.lvld : which == 2 ? p.fvld : s.c.mclk;
}
void internalRestorePins() { inputPins(); }
bool internalOk(bool right) { return s.ok[right]; }
bool internalRunning() { return s.run; }
esp_err_t internalStream(bool right, bool on) {
  if (on) {
    if (s.c.tune.sync == Sync::kI2c) return s.chip[right].mode(Hm01b0::kStream);
    const esp_err_t r = s.chip[right].mode(Hm01b0::kTrigStream);
    trig(!right, right);
    return r;
  }
  trig(false, false);
  return s.chip[right].mode(Hm01b0::kStandby);
}

#if CONFIG_NF_FAKE_SENSORS
void setFakeSource(FakeSource f) { s.fake = f; }
void fakeSulk(int eye) { s.sulk = eye; }
float fakeExposure() { return s_fake_exp; }
#endif

}  // namespace nf::cam
