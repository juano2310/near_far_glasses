#include "nf_proto.h"
#include <cstring>

namespace nf {
namespace proto {

static_assert(sizeof(Header) == 8 && sizeof(Telemetry) == 50 && sizeof(EyeImage) == 32 && sizeof(Depth) == 332 && sizeof(Log) == 9 && sizeof(Cal) == 17 && sizeof(Reply) == 9,
              "wire sizes are part of the protocol: change kVersion and docs/protocol.md with them");

uint16_t crc16(const uint8_t* p, size_t n, uint16_t c) {
  while (n--) { c = uint16_t(c >> 8 | c << 8); c ^= *p++; c ^= uint8_t(c & 0xFF) >> 4; c = uint16_t(c ^ c << 12); c = uint16_t(c ^ (c & 0xFF) << 5); }
  return c;
}

size_t encode(const void* msg, size_t n, const void* tail, size_t tn, uint8_t* out, size_t cap) {
  const uint8_t *a = static_cast<const uint8_t*>(msg), *b = static_cast<const uint8_t*>(tail);
  const size_t total = n + tn + 2;
  if (n < sizeof(Header) || n + tn > kMaxPayload || cap < total + total / 254 + 2) return 0;
  const uint16_t crc = crc16(b, tn, crc16(a, n)); const uint8_t c[2] = {uint8_t(crc), uint8_t(crc >> 8)};
  size_t w = 1, mark = 0; uint8_t code = 1;             // COBS: `mark` is where the length of the current block goes
  for (size_t i = 0; i < total; ++i) {
    const uint8_t v = i < n ? a[i] : i < n + tn ? b[i - n] : c[i - n - tn];
    if (v) { out[w++] = v; ++code; }
    if (!v || code == 0xFF) { out[mark] = code; code = 1; mark = w; if (!v || i + 1 < total) ++w; }
  }
  if (mark < w) out[mark] = code;
  out[w++] = 0; return w;
}

bool Decoder::push(uint8_t b) {
  if (b) {
    if (left_ == 0) { if (!fresh_ && code_ != 0xFF) { if (w_ < sizeof buf_) buf_[w_++] = 0; else bad_ = true; } code_ = b; left_ = uint8_t(b - 1); fresh_ = false; }
    else { --left_; if (w_ < sizeof buf_) buf_[w_++] = b; else bad_ = true; }
    return false;
  }
  const bool some = !fresh_; bool ok = some && !bad_ && left_ == 0 && w_ >= sizeof(Header) + 2;
  if (ok) { n_ = w_ - 2; ok = crc16(buf_, n_) == uint16_t(buf_[n_] | buf_[n_ + 1] << 8); }
  if (some && !ok) { ++errors_; n_ = 0; }
  w_ = 0; left_ = code_ = 0; bad_ = false; fresh_ = true; return ok;
}

}  // namespace proto
}  // namespace nf
