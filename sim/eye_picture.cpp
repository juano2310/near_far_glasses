// Two eye pictures as the cameras of the thin frame would send them, and where the firmware's tracker puts the pupil. For the web page.
//   make -C sim picture      writes site/img/eyes_revb.png
#include "eye_render.h"
#include "nf_eye.h"
#include <cstdio>
int main(int argc, char** argv) {
  using namespace sim;
  const std::string out = argc > 1 ? argv[1] : ".";
  for (int right = 0; right < 2; ++right) {
    Eye e; e.pupil_r = 1.7;
    Renderer r(revB(), Camera{183.3, 320, 240, 0.9, 3.0}, e, 7 + right);
    nf::EyeTracker t; nf::EyeCfg k; k.right = right; t.configure(k); nf::EyeObs o; Frame f;
    for (int i = 0; i < 4; ++i) { f = r.render(right ? -1 : 1, gazeTo(right ? -1 : 1, 59, at(0.40, 0, -15))); t.process(f.px.data(), o); }
    FILE* p = fopen((out + (right ? "/right.pgm" : "/left.pgm")).c_str(), "wb"); fprintf(p, "P5\n320 240\n255\n"); fwrite(f.px.data(), 1, 76800, p); fclose(p);
    printf("%s %d %.2f %.2f conf %.2f glints %d\n", right ? "right" : "left", o.valid, o.px, o.py, o.conf, o.glints);
  }
}
