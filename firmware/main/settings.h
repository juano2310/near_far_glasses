// Near Far: settings. One table holds name, range, default and help; the same table drives NVS, `get` and `set`.
// Only values that differ from their default are stored, so a later firmware may add settings, or improve a default,
// without a migration. `schema` in NVS counts the changes that do need one.
#pragma once
#include <cstdint>
#include "esp_err.h"
#include "nf_calib.h"
#include "nf_motion.h"

namespace app {

constexpr uint16_t kSchema = 1;

struct Settings {
  // who wears it
  float pd_mm, add_max, add_gain, far_trim;
  // focus behaviour
  int32_t list_mode; float move_d, snap_ms, dwell_ms, safe_ms;
  // Rev B: one switched power
  float near_cm, far_cm, lc_add; int32_t lc_hz;
  // light
  float ir_duty;
  // cameras
  int32_t cam_mclk, cam_nib, cam_pinv, cam_or_l, cam_or_r, cam_sync, cam_ae, cam_exp, cam_expmax, cam_gain, cam_target;
  // depth
  int32_t tof_orient, tof_hz, tof_khz, tof_sharp; float tof_pitch;
  // motion
  float mot_steps, mot_gear, mot_pitch, mot_pps, mot_pps0, mot_acc, mot_backl, hall_r, hall_l;
  int32_t mot_micro, inv_r, inv_l, mot_rel;
  // power
  float bat_div, bat_low, bat_off; int32_t idle_s, sleep_s, peek_s;
  // links
  int32_t ble_on, tele_div;
};

enum class Kind : uint8_t { kFloat, kInt };
enum Effect : uint8_t { kLive = 0, kCam = 1, kTof = 2, kMotor = 4, kFocus = 8, kReboot = 16 };   // what to refresh
struct Param { const char* name; Kind kind; void* p; float min, max, def; uint8_t effect; const char* help; };

extern Settings cfg;
extern nf::GazeCal gaze_cal;              // magic == 0 when the user never calibrated
extern nf::OpticsCal optics_cal;

esp_err_t settingsInit();                 // opens NVS, repairs it when it must, loads everything
const Param* params(int& n);
const Param* findParam(const char* name);
bool setParam(const Param& p, float v);   // range check, applies in RAM
float value(const Param& p);
esp_err_t saveSettings();
esp_err_t factoryReset(bool calibration_too);
esp_err_t saveGaze(), saveOptics();
float loadBias();
void saveBias(float d);

}  // namespace app
