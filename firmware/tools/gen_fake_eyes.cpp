// Host tool: ray-traces the eye pictures for the emulator build (CONFIG_NF_FAKE_SENSORS) with the project's own
// simulator, so that the target decodes, unpacks and tracks what the simulated cameras would really send.
//   g++ -O2 -std=c++17 -I../sim tools/gen_fake_eyes.cpp -lz -o /tmp/gen && /tmp/gen components/nf_fake/fake_eyes.bin
// File: "NFEY", count, then per picture {uint32 offset, uint32 packed size}, then zlib streams of 320 x 240 grey bytes.
// Picture k = scene * 2 + (0 left, 1 right). Noise is left out here and added on the target, fresh in every frame.
#include "eye_render.h"
#include <cstdio>
#include <cstring>
#include <vector>
#include <zlib.h>
#include "../components/nf_fake/include/nf_fake_scenes.h"

#ifdef NF_FRAME_REVB
static const sim::Geometry kFrame = sim::revB();
#else
static const sim::Geometry kFrame{};
#endif
int main(int argc, char** argv) {
  if (argc < 2) return 1;
  using namespace sim;
  std::vector<std::vector<uint8_t>> z;
  for (const nf::fake::Scene& s : nf::fake::kScenes) for (int right = 0; right < 2; ++right) {
    Eye e; e.pupil_r = 1.7;                                    // 3.4 mm: a lit room
    if (s.closed) e.close = 1.25;
    Renderer r(kFrame, Camera{183.3, 320, 240, 0.9, 0.0}, e, 1);
    const int side = right ? -1 : 1;
    const Frame f = r.render(side, gazeTo(side, 63, at(s.metres, s.az, s.el)));
    uLongf n = compressBound(76800);
    std::vector<uint8_t> b(n);
    if (compress2(b.data(), &n, f.px.data(), 76800, 9) != Z_OK) return 1;
    b.resize(n); z.push_back(b);
  }
  FILE* o = fopen(argv[1], "wb");
  uint32_t head[2]; memcpy(head, "NFEY", 4); head[1] = uint32_t(z.size());
  fwrite(head, 4, 2, o);
  uint32_t at = 8 + 8 * uint32_t(z.size());
  for (auto& b : z) { const uint32_t h[2] = {at, uint32_t(b.size())}; fwrite(h, 4, 2, o); at += h[1]; }
  for (auto& b : z) fwrite(b.data(), 1, b.size(), o);
  fclose(o);
  printf("%zu pictures, %u bytes\n", z.size(), at);
}
