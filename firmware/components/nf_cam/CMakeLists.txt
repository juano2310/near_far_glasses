idf_component_register(
  SRCS "src/nf_cam.cpp" "src/hm01b0.cpp" "src/nf_cam_probe.cpp"
  INCLUDE_DIRS "include"
  PRIV_INCLUDE_DIRS "src"
  REQUIRES esp_driver_i2c
  PRIV_REQUIRES esp_driver_gpio esp_driver_pcnt esp_hw_support esp_rom esp_timer soc hal
  LDFRAGMENTS "linker.lf")
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
