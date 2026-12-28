// Near Far: pupil and corneal-glint tracker for an off-axis near-IR eye camera.
// Pure C++17, no platform headers: the same file runs on the ESP32-S3 and in the host tests.
#pragma once
#include <cstdint>

namespace nf {

struct EyeCfg {
  int   w = 320, h = 240;
  bool  right = false;                      // which eye: the geometry prior is mirrored for the right one
  uint8_t orient = 0;                       // how the picture differs from what the module drawing promises. Bits 0-1:
                                            // quarter turns, bit 2: mirrored. Pixels are never moved, the expectations are
  float major_min = 7.0f, major_max = 38.f; // pupil semi-major axis, px (2 mm and 8 mm pupils)
  float contrast_min = 6.f;                 // iris minus pupil, grey levels
  float conf_min = 0.32f;                   // below this the frame counts as "no eye"
  float glint_reach = 20.f;                 // px the glints may sit from where a perfectly seated frame puts them
};

// Signed permutation from picture coordinates (from the picture centre) to the left-eye picture the geometry is written for.
struct Turn {
  int8_t a = 1, b = 0, c = 0, d = 1;
  static Turn of(bool right, uint8_t orient);
  void to(float x, float y, float& u, float& v) const { u = a * x + b * y; v = c * x + d * y; }
  void back(float u, float v, float& x, float& y) const { x = a * u + c * v; y = b * u + d * v; }
};

struct EyeObs {
  bool  valid = false;
  float px = 0, py = 0;          // pupil centre, px
  float gx = 0, gy = 0;          // mid-point of the two glints, px
  float ax = 0, ay = 0, bx = 0, by = 0;   // glint A (upper LED) and B. A missing one is inferred from the other
  float major = 0, minor = 0;    // semi-axes, px
  float angle = 0;               // major axis, rad
  float contrast = 0;            // iris minus pupil, grey levels
  float conf = 0;                // 0..1
  float arc = 0;                 // share of the outline that is visible
  uint8_t glints = 0;            // glints actually seen
  uint8_t seen = 0;              // bit 0: A, bit 1: B
  Turn  turn;                    // picture to geometry coordinates, for the gaze model
  uint8_t why = 0;               // why a frame failed: 1 no dark blob, 2 no outline, 3 shape, 4 no glint, 5 low confidence
  float vx() const { return px - gx; }
  float vy() const { return py - gy; }
};

struct Ellipse { float x = 0, y = 0, a = 0, b = 0, th = 0; };   // centre, semi-axes (a >= b), direction of a

// Least-squares conic through n points that tolerates a contiguous stretch of wrong ones (a lid cutting the pupil).
// shape: expected {A, B} of A xx + B xy + (1-A) yy + ..., held with weight lambda. nullptr = none.
// soft: bit i set = point i may belong to a lid; used only if such points agree with the outline as a group. Points in ray order.
bool fitEllipse(const float* x, const float* y, int n, Ellipse& e, uint64_t& mask,
                const float* shape = nullptr, float lambda = 0, float tol = 0.7f, uint64_t soft = 0);

class EyeTracker {
 public:
  explicit EyeTracker(const EyeCfg& c = EyeCfg()) { configure(c); }
  void configure(const EyeCfg& c);          // also resets
  void reset();
  // img: 8-bit grey, row-major, stride == cfg.w. Returns obs.valid.
  bool process(const uint8_t* img, EyeObs& out);
  const EyeCfg& cfg() const { return cfg_; }

 private:
  static constexpr int kMaxC = 84, kRays = 64, kDeep = 2048;
  struct Cand { float x, y, r, s; };        // r = inscribed radius, px
  bool shrink(const uint8_t* img, int& lo, int& mid);
  int  peaks(int lo, int mid, int level, Cand* out);
  float probe(const uint8_t* img, const Cand& c) const;
  bool refine(const uint8_t* img, const Cand& c, EyeObs& o) const;
  bool polish(const uint8_t* img, Ellipse e, float pup, float con, bool held, EyeObs& o) const;
  void glints(const uint8_t* img, EyeObs& o, float& mx, float& my) const;
  void pairUp(const uint8_t* img, EyeObs& o, bool known, float& mx, float& my) const;
  EyeCfg cfg_;
  Turn turn_;
  int16_t x0_ = 0, y0_ = 0, x1_ = 0, y1_ = 0;   // the pupil centre is searched in here
  uint8_t cells_[kMaxC * kMaxC];
  uint8_t dist_[(kMaxC + 2) * (kMaxC + 2)];
  uint16_t deep_[kDeep];
  int cw_ = 0, ch_ = 0;
  Cand last_{0, 0, 0, 0};                   // where the pupil was, and how good the last full search was
  float ref_ = 0;
  int   short_ = 0;                         // frames since then
  float off_x_ = 0, off_y_ = 0;             // glint offset from the nominal seat, learned over good frames
  int   off_n_ = 0, off_miss_ = 0;
};

// Is the picture the way round we think? Feed it a few frames with an open eye (any gaze). It tracks each frame in all eight
// orientations; only the right one finds the glints where this frame's LEDs put them. Costs 8 trackings per frame.
class OrientCheck {
 public:
  void reset() { n_ = 0; for (float& s : s_) s = 0; }
  void push(EyeTracker& scratch, const EyeCfg& cfg, const uint8_t* img);   // scratch: any tracker, left as configured by cfg
  int  best() const;                        // 0..7, the EyeCfg::orient that fits best
  bool sure() const;                        // it wins clearly
  float score(int orient) const { return n_ ? s_[orient] / n_ : 0; }        // mean confidence
 private:
  float s_[8] = {}; int n_ = 0;
};

}  // namespace nf
