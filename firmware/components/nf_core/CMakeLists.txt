# Pure C++17, no platform headers. The host tests compile the same files (sim/Makefile).
idf_component_register(SRCS src/nf_eye.cpp src/nf_calib.cpp src/nf_gaze.cpp src/nf_fusion.cpp src/nf_focus.cpp src/nf_motion.cpp src/nf_proto.cpp
                       INCLUDE_DIRS include)
target_compile_options(${COMPONENT_LIB} PRIVATE -O2 -Wall -Wextra)
if(CONFIG_NF_FRAME_REVB)
  target_compile_definitions(${COMPONENT_LIB} PRIVATE NF_FRAME_REVB)
endif()
