#pragma once
#include "esp_err.h"
namespace nf::cam {
int internalPin(bool right, int which);           // 0 PCLK, 1 LVLD, 2 FVLD, 3 MCLK
bool internalOk(bool right);
bool internalRunning();
void internalRestorePins();                        // the pulse counter leaves pulls behind
esp_err_t internalStream(bool right, bool on);
}  // namespace nf::cam
