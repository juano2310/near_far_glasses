#include "nf_fake.h"
#include "sdkconfig.h"
#if CONFIG_NF_FAKE_SENSORS
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <strings.h>
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "miniz.h"
#include "nf_cam.h"
#include "nf_ir.h"
#include "nf_motor.h"
#include "nf_tof.h"

extern const uint8_t eyes_start[] asm("_binary_fake_eyes_bin_start");

namespace nf::fake {
namespace {
const char* TAG = "fake";

uint8_t* s_px[2][2];                       // [left/right][shown, being unpacked]
uint8_t* s_shut[2];
std::atomic<int> s_side[2] = {0, 0};
std::atomic<int> s_scene{0};
std::atomic<bool> s_script{true}, s_blink{false}, s_ir_stuck{false};
std::atomic<int> s_unplug{-1};
uint32_t s_rng = 0x2545F491;

inline uint32_t rnd() { s_rng ^= s_rng << 13; s_rng ^= s_rng >> 17; s_rng ^= s_rng << 5; return s_rng; }
inline float gauss() { float v = 0; for (int i = 0; i < 4; ++i) v += float(rnd() & 0xFFFF) / 65536.f - 0.5f; return v * 1.732f; }

bool unpack(int scene, int right, uint8_t* out) {
  static tinfl_decompressor* d = static_cast<tinfl_decompressor*>(heap_caps_malloc(sizeof(tinfl_decompressor), MALLOC_CAP_DEFAULT));
  if (!d) return false;
  uint32_t h[2];
  memcpy(h, eyes_start + 8 + 8 * (scene * 2 + right), 8);
  size_t in = h[1], n = cam::kImgW * cam::kImgH;
  tinfl_init(d);
  return tinfl_decompress(d, eyes_start + h[0], &in, out, out, &n, TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF) == TINFL_STATUS_DONE;
}

void show(int scene) {
  for (int e = 0; e < 2; ++e) { const int b = s_side[e] ^ 1; if (unpack(scene, e, s_px[e][b])) s_side[e] = b; }
  s_scene = scene;
}

// The camera's side of the wire: 324 x 244 window, high nibble first or last as the driver has set it up.
bool eyeSource(bool right, uint32_t, int first, int lines, uint8_t* nib) {
  if (s_unplug == int(right)) return false;
  const uint8_t* pic = s_blink || s_scene == kClosed ? s_shut[right] : s_px[right][s_side[right]];
  const bool lit = ir::enabled() || (s_ir_stuck && ir::pinHeld());
  // Three tables, so that pretending costs few instructions per pixel: brightness (exposure and light), noise, and
  // clamped level to two nibble bytes.
  static uint8_t gain[256]; static float have_exp = -1; static bool have_lit = false;
  static int8_t noise[256]; static uint16_t nibs[320]; static int have_order = -1;
  const float x = cam::fakeExposure();
  if (x != have_exp || lit != have_lit) {
    have_exp = x; have_lit = lit;
    for (int i = 0; i < 256; ++i) { const float v = std::min(255.f, float(i) * x) * (lit ? 1.f : 0.06f); gain[i] = uint8_t(v); }
  }
  if (const int low = cam::tune().low_nibble_first; low != have_order) {
    have_order = low;
    for (int i = 0; i < 320; ++i) { const int v = i < 32 ? 0 : i > 287 ? 255 : i - 32; nibs[i] = uint16_t(low ? (v & 15) | (v >> 4) << 8 : (v >> 4) | (v & 15) << 8); }
    for (int8_t& v : noise) { const float g = gauss() * 3.2f; v = int8_t(g > 15 ? 15 : g < -15 ? -15 : g); }
  }
  uint16_t* out = reinterpret_cast<uint16_t*>(nib);
  for (int l = 0; l < lines; ++l) {
    int y = first + l - 2; y = y < 0 ? 0 : y > 239 ? 239 : y;
    const uint8_t* s = pic + y * cam::kImgW;
    const uint8_t start = uint8_t(rnd());                  // the noise row starts somewhere else in every line
    const int8_t* z = noise + start; int left = 256 - start;
    *out++ = nibs[gain[s[0]] + 32]; *out++ = nibs[gain[s[1]] + 32];
    for (int i = 0; i < cam::kImgW;) {
      const int n = std::min(left, cam::kImgW - i);
      for (const uint8_t* e = s + i + n; s + i < e; ++i) *out++ = nibs[gain[s[i]] + 32 + *z++];
      z = noise; left = 256;
    }
    *out++ = nibs[gain[s[318]] + 32]; *out++ = nibs[gain[s[319]] + 32];
  }
  return true;
}

// The depth sensor's side: zone 0 looks at the top right. Error grows with distance, as on the datasheet.
bool depthSource(int16_t mm[64][2], uint8_t st[64][2], uint8_t cnt[64]) {
  const Scene& s = kScenes[s_scene];
  constexpr float kCell = 5.625f, kPitch = -13;
  // The sensor sits between the eyes and 20 mm in front of them: near targets move on the grid
  const float ce = std::cos(s.el / 57.2958f), x = s.metres * ce * std::sin(s.az / 57.2958f), y = s.metres * std::sin(s.el / 57.2958f) - 0.012f, z = s.metres * ce * std::cos(s.az / 57.2958f) - 0.02f;
  const float az = std::atan2(x, z) * 57.2958f, el = std::atan2(y, z) * 57.2958f;
  const float col = 3.5f + az / kCell, row = 3.5f - (el - kPitch) / kCell;
  const float hw = s.width_deg / kCell / 2, hh = s.height_deg / kCell / 2;
  for (int i = 0; i < 64; ++i) {
    const int r = i >> 3, c = i & 7;
    int n = 0;
    auto add = [&](float m, uint8_t status) { if (m <= 0 || m > 3.5f || n > 1) return; m *= 1 + 0.02f * gauss(); mm[i][n] = int16_t(m * 1000); st[i][n] = status; ++n; };
    const float over_c = std::min(c + 0.5f, col + hw) - std::max(c - 0.5f, col - hw), over_r = std::min(r + 0.5f, row + hh) - std::max(r - 0.5f, row - hh);
    const float share = over_c > 0 && over_r > 0 ? over_c * over_r : 0;
    if (share > 0.2f) add(s.metres, share > 0.35f ? 5 : 9);
    if (share < 0.9f) add(s.behind_m, 5);
    if (n && (rnd() & 63) == 0) st[i][0] = 4;                         // now and then a zone fails its consistency check
    cnt[i] = uint8_t(n);
  }
  return true;
}

// Carriages start at an arbitrary place; the hall switch closes below 1.1 mm and opens again above 1.25 mm.
bool hallSource(int side, float mm) {
  static bool on[2]; static bool out[2]; static int64_t t[2];
  if (mm < 1.10f) on[side] = true; else if (mm > 1.25f) on[side] = false;
  const int64_t now = esp_timer_get_time();
  if (now - t[side] > 50000) { t[side] = now; out[side] = on[side]; }  // DRV5032FA samples at 20 Hz
  return out[side];
}

void task(void*) {
  static const struct { int scene; int ms; } plan[] = {{0, 2500}, {2, 3000}, {3, 3000}, {0, 2000}, {5, 2500}, {4, 3000}, {1, 2500}};
  int i = 0; int64_t next = 0, blink = esp_timer_get_time() + 2000000;
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(20));
    const int64_t now = esp_timer_get_time();
    if (now > blink) { s_blink = !s_blink; blink = now + (s_blink ? 130000 : 2600000 + int(rnd() % 1500000)); }
    if (!s_script) { s_blink = s_blink && s_scene != kClosed; next = 0; continue; }
    if (now < next) continue;
    show(plan[i].scene);
    ESP_LOGI(TAG, "the wearer looks at: %s, %.2f m", kScenes[plan[i].scene].name, double(kScenes[plan[i].scene].metres));
    next = now + int64_t(plan[i].ms) * 1000;
    i = (i + 1) % int(sizeof plan / sizeof plan[0]);
  }
}
}  // namespace

