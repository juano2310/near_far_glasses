// The scenes the emulator build can play. Shared with the host tool that renders the eye pictures.
#pragma once
namespace nf::fake {
struct Scene {
  const char* name;
  float metres, az, el;            // what the eyes look at. az + = wearer's left, el + = up
  float width_deg, height_deg;     // how much of the depth grid it covers
  float behind_m;                  // what stands behind it. 0 = nothing within range
  bool closed;                     // lids shut
};
constexpr Scene kScenes[] = {
    {"wall", 4.0f, 0, 0, 0, 0, 0, false},                 // out of the depth sensor's reach: only vergence knows
    {"tv", 2.2f, 4, -3, 22, 14, 3.2f, false},
    {"monitor", 0.70f, 0, -8, 40, 24, 2.5f, false},
    {"phone", 0.35f, 0, -22, 9, 14, 2.5f, false},         // small and near, with a wall behind it: the hard case
    {"book", 0.45f, -6, -25, 24, 16, 0, false},
    {"face", 1.2f, 6, -4, 10, 13, 3.0f, false},
    {"cal1", 3.0f, 0, 0, 60, 60, 0, false},
    {"cal2", 0.40f, 0, 0, 7, 9, 2.6f, false},
    {"cal3", 0.60f, 0, -25, 7, 9, 2.6f, false},
    {"cal4", 0.60f, 15, -8, 7, 9, 2.6f, false},
    {"cal5", 0.60f, -15, -8, 7, 9, 2.6f, false},
    {"closed", 1.0f, 0, 0, 0, 0, 2.5f, true},
};
constexpr int kSceneCount = int(sizeof kScenes / sizeof kScenes[0]);
constexpr int kClosed = kSceneCount - 1;
}  // namespace nf::fake
