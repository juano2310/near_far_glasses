cmake_minimum_required(VERSION 3.16)

# Pins come from the board design. A net that is missing, doubled or impossible stops the build here.
set(NF_PINMAP "${CMAKE_CURRENT_LIST_DIR}/../hardware/pinmap.json")
set(NF_PINMAP_NAME "hardware/pinmap.json")
if(NOT EXISTS "${NF_PINMAP}")
  set(NF_PINMAP "${CMAKE_CURRENT_LIST_DIR}/pinmap.provisional.json")
  set(NF_PINMAP_NAME "pinmap.provisional.json (the board has no pin map yet)")
endif()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${NF_PINMAP}" "${CMAKE_CURRENT_LIST_DIR}/tools/gen_pins.py")
find_program(NF_PY NAMES python python3 REQUIRED)     # python first: on Windows python3 is often the Store stub
execute_process(COMMAND ${NF_PY} "${CMAKE_CURRENT_LIST_DIR}/tools/gen_pins.py" "${NF_PINMAP}"
                        "${CMAKE_CURRENT_LIST_DIR}/main/board_pins.h" "${NF_PINMAP_NAME}"
                RESULT_VARIABLE NF_PINS_BAD)
if(NF_PINS_BAD)
  message(FATAL_ERROR "The pin map cannot be used, see above.")
endif()

set(PROJECT_VER "0.1.0")
set(EXTRA_COMPONENT_DIRS "")
set(COMPONENTS main)                      # and what it needs: no Wi-Fi, no lwIP
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
idf_build_set_property(MINIMAL_BUILD ON)
project(near_far)

# GCC 14 sees an overrun in std::sort() on a three-element array in the tracker. There is none: k is at most 3. IDF turns
# that warning into an error, so this one check is off for this one library.
idf_component_get_property(nf_core_lib nf_core COMPONENT_LIB)
target_compile_options(${nf_core_lib} PRIVATE -Wno-array-bounds)
