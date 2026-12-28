// Near Far: eye illumination. Light is something a camera frame asks for, not something that is on.
//
// The PWM comes from the RMT as finite bursts, one burst per camera frame, and the hardware ends each burst with the
// pin low. A crashed CPU, a hung task or a silent camera all look the same from here: nobody asks for the next burst,
// and the LEDs are dark within 34 ms. The charge pump on the board covers the one case left, a pin stuck high.
#pragma once
#include <cstdint>
#include "esp_err.h"

namespace nf::ir {

constexpr uint32_t kPwmHz = 78125;                    // 80 MHz / 1024. 64 us camera line = 5 periods exactly
constexpr float kDutyMin = 5.f, kDutyMax = 95.f;      // per cent. The pump needs edges, so 100 % does not exist
constexpr float kDutyCeiling = 60.f;                  // hard limit in code, whatever the configuration says

enum class Fault : uint8_t { kNone = 0, kStuckHigh = 1, kKilled = 2, kDriver = 3 };

esp_err_t init(int gpio);
void setDuty(float pct);                              // clamped to [kDutyMin, kDutyCeiling]
float duty();
void enable(bool on);                                 // off at boot. Refused while a fault is latched
bool enabled();
void burst(uint32_t ns);                              // light for the next ns, called by the camera task per frame
bool lit();                                           // light was asked for and has not run out yet
bool padMoving();                                     // looks at the pad itself: is it switching? 60 us, for the watchdog
void kill(Fault f);                                   // off, and stays off until clearFault()
Fault fault();
void clearFault();
void holdHigh(bool on);                               // interlock test: pin high without edges. LEDs must go dark
bool pinHeld();
void panicOff();                                      // callable from the panic handler: registers only

}  // namespace nf::ir
