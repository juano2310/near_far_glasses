// Nibble stream to 8-bit pixels. Header only and free of platform code: the host tests and the self-test use it too.
//
// The HM01B0 sends each pixel as two nibbles on D0..D3, one per PCLK. LCD_CAM stores one byte per PCLK with D4..D7
// tied low, so the DMA buffer holds 0x0H 0x0L 0x0H 0x0L ... Two pixels sit in one 32-bit word, and one shift, one OR
// and one mask turn it into two bytes. No per-pixel branches.
#pragma once
#include <cstdint>

namespace nf {

template <bool kLowFirst> inline uint32_t packWord(uint32_t w) {          // 4 nibble bytes -> 2 pixels in bits 0..15
  const uint32_t t = kLowFirst ? (w | (w >> 4)) & 0x00FF00FFu : ((w << 4) | (w >> 8)) & 0x00FF00FFu;
  return (t | (t >> 8)) & 0xFFFFu;
}

// n pixels, n a multiple of 4. nib and out are 4-byte aligned.
template <bool kLowFirst> inline void packLineT(const uint8_t* nib, uint8_t* out, int n) {
  const uint32_t* s = reinterpret_cast<const uint32_t*>(nib);
  uint32_t* d = reinterpret_cast<uint32_t*>(out);
  for (const uint32_t* e = d + n / 4; d != e; s += 2) *d++ = packWord<kLowFirst>(s[0]) | (packWord<kLowFirst>(s[1]) << 16);
}
inline void packLine(const uint8_t* nib, uint8_t* out, int n, bool low_first) {
  if (low_first) packLineT<true>(nib, out, n); else packLineT<false>(nib, out, n);
}

// Sum of |step| between neighbours, for both nibble orders. A real picture is smooth only in the right order.
inline void lineRoughness(const uint8_t* nib, int n, uint32_t& hi_first, uint32_t& lo_first) {
  int ph = -1, pl = -1;
  for (int i = 0; i < n; ++i, nib += 2) {
    const int h = ((nib[0] & 15) << 4) | (nib[1] & 15), l = ((nib[1] & 15) << 4) | (nib[0] & 15);
    if (ph >= 0) { hi_first += uint32_t(h > ph ? h - ph : ph - h); lo_first += uint32_t(l > pl ? l - pl : pl - l); }
    ph = h; pl = l;
  }
}

}  // namespace nf
