# Thumby De Go — Original Thumby MicroPython Edition (72x40 Monochrome OLED)
# Runs alongside installed games from /Games/ThumbyDeGo/ThumbyDeGo.py
# (no firmware flashing required!).
#
# Controls (Two-Handle Mascon, interlocked):
#   UP / DOWN     : Power notch (N <-> P5) [requires brake B0]
#   RIGHT / LEFT  : Brake notch (B0 <-> B8 <-> EB) [auto-cuts power to N]
#   A             : Horn (Keiteki) / Confirm
#   B             : Cut power to N (or Pause when in N)

import sys

if "/Games/ThumbyDeGo" not in sys.path:
    sys.path.append("/Games/ThumbyDeGo")

import gc
import time
import thumby
import ddgo_sim as sim

d = thumby.display
audio = thumby.audio

W = 72
H = 40

d.setFont("/lib/font3x5.bin", 3, 5, 1)
d.setFPS(20)

_SKY_H = (2, 4, 3, 5, 2, 5, 3, 4, 2, 4, 3, 2)

# Non-blocking piezo tone sequencer: (freq_hz, duration_ms)
_SEQ_DEPART = ((523, 90), (659, 90), (784, 90), (1047, 160))
_SEQ_GREAT = ((659, 80), (784, 80), (1047, 180))
_SEQ_OK = ((523, 80), (659, 120))
_SEQ_PEN = ((190, 140), (140, 160))
_SEQ_ATS = ((1320, 60), (880, 60))
_SEQ_NOTCH = ((1250, 25),)
_SEQ_JOINT = ((140, 18),)
_SEQ_OVER = ((330, 180), (262, 180), (196, 280))


