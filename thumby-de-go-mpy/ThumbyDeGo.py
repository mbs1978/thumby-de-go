# Thumby De Go — Original Thumby MicroPython Edition (72x40 Monochrome OLED)
# Runs alongside installed games from /Games/ThumbyDeGo/ThumbyDeGo.py
# (no firmware flashing required!).
#
# Modes (LEFT/RIGHT on Title, A to start):
#   SOLO  : Classic single-player Yamanote commuter run
#   VS    : Head-to-head parallel-track race over Thumby Link cable!
#   CO-OP : P1 (Driver) + P2 (Horn / Safety Call / EB Cord)!
#
# Controls (Two-Handle Mascon, interlocked):
#   UP / DOWN     : Power notch (N <-> P5) [requires brake B0]
#   RIGHT / LEFT  : Brake notch (B0 <-> B8 <-> EB) [auto-cuts power to N]
#   A             : Horn (Keiteki) / Confirm [P2 owns horn in CO-OP]
#   B             : Cut power to N (Pause in N) / Safety Call (P2 CO-OP)

import sys

if "/Games/ThumbyDeGo" not in sys.path:
    sys.path.append("/Games/ThumbyDeGo")

import gc
import time
import thumby
import ddgo_sim as sim
import ddgo_link as lnk

d = thumby.display
audio = thumby.audio

W = 72
H = 40

d.setFont("/lib/font3x5.bin", 3, 5, 1)
d.setFPS(20)

_SKY_H = (2, 4, 3, 5, 2, 5, 3, 4, 2, 4, 3, 2)

