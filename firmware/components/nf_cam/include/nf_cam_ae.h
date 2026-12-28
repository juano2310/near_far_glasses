// Exposure loop for one eye camera. Header only and free of platform code: the host tests use it too.
//
// Aims the mean of the middle of the picture at a target. Exposure first, gain only when exposure is at its limit: an extra
// stop of gain costs noise, an extra 5 ms of light costs sharpness in motion and power.
#pragma once
#include <cstdint>

namespace nf {

// The HM01B0 takes a new exposure two frames after the write (datasheet, section 8.1). The pictures until then still show the
// old one, and judging them by the new one would correct twice.
constexpr uint8_t kAeSettle = 3;

// mean: of a picture taken with `lines` and 2^gain. False: leave it.
inline bool aeStep(float mean, uint16_t& lines, uint8_t& gain, uint16_t lines_max, uint8_t target) {
  const float k = float(target) / (mean < 4 ? 4 : mean);
  if (k > 0.85f && k < 1.18f) return false;                 // dead band: a hunting exposure would modulate the tracker
  const float total = float(lines << gain) * (1 + 0.5f * ((k > 4 ? 4 : k) - 1));
  int g = 0;
  while (g < 3 && total > float(lines_max << g)) ++g;
  int l = int(total / float(1 << g) + 0.5f);
  l = l < 4 ? 4 : l > lines_max ? lines_max : l;
  if (l == lines && g == gain) return false;
  lines = uint16_t(l); gain = uint8_t(g);
  return true;
}

}  // namespace nf
