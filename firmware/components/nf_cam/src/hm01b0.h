#pragma once
#include <cstdint>
#include "driver/i2c_master.h"
#include "esp_err.h"
#include "nf_cam.h"

namespace nf::cam {

class Hm01b0 {
 public:
  esp_err_t attach(i2c_master_bus_handle_t bus);
  esp_err_t probe(uint16_t& model);
  esp_err_t configure(const Tune& t);
  esp_err_t mode(uint8_t m);                                 // kStandby, kStream, kTrigStream
  esp_err_t exposure(uint16_t lines, uint8_t again);
  esp_err_t write(uint16_t reg, uint8_t v);
  esp_err_t read(uint16_t reg, uint8_t& v);
  static constexpr uint8_t kStandby = 0, kStream = 1, kTrigStream = 5;

 private:
  i2c_master_dev_handle_t dev_ = nullptr;
};

}  // namespace nf::cam
