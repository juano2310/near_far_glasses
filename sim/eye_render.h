// Ray-traced near-IR eye images with exact ground truth, for testing the tracker before any hardware exists.
// Head frame, millimetres: X = wearer's left, Y = up, Z = forward. Z = 0 at the cornea apex plane, eyes straight ahead.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>

namespace sim {

struct V3 { double x = 0, y = 0, z = 0; };
inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline V3 operator*(V3 a, double k) { return {a.x * k, a.y * k, a.z * k}; }
inline double dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline double len(V3 a) { return std::sqrt(dot(a, a)); }
inline V3 unit(V3 a) { return a * (1 / len(a)); }
constexpr double kRad = M_PI / 180;
inline V3 rotX(V3 p, double deg) { const double c = std::cos(deg * kRad), s = std::sin(deg * kRad); return {p.x, p.y * c - p.z * s, p.y * s + p.z * c}; }
inline V3 rotY(V3 p, double deg) { const double c = std::cos(deg * kRad), s = std::sin(deg * kRad); return {p.x * c + p.z * s, p.y, p.z * c - p.x * s}; }

// Build geometry, wearer's LEFT eye relative to its cornea apex, in the un-leaned frame plane; the right eye mirrors it.
struct Geometry {
  double pd = 63, lean_deg = 8, hinge_z = 14.0;   // the whole front leans about X through z = 14: bottom towards the cheek
  V3 cam{14.0, -13.8, 11.0};      // camera entrance pupil: lower temporal, just behind the rear plate
  V3 aim{0, 0, -3.6};             // looks at the iris
  bool aim_leans = true;          // true: aimed in the un-leaned frame, as the boards and the CAD do. The whole head then leans
  double roll_deg = 116.5;        // image +y (down) along the module's tail, read from the "Real Object" figure in the module drawing.
                                  // Tail direction: hardware/boards.json, FRONT.camera (26.5 deg would put image +x along the tail)
  V3 led_a{-20.4, 1.5, 12.5};     // nasal rim, level with the pupil
  V3 led_b{-18.0, -8.5, 12.5};    // nasal rim, lower
  // How far this unit is from the drawing, per side (0 = left, 1 = right)
  struct Tol { V3 cam, led_a, led_b; double yaw = 0, pitch = 0, roll = 0, f = 1; } tol[2];
  double plate_z = 14.0;          // flat face of the lens behind the LEDs, the one that mirrors them
  V3 leaned(V3 p) const { return rotX(p - V3{0, 0, hinge_z}, lean_deg) + V3{0, 0, hinge_z}; }
};

// Rev B, the thin frame: camera behind the outer rim below the end piece, both LEDs on the nasal rim. Numbers from hardware/cad/revb/pb.py;
// python -m revb.check compares them. (A camera in the nose wing loses the pupil behind the lower lid when the wearer reads.)
// NF_GEO="cam x,y,z ledA x,y,z ledB x,y,z roll" overrides them for a study.
inline Geometry revB() {
  Geometry g; g.pd = 59; g.plate_z = 12.5; g.cam = {26.5, -8.3, 9.3}; g.led_a = {-18.6, 4.0, 11.2}; g.led_b = {-17.2, -5.0, 11.2}; g.roll_deg = 168.5;
  if (const char* e = std::getenv("NF_GEO")) std::sscanf(e, "%lf,%lf,%lf %lf,%lf,%lf %lf,%lf,%lf %lf", &g.cam.x, &g.cam.y, &g.cam.z, &g.led_a.x, &g.led_a.y, &g.led_a.z, &g.led_b.x, &g.led_b.y, &g.led_b.z, &g.roll_deg);
  return g;
}

struct Camera { double f_px; int w, h; double blur_px; double noise; double k1 = 0; };  // HM01B0: 0.66 mm / 3.6 um = 183 px
struct Eye {
  double cornea_r = 7.8, cornea_q = -0.25, cor_depth = 13.5, iris_depth = 3.6, iris_r = 6.0, sclera_r = 11.8, n = 1.3375;
  double pupil_r = 2.0, kappa_deg = 5.0, kappa_v = 1.5;   // visual axis sits ~5 deg nasal of the optical axis, a little up
  double pupil_shift = 0.05;               // mm the pupil centre drifts temporally per mm of extra diameter (real eyes do this)
  double iris_level = 62;                  // grey level at 850 nm; brown and blue irises are both bright here
  double sclera_gain = 1, lid_up = 5.0, lid_dn = -5.5, close = 0;     // close: 0 open .. 1 shut
  double lash_level = 34, lash_len = 1.9, lash_duty = 0.07, lash_low = 0;
};
inline Eye mascara(Eye e) { e.lash_level = 9; e.lash_len = 3.0; e.lash_duty = 0.22; e.lash_low = 1.2; return e; }

struct Frame { int w, h; std::vector<uint8_t> px; double vis = 0; };   // vis: share of the pupil not hidden by lids or lashes
struct Truth { double px, py, major, minor, angle, ax, ay, bx, by; V3 optical; };

struct Light {                    // everything that belongs to the exposure and not to the eye
  double gain = 1;                // exposure error
  double plate = 1;               // 1 = the rear lens plate mirrors the LEDs (4.5 % per face), 0 = no plate
  double window = 0;              // grey level of a bright window mirrored by the cornea
};

// side: +1 = left eye, -1 = right eye. gaze: unit vector of the visual axis. slip: frame moved relative to the head.
class Renderer {
 public:
  Renderer(Geometry g, Camera c, Eye e, uint32_t seed = 1) : g_(g), c_(c), e_{e, e}, rng_(seed) {}
  Geometry& geo() { return g_; }
  Eye& eye(int side = 1) { return e_[side < 0]; }
  void setEyes(const Eye& e) { e_[0] = e_[1] = e; }
  Light& light() { return li_; }
  Camera& camera() { return c_; }

