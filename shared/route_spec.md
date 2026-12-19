# Shared Specification — Thumby De Go & Thumby De Go Color

Canonical physics, rules, and route table shared verbatim between:
- `thumby_de_go/ddgo_core.cpp` (Original Thumby, Arduino C/C++, RP2040, 72×40 OLED)
- `thumby-de-go-color/ddgo_sim.py` (Thumby Color, MicroPython, RP2350, 128×128 TFT)

## Units (Deterministic Fixed-Point Integer Math)
- `pos_cm` (`int32`): Distance traveled in current leg in centimeters (`0` → `length_cm`).
- `speed_cms` (`int32`): Speed in centimeters/second (`0`–`3000`, `1 km/h ≈ 27.78 cm/s`).
  - `speed_kmh = (speed_cms * 36) / 1000`
  - `speed_kmh_x10 = (speed_cms * 36) / 100`
- Fixed simulation tick: `50 ms` (20 Hz).

## Controls (Two-Handle Mascon, Interlocked)
- Applying brake (`B1`–`EB`) immediately cuts power to `N`.
- Raising power requires brake to be released (`B0`).
- Original Thumby (6 buttons):
  - `UP` / `DOWN`: Power notch `N` ↔ `P5`
  - `RIGHT` / `LEFT`: Brake notch `B0` ↔ `B8` ↔ `EB`
  - `A`: Horn (*Keiteki*) / Confirm on title & results
  - `B`: Cut power to `N` (when powering), else toggle Pause
- Thumby Color (9 buttons):
  - `UP` / `DOWN`: Power notch `N` ↔ `P5`
  - `RIGHT` / `LEFT`: Brake notch `B0` ↔ `B8` ↔ `EB`
  - `A` or `L`: Horn (*Keiteki*) / Confirm on title & results
  - `B`: Cut power to `N` (when running) / Cycle RTC sky mode (on title)
  - `R`: Toggle Emergency Brake (`EB` ↔ `B4`)
  - `Menu`: Pause / Resume

## Power & Brake Curves (cm/s²)
- Power: `N=0, P1=42, P2=64, P3=84, P4=102, P5=118`
  - Linear taper from `100%` at `≤ 35 km/h` (`972 cm/s`) down to `35%` at `≥ 95 km/h` (`2639 cm/s`).
- Brake: `B0=0, B1=32, B2=54, B3=74, B4=94, B5=112, B6=130, B7=148, B8=166, EB=220`
- Drag: `3 + speed_cms / 180`
- Grade: `-grade_permille` (e.g. `+15‰` uphill = `-15 cm/s²`, `-15‰` downhill = `+15 cm/s²`).

## 3-Station Commuter Line (Yamanote-Inspired)

| Leg | From → To | Length | Target Time | Speed Limits | Signals | Whistle (`X`) | Grades (‰) | Curves (-127..127) |
|---|---|---|---|---|---|---|---|---|
| 1 | `SHINJUKU` → `HARAJUKU` | 1000 m | 62 s | 0m: 70, 560m: 60, 820m: 45 | 460m: `G`, 820m: `Y` | 300m, 710m | 0m: 0, 420m: +8, 700m: 0 | 0m: 0, 260m: +14, 520m: -12, 820m: 0 |
| 2 | `HARAJUKU` → `SHIBUYA` | 950 m | 60 s | 0m: 65, 360m: 50, 740m: 45 | 380m: `Y`, 740m: `G` | 260m, 640m | 0m: -12, 520m: -6, 760m: 0 | 0m: 0, 200m: -22, 480m: +18, 720m: 0 |
| 3 | `SHIBUYA` → `EBISU` | 1200 m | 72 s | 0m: 80, 520m: 55, 860m: 45 | 480m: `R` (clears to `Y` on slow/stop), 920m: `Y` | 320m, 760m | 0m: +10, 400m: -14, 820m: +6, 1020m: 0 | 0m: 0, 280m: +12, 520m: +26, 860m: -16, 1040m: 0 |

## Credit Clock & Scoring
- Starting Credit Time: `30 s` (`30000 ms`). Game over when `≤ 0 s`.
- Speed Limit Violation (`≥ limit + 2 km/h`): `0.8 s` ATS warning grace, then `-1 s` & `-100 pts` every `1.0 s`.
- Caution Signal (`Y`): passing at `> 48 km/h` → `-3 s` & `-200 pts`.
- Stop Signal (`R`): passing while still Red → `-8 s` & `-500 pts`. (Clears to `Y` automatically if speed `≤ 12 km/h` within `90 m` or after stopping.)
- Whistle Sign (`X`): zone is `[dist - 65 m, dist + 15 m]`. Blowing horn → `+2 s` & `+300 pts`. Missing → `-2 s`.
- Harsh `EB` in station (`dist_rem < 150 m` and `speed > 10 km/h`): `-2 s` (once per leg).
- Stop-Line Judgment (`offset = pos_cm - length_cm`):
  - `|offset| ≤ 25 cm`: `EXCELLENT!` (`+15 s`, `+2000 pts`)
  - `|offset| ≤ 55 cm`: `GREAT!` (`+10 s`, `+1200 pts`)
  - `|offset| ≤ 120 cm`: `GOOD` (`+6 s`, `+600 pts`)
  - `|offset| ≤ 400 cm`: `OK` (`+2 s`, `+200 pts`)
  - `|offset| ≤ 1000 cm`: `OFF STOP` (`-3 s`, `0 pts`)
  - `offset > +1000 cm`: `OVERRUN!` (`-6 s`, `0 pts`, auto-halts)
- Arrival Time Diff (`dt_s = (elapsed - target) / 1000`):
  - `|dt_s| ≤ 1`: `ON TIME` (`+5 s`, `+1000 pts`)
  - `|dt_s| ≤ 3`: `NEAR` (`+2 s`, `+400 pts`)
  - `|dt_s| > 3`: `-(|dt_s| - 2) / 2` s (capped `-10 s`)
- Smooth Stop Bonus (`max brake inside final 25 m ≤ B3` and `|offset| ≤ 120 cm`): `+300 pts`.
- Final Ranks (3-leg total): `S ≥ 9500`, `A ≥ 7200`, `B ≥ 4800`, `C < 4800`.
