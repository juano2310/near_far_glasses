#include "settings.h"
#include <cmath>
#include <cstring>
#include <initializer_list>
#include "esp_check.h"
#include "esp_log.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "sdkconfig.h"

namespace app {

Settings cfg;
nf::GazeCal gaze_cal;
nf::OpticsCal optics_cal;

namespace {
const char* TAG = "settings";
const char* NS = "nearfar";
nvs_handle_t h;

#define F(field, name, lo, hi, def, fx, help) {name, Kind::kFloat, &cfg.field, lo, hi, def, fx, help}
#define I(field, name, lo, hi, def, fx, help) {name, Kind::kInt, &cfg.field, lo, hi, def, fx, help}
#if CONFIG_NF_FRAME_REVB
constexpr float kPd = 59;
#else
constexpr float kPd = 63;
#endif
const Param kParams[] = {                                    // names are NVS keys: 15 characters at most
    F(pd_mm, "pd", 50, 76, kPd, kFocus, "distance between the pupils, mm"),
    F(add_max, "add.max", 0.5f, 3.0f, 2.5f, kFocus, "strongest reading power, dioptres"),
    F(add_gain, "add.gain", 0.3f, 1.0f, 1.0f, kFocus, "1 = lens does all the work, 0.6 = the eye does 40 %"),
    F(far_trim, "far.trim", -0.5f, 0.5f, 0, kFocus, "distance correction, dioptres"),
    I(list_mode, "fuse.list", 0, 1, 0, kFocus, "1 = the V2 list's fusion rule, for comparison"),
    F(move_d, "focus.move", 0.05f, 0.8f, 0.20f, kFocus, "smallest refocus on a new fixation, dioptres"),
    F(snap_ms, "focus.snap", 0, 500, 32, kFocus, "ms a new distance must hold when both sensors agree"),
    F(dwell_ms, "focus.dwell", 0, 1000, 150, kFocus, "same, when only one sensor sees it"),
    F(safe_ms, "focus.safe", 300, 10000, 1500, kFocus, "ms without eyes before the lens glides to far"),
#if CONFIG_NF_FRAME_REVB
    F(near_cm, "near.cm", 25, 100, 60, kFocus, "closer than this: near. Keep it below far.cm"),
    F(far_cm, "far.cm", 40, 200, 80, kFocus, "further than this: far. In between nothing changes"),
    F(lc_add, "lc.add", 0.5f, 2.5f, 1.0f, kFocus, "what the cell adds when it is on, dioptres"),
    I(lc_hz, "lc.hz", 50, 4000, 1000, kFocus, "square wave at the cell, Hz"),
#endif
    F(ir_duty, "ir.duty", 5, 60, 25, kLive, "LED duty, per cent"),
    I(cam_mclk, "cam.mclk", 20, 24, 24, kCam, "24 or 20 MHz"),
    I(cam_nib, "cam.nib", 0, 1, 0, kCam, "1 = low nibble first. `cam tune` finds it"),
    I(cam_pinv, "cam.pinv", 0, 1, 0, kCam, "1 = sample on the other PCLK edge. `cam tune` finds it"),
    I(cam_or_l, "cam.orl", 0, 7, 0, kFocus, "left picture: quarter turns, +4 mirrored. `cam orient l` finds it"),
    I(cam_or_r, "cam.orr", 0, 7, 0, kFocus, "right picture, same. `cam orient r` finds it"),
    I(cam_sync, "cam.sync", 0, 2, 0, kCam, "0 = TRIG starts both, 1 = I2C start, 2 = one shot per TRIG"),
    I(cam_ae, "cam.ae", 0, 2, 0, kCam, "exposure: 0 = ours, 1 = the sensor's, 2 = fixed"),
    I(cam_exp, "cam.exp", 2, 250, 32, kCam, "exposure in lines of 64 us (start value, or fixed)"),
    I(cam_expmax, "cam.expmax", 8, 250, 78, kCam, "longest exposure in lines"),
    I(cam_gain, "cam.gain", 0, 3, 0, kCam, "analogue gain, 2^n"),
    I(cam_target, "cam.target", 30, 160, 70, kCam, "wanted picture brightness"),
    I(tof_orient, "tof.orient", 0, 7, 0, kTof, "how the sensor is turned: bit 0 swap, 1 mirror columns, 2 mirror rows"),
    I(tof_hz, "tof.hz", 1, 15, 15, kTof, "depth frames per second"),
    I(tof_khz, "tof.khz", 100, 1000, 400, kReboot, "I2C speed. The right camera on this bus is rated 400"),
    I(tof_sharp, "tof.sharp", 0, 99, 20, kReboot, "sharpener, per cent"),
    F(tof_pitch, "tof.pitch", -30, 10, -13, kFocus, "sensor axis against straight ahead, degrees"),
    F(mot_steps, "mot.steps", 4, 200, 20, kMotor, "motor full steps per turn"),
    F(mot_gear, "mot.gear", 1, 300, 20, kMotor, "gearbox reduction. MEASURE IT: jog 1000 and use calipers"),
    F(mot_pitch, "mot.pitch", 0.1f, 2, 0.5f, kMotor, "screw pitch, mm per turn"),
    I(mot_micro, "mot.micro", 8, 64, 8, kMotor, "microsteps per full step: 8, 16 or 64"),
    F(mot_pps, "mot.pps", 50, 2000, 1000, kMotor, "cruise speed, full steps per second"),
    F(mot_pps0, "mot.pps0", 20, 800, 150, kMotor, "start and stop speed, full steps per second"),
    F(mot_acc, "mot.acc", 500, 60000, 12000, kMotor, "acceleration, full steps per second squared"),
    F(mot_backl, "mot.backl", 0, 0.5f, 0.06f, kMotor, "backlash, mm"),
    // 1.1 = where the CAD puts it (magnet and sensor positions, DRV5032FA typical 3 mT; its spread gives 0.85 to 1.4).
    // MEASURE IT: this number decides where 0 dioptres is
    F(hall_r, "hall.r", -1, 2, 1.1f, kMotor, "right hall edge on the carriage scale, mm"),
    F(hall_l, "hall.l", -1, 2, 1.1f, kMotor, "left hall edge on the carriage scale, mm"),
    I(inv_r, "mot.invr", 0, 1, 0, kMotor, "right motor turns the other way"),
    I(inv_l, "mot.invl", 0, 1, 0, kMotor, "left motor turns the other way"),
    I(mot_rel, "mot.rel", 10, 5000, 120, kReboot, "ms until the coils let go after a move"),
    F(bat_div, "bat.div", 1, 6, 2.0f, kLive, "battery divider. `bat cal <volts>` sets it"),
    F(bat_low, "bat.low", 3.2f, 3.8f, 3.45f, kLive, "low battery warning, volts"),
    F(bat_off, "bat.off", 3.0f, 3.5f, 3.25f, kLive, "goes to sleep below this, volts"),
    I(idle_s, "idle.s", 2, 600, 15, kLive, "seconds without eyes before idling"),
    I(sleep_s, "sleep.s", 10, 7200, 300, kLive, "seconds of idling before deep sleep"),
    I(peek_s, "peek.s", 1, 30, 2, kLive, "while idling, one lit look at the eyes this often"),
    I(ble_on, "ble", 0, 1, 1, kReboot, "Bluetooth"),
    I(tele_div, "tele.div", 1, 60, 2, kLive, "telemetry every n-th eye frame"),
};
#undef F
#undef I

void loadBlob(const char* key, void* out, size_t n, uint32_t magic) {
  size_t have = n;
  uint8_t b[256];
  if (n > sizeof b || nvs_get_blob(h, key, b, &have) != ESP_OK) return;
  uint32_t m; memcpy(&m, b, 4);
  if (have != n || m != magic) { ESP_LOGW(TAG, "%s calibration is from another firmware, ignored", key); return; }
  memcpy(out, b, n);
}
esp_err_t saveBlob(const char* key, const void* p, size_t n) {
  esp_err_t e = nvs_set_blob(h, key, p, n);
  return e == ESP_OK ? nvs_commit(h) : e;
}

// One case per schema step, oldest first, each falling into the next. Version 1 is the first, so there is none yet.
void migrate(uint16_t from) {
  switch (from) {
    default: break;
  }
}
}  // namespace

const Param* params(int& n) { n = int(sizeof kParams / sizeof kParams[0]); return kParams; }
const Param* findParam(const char* name) {
  for (const Param& p : kParams) if (!strcmp(p.name, name)) return &p;
  return nullptr;
}
float value(const Param& p) { return p.kind == Kind::kFloat ? *static_cast<float*>(p.p) : float(*static_cast<int32_t*>(p.p)); }
bool setParam(const Param& p, float v) {
  if (!(v >= p.min && v <= p.max)) return false;             // also refuses NaN
  if (p.p == &cfg.mot_micro && v != 8 && v != 16 && v != 64) return false;
  if (p.p == &cfg.cam_mclk && v != 20 && v != 24) return false;
  if (p.kind == Kind::kFloat) *static_cast<float*>(p.p) = v; else *static_cast<int32_t*>(p.p) = int32_t(lroundf(v));
  return true;
}

esp_err_t settingsInit() {
  for (const Param& p : kParams) setParam(p, p.def);
  esp_err_t e = nvs_flash_init();
  if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    ESP_LOGW(TAG, "NVS unreadable (%s), starting from defaults", esp_err_to_name(e));
    ESP_RETURN_ON_ERROR(nvs_flash_erase(), TAG, "erase");
    e = nvs_flash_init();
  }
  ESP_RETURN_ON_ERROR(e, TAG, "nvs");
  ESP_RETURN_ON_ERROR(nvs_open(NS, NVS_READWRITE, &h), TAG, "open");
  uint16_t ver = 0;
  if (nvs_get_u16(h, "schema", &ver) != ESP_OK) { ver = kSchema; nvs_set_u16(h, "schema", ver); nvs_commit(h); }
  if (ver < kSchema) { migrate(ver); nvs_set_u16(h, "schema", kSchema); nvs_commit(h); }
  if (ver > kSchema) ESP_LOGW(TAG, "settings come from newer firmware (schema %u > %u): unknown ones are left alone", ver, kSchema);
  int stored = 0;
  for (const Param& p : kParams) {
    uint32_t raw;
    if (nvs_get_u32(h, p.name, &raw) != ESP_OK) continue;
    float v;
    if (p.kind == Kind::kFloat) memcpy(&v, &raw, 4); else v = float(int32_t(raw));
    if (setParam(p, v)) ++stored; else ESP_LOGW(TAG, "%s = %g is out of range, default used", p.name, double(v));
  }
  loadBlob("gaze", &gaze_cal, sizeof gaze_cal, nf::GazeCal::kMagic);
  loadBlob("optics", &optics_cal, sizeof optics_cal, nf::OpticsCal::kMagic);
  ESP_LOGI(TAG, "schema %u, %d of %d settings changed, eye calibration %s, optics calibration %s", kSchema, stored,
           int(sizeof kParams / sizeof kParams[0]), gaze_cal.ok() ? "yes" : "no", optics_cal.ok() ? "yes" : "no");
  return ESP_OK;
}

