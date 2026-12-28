idf_component_register(SRCS "src/nf_ir.cpp" INCLUDE_DIRS "include"
  PRIV_REQUIRES esp_driver_rmt esp_driver_gpio esp_rom soc hal esp_timer)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
