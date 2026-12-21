# Thumby De Go & Thumby De Go Color

A dual-native **PS1 *Densha de GO!***–style commuter train simulator built for both TinyCircuits handhelds with **bit-exact shared fixed-point physics** and a 3-station Yamanote-inspired route:

- **Thumby De Go — MicroPython** (`thumby-de-go-mpy/`) — **No-flash** edition for **Original Thumby** (RP2040, `72×40` 1-bit OLED) that runs inside `/Games/ThumbyDeGo/` right alongside your existing installed games
- **Thumby De Go — Arduino C/C++** (`thumby_de_go/`) — Native **Arduino C/C++** sketch for **Original Thumby** (RP2040, `72×40` 1-bit monochrome OLED, 6 buttons, piezo speaker)
- **Thumby De Go Color** (`thumby-de-go-color/`) — Native **MicroPython** game for **Thumby Color** (RP2350, `128×128` 16-bit RGB565 TFT, 9 buttons, magnetic buzzer, **DC vibration motor**, **internal RTC clock**)
- **Arduboy De Go** (`arduboy_de_go/`) — Native **Arduino C/C++** sketch (`Arduboy2` + `ArduboyTones`) for **Arduboy FX** and **Arduboy Mini** (ATmega32u4, `128×64` 1-bit OLED, 6 buttons, piezo speaker, plus `info.json` multi-game flashcart manifest)
- **`desktop-preview/`** — C++ & Python **bit-exact parity tests**, PNG frame exporter, and an interactive **Tkinter dual-screen preview**
- **`shared/route_spec.md`** — Canonical physics constants, scoring rules, and route table

---

## Modes (Solo & 2-Player USB Link!)

On **both** `Thumby De Go` (MicroPython) and `Thumby De Go Color`, use **`LEFT` / `RIGHT`** on the title screen to switch modes:

1. **`SOLO`** — Classic single-player Yamanote commuter run.
2. **`VS RACE`** — Connect two matching handhelds via USB link cable and race head-to-head on **parallel tracks**! You'll see your rival's train rushing ahead/beside you (with a live `R:+/-m` delta badge), and finish screens show **`YOU WIN!` / `YOU LOSE` / `TIE!`**.
3. **`CO-OP`** — Two-player train crew (**strictly locked roles**!):
   - **P1 (Host — Driver):** Owns Power & Brake (`EB` included). *Horn is handed over to P2!*
   - **P2 (Client — Conductor):** Sees the live cab view + locked **Conductor Console** (cannot change Power, Brake, or EB):
     - **`A` / `LEFT`** (`A` on Original Thumby) — **Keiteki Horn** (sounds & vibrates on *both* devices; scores **`HORN OK! +2s +300`** at `[X]` signs!)
     - **`B`** — **Safety Call** (scores **`SAFE OK! +1s +150`** / **`LIM CALL! +1s +150`** near Yellow/Red signals or lower speed limits!)

> **Link pairing tip:** On **Thumby Color**, `engine_link` auto-assigns Host/Client and permanently locks roles at launch—Host presses **`A`** to start. On **Original Thumby** (`CO-OP` lobby), pick **`<P1:DRV>`** on one unit and **`<P2:CON>`** on the other with `LEFT`/`RIGHT`, then P1 presses **`A`** to launch.

## Controls (Authentic Two-Handle Mascon, Interlocked)

Applying brake (`B1`–`EB`) automatically cuts power to `N`. Raising power requires brake released (`B0`).

