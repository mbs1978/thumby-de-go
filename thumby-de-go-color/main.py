# Thumby De Go Color — Thumby Color (RP2350, 128x128 RGB565)
# Copy this folder to your Thumby Color filesystem (e.g. /Games/ThumbyDeGoColor/).
#
# Modes (select with LEFT/RIGHT on Title, press A):
#   SOLO    : Classic single-player Yamanote commuter run
#   VS RACE : Head-to-head parallel-track race over USB-C link cable!
#   CO-OP   : Host (P1 Driver) + Client (P2 Horn / Safety Call / EB Cord)!
#
# Controls (Thumby Color layout — Two-Handle Mascon, interlocked):
#   UP / DOWN   : Brake notch (UP releases B8->B0, DOWN applies B0->B8->EB)
#   LB / RB     : Power notch (LB down P5->N, RB up N->P5) [requires brake B0]
#   LEFT        : Horn (Keiteki) [same as A] / Mode prev on Title
#   RIGHT       : Emergency Brake (EB) toggle / Mode next on Title
#   A           : Horn (Keiteki) / Confirm   [P2 owns horn in CO-OP]
#   B           : Cut power to N / Sky (Title) / Safety Call (P2 CO-OP)
#   MENU        : Pause / Cancel Link / Return to Title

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
    import engine_link
except ImportError:
    engine_link = None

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
import ddgo_link as lnk
from ddgo_audio import Feedback