bool init() {
  if (memcmp(eyes_start, "NFEY", 4) != 0) return false;
  for (int e = 0; e < 2; ++e) {
    for (uint8_t*& p : s_px[e]) if (!(p = static_cast<uint8_t*>(heap_caps_malloc(cam::kImgW * cam::kImgH, MALLOC_CAP_SPIRAM)))) return false;
    if (!(s_shut[e] = static_cast<uint8_t*>(heap_caps_malloc(cam::kImgW * cam::kImgH, MALLOC_CAP_SPIRAM)))) return false;
    if (!unpack(kClosed, e, s_shut[e])) return false;
  }
  show(0);
  cam::setFakeSource(eyeSource);
  tof::setFakeSource(depthSource);
  motor::setFakeHall(hallSource);
  return xTaskCreatePinnedToCore(task, "nf_fake", 3072, nullptr, 3, nullptr, 0) == pdPASS;
}

bool play(const char* name) {
  for (int i = 0; i < kSceneCount; ++i) if (!strcasecmp(kScenes[i].name, name)) { s_script = false; show(i); return true; }
  return false;
}
void script(bool on) { s_script = on; }
const char* scene() { return kScenes[s_scene].name; }

bool command(const char* a, const char* b, char* out, size_t n) {
  if (!strcasecmp(a, "play")) script(true);
  else if (!strcasecmp(a, "unplug")) s_unplug = *b == 'l' ? 0 : *b == 'r' ? 1 : -1;
  else if (!strcasecmp(a, "irstuck")) s_ir_stuck = strcasecmp(b, "off") != 0;
  else if (*a && !play(a)) {
    size_t k = 0;
    for (const Scene& s : kScenes) if (k < n) k += size_t(snprintf(out + k, n - k, "%-8s %.2f m, %+.0f / %+.0f deg\n", s.name, double(s.metres), double(s.az), double(s.el)));
    if (k < n) snprintf(out + k, n - k, "play: everyday script. unplug l|r|none. irstuck on|off");
    return !strcasecmp(a, "list");
  }
  snprintf(out, n, "%s%s", scene(), s_script ? ", script running" : "");
  return true;
}
}  // namespace nf::fake
#endif