  // gaze1: where the eye points at the end of the exposure (motion blur). nullptr = still.
  Frame render(int side, V3 gaze, V3 slip = {}, const V3* gaze1 = nullptr) {
    const int W = c_.w, H = c_.h, SS = 2;
    const Pose q0 = pose(side, gaze, slip); Pose qs[4] = {q0, q0, q0, q0};
    if (gaze1) for (int i = 0; i < 4; ++i) qs[i] = pose(side, unit(gaze + (*gaze1 - gaze) * ((i + 0.5) / 4)), slip);
    std::vector<float> acc(W * H, 0.f);
    long seen = 0, hid = 0;
    for (int y = 0; y < H; ++y) for (int x = 0; x < W; ++x) {
      double s = 0;
      if (plain(q0, q0.ray(x, y, c_))) { acc[y * W + x] = float(face(q0, q0.ray(x, y, c_)) * li_.gain); continue; }   // bare skin needs one ray
      for (int j = 0; j < SS; ++j) for (int i = 0; i < SS; ++i) {
        const int k = (x + y) & 1 ? 3 - (j * 2 + i) : j * 2 + i;    // each sub-sample is another moment of the exposure
        int pup = 0; s += shade(qs[k], q0.ray(x + (i + .5) / SS - .5, y + (j + .5) / SS - .5, c_), &pup);
        seen += pup == 1; hid += pup == 2;
      }
      acc[y * W + x] = float(s / (SS * SS) * li_.gain);
    }
    blur(acc, W, H, c_.blur_px);
    Frame out{W, H, std::vector<uint8_t>(W * H), double(seen) / std::max(1L, seen + hid)};
    std::normal_distribution<float> n01(0, 1);
    for (int i = 0; i < W * H; ++i) {
      const float m = std::min(acc[i], 255.f);
      const float q = m + n01(rng_) * float(std::sqrt(c_.noise * c_.noise + 0.05 * m));
      out.px[i] = uint8_t(std::lround(std::min(255.f, std::max(0.f, q))));
    }
    return out;
  }