| Action | Original Thumby (6 buttons) | Thumby Color (9 buttons) | Desktop Preview |
|---|---|---|---|
| Power Notch (`N` ↔ `P5`) | `UP` / `DOWN` | `RB` (Up) / `LB` (Down) | `Up` / `Down` |
| Brake Notch (`B0` ↔ `B8` ↔ `EB`) | `RIGHT` / `LEFT` | `DOWN` (Apply) / `UP` (Release) | `Right` / `Left` |
| Horn (*Keiteki*) / Confirm | `A` | `A` or `LEFT` *(Title `L/R`: mode select)* | `A` / `Space` / `Enter` |
| Quick Cut to `N` / Pause / Sky | `B` (cuts to `N`, or Pause in `N`) | `B` (cuts to `N`; on title cycles RTC sky) | `B` / `N` |
| Emergency Brake (`EB`) toggle | Right to `B8` → `EB` | `RIGHT` (or Down past `B8`) | `R` |
| Pause / Resume | `B` (when in `N`) | `MENU` button | `P` / `Esc` |

---

## Gameplay (1997 PS1 *Densha de GO!* Style)

1. **Credit Time (`30s` start):** Deductions happen immediately for overspeed, running red/caution signals, missing whistle signs, harsh `EB` inside stations, or poor stops. Hit `0s` → **DELAY OVER**.
2. **Speed Limits (`LIM`):** Advance warning flashes before the limit drops. Exceeding limit by `≥ 2 km/h` sounds the **ATS alarm** (`0.8s` grace, then `-1s` & `-100 pts` per second).
3. **Signals (`G` / `Y` / `R`):** Pass Yellow at `≤ 48 km/h` (`-3s` if faster). Passing Red deducts `-8s` — slow below `12 km/h` or stop ahead of it to clear to Yellow.
4. **Whistle Signs (`X`):** Blow the horn (`A`/`L`) inside the zone (`-65m` to `+15m`) for **`HORN OK! +2s +300`**, or miss it for `-2s`.
5. **Station Stop-Line (`0m` board):**
   - `±0.25m`: **EXCELLENT!** (`+15s`, `+2000 pts`)
   - `±0.55m`: **GREAT!** (`+10s`, `+1200 pts`)
   - `±1.20m`: **GOOD** (`+6s`, `+600 pts`)
   - `±4.00m`: **OK** (`+2s`, `+200 pts`)
   - `±10.0m`: **OFF STOP** (`-3s`)
   - `> +10.0m`: **OVERRUN!** (`-6s`, auto-halts)
   - Plus **On-Time Schedule Bonus** (`±1s`: `+5s, +1000 pts`) and **Smooth Stop Bonus** (`max brake ≤ B3` in final `25m`: `+300 pts`).

### 3-Station Route
1. **SHINJUKU → HARAJUKU** (`1000 m`, target `62 s`)
2. **HARAJUKU → SHIBUYA** (`950 m`, target `60 s`, downhill curve & caution signal)
3. **SHIBUYA → EBISU** (`1200 m`, target `72 s`, fast stretch & red signal check)

---

## Flashing & Loading to Hardware

### 1. Original Thumby — MicroPython (No Flashing, Recommended)
Runs right alongside your other games inside the Thumby launcher menu without replacing firmware:

```bash
mpremote connect /dev/ttyACM0 fs mkdir :/Games/ThumbyDeGo
mpremote connect /dev/ttyACM0 fs cp thumby-de-go-mpy/ThumbyDeGo.py :/Games/ThumbyDeGo/ThumbyDeGo.py + fs cp thumby-de-go-mpy/ddgo_sim.py :/Games/ThumbyDeGo/ddgo_sim.py + fs cp thumby-de-go-mpy/ddgo_link.py :/Games/ThumbyDeGo/ddgo_link.py
```

Power-cycle your Thumby and launch **ThumbyDeGo** from the menu. *(You can also upload these two files using the Thumby web code editor.)*

### 2. Original Thumby — Arduino C/C++ (Standalone Firmware)
1. Install the RP2040 board package (`earlephilhower/arduino-pico`) and TinyCircuits libraries (`TinyCircuits-Thumby-Lib` and `TinyCircuits-GraphicsBuffer-Lib`).
2. Compile with `arduino-cli`:
   ```bash
   arduino-cli compile --fqbn rp2040:rp2040:rpipico thumby_de_go
   ```
   *(Verified: 71,684 bytes / 3% flash, 12,764 bytes / 4% RAM.)*
