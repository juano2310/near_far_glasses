// Near Far CORE board: rails, buses, battery, charger, button, reset cause.
#pragma once
#include <cstdint>
#include "driver/i2c_master.h"
#include "esp_err.h"
#include "nf_rules.h"
#include "sdkconfig.h"

namespace app::board {

void early();                          // first thing in app_main: takes the pads back from the boot ROM, all loads off
bool emulated();                       // true in QEMU, which has no LCD_CAM, radio, ADC or I2C
const char* resetCause();
bool afterCrash(), afterBrownout();
int crashStreak();                     // resets by panic, watchdog or brown-out without 60 good seconds in between
void markHealthy();
nf::OnceEach& onceEach();              // what safe mode has tried in this run of crashes. Survives resets, not markHealthy()

esp_err_t buses();                     // both I2C buses
i2c_master_bus_handle_t bus0(), bus1();
int linesStuck(int bus);               // bit 0 SDA low, bit 1 SCL low, with the bus idle
void cameraPower(bool on);

float battery();                       // volts, 0 = cannot be measured
float batteryRaw();                    // at the pin
int batteryPercent(float v);
enum class Charge : uint8_t { kNone, kCharging, kDone, kUnknown };
Charge charge();
const char* chargeName(Charge c);

bool button();                         // pressed now
#if CONFIG_NF_FAKE_SENSORS
void fakePress(int ms);
void fakeCrashes(int resets, uint32_t tried, uint32_t done);     // noted in flash...
void fakeRestore();                    // ...and put in place of the RTC memory at the next start, once
#endif
void printPins();
[[noreturn]] void deepSleep();         // wakes on the button

}  // namespace app::board