def _read_rtc():
    if _rtc is not None:
        try:
            dt = _rtc.datetime()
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
    link = lnk.EngineLinkTransport(engine_link) if engine_link is not None else None

    # Dedicated work buffer copied to active back_fb_data() every engine.tick()
    # (never call engine_draw.update() or it double-swaps and strobes!).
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

    mp_mode = lnk.MP_SOLO
    in_lobby = False
    is_host = True
    # Locked Co-op role latched at game launch (0=none, 1=P1 Driver, 2=P2 Conductor)
    ROLE_NONE = 0
    ROLE_DRIVER = 1
    ROLE_CONDUCTOR = 2
    coop_role = ROLE_NONE
    rival = None
    coop_guest_sig_warn = False
    coop_guest_whistle = False
    coop_guest_horn = False
    pending_guest_horn_edge = False
    pending_guest_alert = False
    pending_guest_confirm = False
    guest_horn_held = False
    link_lost_shown = False

    def _leave_link():
        nonlocal in_lobby, rival, link_lost_shown, coop_role, guest_horn_held
        if link is not None:
            link.stop()
        in_lobby = False
        rival = None
        link_lost_shown = False
        coop_role = ROLE_NONE
        guest_horn_held = False
        state.horn_disabled = False
        state.mode = sim.MODE_TITLE

    while True:
        if not engine.tick():
            continue

        rtc_refresh_ms += sim.FIXED_DT_MS
        if rtc_refresh_ms >= 5000:
            rtc_refresh_ms = 0
            rtc_hour, rtc_hm = _read_rtc()

        j_up = _btn_just(btn_up)
        j_down = _btn_just(btn_down)
        j_left = _btn_just(btn_left)
        j_right = _btn_just(btn_right)
        j_a = _btn_just(btn_a)
        j_b = _btn_just(btn_b)
        j_l = _btn_just(btn_l)
        j_r = _btn_just(btn_r)
        j_menu = _btn_just(btn_menu)
        # During driving/lobby/co-op, LEFT mirrors Horn and RIGHT toggles EB
        j_horn = j_a or j_left
        h_horn = _btn_held(btn_a) or _btn_held(btn_left)

        # ------------------------------------------------------------------
        # TITLE MENU: pick SOLO / VS RACE / CO-OP
        # ------------------------------------------------------------------
        if state.mode == sim.MODE_TITLE and not in_lobby:
            if j_left:
                mp_mode = (mp_mode - 1) % 3
                feedback.update(sim.EVT_NOTCH, False, state.mode, 0, sim.FIXED_DT_MS)
            elif j_right:
                mp_mode = (mp_mode + 1) % 3
                feedback.update(sim.EVT_NOTCH, False, state.mode, 0, sim.FIXED_DT_MS)
            elif j_b:
                state.sky_pref = (state.sky_pref + 1) % 5
                feedback.update(sim.EVT_NOTCH, False, state.mode, 0, sim.FIXED_DT_MS)
            elif j_a:
                if mp_mode == lnk.MP_SOLO:
                    state.horn_disabled = False
                    rival = None
                    state.start_new_run()
                elif link is not None:
                    in_lobby = True
                    link_lost_shown = False
                    link.start()
                    feedback.update(sim.EVT_NOTCH, False, state.mode, 0, sim.FIXED_DT_MS)
            state.blink_ms = (state.blink_ms + sim.FIXED_DT_MS) % 1000
            gfx.render(adapter, state, rtc_hour=rtc_hour, rtc_hm=rtc_hm, mp_mode=mp_mode)
            engine_draw.back_fb_data()[:] = work_buf
            continue

        # ------------------------------------------------------------------
        # LOBBY: USB-C Link handshake (auto Host/Client)
        # ------------------------------------------------------------------
        if in_lobby:
            state.blink_ms = (state.blink_ms + sim.FIXED_DT_MS) % 1000
            if j_b or j_menu:
                _leave_link()
                continue

            connected = link.connected()
            if connected:
                is_host = link.is_host()
                pkt = link.poll()
                if pkt is not None and pkt[1] == lnk.PKT_LOBBY:
                    info = lnk.unpack_lobby(pkt)
                    if not is_host:
                        mp_mode = info["mp_mode"]
                        state.sky_pref = info["sky_pref"]
                        if info["go"]:
                            in_lobby = False
                            coop_role = ROLE_CONDUCTOR if mp_mode == lnk.MP_COOP else ROLE_NONE
                            state.horn_disabled = False
                            rival = {"pos_cm": 0, "speed_kmh": 0, "score": 0, "finished": False, "horn_on": False, "eb_on": False} if mp_mode == lnk.MP_VS else None
                            state.start_new_run()
                            continue

                go_now = is_host and j_a
                link.send(lnk.pack_lobby(mp_mode, 0, go_now, True, state.sky_pref))
                if go_now:
                    in_lobby = False
                    coop_role = ROLE_DRIVER if mp_mode == lnk.MP_COOP else ROLE_NONE
                    state.horn_disabled = (mp_mode == lnk.MP_COOP)
                    rival = {"pos_cm": 0, "speed_kmh": 0, "score": 0, "finished": False, "horn_on": False, "eb_on": False} if mp_mode == lnk.MP_VS else None
                    state.start_new_run()
                    continue

            pal = gfx.PALETTES[gfx.resolve_palette_id(state.sky_pref, rtc_hour)]
            gfx.draw_lobby(adapter, pal, lnk.MP_LABELS[mp_mode], is_host, connected, rtc_hm=rtc_hm)
            engine_draw.back_fb_data()[:] = work_buf
            continue

        # ------------------------------------------------------------------
        # ACTIVE GAMEPLAY: SOLO / VS RACE / CO-OP HOST / CO-OP GUEST
        # ------------------------------------------------------------------
        if mp_mode == lnk.MP_COOP and coop_role == ROLE_CONDUCTOR:
            # LOCKED P2 Conductor: ONLY Horn (A/LEFT) + Safety Call (B).
            # Zero access to power, brake, or EB controls!
            if j_menu:
                _leave_link()
                continue

            link.send(lnk.pack_coop_guest(j_horn, h_horn, j_b, False, j_a))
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
                coop_guest_sig_warn = h["sig_warn"]
                coop_guest_whistle = h["whistle_near"]
                coop_guest_horn = h["horn_on"]
                ev = h["events_lo"]
            elif not link.connected() and not link_lost_shown:
                state._set_banner("LINK LOST", 1800, True)
                link_lost_shown = True

            # Smooth dead-reckoning between link packets so track scrolls at full 20 Hz
            if state.mode == sim.MODE_DRIVING and state.speed_cms > 0 and pkt is None:
                dp_num = state.speed_cms * sim.FIXED_DT_MS + state.pos_rem
                state.pos_cm += dp_num // 1000
                state.pos_rem = dp_num % 1000
            elif pkt is not None:
                state.pos_rem = 0
            target_c = state.active_curve * 10
            state.visual_curve_x10 += (target_c - state.visual_curve_x10) // 8
            if state.mode == sim.MODE_DRIVING:
                state.sky_scroll_x100 += (state.visual_curve_x10 * state.speed_cms) // 3600
            state.blink_ms = (state.blink_ms + sim.FIXED_DT_MS) % 1000
            if state.banner_ms > 0:
                state.banner_ms = max(0, state.banner_ms - sim.FIXED_DT_MS)
            feedback.update(ev, (h_horn or coop_guest_horn), state.mode, state.brake, sim.FIXED_DT_MS)
            gfx.render(
                adapter, state, rtc_hour=rtc_hour, rtc_hm=rtc_hm,
                mp_mode=mp_mode, conductor_view=True,
                horn_held=(h_horn or coop_guest_horn),
                sig_warn=coop_guest_sig_warn,
                whistle_near=coop_guest_whistle,
            )
            engine_draw.back_fb_data()[:] = work_buf
            continue

        # Host (SOLO, VS RACE, or LOCKED CO-OP P1 Driver)
        if mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER:
            pkt = link.poll()
            if pkt is not None and pkt[1] == lnk.PKT_COOP_GUEST:
                g = lnk.unpack_coop_guest(pkt)
                if g["horn_pressed"]:
                    pending_guest_horn_edge = True
                if g["alert_pressed"]:
                    pending_guest_alert = True
                if g["confirm_pressed"]:
                    pending_guest_confirm = True
                guest_horn_held = g["horn_held"]
            elif not link.connected() and not link_lost_shown:
                state._set_banner("LINK LOST", 1800, True)
                link_lost_shown = True

        # Apply P2 confirm on Result / End screens in Co-op
        confirm_a = j_a or (mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER and pending_guest_confirm)
        if state.mode in (sim.MODE_RESULT, sim.MODE_GAMEOVER, sim.MODE_CLEAR):
            pending_guest_confirm = False

        if j_menu and mp_mode != lnk.MP_SOLO and state.mode in (sim.MODE_PAUSED, sim.MODE_GAMEOVER, sim.MODE_CLEAR):
            _leave_link()
            continue

        state.step(
            up=j_r,          # RB: Power Up (N -> P5)
            down=j_l,        # LB: Power Down (P5 -> N)
            left=j_up,       # UP: Release Brake (EB -> B8 -> B0)
            right=j_down,    # DOWN: Apply Brake (B0 -> B8 -> EB)
            a=confirm_a if state.mode in (sim.MODE_RESULT, sim.MODE_GAMEOVER, sim.MODE_CLEAR) else j_horn,
            b=j_b,
            r=j_right,       # RIGHT: EB toggle (P1 Driver only)
            menu=j_menu,
            horn_held=(guest_horn_held if mp_mode == lnk.MP_COOP else h_horn),
            dt_ms=sim.FIXED_DT_MS,
        )

        # Apply P2 Conductor's Horn & Safety Call on locked P1 Driver!
        if mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER and state.mode == sim.MODE_DRIVING:
            if pending_guest_horn_edge:
                state.trigger_horn()
            if pending_guest_alert:
                state.trigger_safety_call()
            pending_guest_horn_edge = False
            pending_guest_alert = False
        elif mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER:
            pending_guest_horn_edge = False
            pending_guest_alert = False

        # Send link updates
        if mp_mode == lnk.MP_VS and link is not None:
            finished_leg = state.mode in (sim.MODE_RESULT, sim.MODE_CLEAR)
            link.send(lnk.pack_vs_state(
                state.pos_cm, state.speed_kmh(), state.score, state.leg_idx,
                state.mode, h_horn, finished_leg, state.brake == sim.MAX_BRAKE,
                state.last_result["offset_cm"] if finished_leg else 0,
                max(0, (state.time_left_ms + 999) // 1000),
            ))
            pkt = link.poll()
            if pkt is not None and pkt[1] == lnk.PKT_VS_STATE:
                rival = lnk.unpack_vs_state(pkt)
            elif not link.connected() and not link_lost_shown:
                state._set_banner("LINK LOST", 1800, True)
                link_lost_shown = True
        elif mp_mode == lnk.MP_COOP and coop_role == ROLE_DRIVER and link is not None:
            si = state.next_signal_idx()
            sig_warn = (si >= 0 and 0 <= state.next_signal_dist_m() <= 220 and state.signal_aspect[si] in (sim.SIG_YELLOW, sim.SIG_RED))
            sig_warn = sig_warn or (0 <= state.next_limit_dist_m <= 180 and state.next_limit_kmh < state.active_limit_kmh)
            wh_near = (state.active_whistle_dist_m != -999 and state.active_whistle_dist_m <= 65)
            link.send(lnk.pack_coop_host(
                state.pos_cm, state.speed_cms, state.leg_elapsed_ms // 1000,
                state.score, max(0, (state.time_left_ms + 999) // 1000),
                state.power, state.brake, state.ats_active, state.mode, state.leg_idx,
                1 if sig_warn else 0, wh_near, guest_horn_held, state.events & 0xFF,
            ))

        horn_sound = guest_horn_held if mp_mode == lnk.MP_COOP else h_horn
        feedback.update(state.events, horn_sound, state.mode, state.brake, sim.FIXED_DT_MS)

        role_hint = "P1:DRVR" if mp_mode == lnk.MP_COOP else None
        gfx.render(adapter, state, rtc_hour=rtc_hour, rtc_hm=rtc_hm, mp_mode=mp_mode, rival=rival, role_hint=role_hint)
        engine_draw.back_fb_data()[:] = work_buf


main()
