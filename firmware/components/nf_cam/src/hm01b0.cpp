// HM01B0 register set-up. The base table is OpenMV's (drivers/sensors/hm01b0.c), whose licence follows; the 4-bit
// output, the clock dividers and the 384-clock line are ours, from the Himax datasheet, tables 6.2 and 10.6.
/*
 * SPDX-License-Identifier: MIT
 *
 * Copyright (C) 2013-2024 OpenMV, LLC.
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */
#include "hm01b0.h"
#include "esp_rom_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace nf::cam {
namespace {

constexpr uint8_t kAddr = 0x24;
constexpr int kI2cMs = 120;             // waiting for the bus counts too, and the depth sensor holds it for 18 to 46 ms

struct Reg { uint16_t a; uint8_t v; };

constexpr Reg kBase[] = {
    {0x1003, 0x08},                    // BLC target
    {0x1007, 0x08},                    // BLI target
    {0x3044, 0x0A}, {0x3045, 0x00}, {0x3047, 0x0A},      // CDS settling
    {0x3050, 0xC0}, {0x3051, 0x42}, {0x3052, 0x50}, {0x3053, 0x00}, {0x3054, 0x03},
    {0x3055, 0xF7}, {0x3056, 0xF8}, {0x3057, 0x29}, {0x3058, 0x1F},
    {0x3064, 0x00}, {0x3065, 0x04},
    {0x1000, 0x43}, {0x1001, 0x43}, {0x1002, 0x43},      // black level
    {0x0350, 0x7F},                    // digital gain control
    {0x1006, 0x01}, {0x1008, 0x01}, {0x1009, 0xA0}, {0x100A, 0x60}, {0x100B, 0x90}, {0x100C, 0x40},  // defect pixels, mono
    {0x1012, 0x00},                    // no sync shift: FVLD and LVLD frame the 324 x 244 window
    {0x2000, 0x07},                    // statistics for the sensor's own AE
    {0x2003, 0x00}, {0x2004, 0x1C}, {0x2007, 0x00}, {0x2008, 0x58}, {0x200B, 0x00}, {0x200C, 0x7A},
    {0x200F, 0x00}, {0x2010, 0xB8}, {0x2013, 0x00}, {0x2014, 0x58}, {0x2017, 0x00}, {0x2018, 0x9B},
    {0x2102, 0x0A}, {0x2103, 0x03}, {0x2104, 0x05},      // AE minimum mean and converge window
    {0x2108, 0x03}, {0x2109, 0x03}, {0x210A, 0x00}, {0x210B, 0xC0},      // AE: analogue gain 1x to 8x
    {0x020E, 0x01}, {0x020F, 0x00},    // digital gain 1.0
    {0x210D, 0x20}, {0x210E, 0x00},    // AE damping. Flicker control off: the light is our own LEDs
    {0x2150, 0x00},                    // motion detector off
    {0x0340, uint8_t(kFrameLines >> 8)}, {0x0341, uint8_t(kFrameLines & 0xFF)},
    {0x0342, uint8_t(kLineClocks >> 8)}, {0x0343, uint8_t(kLineClocks & 0xFF)},
    {0x3010, 0x01},                    // QVGA window, 324 x 244
    {0x0383, 0x01}, {0x0387, 0x01}, {0x0390, 0x00},      // no sub-sampling, no binning
    {0x3011, 0x70},                    // 8-bit pixels
};

}  // namespace

esp_err_t Hm01b0::attach(i2c_master_bus_handle_t bus) {
  if (dev_) return ESP_OK;
  i2c_device_config_t c = {};
  c.dev_addr_length = I2C_ADDR_BIT_LEN_7;
  c.device_address = kAddr;
  c.scl_speed_hz = 400000;             // the datasheet's limit
  return i2c_master_bus_add_device(bus, &c, &dev_);
}

