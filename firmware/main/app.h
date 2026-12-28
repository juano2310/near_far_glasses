// Near Far: what the tasks of the application share.
#pragma once
#include "sdkconfig.h"
#include <cstdint>
#include "nf_focus.h"
#include "nf_fusion.h"
#include "nf_gaze.h"
#include "nf_link.h"
#include "nf_motion.h"

namespace app {

enum class PowerState : uint8_t { kActive = 0, kIdle = 1, kSleep = 2, kSafe = 3 };
enum class LensMode : uint8_t {
  kAuto = 0,        // the eyes decide
  kFar = 1,         // locked to distance (single click)
  kHold = 2,        // stays where it is
  kManual = 3,      // `lens` command
};

// ---- pipeline.cpp: eye frame -> gaze -> distance -> lens
esp_err_t pipelineStart();
void pipelineRefresh();                       // settings or calibration changed
void setLensMode(LensMode m);
LensMode lensMode();
#if CONFIG_NF_FRAME_REVB
void lensFlip();                              // near to far or back, by hand
bool lensNear();
bool lensByHand();
#endif
bool lensTo(float dioptres);                  // manual, dioptres of lens power
bool lensToMm(float right, float left);
void nod(int times);                          // the glasses have no lamp: the lenses say "understood"
bool eyesSeen(int64_t within_us);             // a tracked eye in the last ... microseconds
void setStreams(int image_every, int scale, int eye_mask, bool depth);
bool streaming();                             // somebody is watching pictures or depth
struct PipelineStats { float fps; uint32_t frames, tracked[2]; float track_us[2], fuse_us; float bias; float latency_us; };
PipelineStats pipelineStats();
bool eyeOrient(bool right, float score[8], int& best, bool& sure);   // which way round is the picture? 1 s
nf::GazeState gazeNow();
nf::FusionOut fusionNow();
nf::FocusOut focusNow();
struct EyeLevels { float mean[2]; uint32_t seq[2]; };          // picture brightness
EyeLevels eyeMeans();
bool bench(char* out, size_t n);              // cost of every step from pixels to steps, on this CPU

// ---- calibration, also in pipeline.cpp because it eats the same samples
bool calEyeStart(float far_m);                // five looks; the depth sensor finds the target
bool calEyeCapture();                         // "now", for a target the depth sensor cannot find
void calAbort();
bool calRunning();
int calPoint();                               // 0..4
void calStatus(char* out, size_t n);
bool calOptics(bool near, float dioptres);    // the picture is sharp now, and the target sits at this many dioptres

// ---- power.cpp: states, button, battery, watchdog of the light
esp_err_t powerStart();
PowerState powerState();
const char* powerName(PowerState s);
void powerWake(const char* why);              // leave IDLE, restart its clock
void powerSleep();                            // deep sleep now
void powerHold(bool on);                      // bench work: no idling. Counts, so every true needs its false
float batteryNow();
bool docked();                                // the charger sees USB power
void powerRestart();                          // clean start in 0.3 s, the way out of safe mode

// ---- selftest.cpp
bool selftest(char* out, size_t n, bool full);
void selftestAtBoot();                        // prints the table into the boot log once the devices had time to start
enum class Interlock : uint8_t { kUnproven = 0, kPass = 1, kFail = 2 };
Interlock interlock();
void interlockLevels(float* on, float* off, float* stuck);          // of the last test
Interlock irInterlockTest(float* on, float* off, float* stuck);     // runs it now, a quarter of a second

// ---- commands.cpp
void onLine(char* line, nf::link::Port from);
nf::AxisCfg axisConfig(bool left);            // from the settings

}  // namespace app