3. To upload, enter BOOTSEL mode (power OFF, hold D-pad Down, power ON) — **note:** this replaces MicroPython firmware so only this sketch runs.

### 3. Thumby Color (MicroPython Game Engine)
1. Connect Thumby Color over USB-C in normal powered-on mode.
2. Copy the contents of `thumby-de-go-color/` into `/Games/ThumbyDeGoColor/` using `mpremote`, Thonny IDE, or the Thumby Color web code editor:
   ```bash
   mpremote connect /dev/ttyACM1 fs mkdir :/Games/ThumbyDeGoColor
   mpremote connect /dev/ttyACM1 fs cp thumby-de-go-color/main.py :/Games/ThumbyDeGoColor/main.py + fs cp thumby-de-go-color/ddgo_sim.py :/Games/ThumbyDeGoColor/ddgo_sim.py + fs cp thumby-de-go-color/ddgo_gfx.py :/Games/ThumbyDeGoColor/ddgo_gfx.py + fs cp thumby-de-go-color/ddgo_audio.py :/Games/ThumbyDeGoColor/ddgo_audio.py + fs cp thumby-de-go-color/ddgo_link.py :/Games/ThumbyDeGoColor/ddgo_link.py + fs cp thumby-de-go-color/manifest.ini :/Games/ThumbyDeGoColor/manifest.ini + fs cp thumby-de-go-color/icon.bmp :/Games/ThumbyDeGoColor/icon.bmp
   ```
3. Launch **ThumbyDeGoColor** from the Thumby Color menu!
   - **Internal RTC:** On startup, the sky automatically switches between **Morning**, **Day**, **Sunset/Dusk**, and **Night** (with lit skyline windows, crescent moon, and headlight cone). Press **`B`** on the title screen to cycle `AUTO / MORN / DAY / DUSK / NIGHT`.
   - **Haptics:** The DC vibration motor pulses rhythmic *clack-clack* bogie rail joints every 25 m, clicks on notch changes, and rumbles on `EB` / horn / penalties.

### 4. Arduboy FX & Arduboy Mini (`Arduboy De Go`)
The same binary runs identically on **both Arduboy FX and Arduboy Mini** (ATmega32u4, `128×64` OLED):

1. Install `arduino:avr` plus libraries `Arduboy2` and `ArduboyTones`:
   ```bash
   arduino-cli core install arduino:avr
   arduino-cli lib install "Arduboy2" "ArduboyTones"
   ```
2. Compile (verified: **23,564 B / 82% flash**, **2,004 B / 78% RAM**, `556 B` free for stack):
   ```bash
   arduino-cli compile --fqbn arduino:avr:leonardo arduboy_de_go
   ```
3. Upload directly over USB (`-p /dev/ttyACM0`):
   ```bash
   arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:avr:leonardo arduboy_de_go
   ```
   *(Or export the `.hex` and add `arduboy_de_go/info.json` + `.hex` into an **Arduboy FX / Mini multi-game flashcart** image via Cart Builder / Arduboy Toolset so it sits alongside all your other games!)*

**Arduboy Controls:** `UP`/`DOWN` Power (`N ↔ P5`), `RIGHT`/`LEFT` Brake (`B0 ↔ B8 ↔ EB`), `A` Horn / Confirm, `B` Cut to `N` (or Pause when in `N`).

---

## Testing & Playtesting on Desktop

Run the headless C++ tests (`-Wall -Wextra -Werror`), MicroPython bit-exact parity check, and PNG frame exports:

```bash
mkdir -p desktop-preview/out
g++ -std=c++17 -Wall -Wextra -Werror -O2 thumby_de_go/ddgo_core.cpp desktop-preview/test_cpp.cpp -o desktop-preview/out/test_cpp
python3 desktop-preview/test_color.py desktop-preview/out
```

Launch the interactive dual-device **Tkinter playable preview** (shows both `72×40` and `128×128` side by side):

```bash
python3 desktop-preview/play_preview.py
```
