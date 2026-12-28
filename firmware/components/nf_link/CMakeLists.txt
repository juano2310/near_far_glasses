set(srcs "src/nf_link.cpp" "src/nf_ble.cpp")
idf_component_register(SRCS ${srcs} INCLUDE_DIRS "include" PRIV_INCLUDE_DIRS "src"
  REQUIRES nf_core
  PRIV_REQUIRES bt nvs_flash esp_driver_usb_serial_jtag esp_driver_uart esp_timer esp_ringbuf)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