  // Exact image of the pupil outline (refracted by the cornea) and of both glints, lids ignored.
  Truth truth(int side, V3 gaze, V3 slip = {}) const {
    const Pose q = pose(side, gaze, slip); Truth t{}; t.optical = q.o;
    const V3 e1 = unit(cross(V3{0, 1, 0}, q.o)), e2 = cross(q.o, e1); const int N = 32; double X[N], Y[N];
    for (int i = 0; i < N; ++i) {
      const V3 P = q.pc + e1 * (q.e->pupil_r * std::cos(2 * M_PI * i / N)) + e2 * (q.e->pupil_r * std::sin(2 * M_PI * i / N));
      project(q, P, X[i], Y[i]);
      solve2(X[i], Y[i], [&](double x, double y, double& a, double& b) {
        V3 h; double tt; if (!iris(q, q.ray(x, y, c_), h, tt)) { a = b = 1e3; return; } const V3 r = h - P; a = dot(r, e1); b = dot(r, e2); });
    }
    // area moments of the polygon give centre and axes
    double A = 0, cx = 0, cy = 0, xx = 0, yy = 0, xy = 0; const double ox = X[0], oy = Y[0];
    for (int i = 0; i < N; ++i) { const int j = (i + 1) % N; const double x0 = X[i] - ox, y0 = Y[i] - oy, x1 = X[j] - ox, y1 = Y[j] - oy, k = x0 * y1 - x1 * y0;
      A += k / 2; cx += (x0 + x1) * k / 6; cy += (y0 + y1) * k / 6; xx += (x0 * x0 + x0 * x1 + x1 * x1) * k / 12; yy += (y0 * y0 + y0 * y1 + y1 * y1) * k / 12; xy += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * k / 24; }
    cx /= A; cy /= A; xx = xx / A - cx * cx; yy = yy / A - cy * cy; xy = xy / A - cx * cy;
    const double m = std::sqrt((xx - yy) * (xx - yy) / 4 + xy * xy);
    t.px = cx + ox; t.py = cy + oy; t.major = 2 * std::sqrt((xx + yy) / 2 + m); t.minor = 2 * std::sqrt((xx + yy) / 2 - m); t.angle = 0.5 * std::atan2(2 * xy, xx - yy);
    for (int i = 0; i < 2; ++i) {
      double x, y; const V3 L = q.led[i]; project(q, q.cc + unit(unit(L - q.cc) + unit(q.cam - q.cc)) * q.e->cornea_r, x, y);
      solve2(x, y, [&](double u, double v, double& a, double& b) {
        V3 h, n; const V3 d = q.ray(u, v, c_); double tt; if (!cornea(q, d, h, n, tt)) { a = b = 1e3; return; }
        const V3 r = d - n * (2 * dot(d, n)) - unit(L - h); a = dot(r, q.r); b = dot(r, q.d); });
      (i ? t.bx : t.ax) = x; (i ? t.by : t.ay) = y;
    }
    return t;
  }

  // Camera pose and LEDs without any tolerance, for gen_prior
  void nominal(V3& cam, V3& fwd, V3& right, V3& down, V3* led) const {
    Renderer n(*this); n.g_.tol[0] = n.g_.tol[1] = {}; const Pose q = n.pose(1, {0, 0, 1}, {}); const V3 E{g_.pd / 2, 0, 0};
    cam = q.cam - E; fwd = q.f; right = q.r; down = q.d; led[0] = q.led[0] - E; led[1] = q.led[1] - E;
  }

 private:
  struct Pose {
    V3 cam, f, r, d, led[2], ghost[4];        // camera basis: forward, image right, image down
    V3 C, o, apex, cc, ic, pc;                // rotation centre, optical axis, cornea apex and centre, iris plane, pupil centre
    double up, dn, Ex, fpx; int side; const Eye* e;
    V3 ray(double x, double y, const Camera& c) const {
      double u = (x - (c.w - 1) / 2.0) / fpx, v = (y - (c.h - 1) / 2.0) / fpx;
      const double k = 1 - c.k1 * (u * u + v * v); u *= k; v *= k;       // radial distortion, first order
      return unit(f + r * u + d * v);
    }
  };

