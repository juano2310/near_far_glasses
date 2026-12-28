// The one loop that matters: eye picture in, lens position out. Runs on core 1 below the camera task.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "app.h"
#include "board.h"
#include "esp_check.h"
#include "esp_cpu.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nf_cam.h"
#include "nf_cam_pack.h"
#include "nf_ir.h"
#include "nf_motor.h"
#include "nf_proto.h"
#include "nf_rules.h"
#include "nf_switch.h"
#include "nf_tof.h"
#include "settings.h"

namespace app {
namespace {

using namespace nf;
const char* TAG = "eye";

struct Pipeline {
  EyeTracker* tracker[2] = {};                 // left, right
  GazeEstimator gaze;
  Fusion fusion;
  FocusController focus;
  TofFrame tof;
  uint32_t tof_seq = 0;
  EyeObs obs[2];
  SemaphoreHandle_t lock = nullptr;            // guards the objects above against commands
  std::atomic<LensMode> mode{LensMode::kAuto};
  std::atomic<int64_t> seen{0};
  std::atomic<bool> refresh{true};
#if CONFIG_NF_FRAME_REVB
  NearSwitch sw;                               // near or far, with the neutral zone in between
  bool changed = false;
#endif
  LensDebt debt;                               // the lens may not be where `focus` believes it is
  float manual_d = 0;
  // published copies
  GazeState g; FusionOut f; FocusOut o;
  PipelineStats st = {};
  EyeLevels means = {};
  float lens_d = 0;
  // streams
  std::atomic<int> img_every{0}, img_scale{4}, img_mask{3};
  std::atomic<bool> depth{false};
  uint32_t n = 0;
  // orientation check, one eye at a time
  std::atomic<int> orient{-1};
  OrientCheck check; int orient_n = 0;
};
Pipeline p;
struct Lock { Lock() { xSemaphoreTake(p.lock, portMAX_DELAY); } ~Lock() { xSemaphoreGive(p.lock); } };

constexpr float kDark = 12;                    // grey levels, mean of the middle of the picture

int16_t i16(float v, float k) { v *= k; return int16_t(v > 32767 ? 32767 : v < -32768 ? -32768 : lroundf(v)); }

// ---------------------------------------------------------------- calibration

// Where to hold the target. Direction in degrees, for the prompt only: the depth grid says where it really was.
struct Spot { const char* say; float near_mm, far_mm; };
constexpr Spot kSpots[5] = {
    {"look at a mark straight ahead, 3 m away or more", 0, 0},
    {"hold a card, 6 cm or wider, at reading distance, straight ahead", 250, 550},
    {"the card low, where a book would be", 350, 900},
    {"the card to your left", 350, 900},
    {"the card to your right", 350, 900},
};

struct Cal {
  bool on = false, capture = false;
  int point = 0;
  CalPoint pts[5];
  float far_m = 3;
  // the target being watched
  float col = 0, row = 0, mm = 0;
  int64_t still_since = 0, t_point = 0;
  EyeMean look[2];                             // left, right
  bool collecting = false;
  float rms_cell = 0, rms_d = 0;
  uint8_t state = 0;                            // as proto::Cal::state
};
Cal c;
constexpr int kSamples = 24;                    // good frames per eye and look, about a second
int calCount() { return std::min(c.look[0].count(), c.look[1].count()); }

void calSay(uint8_t state) {
  c.state = state;
  proto::Cal m = {};
  m.kind = 0; m.point = uint8_t(c.point + 1); m.points = 5; m.state = state;
  m.progress = uint8_t(std::min(100, calCount() * 100 / kSamples));
  m.rms_cdeg = uint16_t(std::min(c.rms_cell * 562.5f, 65535.f));      // one cell is 5.625 degrees
  m.rms_mD = uint16_t(std::min(c.rms_d * 1000, 65535.f));
  link::send(proto::kMsgCal, &m, sizeof m);
}

void calBegin() { c.collecting = true; c.capture = false; for (EyeMean& m : c.look) m.reset(); calSay(1); }

// Median depth of the four cells around the middle of the grid where straight ahead lands. 0 = no answer.
float aheadMm() {
  float col, w, par[2];
  gridOf(nominalGaze(cfg.pd_mm, cfg.tof_pitch), EyeAngles{}, 3, 1 / c.far_m, col, w, par);
  const int row = int(w);
  float v[4]; int n = 0;
  for (int r = row; r <= row + 1; ++r) for (int k = 3; k <= 4; ++k) {
    if (r < 0 || r > 7 || !p.tof.ok[r * 8 + k][0]) continue;
    int i = n++;
    const float d = p.tof.mm[r * 8 + k][0];
    for (; i > 0 && v[i - 1] > d; --i) v[i] = v[i - 1];      // four values: insert them in order
    v[i] = d;
  }
  return n ? v[n / 2] : 0;
}

// Called with every new depth frame: is there a target, is it new, does it keep still?
void calDepth() {
  if (!c.on || c.collecting) return;
  const Spot& s = kSpots[c.point];
  const int64_t now = esp_timer_get_time();
  if (c.point == 0) {                           // too far for a compact blob: the command says how far, depth may refine it
    if (c.capture || now - c.t_point > 4000000) {
      float par[2];
      gridOf(nominalGaze(cfg.pd_mm, cfg.tof_pitch), EyeAngles{}, 3, 1 / c.far_m, c.col, c.row, par);
      const float d = aheadMm();
      c.mm = d > 2000 ? d : c.far_m * 1000;
      calBegin();
    }
    return;
  }
  float col, row, mm;
  if (!locateTarget(p.tof, s.near_mm, s.far_mm, col, row, mm)) { c.still_since = 0; return; }
  bool fresh = true;                            // not the spot of the point before
  if (c.point > 1) fresh = std::hypot(col - c.pts[c.point - 1].u, row - c.pts[c.point - 1].w) > 1.2f;
  if (!fresh || std::hypot(col - c.col, row - c.row) > 0.45f || std::fabs(mm - c.mm) > 0.06f * mm) {
    c.col = col; c.row = row; c.mm = mm; c.still_since = now;
    return;
  }
  c.col += 0.3f * (col - c.col); c.row += 0.3f * (row - c.row); c.mm += 0.3f * (mm - c.mm);
  if (c.capture || (c.still_since && now - c.still_since > 700000)) calBegin();
}

void calFinish() {
  GazeCal r;
  const bool ok = solveGaze(c.pts, 5, cfg.pd_mm, cfg.tof_pitch, r) && r.rms_cell < 1.0f && r.rms_d < 0.5f;
  c.rms_cell = r.rms_cell; c.rms_d = r.rms_d;
  c.on = false;
  if (ok) {
    gaze_cal = r;
    saveGaze();
    p.gaze.setCal(gaze_cal); p.fusion.setBias(0); p.fusion.reset(); p.focus.reset(); saveBias(0);
    ESP_LOGI(TAG, "eye calibration stored: %.2f deg, %.2f D rms", double(r.rms_cell * 5.625f), double(r.rms_d));
  } else ESP_LOGW(TAG, "eye calibration rejected: %.2f deg, %.2f D rms", double(r.rms_cell * 5.625f), double(r.rms_d));
  calSay(ok ? 3 : 4);
}

void calEye(int e, const EyeObs& o) {
  if (!c.on || !c.collecting) return;
  if (!o.valid || p.g.event == GazeEvent::kSaccade) return;
  c.look[e].add(o);
  if (e == 0 && c.look[0].count() % 6 == 0) calSay(1);
  if (calCount() < kSamples) return;
  CalPoint& q = c.pts[c.point];
  q.v.l = c.look[0].mean(); q.v.r = c.look[1].mean();
  q.u = c.col; q.w = c.row; q.dioptres = 1000.f / c.mm;
  ESP_LOGI(TAG, "point %d of 5: %.0f mm, cell %.1f, %.1f", c.point + 1, double(c.mm), double(c.col), double(c.row));
  calSay(2);
  c.collecting = false; c.capture = false; c.still_since = 0; c.t_point = esp_timer_get_time(); c.col = c.row = -9;
  if (++c.point == 5) calFinish();
  else ESP_LOGI(TAG, "next: %s", kSpots[c.point].say);
}

// ---------------------------------------------------------------- set-up

void configureTrackers();
void applySettings() {
  configureTrackers();
  FusionCfg& f = p.fusion.cfg();
  const FuseMode m = cfg.list_mode ? FuseMode::kList : FuseMode::kAssociate;
  if (f.mode != m) p.fusion.setMode(m);
  FocusCfg& o = p.focus.cfg();
  o.far_d = cfg.far_trim; o.max_add = cfg.add_max; o.gain = cfg.add_gain; o.move_d = cfg.move_d;
  o.list_safe = true;                          // worn, not simulated: the list's rule gets the way back to far that it lacks
  o.snap_ms = cfg.snap_ms; o.dwell_ms = cfg.dwell_ms; o.safe_ms = cfg.safe_ms;
  p.focus.setMode(m);
#if CONFIG_NF_FRAME_REVB
  p.sw.cfg().near_d = 100 / cfg.near_cm; p.sw.cfg().far_d = 100 / std::max(cfg.far_cm, cfg.near_cm + 5);
  p.sw.reset();
  motor::setWave(uint32_t(cfg.lc_hz));
#endif
  p.gaze.setCal(gaze_cal.ok() ? gaze_cal : nominalGaze(cfg.pd_mm, cfg.tof_pitch));
}

void configureTrackers() {
  for (int e = 0; e < 2; ++e) {
    EyeCfg k;
    k.right = e;
    k.orient = uint8_t(e ? cfg.cam_or_r : cfg.cam_or_l);
    p.tracker[e]->configure(k);
  }
}

bool lensMove(float d) {                              // false: not homed or in standby, nothing moves
  p.lens_d = d;
  const float mm = optics_cal.mm(d);
  return motor::moveBoth(mm, mm);
}

// ---------------------------------------------------------------- out

void sendTelemetry() {
  const motor::Status ms = motor::status();
  proto::Telemetry t = {};
  const GazeState& g = p.g; const FusionOut& f = p.f;
  t.az_cdeg = i16(g.az, 100); t.el_cdeg = i16(g.el, 100); t.col_c = i16(g.col, 100); t.row_c = i16(g.row, 100);
  t.p_verg_mD = i16(f.p_verg, 1000); t.p_tof_mD = f.cell == 255 ? int16_t(-1) : i16(f.p_tof, 1000);
  t.add_mD = i16(f.add_d, 1000); t.lens_mD = i16(p.lens_d, 1000);
  t.sigma_mD = uint16_t(std::min(f.sigma_d * 1000, 65535.f)); t.bias_mD = i16(f.slip_bias, 1000);
  for (int i = 0; i < 2; ++i) t.pos_um[i] = i16(ms.mm[i], 1000);
  for (int i = 0; i < 3; ++i) t.slip_um[i] = i16(g.slip[i], 1000);
  t.event = uint8_t(g.event); t.eyes = g.eyes; t.source = f.source; t.focus = uint8_t(p.o.state);
  t.conf_l = uint8_t(p.obs[0].valid ? p.obs[0].conf * 255 : 0); t.conf_r = uint8_t(p.obs[1].valid ? p.obs[1].conf * 255 : 0);
  t.axis = uint8_t((uint8_t(ms.axis[0]) & 7) | (ms.stall[0] ? 8 : 0) | (uint8_t(ms.axis[1]) & 7) << 4 | (ms.stall[1] ? 128 : 0));
  const float v = batteryNow();
  t.flags = uint8_t((ir::lit() ? proto::kFlagIr : 0) | (gaze_cal.ok() ? proto::kFlagCalGaze : 0) |
                    (optics_cal.ok() ? proto::kFlagCalOptics : 0) | (cfg.list_mode ? proto::kFlagListMode : 0) |
                    (v > 1 && v < cfg.bat_low ? proto::kFlagLowBatt : 0) |
                    (board::charge() == board::Charge::kCharging ? proto::kFlagCharging : 0));
  t.vbat_mV = uint16_t(v * 1000); t.cell = f.cell; t.fps = uint8_t(std::min(p.st.fps + 0.5f, 255.f));
  link::send(proto::kMsgTelemetry, &t, sizeof t);
}

void sendImage(const cam::Frame& fr, const EyeObs& o) {
  static uint8_t* small = static_cast<uint8_t*>(heap_caps_malloc(160 * 120, MALLOC_CAP_SPIRAM));
  if (!small) small = static_cast<uint8_t*>(heap_caps_malloc(80 * 60, MALLOC_CAP_8BIT));
  if (!small) return;
  const int s = p.img_scale == 2 && heap_caps_get_free_size(MALLOC_CAP_SPIRAM) ? 2 : 4;
  const int w = cam::kImgW / s, h = cam::kImgH / s;
  for (int y = 0; y < h; ++y) {                       // box filter: aliasing would hide a soft focus
    const uint8_t* r = fr.px + y * s * cam::kImgW;
    for (int x = 0; x < w; ++x) {
      uint32_t a = 0;
      for (int j = 0; j < s; ++j) for (int i = 0; i < s; ++i) a += r[j * cam::kImgW + x * s + i];
      small[y * w + x] = uint8_t(a / uint32_t(s * s));
    }
  }
  proto::EyeImage m = {};
  m.eye = fr.right; m.scale = uint8_t(s); m.w = uint8_t(w); m.h_px = uint8_t(h); m.valid = o.valid; m.glints = o.glints;
  m.px = i16(o.px, 10); m.py = i16(o.py, 10); m.gx = i16(o.gx, 10); m.gy = i16(o.gy, 10);
  m.major = uint16_t(o.major * 10); m.minor = uint16_t(o.minor * 10); m.angle_mrad = i16(o.angle, 1000);
  m.total = uint16_t(w * h);
  const size_t room = proto::kMaxPayload - sizeof m;
  for (size_t at = 0; at < m.total; at += room) {
    m.offset = uint16_t(at);
    link::send(proto::kMsgEyeImage, &m, sizeof m, small + at, std::min(room, size_t(m.total) - at));
  }
}

void sendDepth() {
  static proto::Depth d;
  d = {};
  d.col_c = i16(p.g.col, 100); d.row_c = i16(p.g.row, 100);
  memcpy(d.mm, p.tof.mm, sizeof d.mm);
  for (int i = 0; i < 64; ++i) d.ok[i] = uint8_t(p.tof.ok[i][0] | p.tof.ok[i][1] << 4);
  link::send(proto::kMsgDepth, &d, sizeof d);
}

// ---------------------------------------------------------------- the loop

void decide(int64_t t) {
  FusionIn in;
  in.t_us = t; in.gaze = p.g; in.tof = p.tof_seq ? &p.tof : nullptr;
  p.f = p.fusion.update(in);
  p.o = p.focus.update(t, p.g, p.f);
  const LensMode m = p.mode;
  const bool far = m == LensMode::kFar;
#if CONFIG_NF_FRAME_REVB
  const bool changed = p.sw.update(t, p.o.lens_d);
  const float want = p.sw.near() ? cfg.lc_add : 0.f;
#else
  const bool changed = p.o.changed;
  const float want = p.o.lens_d;
#endif
  if (p.debt.due(changed && !far, motor::ready(), !c.on && (far || m == LensMode::kAuto))) p.debt.sent(lensMove(far ? cfg.far_trim : want));
}

void task(void*) {
  esp_task_wdt_add(nullptr);
  int64_t quiet = esp_timer_get_time(), fps_t = quiet;
  uint32_t fps_n = 0;
  for (;;) {
    esp_task_wdt_reset();
    cam::Frame fr;
    const bool got = cam::take(fr, 50);
    if (p.refresh.exchange(false)) { Lock l; applySettings(); }

    const uint32_t seq = tof::sequence();
    const bool new_tof = seq != p.tof_seq && tof::latest(p.tof);
    if (new_tof) { p.tof_seq = seq; Lock l; calDepth(); }

    if (!got) {                                        // no picture: the safety glide to far still has to run
      Lock l;
      const int64_t now = esp_timer_get_time();
      if (now - quiet > 1000000) p.st.fps = 0;
      if (now - quiet > 45000) {
        if (now - quiet > 200000) { EyeObs none; p.obs[0] = p.obs[1] = none; p.g = p.gaze.push(false, now, none); p.g = p.gaze.push(true, now, none); }
        decide(now);
      }
      if (new_tof && p.depth) sendDepth();
      continue;
    }
    quiet = esp_timer_get_time();

    const int e = fr.right;
    EyeObs o;
    if (p.orient == e) {                                // eight trackings: this frame is not for focusing
      p.check.push(*p.tracker[e], p.tracker[e]->cfg(), fr.px);
      cam::give(fr);
      if (++p.orient_n >= 15) p.orient = -1;
      continue;
    }
    const int64_t t0 = esp_timer_get_time();
    // Light off, or a covered lens: nothing to find. The tracker would search the noise for up to four frame times
    const float level = cam::meanLevel(fr);
    if (level >= kDark) p.tracker[e]->process(fr.px, o);
    const int64_t t1 = esp_timer_get_time();
    if (ir::enabled()) cam::meter(fr);                 // no light: winding the exposure up would only blind the next picture
    {
      Lock l;
      p.obs[e] = o;
      p.g = p.gaze.push(e, fr.t_mid_us, o);
      calEye(e, o);
      decide(fr.t_mid_us);
      const int64_t t2 = esp_timer_get_time();
      p.st.track_us[e] += 0.05f * (float(t1 - t0) - p.st.track_us[e]);
      p.st.fuse_us += 0.05f * (float(t2 - t1) - p.st.fuse_us);
      if (p.o.changed) p.st.latency_us = float(t2 - fr.t_mid_us);
      ++p.st.frames;
      if (t2 - fps_t > 1000000) { p.st.fps = float(p.st.frames - fps_n) * 1e6f / float(t2 - fps_t); fps_t = t2; fps_n = p.st.frames; }
      if (o.valid) { ++p.st.tracked[e]; p.seen = t2; }
      p.st.bias = p.fusion.bias();
      p.means.mean[e] = level; p.means.seq[e] = fr.seq;
    }
    ++p.n;
    if (p.n % uint32_t(cfg.tele_div) == 0 && link::listening()) sendTelemetry();
    if (new_tof && p.depth) sendDepth();
    const int every = p.img_every;
    if (every && (p.img_mask & (1 << e)) && (p.n / 2) % uint32_t(every) == 0) sendImage(fr, o);
    cam::give(fr);
  }
}

}  // namespace

esp_err_t pipelineStart() {
  p.lock = xSemaphoreCreateMutex();
  for (EyeTracker*& t : p.tracker) {
    // About 26 kB each, read and written per pixel block: internal RAM, or tracking takes twice as long
    void* m = heap_caps_malloc(sizeof(EyeTracker), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!m) { ESP_LOGW(TAG, "tracker state in PSRAM"); m = heap_caps_malloc(sizeof(EyeTracker), MALLOC_CAP_SPIRAM); }
    ESP_RETURN_ON_FALSE(m, ESP_ERR_NO_MEM, TAG, "tracker");
    t = new (m) EyeTracker();
  }
  configureTrackers();
  p.fusion.setBias(loadBias());
  // 10 kB: the ellipse fit and the calibration solver keep their matrices on the stack
  return xTaskCreatePinnedToCore(task, "nf_eye", 10240, nullptr, 15, nullptr, 1) == pdPASS ? ESP_OK : ESP_ERR_NO_MEM;
}

void pipelineRefresh() { p.refresh = true; }
LensMode lensMode() { return p.mode; }
void setLensMode(LensMode m) {
  Lock l;
  p.mode = m;
  if (m == LensMode::kFar) p.debt.sent(lensMove(cfg.far_trim));
  if (m == LensMode::kAuto) { p.focus.reset(); p.debt.owe(); }         // whoever had the lens left it somewhere else
}
#if CONFIG_NF_FRAME_REVB
void lensFlip() {                                      // by hand: holds until the wearer looks into another zone
  Lock l;
  if (p.mode != LensMode::kAuto) { p.mode = LensMode::kAuto; p.focus.reset(); }
  p.sw.flip(esp_timer_get_time(), p.o.lens_d);
  p.debt.owe();
  p.debt.sent(lensMove(p.sw.near() ? cfg.lc_add : 0.f));
}
bool lensNear() { return p.sw.near(); }
bool lensByHand() { return p.sw.byHand(); }
#endif
bool lensTo(float d) {
  if (!motor::ready()) return false;
  Lock l;
  p.mode = LensMode::kManual; p.manual_d = d;
  lensMove(d);
  return true;
}
bool lensToMm(float r, float lf) {
  if (!motor::ready()) return false;
  Lock l;
  p.mode = LensMode::kManual; p.lens_d = optics_cal.dioptres(0.5f * (r + lf));
  return motor::moveBoth(r, lf);
}
void nod(int times) {
  if (!motor::ready()) return;
  const LensMode m = p.mode.exchange(LensMode::kHold);
  // Around where the lens is going, not around where it is: the nod after "lock to far" starts while the lens is still
  // near, and used to bring it back there for good.
#if CONFIG_NF_FRAME_REVB
  const bool was = motor::nearOn();
  for (int i = 0; i < 2 * times; ++i) { const bool on = (i & 1) ? was : !was; const float mm = optics_cal.mm(on ? cfg.lc_add : 0.f); motor::moveBoth(mm, mm); vTaskDelay(pdMS_TO_TICKS(120)); }
  p.mode = m;
  p.debt.owe();
  return;
#else
  const bool moving = motor::busy();
  const float to = optics_cal.mm(p.lens_d);
  const float a = moving ? to : motor::axis(motor::kRight).mm(), b = moving ? to : motor::axis(motor::kLeft).mm();
  for (int i = 0; i < times; ++i) for (float d : {0.35f, 0.f}) {
    motor::moveBoth(a + d, b + d);
    for (int t = 0; t < 40 && motor::busy(); ++t) vTaskDelay(pdMS_TO_TICKS(5));
    vTaskDelay(pdMS_TO_TICKS(40));
  }
  p.mode = m;
  p.debt.owe();                                        // what `focus` asked for meanwhile, or far when locked to far
#endif
}
bool eyesSeen(int64_t us) { return p.seen && esp_timer_get_time() - p.seen < us; }
bool streaming() { return p.img_every || p.depth; }
void setStreams(int every, int sc, int mask, bool depth) { p.img_every = every; p.img_scale = sc; p.img_mask = mask; p.depth = depth; }
PipelineStats pipelineStats() { return p.st; }
bool eyeOrient(bool right, float score[8], int& best, bool& sure) {
  { Lock l; p.check.reset(); p.orient_n = 0; }
  p.orient = right;
  for (int i = 0; i < 400 && p.orient >= 0; ++i) vTaskDelay(pdMS_TO_TICKS(10));
  const bool done = p.orient.exchange(-1) < 0;
  for (int i = 0; i < 8; ++i) score[i] = p.check.score(i);
  best = p.check.best(); sure = p.check.sure();
  return done;
}
GazeState gazeNow() { Lock l; return p.g; }
FusionOut fusionNow() { Lock l; return p.f; }
FocusOut focusNow() { Lock l; return p.o; }
EyeLevels eyeMeans() { Lock l; return p.means; }

bool calEyeStart(float far_m) {
  if (far_m < 2) return false;
  Lock l;
  c = Cal();
  c.on = true; c.far_m = far_m; c.t_point = esp_timer_get_time(); c.col = c.row = -9;
  calSay(0);
  ESP_LOGI(TAG, "eye calibration, 5 looks. 1: %s", kSpots[0].say);
  return true;
}
bool calEyeCapture() { if (!c.on) return false; c.capture = true; return true; }
void calAbort() { Lock l; if (c.on) { c.on = false; calSay(4); } }
bool calRunning() { return c.on; }
int calPoint() { return c.point; }
void calStatus(char* out, size_t n) {
  Lock l;
  if (c.on) snprintf(out, n, "point %d of 5, %s: %s", c.point + 1, c.collecting ? "collecting" : "waiting", kSpots[c.point].say);
  else if (c.state == 3) snprintf(out, n, "solved: %.2f deg, %.2f D rms", double(c.rms_cell * 5.625f), double(c.rms_d));
  else if (c.state == 4) snprintf(out, n, "failed or stopped (%.2f deg, %.2f D rms). Keep the head still and move only the eyes", double(c.rms_cell * 5.625f), double(c.rms_d));
  else snprintf(out, n, "eye calibration %s", gaze_cal.ok() ? "stored" : "missing, nominal geometry in use");
}

// Runs each step alone with the cameras stopped, on core 1 like the real thing. Interrupts stay on, so the median counts.
static bool benchBody(char* out, size_t cap) {
  static constexpr int kRuns = 15;
  auto med = [](auto&& f) {
    uint32_t v[kRuns];
    for (int i = 0; i < kRuns; ++i) {
      const uint32_t t = esp_cpu_get_cycle_count();
      f();
      const uint32_t d = esp_cpu_get_cycle_count() - t;
      int k = i;
      for (; k > 0 && v[k - 1] > d; --k) v[k] = v[k - 1];
      v[k] = d;
    }
    return v[kRuns / 2];
  };
  cam::Claim job;
  const bool was = cam::stats().running;
  cam::Frame f;
  for (int i = 0; i < 40; ++i) if (cam::take(f, 100)) { if (!f.right) break; cam::give(f); f.px = nullptr; }
  if (!f.px) { snprintf(out, cap, "no picture to work on"); return false; }
  cam::stop();
  EyeTracker* t = p.tracker[0];                        // the cameras rest, so the real one is free
  uint8_t* nib = static_cast<uint8_t*>(heap_caps_aligned_alloc(4, cam::kChunkBytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
  uint8_t* line = static_cast<uint8_t*>(heap_caps_aligned_alloc(4, cam::kImgW * cam::kLinesPerChunk, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
  size_t n = 0;
  if (nib && line) {
    memset(nib, 7, cam::kChunkBytes);
    t->reset();
    EyeObs o;
    t->process(f.px, o);
    const uint32_t trk = med([&] { t->process(f.px, o); });
    const uint32_t find = med([&] { t->reset(); t->process(f.px, o); });
    const uint32_t pack = med([&] { for (int l = 0; l < cam::kLinesPerChunk; ++l) packLine(nib + l * cam::kWinW * 2, line + l * cam::kImgW, cam::kImgW, false); }) * cam::kChunksPerFrame;
    GazeEstimator g; g.setCal(p.gaze.cal());
    Fusion fu; FocusController fc; FusionIn in; in.tof = &p.tof;
    int64_t now = esp_timer_get_time();
    const uint32_t gz = med([&] { now += 16640; in.gaze = g.push(false, now, o); });
    const uint32_t fx = med([&] { now += 16640; in.t_us = now; fc.update(now, in.gaze, fu.update(in)); });
    const uint32_t me = med([&] { cam::meanLevel(f); });
    Axis ax; ax.setPosition(0); ax.moveTo(2);
    const uint32_t tk = med([&] { for (int i = 0; i < 100; ++i) ax.tick(); }) / 100;
    // The cycle counter against the timer: 240 per us on silicon. QEMU's runs at some other rate, so never assume it
    const int64_t w0 = esp_timer_get_time(); const uint32_t c0 = esp_cpu_get_cycle_count();
    while (esp_timer_get_time() - w0 < 5000) {}
    const float rate = float(esp_cpu_get_cycle_count() - c0) / float(esp_timer_get_time() - w0);
    auto row = [&](const char* what, uint32_t c, const char* note) { if (n < cap) n += size_t(snprintf(out + n, cap - n, "%-18s %8.1f us  %s\n", what, double(float(c) / rate), note)); };
    row("unpack a frame", pack, "61 chunks, spread over the 15.6 ms of the frame");
    row(o.valid ? "track the eye" : "track (no eye)", trk, "once per frame, following");
    row("find the eye", find, "after a blink or a jump");
    row("gaze", gz, "eye model, slip, blink and saccade");
    row("fusion and focus", fx, "");
    row("brightness", me, "");
    row("one step tick", tk, "one axis moving, 20 kHz while the lens moves");
    const uint32_t sum = pack + trk + gz + fx + me;
    if (n < cap) snprintf(out + n, cap - n, "together %.1f ms of the 16.6 ms between frames%s", double(float(sum) / rate / 1000), board::emulated() ? ". EMULATOR: meaningless, except under -icount shift=2, where 1 us is 250 instructions" : "");
  }
  else snprintf(out, cap, "not enough internal RAM for the test");
  t->reset();
  free(nib); free(line);
  cam::give(f);
  if (was) cam::start(60);
  return n > 0;
}

bool bench(char* out, size_t cap) {                    // its own task: the tracker wants more stack than a command has
  struct Job { char* out; size_t cap; bool ok; SemaphoreHandle_t done; } j = {out, cap, false, xSemaphoreCreateBinary()};
  if (!j.done) return false;
  out[0] = 0;
  auto run = [](void* a) { Job* q = static_cast<Job*>(a); q->ok = benchBody(q->out, q->cap); xSemaphoreGive(q->done); vTaskDelete(nullptr); };
  if (xTaskCreatePinnedToCore(run, "nf_bench", 10240, &j, 16, nullptr, 1) == pdPASS) xSemaphoreTake(j.done, portMAX_DELAY);
  else snprintf(out, cap, "no memory for the test");
  vSemaphoreDelete(j.done);
  return j.ok;
}

// Two sharpness settings. The first one (either) is remembered in the current calibration, the pair makes it valid.
bool calOptics(bool near, float d) {
  static bool have[2];
  static OpticsCal t;
  if (!motor::ready() || !(d >= 0 && d <= 5)) return false;
  const float mm = 0.5f * (motor::axis(motor::kRight).mm() + motor::axis(motor::kLeft).mm());
  if (near) { t.near_mm = mm; t.near_d = d; have[1] = true; } else { t.far_mm = mm; t.far_d = d; have[0] = true; }
  if (!have[0] || !have[1]) return true;
  have[0] = have[1] = false;
  const bool ok = t.near_d - t.far_d > 1.f && std::fabs(t.near_mm - t.far_mm) > 0.8f;
  proto::Cal m = {};
  m.kind = 1; m.point = 2; m.points = 2; m.progress = 100; m.state = ok ? 3 : 4;
  if (ok) { t.magic = OpticsCal::kMagic; Lock l; optics_cal = t; saveOptics(); }
  link::send(proto::kMsgCal, &m, sizeof m);
  return ok;
}

}  // namespace app
