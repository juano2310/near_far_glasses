# Compiled in every build so that it cannot rot, but only the emulator build has anything inside, and only that one
# carries the pictures.
if(CONFIG_NF_FAKE_SENSORS)
  if(CONFIG_NF_FRAME_REVB)
    set(pics EMBED_FILES "revb/fake_eyes.bin")       # seen from the camera position of the thin frame
  else()
    set(pics EMBED_FILES "fake_eyes.bin")
  endif()
endif()
idf_component_register(SRCS "src/nf_fake.cpp" INCLUDE_DIRS "include"
  PRIV_REQUIRES nf_cam nf_tof nf_motor nf_ir esp_rom esp_timer ${pics})
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