esp_err_t Hm01b0::write(uint16_t reg, uint8_t v) {
  if (!dev_) return ESP_ERR_INVALID_STATE;
  const uint8_t b[3] = {uint8_t(reg >> 8), uint8_t(reg & 0xFF), v};
  return i2c_master_transmit(dev_, b, sizeof b, kI2cMs);
}

esp_err_t Hm01b0::read(uint16_t reg, uint8_t& v) {
  if (!dev_) return ESP_ERR_INVALID_STATE;
  const uint8_t b[2] = {uint8_t(reg >> 8), uint8_t(reg & 0xFF)};
  return i2c_master_transmit_receive(dev_, b, sizeof b, &v, 1, kI2cMs);
}

esp_err_t Hm01b0::probe(uint16_t& model) {
  uint8_t h = 0, l = 0;
  model = 0;
  esp_err_t e = read(0x0000, h);
  if (e == ESP_OK) e = read(0x0001, l);
  if (e == ESP_OK) model = uint16_t(h << 8 | l);
  return e;
}

esp_err_t Hm01b0::mode(uint8_t m) { return write(0x0100, m); }

esp_err_t Hm01b0::configure(const Tune& t) {
  esp_err_t e = write(0x0103, 0x01);   // software reset
  if (e != ESP_OK) return e;
  uint8_t m = 0xFF;
  for (int i = 0; i < 10 && m != kStandby; ++i) { vTaskDelay(pdMS_TO_TICKS(2)); e = read(0x0100, m); }
  if (e != ESP_OK) return e;
  if (m != kStandby) return ESP_ERR_INVALID_RESPONSE;
  for (const Reg& r : kBase) if ((e = write(r.a, r.v)) != ESP_OK) return e;

  // 24 MHz MCLK / 4 or 20 MHz / 4: the core runs at 6 or 5 MHz, registers from MCLK / 1 (bits 3:2 = 10), as table 6.2
  // asks for in the synchronised 4-bit mode. Bit 4 = most significant nibble first. Bit 5 = 0: PCLK keeps running
  // between lines, so LCD_CAM's synchronisers always have a clock.
  const Reg tail[] = {
      {0x3060, 0x19},
      {0x3059, 0x42},                                              // 4-bit output on D0..D3
      // The datasheet's table reads as if 0 meant "internal oscillator". OpenMV and Arducam leave it at 0 and run from
      // MCLK, so 0 it is. If `cam measure` shows a PCLK that is not MCLK / 2, this is the first thing to flip.
      {0x3067, 0x00},
      {0x3064, uint8_t(t.sync == Sync::kI2c ? 0x00 : 0x04)},       // sample TRIG on MCLK, so both sensors see one edge
      {0x3068, uint8_t(0x20)},                                     // PCLK polarity: the edge is chosen on our side
      {0x0101, 0x00},                                              // pixels stay where they are: the tracker turns its expectations
      {0x2100, uint8_t(t.ae == Ae::kSensor ? 1 : 0)},
      {0x2101, t.ae_target},
      {0x2105, uint8_t(t.exp_max >> 8)}, {0x2106, uint8_t(t.exp_max & 0xFF)},
      {0x0601, 0x00},
  };
  for (const Reg& r : tail) if ((e = write(r.a, r.v)) != ESP_OK) return e;
  return exposure(t.exp_lines, t.again);
}

esp_err_t Hm01b0::exposure(uint16_t lines, uint8_t again) {
  if (lines < 2) lines = 2;
  if (lines > kFrameLines - 2) lines = kFrameLines - 2;
  esp_err_t e = write(0x0202, uint8_t(lines >> 8));
  if (e == ESP_OK) e = write(0x0203, uint8_t(lines & 0xFF));
  if (e == ESP_OK) e = write(0x0205, uint8_t((again & 7) << 4));
  // The datasheet reads as if 1 meant "hold". OpenMV writes 1 to apply a group, and that code runs on real parts.
  if (e == ESP_OK) e = write(0x0104, 0x01);
  return e;
}

}  // namespace nf::cam
