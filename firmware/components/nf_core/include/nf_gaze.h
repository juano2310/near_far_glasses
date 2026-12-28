// Near Far: from two eye trackers to one calibrated gaze state, with blink and saccade detection.
// Call order per eye frame:  tracker.process() -> gaze.push() -> fusion.update() -> focus.update() -> axis.moveTo()
#pragma once
#include <cstdint>
#include "nf_calib.h"
#include "nf_eye.h"

namespace nf {

enum class GazeEvent : uint8_t { kLost = 0, kFixation = 1, kSaccade = 2, kBlink = 3 };

struct GazeState {
  int64_t t_us = 0;                 // capture time of the newest eye frame
  GazeEvent event = GazeEvent::kLost;
  uint8_t eyes = 0;                 // bit 0 = left, bit 1 = right: tracked in its newest frame
  float az = 0, el = 0;             // where both eyes point, deg from straight ahead. az + = wearer's left, el + = up
  float col = 3.5f, row = 3.5f;     // the same direction on the depth grid, cell units (integers are cell centres)
  float par_col = 0, par_row = 0, par_p = 0;   // col and row hold for a target at par_p dioptres; they shift by par_* per dioptre
  float p_verg = 0;                 // vergence, dioptres (1 / distance), smoothed inside a fixation
  float s_verg = 9;                 // its 1-sigma. 9 = no information (one eye, or none)
  float slip[3] = {};               // frame against head since calibration, mm (x left, y up, z forward)
  float pupil_mm = 0;               // pupil diameter, mean of both eyes
  float misfit = 0;                 // how well the last frame fits the eye model, sigmas. Above 3 it is not used
  uint16_t fix_frames = 0;          // eye frames since this fixation began
  uint32_t fixations = 0;           // counts up at every confirmed refixation
  bool usable() const { return event == GazeEvent::kFixation && eyes != 0; }
};

class GazeEstimator {
 public:
  void setCal(const GazeCal& c);    // also resets the slip estimate
  const GazeCal& cal() const { return cal_; }
  void reset();
  // One eye frame. Call it for failed frames too (o.valid == false): that is how a blink is seen.
  const GazeState& push(bool right_eye, int64_t t_us, const EyeObs& o);
  const GazeState& state() const { return s_; }

 private:
  struct Eye { EyeAngles a; int64_t t = 0, t_ok = 0; float pupil = 4, move = 0; uint8_t bad = 0, good = 0, odd = 0; bool ok = false; };
  void fixate(bool fresh);
  void grid();
  GazeCal cal_;
  Eye e_[2];
  GazeState s_;
  SlipState slip_;
  float fast_ = 0, var_ = 0.01f, az_fix_ = 0, el_fix_ = 0, p_fix_ = 0;
  int64_t t_slip_ = 0;
  uint16_t strange_ = 0;            // tracked frames in a row that do not fit the model: the frame has jumped
  uint8_t off_ = 0;
};

}  // namespace nf
