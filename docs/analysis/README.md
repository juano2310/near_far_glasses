# Analysis

Five short pages. Each says what was calculated or simulated, lists its assumptions and names the script that made it. **Nothing on these pages has been measured on hardware.**

| Page | Question | Answer |
|---|---|---|
| [01 IR safety driver](01_ir_driver.md) | Do the eye LEDs go dark when the pin sticks? | Yes, in 1.3 ms, 2.4 ms in the slowest corner (ngspice) |
| [02 Eye safety](02_eye_safety.md) | How much infrared reaches the eye? | About 0.06 mW/cm2 in use, 1.1 at worst, limit 10 (calculated) |
| [03 Power](03_power.md) | How long does it run? | About 1 h 40 min active, 33 h idle as a target (calculated) |
| [04 Latency](04_latency.md) | How fast does it refocus? | 71 ms plus the slider. The slider could take 2 s: measure it first (calculated) |
| [05 Motor drive](05_motor.md) | Is there enough current, voltage and force? | Yes, down to 3.3 V. A geared slider keeps its spring, a gearless one must go without (calculated, motor data estimated) |

## Run it again
```
apt install ngspice
cd sim/analysis
python3 ir_driver.py && python3 ir_report.py
python3 eye_safety.py && python3 power.py && python3 latency.py && python3 motor.py
```
Pages 02 to 05 take their LED current from page 01, and page 04 reads its motion and timing constants from `firmware/components/nf_core/include`, so they follow a change there.