  Pose pose(int side, V3 gaze, V3 slip) const {
    Pose q; const Eye& e = e_[side < 0]; const Geometry::Tol& T = g_.tol[side < 0]; q.e = &e; q.side = side;
    const V3 E{side * g_.pd / 2, 0, 0}; q.Ex = E.x; q.fpx = c_.f_px * T.f;
    auto place = [&](V3 p) { const V3 l = g_.leaned(p); return V3{E.x + side * l.x, l.y, l.z} + slip; };
    q.cam = place(g_.cam + T.cam); q.led[0] = place(g_.led_a + T.led_a); q.led[1] = place(g_.led_b + T.led_b);
    // the rear plate's two faces mirror each LED
    const V3 a = g_.led_a + T.led_a, b = g_.led_b + T.led_b; const double z1 = 2 * g_.plate_z, z2 = z1 + 2 * 1.85 / 1.49;
    q.ghost[0] = place({a.x, a.y, z1 - a.z}); q.ghost[1] = place({b.x, b.y, z1 - b.z}); q.ghost[2] = place({a.x, a.y, z2 - a.z}); q.ghost[3] = place({b.x, b.y, z2 - b.z});
    const V3 aim = g_.aim_leans ? place(g_.aim) : V3{E.x + side * g_.aim.x, g_.aim.y, g_.aim.z} + slip;
    q.f = unit(aim - q.cam); V3 r = unit(cross(V3{0, 1, 0}, q.f)), d = cross(r, q.f);
    if (d.y > 0) d = d * -1.0;
    r = r * (r.x < 0 ? -1.0 : 1.0);                   // +x in the image is the wearer's left for both cameras
    const double an = -side * (g_.roll_deg + T.roll) * kRad, ca = std::cos(an), sa = std::sin(an);
    q.r = r * ca + d * sa; q.d = d * ca - r * sa;
    q.f = unit(q.f + q.r * std::tan(side * T.yaw * kRad) + q.d * std::tan(T.pitch * kRad));   // aiming error
    q.r = unit(q.r - q.f * dot(q.r, q.f)); q.d = unit(q.d - q.f * dot(q.d, q.f) - q.r * dot(q.d, q.r));
    // optical axis = visual axis turned outward (and down) by kappa
    const double k = side * e.kappa_deg * kRad; V3 o{gaze.x * std::cos(k) + gaze.z * std::sin(k), gaze.y, gaze.z * std::cos(k) - gaze.x * std::sin(k)};
    o.y -= std::sin(e.kappa_v * kRad); q.o = unit(o);
    q.C = {E.x, 0, -e.cor_depth}; q.apex = q.C + q.o * e.cor_depth; q.cc = q.apex - q.o * e.cornea_r; q.ic = q.apex - q.o * e.iris_depth;
    q.pc = q.ic + unit(cross(V3{0, 1, 0}, q.o)) * (side * e.pupil_shift * 2 * (e.pupil_r - 2.0));
    const double gy = std::asin(gaze.y) / kRad;
    const double up = e.lid_up + 0.13 * gy + (gy < 0 ? 0.05 * gy : 0), dn = e.lid_dn + 0.07 * gy;
    q.dn = dn + 0.15 * e.close * (up - dn); q.up = up - 0.85 * e.close * (up - dn);
    return q;
  }
  static bool hit(V3 p, V3 d, V3 c, double R, double& t) {
    const V3 m = p - c; const double b = dot(m, d), q = dot(m, m) - R * R, D = b * b - q;
    if (D < 0) return false;
    t = -b - std::sqrt(D); return t > 0;
  }
  // Prolate conicoid: |X|^2 + Q z^2 - 2 R z = 0, z = depth behind the apex
  bool cornea(const Pose& q, V3 d, V3& h, V3& n, double& t) const {
    const Eye& e = *q.e; const V3 m = q.cam - q.apex; const double z0 = -dot(m, q.o), zd = -dot(d, q.o), Q = e.cornea_q;
    const double A = 1 + Q * zd * zd, B = dot(m, d) + Q * z0 * zd - e.cornea_r * zd, C = dot(m, m) + Q * z0 * z0 - 2 * e.cornea_r * z0, D = B * B - A * C;
    if (D < 0) return false;
    t = (-B - std::sqrt(D)) / A; if (t <= 0) return false;
    h = q.cam + d * t; const V3 X = h - q.apex; const double z = -dot(X, q.o);
    n = unit(X + q.o * (e.cornea_r - Q * z));
    return z > -1e-9 && dot(X, X) - z * z < (e.iris_r + 0.1) * (e.iris_r + 0.1) * 1.6 && z < 5;
  }
  bool iris(const Pose& q, V3 d, V3& h, double& t) const {    // refracted point in the iris plane
    V3 s, n; if (!cornea(q, d, s, n, t)) return false;
    const double eta = 1 / q.e->n, ci = -dot(n, d), k = 1 - eta * eta * (1 - ci * ci);
    const V3 rd = d * eta + n * (eta * ci - std::sqrt(k));
    h = s + rd * (dot(q.ic - s, q.o) / dot(rd, q.o)); return true;
  }
  void project(const Pose& q, V3 P, double& x, double& y) const {
    const V3 m = P - q.cam; const double z = dot(m, q.f); x = q.fpx * dot(m, q.r) / z + (c_.w - 1) / 2.0; y = q.fpx * dot(m, q.d) / z + (c_.h - 1) / 2.0;
  }
  template <class F> static void solve2(double& x, double& y, F f) {
    for (int it = 0; it < 12; ++it) {
      double a, b, ax, bx, ay, by; const double h = 0.02; f(x, y, a, b); f(x + h, y, ax, bx); f(x, y + h, ay, by);
      const double j00 = (ax - a) / h, j10 = (bx - b) / h, j01 = (ay - a) / h, j11 = (by - b) / h, D = j00 * j11 - j01 * j10;
      if (std::fabs(D) < 1e-15) return;
      double dx = (a * j11 - b * j01) / D, dy = (b * j00 - a * j10) / D; const double m = std::hypot(dx, dy); if (m > 8) { dx *= 8 / m; dy *= 8 / m; }
      x -= dx; y -= dy; if (m < 1e-6) return;
    }
  }
  static double lobe(V3 p, V3 r, V3 L, double sigma) { const double c = dot(r, unit(L - p)); if (c < 0.9) return 0; const double a2 = 2 * (1 - c); return std::exp(-0.5 * a2 / (sigma * sigma)); }
  double glint(const Pose& q, V3 p, V3 n, V3 d, double sigma, double k) const {
    double s = 0; const V3 r = d - n * (2 * dot(d, n));
    for (int i = 0; i < 2; ++i) s += k * lobe(p, r, q.led[i], sigma);
    if (li_.plate > 0) for (int i = 0; i < 4; ++i) s += k * 0.045 * li_.plate * lobe(p, r, q.ghost[i], sigma);
    if (li_.window > 0 && r.z > 0) { const double az = std::atan2(r.x, r.z) / kRad, el = std::asin(r.y) / kRad; if (std::fabs(az - 25) < 14 && std::fabs(el - 18) < 11 && std::fabs(az - 25) > 0.8) s += li_.window; }
    return s;
  }
  static double lambert(V3 p, V3 n, const V3* L) {
    double s = 0; for (int i = 0; i < 2; ++i) { const V3 v = L[i] - p; const double q2 = dot(v, v), c = dot(v, n); if (c > 0) s += c * 560 / (q2 * std::sqrt(q2)); } return s;
  }
  static double tex(double a, double b) { return std::sin(a * 1.7 + 1.3 * std::sin(b * 0.9)) * std::sin(b * 2.1 + 0.7 * a); }

