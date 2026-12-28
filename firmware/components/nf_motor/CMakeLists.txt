if(CONFIG_NF_FRAME_REVB)
  set(drv "src/nf_lc.cpp")            # Rev B: liquid crystal cells on the same two drivers
else()
  set(drv "src/nf_motor.cpp")
endif()
idf_component_register(SRCS ${drv} INCLUDE_DIRS "include"
  REQUIRES nf_core
  PRIV_REQUIRES esp_driver_gpio esp_driver_gptimer esp_driver_ledc esp_rom soc hal esp_timer
  LDFRAGMENTS "linker.lf")
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