esp_err_t saveSettings() {
  for (const Param& p : kParams) {
    const float v = value(p);
    if (v == p.def || (p.kind == Kind::kFloat && fabsf(v - p.def) < 1e-6f)) { nvs_erase_key(h, p.name); continue; }
    uint32_t raw;
    if (p.kind == Kind::kFloat) memcpy(&raw, &v, 4); else raw = uint32_t(int32_t(v));
    ESP_RETURN_ON_ERROR(nvs_set_u32(h, p.name, raw), TAG, "%s", p.name);
  }
  return nvs_commit(h);
}

esp_err_t factoryReset(bool cal) {
  for (const Param& p : kParams) { nvs_erase_key(h, p.name); setParam(p, p.def); }
  if (cal) { for (const char* k : {"gaze", "optics", "bias"}) nvs_erase_key(h, k); gaze_cal = {}; optics_cal = {}; }
  return nvs_commit(h);
}

esp_err_t saveGaze() { return saveBlob("gaze", &gaze_cal, sizeof gaze_cal); }
esp_err_t saveOptics() { return saveBlob("optics", &optics_cal, sizeof optics_cal); }
float loadBias() { int32_t v = 0; return nvs_get_i32(h, "bias", &v) == ESP_OK && v > -1000 && v < 1000 ? v * 0.001f : 0.f; }
void saveBias(float d) { nvs_set_i32(h, "bias", int32_t(lroundf(d * 1000))); nvs_commit(h); }

}  // namespace app
