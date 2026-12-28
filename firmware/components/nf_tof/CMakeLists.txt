idf_component_register(SRCS "src/nf_tof.cpp" "src/platform.cpp" "uld/vl53l5cx_api.cpp"
  INCLUDE_DIRS "include" PRIV_INCLUDE_DIRS "uld"
  REQUIRES nf_core esp_driver_i2c
  PRIV_REQUIRES esp_driver_gpio esp_timer)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
# ST's file is third-party code: built as shipped, but for three `break`s (uld/README.txt)
set_source_files_properties("uld/vl53l5cx_api.cpp" PROPERTIES COMPILE_OPTIONS "-Wno-unused-parameter;-Wno-maybe-uninitialized;-Wno-unused-but-set-variable")
