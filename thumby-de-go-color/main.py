# Thumby De Go Color — Thumby Color (RP2350, 128x128 RGB565)
# Copy this folder to your Thumby Color filesystem (e.g. /Games/ThumbyDeGoColor/).
#
# Controls (Two-Handle Mascon, interlocked):
#   UP / DOWN   : Power notch (N <-> P5) [requires brake B0]
#   RIGHT / LEFT: Brake notch (B0 <-> B8 <-> EB) [auto-cuts power to N]
#   A or L      : Horn (Keiteki) / Confirm
#   B           : Cut power to N (in game) / Cycle RTC Sky Mode (title)
#   R           : Toggle Emergency Brake (EB)
#   MENU        : Pause / Resume

import engine_main
import engine
import engine_draw
import engine_io
import time

try:
    import engine_audio
except ImportError:
    engine_audio = None

try:
    import engine_resources
except ImportError:
    engine_resources = None

try:
    import framebuf
except ImportError:
    framebuf = None

try:
    from machine import RTC
    _rtc = RTC()
except Exception:
    _rtc = None

import ddgo_sim as sim
import ddgo_gfx as gfx
from ddgo_audio import Feedback


def _read_rtc():
    if _rtc is not None:
        try:
            dt = _rtc.datetime()  # (year, month, day, wday, hour, min, sec, sub)
            return int(dt[4]), "%02d:%02d" % (int(dt[4]), int(dt[5]))
        except Exception:
            pass
    try:
        t = time.localtime()
        return int(t[3]), "%02d:%02d" % (int(t[3]), int(t[4]))
    except Exception:
        return 17, ""


def _btn_just(btn):
    if btn is None:
        return False
    val = getattr(btn, "is_just_pressed", False)
    return val() if callable(val) else bool(val)


def _btn_held(btn):
    if btn is None:
        return False
    val = getattr(btn, "is_pressed", False)
    return val() if callable(val) else bool(val)


class _FrameBufAdapter:
    """Thin adapter around Thumby Color's engine_draw.back_fb() (framebuf RGB565)."""

    def __init__(self, fb):
        self.fb = fb

    def pixel(self, x, y, c):
        if 0 <= x < gfx.W and 0 <= y < gfx.H:
            self.fb.pixel(x, y, c)

    def hline(self, x, y, w, c):
        if w > 0 and 0 <= y < gfx.H:
            self.fb.hline(x, y, w, c)

    def fill_rect(self, x, y, w, h, c):
        if w > 0 and h > 0:
            self.fb.fill_rect(x, y, w, h, c)

    def rect(self, x, y, w, h, c):
        if w > 0 and h > 0:
            self.fb.rect(x, y, w, h, c)

    def line(self, x0, y0, x1, y1, c):
        self.fb.line(x0, y0, x1, y1, c)


def main():
    engine.fps_limit(20)
    if hasattr(engine_draw, "set_background_color") and hasattr(engine_draw, "black"):
        engine_draw.set_background_color(engine_draw.black)

    state = sim.GameState()
    feedback = Feedback(engine_io, engine_audio, engine_resources)

    # Render into our own 128x128 RGB565 buffer, then copy into whichever
    # back buffer the engine currently exposes (avoids stale-buffer ghosting).
    work_buf = bytearray(gfx.W * gfx.H * 2)
    fb_raw = framebuf.FrameBuffer(work_buf, gfx.W, gfx.H, framebuf.RGB565)
    adapter = _FrameBufAdapter(fb_raw)

    btn_up = getattr(engine_io, "UP", None)
    btn_down = getattr(engine_io, "DOWN", None)
    btn_left = getattr(engine_io, "LEFT", None)
    btn_right = getattr(engine_io, "RIGHT", None)
    btn_a = getattr(engine_io, "A", None)
    btn_b = getattr(engine_io, "B", None)
    btn_l = getattr(engine_io, "LB", None)
    btn_r = getattr(engine_io, "RB", None)
    btn_menu = getattr(engine_io, "MENU", None)

    rtc_hour, rtc_hm = _read_rtc()
    rtc_refresh_ms = 0

    while True:
        if not engine.tick():
            continue

        rtc_refresh_ms += sim.FIXED_DT_MS
        if rtc_refresh_ms >= 5000:
            rtc_refresh_ms = 0
            rtc_hour, rtc_hm = _read_rtc()

        horn_just = _btn_just(btn_a) or _btn_just(btn_l)
        horn_held = _btn_held(btn_a) or _btn_held(btn_l)

        state.step(
            up=_btn_just(btn_up),
            down=_btn_just(btn_down),
            left=_btn_just(btn_left),
            right=_btn_just(btn_right),
            a=horn_just,
            b=_btn_just(btn_b),
            r=_btn_just(btn_r),
            menu=_btn_just(btn_menu),
            horn_held=horn_held,
            dt_ms=sim.FIXED_DT_MS,
        )

        feedback.update(state.events, horn_held, state.mode, state.brake, sim.FIXED_DT_MS)

        gfx.render(adapter, state, rtc_hour=rtc_hour, rtc_hm=rtc_hm)
        # Copy full frame atomically into the active back buffer and let
        # engine.tick() handle the single swap (do not call engine_draw.update()
        # separately or it double-swaps and strobes at 20 Hz!).
        dst = engine_draw.back_fb_data()
        dst[:] = work_buf


main()