class PiezoSeq:
    def __init__(self):
        self.seq = None
        self.idx = 0
        self.timer = 0
        self.horn_phase = 0
        self.playing_horn = False

    def _start(self, seq):
        self.seq = seq
        self.idx = 0
        self.timer = seq[0][1]
        f, ms = seq[0]
        if f > 0:
            audio.play(f, ms)
        else:
            audio.stop()

    def update(self, events, horn_held, mode, dt_ms):
        if events & sim.EVT_GAMEOVER:
            self._start(_SEQ_OVER)
        elif events & sim.EVT_STOP_GREAT:
            self._start(_SEQ_GREAT)
        elif events & sim.EVT_DEPART:
            self._start(_SEQ_DEPART)
        elif events & sim.EVT_PENALTY:
            self._start(_SEQ_PEN)
        elif events & sim.EVT_ATS:
            self._start(_SEQ_ATS)
        elif events & sim.EVT_WHISTLE_OK:
            self._start(_SEQ_GREAT)
        elif events & sim.EVT_STOP_OK:
            self._start(_SEQ_OK)
        elif events & sim.EVT_EB_ENGAGE:
            self._start(_SEQ_PEN)
        elif (events & sim.EVT_NOTCH) and not self.seq:
            self._start(_SEQ_NOTCH)
        elif (events & sim.EVT_JOINT) and not self.seq and not horn_held:
            self._start(_SEQ_JOINT)

        if self.seq:
            self.timer -= dt_ms
            if self.timer <= 0:
                self.idx += 1
                if self.idx < len(self.seq):
                    f, ms = self.seq[self.idx]
                    self.timer = ms
                    if f > 0:
                        audio.play(f, ms)
                    else:
                        audio.stop()
                else:
                    self.seq = None
                    audio.stop()
            self.playing_horn = False
            return

        if horn_held and mode == sim.MODE_DRIVING:
            self.horn_phase += dt_ms
            f = 440 if ((self.horn_phase // 55) & 1) else 370
            audio.play(f, 60)
            self.playing_horn = True
        elif self.playing_horn:
            audio.stop()
            self.playing_horn = False
            self.horn_phase = 0


def _text_center(cx, y, s, c=1):
    w = len(s) * 4 - 1 if s else 0
    d.drawText(s, cx - w // 2, y, c)


def _draw_title(st):
    d.fill(0)
    d.drawLine(0, 39, 30, 21, 1)
    d.drawLine(71, 39, 42, 21, 1)
    for i in range(4):
        y = 24 + i * 4
        span = 8 + i * 10
        d.drawLine(36 - span, y, 36 + span, y, 1)

    d.drawFilledRectangle(2, 2, 68, 9, 1)
    _text_center(36, 4, "THUMBY DE GO", 0)
    _text_center(36, 13, "YAMANOTE 72X40", 1)

    if st.blink_ms < 650:
        d.drawFilledRectangle(12, 28, 48, 8, 0)
        d.drawRectangle(12, 28, 48, 8, 1)
        _text_center(36, 30, "A: DEPART!", 1)


def _draw_track_view(st):
    hy = 14
    by = 31
    vp_x = 36 + st.visual_curve_x10 // 28

    # Sparse outlined skyline so rails & HUD stay sharp
    for i in range(12):
        bx = i * 6
        bh = _SKY_H[i]
        top = hy - bh
        d.drawLine(bx, top, bx + 4, top, 1)
        d.drawLine(bx, top, bx, hy, 1)
        d.drawLine(bx + 4, top, bx + 4, hy, 1)
    d.drawLine(0, hy, 71, hy, 1)

    # Overhead catenary wires
    d.drawLine(18, 8, vp_x - 1, hy - 3, 1)
    d.drawLine(54, 8, vp_x + 1, hy - 3, 1)

    # Perspective sleepers & catenary poles (scroll forward toward camera)
    phase = (st.pos_cm // 20) % 10
    for k in range(5):
        t = k * 10 + phase
        y = hy + (t * t * (by - hy)) // 2500
        if y <= hy or y > by:
            continue
        pct = ((y - hy) * 100) // (by - hy)
        cx = vp_x + ((36 - vp_x) * pct) // 100
        hw = 2 + (pct * 21) // 100
        if (k & 1) == 0:
            d.drawLine(cx - hw, y, cx + hw, y, 1)
        if k == 1 or k == 3:
            ph = 3 + (pct * 9) // 100
            px_l = cx - hw - 3 - pct // 12
            px_r = cx + hw + 3 + pct // 12
            d.drawLine(px_l, y, px_l, y - ph, 1)
            d.drawLine(px_r, y, px_r, y - ph, 1)
            if pct > 30:
                d.drawLine(px_l, y - ph, px_r, y - ph, 1)

    # Two steel rails
    for seg in range(6):
        y0 = hy + (seg * (by - hy)) // 6
        y1 = hy + ((seg + 1) * (by - hy)) // 6
        p0 = (seg * 100) // 6
        p1 = ((seg + 1) * 100) // 6
        cx0 = vp_x + ((36 - vp_x) * p0) // 100
        cx1 = vp_x + ((36 - vp_x) * p1) // 100
        hw0 = 2 + (p0 * 19) // 100
        hw1 = 2 + (p1 * 19) // 100
        d.drawLine(cx0 - hw0, y0, cx1 - hw1, y1, 1)
        d.drawLine(cx0 + hw0, y0, cx1 + hw1, y1, 1)

    # Approaching station platform & 0m stop board
    leg = st.leg()
    rem_m = st.dist_rem_m()
    if -15 <= rem_m <= 220:
        near_pct = max(0, min(100, ((220 - rem_m) * 100) // 220))
        side_dir = -1 if leg["platform_side"] == 0 else 1
        plat_top = hy + 2 + (near_pct * 8) // 100
        inner_far = vp_x + side_dir * 4
        inner_near = 36 + side_dir * 26
        outer_x = 0 if side_dir < 0 else 71
        d.drawLine(inner_far, plat_top, inner_near, by, 1)
        d.drawLine(outer_x, plat_top, inner_far, plat_top, 1)
        if -12 <= rem_m <= 60:
            sp = max(0, min(100, ((60 - rem_m) * 100) // 60))
            sy = hy + 2 + (sp * (by - hy - 3)) // 100
            mx = 36 + side_dir * (10 + sp // 5)
            d.drawFilledRectangle(mx - 2, sy - 4, 5, 5, 1)
            d.setPixel(mx, sy - 2, 0)

    # Upcoming signal mast (right)
    sig_idx = st.next_signal_idx()
    if sig_idx >= 0:
        sd = st.next_signal_dist_m()
        if 0 <= sd <= 240:
            sp = ((240 - sd) * 100) // 240
            sy = hy + (sp * 11) // 100
            sx = 57 + sp // 12
            d.drawLine(sx, sy + 6, sx, sy - 5, 1)
            d.drawFilledRectangle(sx - 2, sy - 7, 5, 6, 0)
            d.drawRectangle(sx - 2, sy - 7, 5, 6, 1)
            asp = st.signal_aspect[sig_idx]
            if asp == sim.SIG_RED:
                if st.blink_ms < 500:
                    d.setPixel(sx, sy - 6, 1)
                d.drawText("R", sx - 6, sy - 7, 1)
            elif asp == sim.SIG_YELLOW:
                d.setPixel(sx, sy - 4, 1)
                d.drawText("Y", sx - 6, sy - 7, 1)
            else:
                d.setPixel(sx, sy - 3, 1)

    # Upcoming whistle sign "X" (left)
    if -15 <= st.active_whistle_dist_m <= 120:
        wp = max(0, min(100, ((120 - st.active_whistle_dist_m) * 100) // 120))
        wx = 12 - wp // 16
        wy = 18 + wp // 20
        d.drawFilledRectangle(wx - 1, wy - 1, 7, 7, 0)
        d.drawRectangle(wx - 1, wy - 1, 7, 7, 1)
        d.drawText("X", wx + 1, wy, 1)
        if st.active_whistle_dist_m <= 65 and st.blink_ms < 500:
            d.drawText("HRN", 2, 10, 1)

    # Upcoming lower speed limit warning
    if (
        0 <= st.next_limit_dist_m <= 180
        and st.next_limit_kmh < st.active_limit_kmh
        and st.blink_ms < 600
    ):
        d.drawFilledRectangle(54, 9, 17, 7, 1)
        d.drawText("<%d" % st.next_limit_kmh, 56, 10, 0)

    # Center banner
    if st.banner and st.banner_ms > 0:
        if not st.banner_bad or st.blink_ms < 700:
            bw = len(st.banner) * 4 + 3
            bx = 36 - bw // 2
            d.drawFilledRectangle(bx, 18, bw, 8, 1 if st.banner_bad else 0)
            d.drawRectangle(bx, 18, bw, 8, 1)
            _text_center(36, 20, st.banner, 0 if st.banner_bad else 1)
    elif st.ats_active and st.blink_ms < 450:
        d.drawFilledRectangle(22, 18, 28, 8, 1)
        _text_center(36, 20, "ATS!", 0)


def _draw_hud(st):
    # Top bar (y=0..7)
    d.drawFilledRectangle(0, 0, 72, 8, 0)
    d.drawLine(0, 7, 71, 7, 1)

    spd = "%02d" % st.speed_kmh()
    if st.ats_active and st.blink_ms < 400:
        d.drawFilledRectangle(0, 0, 10, 7, 1)
        d.drawText(spd, 1, 1, 0)
    else:
        d.drawText(spd, 1, 1, 1)

    d.drawText("L%d" % st.active_limit_kmh, 12, 1, 1)

    if st.brake == sim.MAX_BRAKE:
        d.drawFilledRectangle(29, 0, 11, 7, 1)
        d.drawText("EB", 31, 1, 0)
    elif st.brake > 0:
        d.drawText("B%d" % st.brake, 31, 1, 1)
    elif st.power > 0:
        d.drawText("P%d" % st.power, 31, 1, 1)
    else:
        d.drawText("N", 33, 1, 1)

    if st.active_grade > 0:
        d.drawLine(46, 5, 48, 2, 1)
        d.drawLine(48, 2, 50, 5, 1)
    elif st.active_grade < 0:
        d.drawLine(46, 2, 48, 5, 1)
        d.drawLine(48, 5, 50, 2, 1)

    tl = max(0, (st.time_left_ms + 999) // 1000)
    d.drawText("%02dS" % tl, 59, 1, 1)

    # Bottom bar (y=32..39)
    d.drawFilledRectangle(0, 32, 72, 8, 0)
    d.drawLine(0, 32, 71, 32, 1)

    rem_cm = st.dist_rem_cm()
    if -10000 < rem_cm < 10000:
        ac = abs(rem_cm)
        sign = "-" if rem_cm < 0 else ""
        d.drawText("%s%d.%dM" % (sign, ac // 100, (ac % 100) // 10), 1, 34, 1)
    else:
        d.drawText("%dM" % (rem_cm // 100), 1, 34, 1)

    leg = st.leg()
    tgt_rem = (leg["target_ms"] - st.leg_elapsed_ms) // 1000
    d.drawText(("T%02d" % tgt_rem) if tgt_rem >= 0 else ("+%d" % (-tgt_rem)), 30, 34, 1)

    if rem_cm <= 6000:
        d.drawRectangle(46, 34, 25, 5, 1)
        fill = max(0, min(23, ((6000 - rem_cm) * 23) // 6000))
        if fill > 0:
            d.drawFilledRectangle(47, 35, fill, 3, 1)
    else:
        d.drawText(leg["to"][:6], 47, 34, 1)


def _draw_result(st):
    d.fill(0)
    r = st.last_result
    grades = ("EXCELLENT!", "GREAT!", "GOOD", "OK", "OFF STOP", "OVERRUN!")
    d.drawFilledRectangle(0, 0, 72, 8, 1)
    _text_center(36, 1, grades[r["grade"]], 0)
    _text_center(36, 10, st.leg()["to"], 1)
    ac = abs(r["offset_cm"])
    sign = "-" if r["offset_cm"] < 0 else "+"
    _text_center(36, 17, "POS %s%d.%dM" % (sign, ac // 100, (ac % 100) // 10), 1)
    _text_center(36, 24, "TIM %+dS %+dS" % (r["time_diff_s"], r["stop_bonus_s"] + r["time_bonus_s"]), 1)
    if st.mode_timer_ms <= 0 and st.blink_ms < 650:
        _text_center(36, 33, "A: NEXT", 1)
    else:
        _text_center(36, 33, "SCR %d" % st.score, 1)


def _draw_end(st):
    d.fill(0)
    cleared = st.mode == sim.MODE_CLEAR
    d.drawFilledRectangle(0, 0, 72, 8, 1)
    _text_center(36, 1, "LINE CLEAR!" if cleared else "DELAY OVER", 0)
    _text_center(36, 12, "SCORE %d" % st.score, 1)
    _text_center(36, 20, ("RANK: " + st.rank_str()) if cleared else st.leg()["to"], 1)
    if st.mode_timer_ms <= 0 and st.blink_ms < 650:
        _text_center(36, 31, "A: RETRY", 1)


def render(st):
    if st.mode == sim.MODE_TITLE:
        _draw_title(st)
    elif st.mode == sim.MODE_RESULT:
        _draw_result(st)
    elif st.mode in (sim.MODE_GAMEOVER, sim.MODE_CLEAR):
        _draw_end(st)
    else:
        d.fill(0)
        _draw_track_view(st)
        _draw_hud(st)
        if st.mode == sim.MODE_PAUSED:
            d.drawFilledRectangle(14, 15, 44, 11, 0)
            d.drawRectangle(14, 15, 44, 11, 1)
            _text_center(36, 18, "PAUSED", 1)


def main():
    gc.collect()
    state = sim.GameState()
    seq = PiezoSeq()
    last_ms = time.ticks_ms()
    accum_ms = 0

    while True:
        now = time.ticks_ms()
        dt = time.ticks_diff(now, last_ms)
        if dt > 200:
            dt = 200
        last_ms = now
        accum_ms += dt

        if accum_ms >= sim.FIXED_DT_MS:
            accum_ms -= sim.FIXED_DT_MS
            state.step(
                up=thumby.buttonU.justPressed(),
                down=thumby.buttonD.justPressed(),
                left=thumby.buttonL.justPressed(),
                right=thumby.buttonR.justPressed(),
                a=thumby.buttonA.justPressed(),
                b=thumby.buttonB.justPressed(),
                horn_held=thumby.buttonA.pressed(),
                dt_ms=sim.FIXED_DT_MS,
            )
            seq.update(state.events, thumby.buttonA.pressed(), state.mode, sim.FIXED_DT_MS)
            render(state)
            d.update()


main()
