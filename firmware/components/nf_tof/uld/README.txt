VL53L5CX Ultra Lite Driver 1.1.1, STMicroelectronics, used under its BSD 3-clause option (the text is in every file).
Files vl53l5cx_api.cpp/.h and vl53l5cx_buffers.h come from SparkFun's Arduino library (src/), unchanged except that
the Arduino PROGMEM keyword is gone and three `break`s were added (marked "Near Far"): two waits for the sensor had
no way out when it stopped answering, and the depth task then hung until the next reset. platform.h is ours: an ESP-IDF I2C master layer in ../src/platform.cpp.
