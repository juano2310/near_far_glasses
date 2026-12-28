// Near Far: two HM01B0 eye cameras on one ESP32-S3 LCD_CAM port.
//
// Both sensors run from one MCLK, so their frame clocks can never drift apart. Raised together through their TRIG pins
// they stay in phase, and the 1 ms vertical gap is long enough to re-point the port at the other camera through the
// GPIO matrix. One port then takes L, R, L, R at 60 frames/s, 30 per eye.
//
// Line length is 384 clocks, not the sensor's minimum of 376. At a 6 MHz sensor core that is 64.0 us per line, exactly
// five periods of the 78.125 kHz LED PWM: every row sees the same light, at any exposure.
#pragma once
#include <cstddef>
#include <cstdint>
#include "driver/i2c_master.h"
#include "esp_err.h"

namespace nf::cam {

constexpr int kWinW = 324, kWinH = 244;                 // what the sensor sends in QVGA window mode
constexpr int kImgW = 320, kImgH = 240;                 // what the tracker gets
constexpr int kLineClocks = 384, kFrameLines = 260;
constexpr int kLinesPerChunk = 4;                       // one DMA descriptor, one interrupt
constexpr int kChunkBytes = kWinW * 2 * kLinesPerChunk; // one byte per nibble
constexpr int kChunksPerFrame = kWinH / kLinesPerChunk;
constexpr int kRing = 6;                                // chunks in flight: the task may be 1.2 ms late
static_assert(kWinH % kLinesPerChunk == 0 && kChunkBytes <= 4092 && kChunkBytes % 4 == 0);

struct EyePins { int8_t d[4]; int8_t pclk, fvld, lvld, trig; };

enum class Sync : uint8_t {
  kTrigger = 0,      // hardware trigger mode, both TRIG pins raised within 50 ns, then free running
  kI2c = 1,          // plain streaming started over I2C, phase measured and corrected by restarting
  kOneShot = 2,      // one frame per TRIG pulse, for low frame rates
};
enum class Ae : uint8_t { kOwn = 0, kSensor = 1, kManual = 2 };

struct Tune {                         // everything a bring-up session may want to flip. Kept in NVS by the app
  uint8_t mclk_mhz = 24;              // 24: LCD_CAM from the 240 MHz PLL tap. 20: fallback, 50 frames/s
  bool low_nibble_first = false;      // not verified on hardware: `cam tune` finds out
  bool pclk_inv = false;              // same
  Sync sync = Sync::kTrigger;
  Ae ae = Ae::kOwn;
  uint16_t exp_lines = 32;            // start value, or fixed in kManual
  uint16_t exp_max = 78;              // 5 ms: longer smears a saccade and lights the eye for no gain
  uint8_t again = 0;                  // analogue gain, 2^n, n = 0..3
  uint8_t ae_target = 70;             // wanted mean grey level of the middle of the picture
};

struct Config {
  EyePins left, right;
  int8_t mclk;
  bool trig_one_write;                // both TRIG pins in one GPIO bank
  i2c_master_bus_handle_t bus_left, bus_right;
  // Called from the camera task just before light is needed. lines = how many rows' worth from now.
  void (*expose)(int lines, void* arg) = nullptr;
  void* arg = nullptr;
  Tune tune;
};

struct Frame {
  const uint8_t* px = nullptr;        // kImgW x kImgH, stride kImgW
  bool right = false;
  int64_t t_mid_us = 0;               // middle of the exposure of the middle row, esp_timer clock
  uint32_t seq = 0;
  uint16_t exp_lines = 0;
  uint8_t gain = 0;
  void* token = nullptr;
};

struct EyeStats {
  bool present = false;
  uint16_t model = 0;                 // 0x01B0 when it is the right chip
  uint32_t frames = 0, shorts = 0, timeouts = 0, overruns = 0;
  uint32_t last_chunks = 0;
  float mean = 0;                     // picture brightness, from the exposure loop
  uint16_t exp_lines = 0;
  uint8_t gain = 0;
};
struct Stats {
  EyeStats eye[2];                    // 0 left, 1 right
  uint32_t skipped = 0;               // no free buffer: the tracker was late
  uint32_t resyncs = 0;
  uint32_t kicks = 0;                 // restarts because one eye alone had gone silent
  float fps = 0;                      // both eyes together
  int32_t phase_us = 0;               // right frame start minus left frame start
  int32_t period_us = 0;              // measured frame period
  int64_t last_frame_us = 0;
  bool running = false;
  uint8_t internal_buffers = 0;       // of the two eye pictures, how many are in internal RAM
};

esp_err_t init(const Config& c);              // starts the task on core 1, probes both sensors
bool present(bool right);
esp_err_t reprobe();                          // after a power cycle or a loose tail
esp_err_t start(float fps);                   // >= 25: free running. Below: one-shot frames at that rate
esp_err_t stop();                             // sensors to standby, port off
bool take(Frame& f, uint32_t timeout_ms);
void give(const Frame& f);
Stats stats();
const Tune& tune();
esp_err_t setTune(const Tune& t);             // re-programs the sensors, keeps running if it was running
void setEyes(bool left, bool right);          // bench use with one camera fitted

// Exclusive use of the cameras for one job: tuning, measuring, a bench run. Meanwhile start() and stop() from other tasks
// give up after 0.3 s with ESP_ERR_TIMEOUT. The job itself may call everything, and may claim twice.
class Claim { public: Claim(); ~Claim(); Claim(const Claim&) = delete; };
bool claimed();

void meter(const Frame& f);                   // exposure loop: call once per frame, cheap
void holdExposure(bool on);                   // freezes the loop while something else changes the light
int lineNs();                                 // 64000 at 24 MHz MCLK, 76800 at 20 MHz: 5 or 6 whole LED periods
void service();                               // low-priority task, ~20 Hz: sends exposure changes over I2C
float meanLevel(const Frame& f);              // sub-sampled mean of the middle of the picture

esp_err_t setTestPattern(uint8_t mode);       // 0 off, 1 colour bar, 2 walking one
esp_err_t reg(bool right, uint16_t addr, int write, uint8_t& value);   // write < 0 reads

// Bring-up instruments, no oscilloscope needed.
struct Measured {
  float mclk_mhz, pclk_mhz, fps, fvld_high_pct;
  int pclk_per_line, lines_per_frame;
};
esp_err_t measure(bool right, Measured& m);   // counts PCLK, LVLD and FVLD with PCNT. Stops the capture
struct TuneResult { uint32_t rough[2][2]; bool ok, pclk_inv, low_first; float margin; };  // [pclk_inv][low_first]
esp_err_t autotune(bool right, TuneResult& r);   // tries PCLK edge x nibble order, keeps the smooth one

#if CONFIG_NF_FAKE_SENSORS
// Fills one chunk with the nibble stream the sensor would send. Returns false when that eye is "unplugged".
using FakeSource = bool (*)(bool right, uint32_t seq, int first_line, int lines, uint8_t* nibbles);
void setFakeSource(FakeSource f);
void fakeSulk(int eye);                       // that eye goes silent until the sensors are started again. -1 none
float fakeExposure();                         // light per pixel against 32 lines at gain 1, so the loop closes
#endif

}  // namespace nf::cam