  // Outside the lid shell there are no fine edges
  static bool plain(const Pose& q, V3 d) { const V3 m = q.cam - q.C; const double b = dot(m, d); return b * b - dot(m, m) + 13.35 * 13.35 < 0; }

  // pup: 1 = this ray ends in the pupil, 2 = it would, but a lid or lash is in the way
  double shade(const Pose& q, V3 d, int* pup) const {
    const Eye& e = *q.e; double t; const V3 p = q.cam; V3 h; double ti;
    const bool see_iris = iris(q, d, h, ti); const double R2 = see_iris ? dot(h - q.pc, h - q.pc) : 1e9; const bool inpup = R2 < e.pupil_r * e.pupil_r;
    double tear = 0;
    // lids: a 13.2 mm shell with an almond-shaped opening
    if (hit(p, d, q.C, 13.2, t)) {
      const V3 s = p + d * t; const double u = (s.x - q.Ex) * q.side, w = 1 - (u / 14.5) * (u / 14.5);
      const double k = std::sqrt(std::max(0.0, w)), yu = q.up * k, yd = q.dn * k, cy = s.y + 0.04 * u;
      if (w <= 0 || cy > yu || cy < yd) {
        const V3 n = unit(s - q.C); if (inpup) *pup = 2; return 45 + 70 * lambert(s, n, q.led) + 3 * tex(s.x * 2, s.y * 2);
      }
      const double st = std::fabs(std::sin(u * 5.1 + 0.8 * cy)), th = std::cos(0.5 * M_PI * e.lash_duty);
      if ((yu - cy < e.lash_len * (0.75 + 0.25 * std::sin(u * 3.3)) && st > th) || (cy - yd < e.lash_low * (0.7 + 0.3 * std::sin(u * 4.1)) && std::fabs(std::sin(u * 3.7 - 0.5 * cy)) > th)) { if (inpup) *pup = 2; return e.lash_level; }
      if (cy - yd < 0.22) tear = 35 + 60 * std::pow(std::max(0.0, std::sin(u * 2.3 + 1)), 6);   // wet lower lid margin
    }
    if (see_iris) {
      V3 s, n; double tc; cornea(q, d, s, n, tc); const V3 rel = h - q.ic; const double Ri = len(rel);
      if (Ri < e.iris_r + 0.35) {
        double v;
        if (inpup) { v = 14; *pup = 1; }
        else if (Ri < e.iris_r) { const double an = std::atan2(rel.y, rel.x); v = (e.iris_level + e.iris_level * (0.145 * std::sin(an * 37 + Ri * 3) + 0.10 * std::sin(an * 11))) * (0.7 + 0.35 * lambert(s, n, q.led)); }
        else v = 95 * e.sclera_gain;
        return v + tear + glint(q, s, n, d, 0.022, 900);
      }
    }
    if (hit(p, d, q.C, e.sclera_r, t)) { const V3 s = p + d * t, n = unit(s - q.C); return (60 + 95 * lambert(s, n, q.led)) * e.sclera_gain + tear + glint(q, s, n, d, 0.03, 120); }
    return face(q, d);
  }
  // The face behind the lid shell: a skin plane with an eyebrow
  static double face(const Pose& q, V3 d) {
    if (d.z > -1e-3) return 30;
    const V3 s = q.cam + d * ((-7 - q.cam.z) / d.z); const double u = (s.x - q.Ex) * q.side;
    if (s.y > 13 + 0.02 * u * u && s.y < 19) return 24 + 14 * tex(s.x * 5, s.y * 2);
    return 38 + 45 * lambert(s, {0, 0, 1}, q.led) + 4 * tex(s.x, s.y);
  }
  static void blur(std::vector<float>& a, int W, int H, double s) {
    if (s <= 0) return;
    const int R = int(std::ceil(3 * s)); std::vector<float> k(2 * R + 1), b(a.size()); float sum = 0;
    for (int i = -R; i <= R; ++i) sum += k[i + R] = float(std::exp(-0.5 * i * i / (s * s)));
    for (float& q : k) q /= sum;
    for (int y = 0; y < H; ++y) for (int x = 0; x < W; ++x) { float v = 0; for (int i = -R; i <= R; ++i) v += k[i + R] * a[y * W + std::min(W - 1, std::max(0, x + i))]; b[y * W + x] = v; }
    std::fill(a.begin(), a.end(), 0.f);
    for (int y = 0; y < H; ++y) for (int i = -R; i <= R; ++i) { const float g = k[i + R], *r = &b[std::min(H - 1, std::max(0, y + i)) * W]; float* o = &a[y * W]; for (int x = 0; x < W; ++x) o[x] += g * r[x]; }
  }
  Geometry g_; Camera c_; Eye e_[2]; Light li_; std::mt19937 rng_;
};

// Unit vector from an eye to a point in the head frame (metres in, eye at its rotation centre).
inline V3 gazeTo(int side, double pd_mm, V3 target_m) {
  const V3 C{side * pd_mm / 2, 0, -13.5};
  return unit(target_m * 1000.0 - C);
}
inline V3 dir(double az_deg, double el_deg) {   // az + = wearer's left, el + = up
  const double a = az_deg * kRad, e = el_deg * kRad;
  return {std::cos(e) * std::sin(a), std::sin(e), std::cos(e) * std::cos(a)};
}
inline V3 at(double dist_m, double az_deg, double el_deg) { return dir(az_deg, el_deg) * dist_m; }
}  // namespace sim