# Non-blocking piezo tone sequencer tuned for RP2040 piezo sweet spot (660-2640 Hz)
_SEQ_DEPART = ((1047, 110), (1319, 110), (1568, 110), (2093, 210))
_SEQ_GREAT = ((1319, 100), (1568, 100), (2093, 220))
_SEQ_OK = ((1047, 100), (1319, 150))
_SEQ_PEN = ((660, 150), (440, 180))
_SEQ_ATS = ((2640, 80), (1760, 80))
_SEQ_NOTCH = ((2200, 42),)
_SEQ_JOINT = ((1400, 35),)
_SEQ_OVER = ((880, 180), (659, 180), (494, 300))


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
            audio.play(f, ms + 12)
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
                        audio.play(f, ms + 12)
                    else:
                        audio.stop()
                else:
                    self.seq = None
                    audio.stop()
            self.playing_horn = False
            return

        if horn_held and mode == sim.MODE_DRIVING:
            self.horn_phase += dt_ms
            f = 1175 if ((self.horn_phase // 60) & 1) else 988
            audio.play(f, 75)
            self.playing_horn = True
        elif self.playing_horn:
            audio.stop()
            self.playing_horn = False
            self.horn_phase = 0


def _text_center(cx, y, s, c=1):
    w = len(s) * 4 - 1 if s else 0
    d.drawText(s, cx - w // 2, y, c)


def _draw_title(st, mp_mode=0):
    d.fill(0)
    d.drawLine(0, 39, 30, 21, 1)
    d.drawLine(71, 39, 42, 21, 1)
    for i in range(4):
        y = 24 + i * 4
        span = 8 + i * 10
        d.drawLine(36 - span, y, 36 + span, y, 1)

    d.drawFilledRectangle(2, 2, 68, 9, 1)
    _text_center(36, 4, "THUMBY DE GO", 0)

    # Compact 3-mode selector pill
    mlbl = "<%s>" % ("SOLO" if mp_mode == 0 else ("VS" if mp_mode == 1 else "COOP"))
    d.drawFilledRectangle(16, 14, 40, 7, 0)
    d.drawRectangle(16, 14, 40, 7, 1)
    _text_center(36, 15, mlbl, 1)

    if st.blink_ms < 650:
        d.drawFilledRectangle(12, 28, 48, 8, 0)
        d.drawRectangle(12, 28, 48, 8, 1)
        _text_center(36, 30, "A: GO!" if mp_mode == 0 else "A: LINK!", 1)


def _draw_lobby(mp_mode, is_host, connected):
    d.fill(0)
    d.drawFilledRectangle(0, 0, 72, 8, 1)
    _text_center(36, 1, "VS RACE" if mp_mode == lnk.MP_VS else "CO-OP 2P", 0)
    if mp_mode == lnk.MP_COOP:
        role = "<P1:DRV>" if is_host else "<P2:CON>"
        _text_center(36, 11, role, 1)
        if connected:
            _text_center(36, 21, "A:START" if is_host else "WAIT P1", 1)
        else:
            _text_center(36, 21, "L/R ROLE", 1)
        _text_center(36, 31, "B: CANCEL", 1)
    elif connected:
        _text_center(36, 13, "LINKED!", 1)
        role = "P1 HOST" if is_host else "P2 JOIN"
        _text_center(36, 21, role, 1)
        _text_center(36, 31, "A:START" if is_host else "WAIT P1", 1)
    else:
        _text_center(36, 12, "PLUG LINK", 1)
        _text_center(36, 20, "A:AS HOST", 1)
        _text_center(36, 31, "B: CANCEL", 1)


def _draw_track_view(st, rival=None):
    hy = 14
    by = 31
    vp_x = 36 + st.visual_curve_x10 // 28

    # Outlined skyline wrapping seamlessly as the track curves
    sky_off = (st.sky_scroll_x100 // 100) % 72
    for i in range(12):
        bx = (i * 6 - sky_off) % 72
        bh = _SKY_H[i]
        top = hy - bh
        for ox in (bx, bx - 72):
            if ox + 4 < 0 or ox >= 72:
                continue
            d.drawLine(ox, top, ox + 4, top, 1)
            d.drawLine(ox, top, ox, hy, 1)
            d.drawLine(ox + 4, top, ox + 4, hy, 1)
    d.drawLine(0, hy, 71, hy, 1)

    d.drawLine(18, 8, vp_x - 1, hy - 3, 1)
    d.drawLine(54, 8, vp_x + 1, hy - 3, 1)

    # Perspective sleepers (scroll forward toward camera)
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

    # Adjacent right parallel track + rival train (VS Mode!)
    if rival is not None:
        d.drawLine(vp_x + 7, hy, 64, by, 1)
        d.drawLine(vp_x + 11, hy, 70, by, 1)
        rel_m = (rival["pos_cm"] - st.pos_cm) // 100
        if -12 <= rel_m <= 160:
            near = 100 - max(0, min(100, (rel_m * 100) // 160))
            if rel_m < 0:
                near = 100
            ty = hy + 2 + (near * (by - hy - 2)) // 100
            tx = vp_x + 9 + ((62 - (vp_x + 9)) * near) // 100
            tw = max(3, 2 + (near * 9) // 100)
            th = max(4, 3 + (near * 10) // 100)
            d.drawFilledRectangle(tx - tw // 2, ty - th, tw, th, 1)
            if tw >= 6 and th >= 6:
                d.drawFilledRectangle(tx - tw // 2 + 1, ty - th + 1, tw - 2, 2, 0)
        d.drawText(("R+%d" % rel_m) if rel_m >= 0 else ("R%d" % rel_m), 43, 9, 1)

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

    sig_idx = st.next_signal_idx()
    if sig_idx >= 0 and rival is None:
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

    if -15 <= st.active_whistle_dist_m <= 120:
        wp = max(0, min(100, ((120 - st.active_whistle_dist_m) * 100) // 120))
        wx = 12 - wp // 16
        wy = 18 + wp // 20
        d.drawFilledRectangle(wx - 1, wy - 1, 7, 7, 0)
        d.drawRectangle(wx - 1, wy - 1, 7, 7, 1)
        d.drawText("X", wx + 1, wy, 1)
        if st.active_whistle_dist_m <= 65 and st.blink_ms < 500:
            d.drawText("HRN", 2, 10, 1)

    if (
        0 <= st.next_limit_dist_m <= 180
        and st.next_limit_kmh < st.active_limit_kmh
        and st.blink_ms < 600
        and rival is None
    ):
        d.drawFilledRectangle(54, 9, 17, 7, 1)
        d.drawText("<%d" % st.next_limit_kmh, 56, 10, 0)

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


def _draw_hud(st, conductor_view=False):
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

    d.drawFilledRectangle(0, 32, 72, 8, 0)
    d.drawLine(0, 32, 71, 32, 1)

    if conductor_view:
        _text_center(36, 34, "P2 A:HRN B:CAL", 1)
        return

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


def _draw_result(st, rival=None):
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
    if rival is not None and rival.get("finished"):
        v = "WIN!" if st.score > rival["score"] else ("LOSE" if st.score < rival["score"] else "TIE!")
        _text_center(36, 33, "%s %d" % (v, rival["score"]), 1)
    elif st.mode_timer_ms <= 0 and st.blink_ms < 650:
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


def render(st, mp_mode=0, rival=None, conductor_view=False):
    if st.mode == sim.MODE_TITLE:
        _draw_title(st, mp_mode=mp_mode)
    elif st.mode == sim.MODE_RESULT:
        _draw_result(st, rival=rival)
    elif st.mode in (sim.MODE_GAMEOVER, sim.MODE_CLEAR):
        _draw_end(st)
    else:
        d.fill(0)
        _draw_track_view(st, rival=rival)
        _draw_hud(st, conductor_view=conductor_view)
        if st.mode == sim.MODE_PAUSED:
            d.drawFilledRectangle(14, 15, 44, 11, 0)
            d.drawRectangle(14, 15, 44, 11, 1)
            _text_center(36, 18, "PAUSED", 1)


def main():
    gc.collect()
    state = sim.GameState()
    seq = PiezoSeq()
    link = lnk.ThumbyLinkTransport(thumby.link) if hasattr(thumby, "link") else None

    mp_mode = lnk.MP_SOLO
    in_lobby = False
    is_host = False
    # Locked Co-op role latched at launch (0=none, 1=P1 Driver, 2=P2 Conductor)
    ROLE_NONE = 0
    ROLE_DRIVER = 1
    ROLE_CONDUCTOR = 2
    coop_role = ROLE_NONE
    rival = None
    guest_horn_held = False
    p_horn_edge = False
    p_alert = False
    p_conf = False
    g_horn_edge = False
    g_alert_edge = False
    g_conf_edge = False
    host_go_burst = 0
    tx_div = 0

    last_ms = time.ticks_ms()
    accum_ms = 0

    while True:
        now = time.ticks_ms()
        dt = time.ticks_diff(now, last_ms)
        if dt > 200:
            dt = 200
        last_ms = now
        accum_ms += dt

        if accum_ms < sim.FIXED_DT_MS:
            continue
        accum_ms -= sim.FIXED_DT_MS

        j_up = thumby.buttonU.justPressed()
        j_down = thumby.buttonD.justPressed()
        j_left = thumby.buttonL.justPressed()
        j_right = thumby.buttonR.justPressed()
        j_a = thumby.buttonA.justPressed()
        j_b = thumby.buttonB.justPressed()
        h_a = thumby.buttonA.pressed()

        # Title mode selector
        if state.mode == sim.MODE_TITLE and not in_lobby:
            if j_left:
                mp_mode = (mp_mode - 1) % 3
                seq.update(sim.EVT_NOTCH, False, state.mode, sim.FIXED_DT_MS)
            elif j_right:
                mp_mode = (mp_mode + 1) % 3
                seq.update(sim.EVT_NOTCH, False, state.mode, sim.FIXED_DT_MS)
            elif j_a:
                if mp_mode == lnk.MP_SOLO:
                    state.horn_disabled = False
                    rival = None
                    state.start_new_run()
                elif link is not None:
                    in_lobby = True
                    is_host = False
                    link.start()
            state.blink_ms = (state.blink_ms + sim.FIXED_DT_MS) % 1000
            render(state, mp_mode=mp_mode)
            d.update()
            continue

        # Half-duplex Link Lobby
        #   CO-OP: explicit L/R role lock (<P1:DRV> vs <P2:CON>) so both never host!
        #   VS   : press A on P1 device to act as Host.
        if in_lobby:
            state.blink_ms = (state.blink_ms + sim.FIXED_DT_MS) % 1000
            if j_b:
                link.stop()
                in_lobby = False
                is_host = False
                coop_role = ROLE_NONE
                continue
            if mp_mode == lnk.MP_COOP and not link.connected():
                if j_left or j_right:
                    is_host = not is_host
                    seq.update(sim.EVT_NOTCH, False, state.mode, sim.FIXED_DT_MS)
            elif mp_mode == lnk.MP_VS and j_a and not link.connected():
                is_host = True

            if is_host and link.connected() and j_a:
                host_go_burst = 3

            tx_div += 1
            if is_host and (host_go_burst > 0 or tx_div % 2 == 0):
                go_now = host_go_burst > 0
                link.send(lnk.pack_lobby(mp_mode, 0, go_now, True, 0))
                if go_now:
                    host_go_burst -= 1
                    if host_go_burst == 0:
                        in_lobby = False
                        coop_role = ROLE_DRIVER if mp_mode == lnk.MP_COOP else ROLE_NONE
                        state.horn_disabled = (mp_mode == lnk.MP_COOP)
                        rival = {"pos_cm": 0, "score": 0, "finished": False} if mp_mode == lnk.MP_VS else None
                        state.start_new_run()
                        continue

            pkt = link.poll()
            if pkt is not None and pkt[1] == lnk.PKT_LOBBY:
                info = lnk.unpack_lobby(pkt)
                if not is_host:
                    mp_mode = info["mp_mode"]
                    link.send(lnk.pack_lobby(mp_mode, 0, False, True, 0))
                    if info["go"]:
                        in_lobby = False
                        coop_role = ROLE_CONDUCTOR if mp_mode == lnk.MP_COOP else ROLE_NONE
                        state.horn_disabled = False
                        rival = {"pos_cm": 0, "score": 0, "finished": False} if mp_mode == lnk.MP_VS else None
                        state.start_new_run()
                        continue

            _draw_lobby(mp_mode, is_host, link.connected())
            d.update()
            continue

        # LOCKED Co-op Guest (P2 Conductor: ONLY Horn A + Safety Call B)
        if mp_mode == lnk.MP_COOP and coop_role == ROLE_CONDUCTOR:
            # Latch button edges so presses between packets are never dropped
            if j_a:
                g_horn_edge = True
                g_conf_edge = True
            if j_b:
                g_alert_edge = True

            pkt = link.poll()
            ev = 0
            if pkt is not None and pkt[1] == lnk.PKT_COOP_HOST:
                h = lnk.unpack_coop_host(pkt)
                state.pos_cm = h["pos_cm"]
                state.speed_cms = h["speed_cms"]
                state.leg_elapsed_ms = h["elapsed_s"] * 1000
                state.score = h["score"]
                state.time_left_ms = h["time_left_s"] * 1000
                state.power = h["power"]
                state.brake = h["brake"]
                state.ats_active = h["ats"]
                state.mode = h["mode"]
                state.leg_idx = h["leg_idx"]
                state._update_track_context()
                guest_horn_held = h["horn_on"]
                ev = h["events_lo"]
                # Clear stale lobby DEPART! banner once synced to live driving
                if state.mode == sim.MODE_DRIVING and state.banner == "DEPART!":
                    state.banner = None
                    state.banner_ms = 0
                if link.send(lnk.pack_coop_guest(g_horn_edge, h_a, g_alert_edge, False, g_conf_edge)):
                    g_horn_edge = False
                    g_alert_edge = False
                    g_conf_edge = False

            # Keep blink, banner countdown, curve smoothing, AND smooth track
            # dead-reckoning alive between link packets (prevents sleeper aliasing!)
            if state.mode == sim.MODE_DRIVING and state.speed_cms > 0 and pkt is None:
                dp_num = state.speed_cms * sim.FIXED_DT_MS + state.pos_rem
                state.pos_cm += dp_num // 1000
                state.pos_rem = dp_num % 1000
            elif pkt is not None:
                state.pos_rem = 0
            state.blink_ms = (state.blink_ms + sim.FIXED_DT_MS) % 1000
            if state.banner_ms > 0:
                state.banner_ms -= sim.FIXED_DT_MS
                if state.banner_ms <= 0:
                    state.banner_ms = 0
                    state.banner = None
            target_c = state.active_curve * 10
            state.visual_curve_x10 += (target_c - state.visual_curve_x10) // 8
            if state.mode == sim.MODE_DRIVING:
                state.sky_scroll_x100 += (state.visual_curve_x10 * state.speed_cms) // 3600

            seq.update(ev, (h_a or guest_horn_held), state.mode, sim.FIXED_DT_MS)
            render(state, mp_mode=mp_mode, conductor_view=True)
            d.update()
            continue

        # Host (SOLO, VS RACE, or LOCKED CO-OP P1 Driver)
        coop_got_reply = False
        if mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER:
            pkt = link.poll()
            if pkt is not None and pkt[1] == lnk.PKT_COOP_GUEST:
                coop_got_reply = True
                g = lnk.unpack_coop_guest(pkt)
                if g["horn_pressed"]:
                    p_horn_edge = True
                if g["alert_pressed"]:
                    p_alert = True
                if g["confirm_pressed"]:
                    p_conf = True
                guest_horn_held = g["horn_held"]

        conf_a = j_a or (mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER and p_conf)
        if state.mode in (sim.MODE_RESULT, sim.MODE_GAMEOVER, sim.MODE_CLEAR):
            p_conf = False

        state.step(
            up=j_up,
            down=j_down,
            left=j_left,
            right=j_right,
            a=conf_a if state.mode in (sim.MODE_RESULT, sim.MODE_GAMEOVER, sim.MODE_CLEAR) else j_a,
            b=j_b,
            r=False,
            horn_held=(guest_horn_held if mp_mode == lnk.MP_COOP else h_a),
            dt_ms=sim.FIXED_DT_MS,
        )

        if mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER and state.mode == sim.MODE_DRIVING:
            if p_horn_edge:
                state.trigger_horn()
            if p_alert:
                state.trigger_safety_call()
            p_horn_edge = False
            p_alert = False
        elif mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER:
            p_horn_edge = False
            p_alert = False

        tx_div += 1
        if mp_mode == lnk.MP_VS and link is not None:
            fin = state.mode in (sim.MODE_RESULT, sim.MODE_CLEAR)
            if is_host and (tx_div % 2 == 0):
                link.send(lnk.pack_vs_state(
                    state.pos_cm, state.speed_kmh(), state.score, state.leg_idx,
                    state.mode, h_a, fin, state.brake == sim.MAX_BRAKE,
                    state.last_result["offset_cm"] if fin else 0,
                    max(0, (state.time_left_ms + 999) // 1000),
                ))
            pkt = link.poll()
            if pkt is not None and pkt[1] == lnk.PKT_VS_STATE:
                rival = lnk.unpack_vs_state(pkt)
                if not is_host:
                    link.send(lnk.pack_vs_state(
                        state.pos_cm, state.speed_kmh(), state.score, state.leg_idx,
                        state.mode, h_a, fin, state.brake == sim.MAX_BRAKE,
                        state.last_result["offset_cm"] if fin else 0,
                        max(0, (state.time_left_ms + 999) // 1000),
                    ))
        elif mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER and link is not None and (coop_got_reply or tx_div % 2 == 0):
            si = state.next_signal_idx()
            sw = (si >= 0 and 0 <= state.next_signal_dist_m() <= 220 and state.signal_aspect[si] in (sim.SIG_YELLOW, sim.SIG_RED))
            wh = (state.active_whistle_dist_m != -999 and state.active_whistle_dist_m <= 65)
            link.send(lnk.pack_coop_host(
                state.pos_cm, state.speed_cms, state.leg_elapsed_ms // 1000,
                state.score, max(0, (state.time_left_ms + 999) // 1000),
                state.power, state.brake, state.ats_active, state.mode, state.leg_idx,
                1 if sw else 0, wh, guest_horn_held, state.events & 0xFF,
            ))

        seq.update(state.events, (guest_horn_held if mp_mode == lnk.MP_COOP else h_a), state.mode, sim.FIXED_DT_MS)
        render(state, mp_mode=mp_mode, rival=rival)
        d.update()


main()
