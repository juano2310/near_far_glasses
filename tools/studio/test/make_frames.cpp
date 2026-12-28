// Writes one of every message with the firmware's own encoder (nf_proto.cpp), so that the page's decoder is tested against it.
//   g++ -std=c++17 -I<nf_core>/include make_frames.cpp <nf_core>/src/nf_proto.cpp -o make_frames && ./make_frames frames.bin
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "nf_proto.h"
using namespace nf::proto;
static FILE* f;
static uint16_t seq = 65530;                       // so that it wraps
template <class T> void put(T m, MsgType t, const void* tail = nullptr, size_t n = 0) {
  m.h.version = kVersion; m.h.type = t; m.h.seq = seq++; m.h.t_ms = 0x01020304u + seq;
  uint8_t out[kMaxFrame + 8]; const size_t k = encode(&m, sizeof m, tail, n, out, sizeof out);
  if (!k) { fprintf(stderr, "encode failed, type %d\n", t); exit(1); }
  fwrite(out, 1, k, f);
}
int main(int c, char** v) {
  f = fopen(c > 1 ? v[1] : "frames.bin", "wb");
  const char* boot = "ESP-ROM:esp32s3-20210327\r\nBuild:Mar 27 2021\r\n"; fwrite(boot, 1, strlen(boot), f);   // boot text before the first frame
  Telemetry t = {}; t.az_cdeg = -1234; t.el_cdeg = 567; t.col_c = 351; t.row_c = -20; t.p_verg_mD = 2512; t.p_tof_mD = -1; t.add_mD = 2430; t.lens_mD = 2400; t.sigma_mD = 65535; t.bias_mD = -321;
  t.pos_um[0] = 2880; t.pos_um[1] = -300; t.slip_um[0] = 1; t.slip_um[1] = -2; t.slip_um[2] = 32767; t.event = 1; t.eyes = 3; t.source = 1; t.focus = 2; t.conf_l = 255; t.conf_r = 0;
  t.axis = 0x2A; t.flags = kFlagIr | kFlagListMode | kFlagLowBatt; t.vbat_mV = 3871; t.cell = 255; t.fps = 60; put(t, kMsgTelemetry);
  t.p_tof_mD = 0; t.cell = 0; put(t, kMsgTelemetry);
  EyeImage e = {}; e.eye = 1; e.scale = 4; e.w = 80; e.h_px = 60; e.valid = 1; e.glints = 2; e.px = 1605; e.py = 1201; e.gx = 1890; e.gy = 1140; e.major = 187; e.minor = 93; e.angle_mrad = -785; e.total = 4800;
  std::vector<uint8_t> px(4800); for (size_t i = 0; i < px.size(); ++i) px[i] = uint8_t(i % 7 == 0 ? 0 : i * 31);   // many zeros: the case COBS is for
  const size_t room = kMaxPayload - sizeof e; for (size_t at = 0; at < px.size(); at += room) { e.offset = uint16_t(at); put(e, kMsgEyeImage, &px[at], px.size() - at < room ? px.size() - at : room); }
  std::vector<uint8_t> full(room, 0xFF); e.offset = 0; e.total = uint16_t(room); put(e, kMsgEyeImage, full.data(), room);                  // longest frame, no zeros in the tail: 254-byte blocks
  static Depth d = {}; d.col_c = 350; d.row_c = 512; for (int i = 0; i < 64; ++i) { d.mm[i][0] = uint16_t(300 + 50 * i); d.mm[i][1] = uint16_t(65535 - i); d.ok[i] = uint8_t(i % 3 | (i % 2) << 4); } put(d, kMsgDepth);
  Log l = {}; l.level = 1; put(l, kMsgLog, "caf\xC3\xA9, 25 \xC2\xB0""C", 13);
  Cal k = {}; k.kind = 0; k.point = 5; k.points = 5; k.progress = 100; k.state = 3; k.rms_cdeg = 118; k.rms_mD = 124; put(k, kMsgCal);
  Reply r = {}; r.ok = 1; put(r, kMsgReply, "pd = 63\nadd.max = 2.5", 21);
  fclose(f); printf("%u frames\n", unsigned(uint16_t(seq - 65530))); return 0;
}
