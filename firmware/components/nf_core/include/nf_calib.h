// Near Far: gaze calibration with a small 3D eye model.
// Each eye is a rotating ball with an aspheric cornea and a pupil behind it; the frame carries one camera and two LEDs per
// eye. Two glints and the pupil centre are six numbers, gaze and frame position are five unknowns: so the frame may slip
// and the model still knows where the eye points. Five looks fit the model to the wearer.
#pragma once
#include <cmath>
#include <cstdint>
#include "nf_eye.h"

namespace nf {

// One eye frame, or a mean of several, in geometry coordinates (px from the picture centre, as a left eye).
struct EyeSample {
  float p[2] = {}, a[2] = {}, b[2] = {};    // pupil centre, glint A, glint B
  float major = 0;                          // pupil semi-major axis, px
  uint8_t seen = 0;                         // glints measured: bit 0 = A, bit 1 = B
};
struct EyePairVec { EyeSample l, r; };
EyeSample sampleOf(const EyeObs& o);

class EyeMean {                             // collects the frames of one calibration look
 public:
  void reset() { *this = EyeMean(); }
  void add(const EyeObs& o);                // ignores invalid frames and frames with a missing glint
  int  count() const { return n_; }
  EyeSample mean() const;                   // outliers against the running mean are left out
 private:
  EyeSample s_; float w_ = 0; int n_ = 0, miss_ = 0;
};

// The wearer's eye. Geometry frame of a left eye: x = temporal, y = up, z = forward, mm from the nominal cornea apex.
struct EyeParams {
  float e[3] = {0, 0, -13.5f};              // rotation centre
  float rc = 7.8f, dc = 5.7f, dp = 4.2f;    // cornea radius; rotation centre to cornea centre; cornea centre to pupil
  float kh = 5.0f, kv = 1.5f;               // visual axis against optical axis, deg nasal and deg up
  float cam[3] = {};                        // camera aiming error, deg about its x, y and optical axis
  float f = 1;                              // focal length scale
};
constexpr int kEyeParams = sizeof(EyeParams) / sizeof(float);

struct EyeAngles { float az = 0, el = 0; }; // visual axis, deg. az + = wearer's left, el + = up

struct GazeCal {
  uint32_t magic = 0;
  EyeParams eye[2];                         // left, right
  float pd = 63;                            // pupil distance, mm
  float gu[3] = {}, gv[3] = {};             // grid column and row = g . [1, az, el]
  float pv[3] = {0, 1, 0};                  // dioptres = pv . [1, geometric vergence, el/10]
  float rms_cell = 0, rms_d = 0, rms_px = 0;   // fit residuals, shown to the user
  uint8_t points = 0;
  static constexpr uint32_t kMagic = 0x4E464735;  // "NFG5"
  bool ok() const { return magic == kMagic; }
};

struct CalPoint { EyePairVec v; float u, w, dioptres; };   // u = column, w = row (0..7, cell centres)

GazeCal nominalGaze(float pd_mm, float tof_pitch_deg);      // works out of the box, roughly (kappa is personal)
// Fits the model. False when the looks do not make sense together; `out` then still holds the residuals.
bool solveGaze(const CalPoint* p, int n, float pd_mm, float tof_pitch_deg, GazeCal& out);

// Frame against head since calibration, in head axes (x = wearer's left, y = up, z = forward), with its uncertainty.
// Both eyes share it, which keeps small model errors from turning into vergence.
struct SlipState {
  float s[3] = {}, P[6] = {};               // mm; P = xx, xy, xz, yy, yz, zz
  void reset(float sigma_mm = 0.5f) { s[0] = s[1] = s[2] = 0; const float v = sigma_mm * sigma_mm; P[0] = P[3] = P[5] = v; P[1] = P[2] = P[4] = 0; }
};
struct EyeFix { EyeAngles a; float misfit = 99; float pupil_mm = 0; bool ok = false; };   // misfit: residual in sigmas
// One eye frame: finds the gaze and refines the slip. The slip is left alone when the frame does not fit the model.
EyeFix solveEye(const GazeCal& c, bool right_eye, const EyeSample& s, SlipState& slip);

float vergence(const GazeCal& c, EyeAngles l, EyeAngles r);                  // dioptres, 1 / distance
// Where that direction falls on the depth grid for a target at that distance. eyes: 3 = mean of both, 1 = left only, 2 = right
// only. par: shift per dioptre, because the sensor sits above the eyes and one eye alone looks from the side.
void  gridOf(const GazeCal& c, EyeAngles a, int eyes, float dioptres, float& col, float& row, float par[2]);

// Forward model, exposed for tests and tools. az, el = OPTICAL axis, geometry frame. slip = frame against head, same frame.
void projectEye(const EyeParams& e, float az, float el, const float slip[3], float pupil_r_mm, float out[6]);
float pupilMajor(const EyeParams& e, float az, float el, const float slip[3], float pupil_r_mm);        // its semi-major axis, px

}  // namespace nf
