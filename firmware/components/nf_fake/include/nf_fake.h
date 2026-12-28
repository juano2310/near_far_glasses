// Near Far, emulator build only: pretend cameras, depth sensor and carriages. The data enters below the drivers'
// processing (nibble stream, raw depth results, step pulses), so everything above that line is the real code.
#pragma once
#include <cstddef>
#include "nf_fake_scenes.h"
namespace nf::fake {
bool init();                                              // unpacks the pictures and hooks the drivers
bool play(const char* scene);                             // stay on one scene
void script(bool on);                                     // walk through everyday scenes, with blinks
bool command(const char* a, const char* b, char* out, size_t n);
const char* scene();
}
