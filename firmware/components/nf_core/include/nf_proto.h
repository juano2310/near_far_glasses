// Near Far: the wire format shared by USB and BLE. Device to host: COBS frames with a CRC. Host to device: text lines.
// The full description, with the command grammar, is docs/protocol.md.
#pragma once
#include <cstddef>
#include <cstdint>

namespace nf {
namespace proto {

constexpr uint8_t kVersion = 1;

enum MsgType : uint8_t {
  kMsgTelemetry = 0x01, kMsgEyeImage = 0x02, kMsgDepth = 0x03, kMsgLog = 0x04, kMsgCal = 0x05, kMsgReply = 0x06,
};

#pragma pack(push, 1)
struct Header { uint8_t version, type; uint16_t seq; uint32_t t_ms; };   // starts every frame

struct Telemetry {              // 0x01, every eye frame or decimated
  Header  h;
  int16_t az_cdeg, el_cdeg;     // gaze, 0.01 deg
  int16_t col_c, row_c;         // depth-grid position, 0.01 cell
  int16_t p_verg_mD, p_tof_mD, add_mD, lens_mD;   // 0.001 dioptre. p_tof = -1: none
  uint16_t sigma_mD;
  int16_t bias_mD;              // learned vergence bias
  int16_t pos_um[2];            // carriage position, right then left
  int16_t slip_um[3];           // frame slip x, y, z
  uint8_t event;                // nf::GazeEvent
  uint8_t eyes;                 // bit 0 left, bit 1 right
  uint8_t source;               // nf::FuseSource
  uint8_t focus;                // nf::FocusState
  uint8_t conf_l, conf_r;       // tracker confidence, 0..255
  uint8_t axis;                 // low nibble right, high nibble left: nf::AxisState; bit 3 of a nibble = stall suspect
  uint8_t flags;                // Flags below
  uint16_t vbat_mV;
  uint8_t cell;                 // depth cell in use, 255 = none
  uint8_t fps;                  // eye frames per second, both eyes
};
enum Flags : uint8_t { kFlagIr = 1, kFlagCharging = 2, kFlagCalGaze = 4, kFlagCalOptics = 8, kFlagListMode = 16, kFlagLowBatt = 32 };

struct EyeImage {               // 0x02, followed by w*h grey bytes; long images are cut into parts
  Header  h;
  uint8_t eye;                  // 0 left, 1 right
  uint8_t scale;                // image pixels per sent pixel (2 or 4)
  uint8_t w, h_px;              // size as sent
  uint8_t valid, glints;
  int16_t px, py, gx, gy;       // pupil centre and glint mid-point, 0.1 px of the full image
  uint16_t major, minor;        // semi-axes, 0.1 px
  int16_t angle_mrad;
  uint16_t offset;              // first byte of this part
  uint16_t total;               // w*h
};

struct Depth {                  // 0x03
  Header  h;
  int16_t col_c, row_c;         // gaze position, 0.01 cell
  uint16_t mm[64][2];
  uint8_t ok[64];               // low nibble target 0, high nibble target 1, as TofFrame::ok
};

struct Log { Header h; uint8_t level; };            // 0x04, followed by UTF-8 text. level: 0 error .. 3 debug

struct Cal {                    // 0x05
  Header  h;
  uint8_t kind;                 // 0 eye, 1 optics
  uint8_t point, points;        // current point (1-based) and how many
  uint8_t progress;             // 0..100
  uint8_t state;                // 0 idle, 1 collecting, 2 point done, 3 solved, 4 failed
  uint16_t rms_cdeg, rms_mD;    // fit residuals once solved
};

struct Reply { Header h; uint8_t ok; };             // 0x06, followed by text; answers one command line
#pragma pack(pop)

constexpr size_t kMaxPayload = 1024;                               // header + body + trailing data
constexpr size_t kMaxFrame = kMaxPayload + 2 + (kMaxPayload + 2) / 254 + 2;   // after CRC, COBS and the 0x00

uint16_t crc16(const uint8_t* p, size_t n, uint16_t crc = 0xFFFF);   // CCITT-FALSE, poly 0x1021

// Writes one wire frame: COBS(msg + tail + CRC16 little-endian) + 0x00. Returns its length, 0 if it does not fit.
size_t encode(const void* msg, size_t n, const void* tail, size_t tail_n, uint8_t* out, size_t cap);
template <class T> size_t encode(const T& m, uint8_t* out, size_t cap) { return encode(&m, sizeof m, nullptr, 0, out, cap); }

// Feed bytes as they arrive; true = data()/size() hold one checked message (CRC removed).
class Decoder {
 public:
  bool push(uint8_t b);
  const uint8_t* data() const { return buf_; }
  size_t size() const { return n_; }
  uint32_t errors() const { return errors_; }
 private:
  uint8_t buf_[kMaxPayload + 2];
  size_t n_ = 0, w_ = 0;
  uint32_t errors_ = 0;
  uint8_t code_ = 0, left_ = 0;
  bool bad_ = false, fresh_ = true;
};

}  // namespace proto
}  // namespace nf
