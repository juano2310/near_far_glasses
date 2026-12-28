# Requests from the firmware side to nf_core

Open
- `nf_motion.h`: `AxisCfg::micro` is a `uint8_t`, but its comment lists 256. 256 becomes 0. A `uint16_t` fixes it.
  Until then `mot.micro` accepts 8, 16 and 64 only.
- `nf_eye.cpp`, `std::sort(c, c + k)` on `Cand c[3]`: GCC 14 for Xtensa reports `array-bounds` and ESP-IDF makes it an
  error. Worked around in the project's CMakeLists.txt. A three-line insertion sort would remove the workaround.
- `Axis::tick()` is placed in IRAM by `components/nf_motor/linker.lf` under its mangled name
  `_ZN2nf4Axis4tickEv`. Please keep the signature, and do not call library code or read `const` tables from it.

Done, thank you
- Tracker speed. Was 2.8 to 4.0 M instructions per frame (16 M in the dark), is 0.6 to 1.4 M while following and 0.9 to
  1.7 M for a full search. Measured with `bench` in QEMU's instruction clock.
- `CMakeLists.txt`.
- Global constructors with floats: the firmware switches the FPU on before them (main/board.cpp).
