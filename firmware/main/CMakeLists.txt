idf_component_register(
  SRCS "app_main.cpp" "board.cpp" "settings.cpp" "pipeline.cpp" "power.cpp" "selftest.cpp" "commands.cpp"
  INCLUDE_DIRS "."
  PRIV_REQUIRES nf_core nf_cam nf_tof nf_motor nf_ir nf_link nf_fake
                nvs_flash app_update espcoredump esp_adc esp_driver_gpio esp_driver_i2c esp_hw_support esp_pm esp_psram
                esp_rom esp_system esp_timer soc spi_flash)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler")
