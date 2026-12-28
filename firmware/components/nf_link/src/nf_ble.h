#pragma once
#include <cstddef>
#include <cstdint>
#include "esp_err.h"
#include "nf_link.h"
namespace nf::link {
esp_err_t bleInit(const char* name, void (*on_bytes)(const uint8_t*, size_t));
void bleStop();
void bleTend();
bool bleReady();                                        // connected, encrypted, bonded and subscribed
bool bleSend(const uint8_t* p, size_t n, bool stream);  // blocks a little when the radio is behind. False = link gone
}
