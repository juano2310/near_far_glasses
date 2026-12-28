// ESP-IDF I2C layer under ST's Ultra Lite Driver.
#include "platform.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace {
constexpr uint32_t kChunk = 2048;       // the firmware download shares the bus with the right eye camera: 46 ms at most
int ms(uint32_t bytes) { return 40 + int(bytes / 8); }       // generous: 400 kHz moves 44 bytes per ms, 100 kHz 11
uint8_t done(VL53L5CX_Platform* p, esp_err_t e) { if (e != ESP_OK) ++p->errors; return e == ESP_OK ? 0 : 1; }
}

uint8_t RdMulti(VL53L5CX_Platform* p, uint16_t reg, uint8_t* v, uint32_t n) {
  const uint8_t a[2] = {uint8_t(reg >> 8), uint8_t(reg & 0xFF)};
  return done(p, i2c_master_transmit_receive(p->dev, a, 2, v, n, ms(n)));
}

uint8_t WrMulti(VL53L5CX_Platform* p, uint16_t reg, uint8_t* v, uint32_t n) {
  for (uint32_t i = 0; i < n; i += kChunk) {
    const uint32_t k = n - i < kChunk ? n - i : kChunk;
    const uint16_t at = uint16_t(reg + i);
    uint8_t a[2] = {uint8_t(at >> 8), uint8_t(at & 0xFF)};
    i2c_master_transmit_multi_buffer_info_t b[2] = {};
    b[0].write_buffer = a; b[0].buffer_size = 2;
    b[1].write_buffer = v + i; b[1].buffer_size = k;
    if (done(p, i2c_master_multi_buffer_transmit(p->dev, b, 2, ms(k)))) return 1;
  }
  return 0;
}

uint8_t RdByte(VL53L5CX_Platform* p, uint16_t reg, uint8_t* v) { return RdMulti(p, reg, v, 1); }
uint8_t WrByte(VL53L5CX_Platform* p, uint16_t reg, uint8_t v) { return WrMulti(p, reg, &v, 1); }

void SwapBuffer(uint8_t* b, uint16_t n) {
  for (uint16_t i = 0; i + 3 < n; i = uint16_t(i + 4)) {
    uint32_t w; memcpy(&w, b + i, 4); w = __builtin_bswap32(w); memcpy(b + i, &w, 4);
  }
}

uint8_t WaitMs(VL53L5CX_Platform*, uint32_t t) { vTaskDelay(pdMS_TO_TICKS(t) + 1); return 0; }
