# Thumby De Go Color — 128x128 RGB565 Renderer for Thumby Color
# Renders perspective cab view, 4 RTC time-of-day palettes, and PS1 two-handle cab desk.

import ddgo_sim as sim

W = 128
H = 128


def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xF8) >> 3)


# Crisp 3x5 bitmap font (drawn at 1x or 2x scale for LED speedometer / titles)
_FONT3X5 = {
    "0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7), "2": (7, 1, 7, 4, 7),
    "3": (7, 1, 7, 1, 7), "4": (5, 5, 7, 1, 1), "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7), "7": (7, 1, 2, 2, 2), "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7), "A": (2, 5, 7, 5, 5), "B": (6, 5, 6, 5, 6),
    "C": (7, 4, 4, 4, 7), "D": (6, 5, 5, 5, 6), "E": (7, 4, 6, 4, 7),
    "F": (7, 4, 6, 4, 4), "G": (7, 4, 5, 5, 7), "H": (5, 5, 7, 5, 5),
    "I": (7, 2, 2, 2, 7), "J": (1, 1, 1, 5, 7), "K": (5, 5, 6, 5, 5),
    "L": (4, 4, 4, 4, 7), "M": (5, 7, 7, 5, 5), "N": (7, 5, 5, 5, 5),
    "O": (7, 5, 5, 5, 7), "P": (7, 5, 7, 4, 4), "Q": (7, 5, 5, 7, 1),
    "R": (6, 5, 6, 5, 5), "S": (7, 4, 7, 1, 7), "T": (7, 2, 2, 2, 2),
    "U": (5, 5, 5, 5, 7), "V": (5, 5, 5, 5, 2), "W": (5, 5, 7, 7, 5),
    "X": (5, 5, 2, 5, 5), "Y": (5, 5, 2, 2, 2), "Z": (7, 1, 2, 4, 7),
    ":": (0, 2, 0, 2, 0), ".": (0, 0, 0, 0, 2), "!": (2, 2, 2, 0, 2),
    "-": (0, 0, 7, 0, 0), "+": (0, 2, 7, 2, 0), "/": (1, 1, 2, 4, 4),
    ">": (4, 2, 1, 2, 4), "<": (1, 2, 4, 2, 1), "%": (5, 1, 2, 4, 5),
    " ": (0, 0, 0, 0, 0),
}

# RTC-driven time-of-day palettes (Morning, Day, Sunset/Dusk, Night)
PALETTES = {
    1: {  # Morning
        "name": "MORN",
        "sky": (rgb565(82, 128, 198), rgb565(130, 174, 224), rgb565(242, 198, 168)),
        "city": rgb565(64, 78, 108),
        "win": rgb565(250, 226, 170),
        "ground": rgb565(72, 92, 66),
        "ballast": rgb565(118, 114, 106),
        "sleeper": rgb565(72, 54, 40),
        "rail": rgb565(212, 220, 232),
        "pole": rgb565(88, 96, 108),
        "sun": rgb565(255, 236, 180),
        "lit_windows": False,
        "night": False,
    },
    2: {  # Day
        "name": "DAY",
        "sky": (rgb565(46, 118, 212), rgb565(94, 166, 238), rgb565(166, 214, 250)),
        "city": rgb565(90, 108, 130),
        "win": rgb565(188, 218, 240),
        "ground": rgb565(74, 112, 68),
        "ballast": rgb565(126, 122, 112),
        "sleeper": rgb565(76, 56, 40),
        "rail": rgb565(220, 228, 236),
        "pole": rgb565(94, 102, 112),
        "sun": rgb565(255, 250, 200),
        "lit_windows": False,
        "night": False,
    },
    3: {  # Sunset (iconic Densha de GO! dusk)
        "name": "DUSK",
        "sky": (rgb565(62, 54, 120), rgb565(178, 86, 106), rgb565(246, 162, 82)),
        "city": rgb565(46, 36, 62),
        "win": rgb565(255, 214, 120),
        "ground": rgb565(58, 52, 54),
        "ballast": rgb565(96, 82, 74),
        "sleeper": rgb565(56, 38, 30),
        "rail": rgb565(228, 198, 166),
        "pole": rgb565(48, 42, 56),
        "sun": rgb565(255, 206, 98),
        "lit_windows": True,
        "night": False,
    },
    4: {  # Night
        "name": "NIGHT",
        "sky": (rgb565(10, 14, 38), rgb565(20, 28, 62), rgb565(34, 46, 86)),
        "city": rgb565(18, 22, 38),
        "win": rgb565(255, 218, 120),
        "ground": rgb565(22, 26, 34),
        "ballast": rgb565(48, 50, 58),
        "sleeper": rgb565(30, 26, 26),
        "rail": rgb565(168, 184, 210),
        "pole": rgb565(40, 46, 62),
        "sun": rgb565(230, 236, 255),
        "lit_windows": True,
        "night": True,
    },
}

# Common UI colors
COL_BLACK = rgb565(8, 10, 16)
COL_WHITE = rgb565(244, 246, 250)
COL_DESK = rgb565(28, 32, 42)
COL_DESK_HI = rgb565(58, 66, 82)
COL_PANEL = rgb565(16, 20, 28)
COL_GRAY = rgb565(120, 128, 142)
COL_GREEN = rgb565(48, 216, 96)
COL_YEL = rgb565(248, 212, 48)
COL_ORANGE = rgb565(252, 138, 34)
COL_RED = rgb565(236, 52, 52)
COL_BLUE = rgb565(54, 152, 246)
COL_CYAN = rgb565(64, 224, 236)
COL_YAMANOTE = rgb565(126, 198, 42)  # Classic Yamanote Line green!
COL_PLAT = rgb565(168, 168, 174)
COL_TACTILE = rgb565(244, 204, 34)

_SKYLINE = (12, 18, 10, 24, 14, 20, 9, 26, 16, 12, 22, 14, 19, 11, 21, 13)


def resolve_palette_id(sky_pref, hour):
    if 1 <= sky_pref <= 4:
        return sky_pref
    if 5 <= hour < 10:
        return 1
    if 10 <= hour < 16:
        return 2
    if 16 <= hour < 19:
        return 3
    return 4


def _text(fb, x, y, s, color, scale=1):
    cx = int(x)
    cy = int(y)
    for ch in str(s).upper():
        g = _FONT3X5.get(ch)
        if g:
            for r in range(5):
                bits = g[r]
                for c in range(3):
                    if bits & (4 >> c):
                        if scale == 1:
                            fb.pixel(cx + c, cy + r, color)
                        else:
                            fb.fill_rect(cx + c * scale, cy + r * scale, scale, scale, color)
        cx += 4 * scale


def _text_center(fb, cx, y, s, color, scale=1):
    s = str(s)
    w = len(s) * 4 * scale - scale if s else 0
    _text(fb, cx - w // 2, y, s, color, scale)


def _circle_fill(fb, cx, cy, r, color):
    rr = r * r
    for dy in range(-r, r + 1):
        span = int((rr - dy * dy) ** 0.5)
        fb.hline(cx - span, cy + dy, span * 2 + 1, color)


def _draw_sky_and_city(fb, pal, horizon_y, sky_off, top_y=12):
    s0, s1, s2 = pal["sky"]
    band = max(1, (horizon_y - top_y) // 3)
    fb.fill_rect(0, top_y, W, band, s0)
    fb.fill_rect(0, top_y + band, W, band, s1)
    fb.fill_rect(0, top_y + band * 2, W, horizon_y - (top_y + band * 2), s2)

    # Sun / Moon / Stars (gentle 1/4-speed parallax for 3D depth!)
    sun_shift = (sky_off // 4) % W
    if pal["night"]:
        mx = (104 - sun_shift) % W
        _circle_fill(fb, mx, 21, 5, pal["sun"])
        _circle_fill(fb, mx + 2, 19, 4, s0)
        for sx, sy in ((14, 16), (34, 19), (58, 15), (76, 22), (90, 16), (118, 25)):
            fb.pixel((sx - sun_shift) % W, sy, COL_WHITE)
    else:
        sx = (98 - sun_shift) % W
        _circle_fill(fb, sx, 28 if pal["name"] == "DUSK" else 22, 6, pal["sun"])

    # Distant Tokyo skyline silhouettes wrapping seamlessly across 128 px
    off = sky_off % 128
    for i in range(16):
        bh = _SKYLINE[i]
        bx = (i * 8 - off) % 128
        for ox in (bx, bx - 128):
            if ox + 7 <= 0 or ox >= W:
                continue
            fb.fill_rect(ox, horizon_y - bh, 7, bh, pal["city"])
            if pal["lit_windows"] and bh >= 14:
                for wy in range(horizon_y - bh + 2, horizon_y - 2, 4):
                    if ((i + wy) & 1) == 0:
                        fb.pixel(ox + 2, wy, pal["win"])
                        fb.pixel(ox + 4, wy, pal["win"])


def _draw_track_scene(fb, st, pal, rival=None, role_hint=None):
    horizon_y = 42
    bottom_y = 81
    vp_shift = st.visual_curve_x10 // 16
    vp_x = 64 + vp_shift

    _draw_sky_and_city(fb, pal, horizon_y, st.sky_scroll_x100 // 100)

    # Ground plane
    fb.fill_rect(0, horizon_y, W, bottom_y - horizon_y + 1, pal["ground"])

    # Gravel ballast bed trapezoid
    for y in range(horizon_y + 1, bottom_y + 1):
        pct = ((y - horizon_y) * 100) // (bottom_y - horizon_y)
        cx = vp_x + ((64 - vp_x) * pct) // 100
        hw = 5 + (pct * 42) // 100
        col = pal["ballast"]
        # Subtle headlight cone on ballast at night
        if pal["night"] and pct > 22:
            col = rgb565(92, 92, 98) if pct > 55 else rgb565(68, 70, 78)
        fb.hline(max(0, cx - hw), y, min(W, hw * 2), col)

    # Scrolling perspective sleepers (forward toward camera as pos_cm increases)
    phase = (st.pos_cm // 20) % 10
    for k in range(8):
        t = k * 10 + phase
        y = horizon_y + (t * t * (bottom_y - horizon_y)) // 6400
        if y <= horizon_y or y > bottom_y:
            continue
        pct = ((y - horizon_y) * 100) // (bottom_y - horizon_y)
        cx = vp_x + ((64 - vp_x) * pct) // 100
        hw = 3 + (pct * 34) // 100
        thick = 2 if pct > 62 else 1
        fb.fill_rect(max(0, cx - hw), y, hw * 2, thick, pal["sleeper"])

    # Overhead catenary wires
    fb.line(18, 12, vp_x - 3, horizon_y - 9, pal["pole"])
    fb.line(110, 12, vp_x + 3, horizon_y - 9, pal["pole"])
    fb.line(64, 12, vp_x, horizon_y - 10, pal["pole"])

    # Catenary gantry poles (scrolling forward toward camera)
    p_phase = (st.pos_cm // 80) % 25
    for k in range(3):
        t = k * 25 + p_phase
        if t <= 2 or t > 75:
            continue
        y = horizon_y + (t * t * (bottom_y - horizon_y)) // 5625
        pct = ((y - horizon_y) * 100) // (bottom_y - horizon_y)
        if pct < 12 or pct > 100:
            continue
        cx = vp_x + ((64 - vp_x) * pct) // 100
        hw = 6 + (pct * 48) // 100
        ph = 10 + (pct * 26) // 100
        pw = 2 if pct > 55 else 1
        lx = cx - hw
        rx = cx + hw
        if 0 <= lx < W:
            fb.fill_rect(lx, max(12, y - ph), pw, min(y, bottom_y) - max(12, y - ph), pal["pole"])
        if 0 <= rx < W:
            fb.fill_rect(rx, max(12, y - ph), pw, min(y, bottom_y) - max(12, y - ph), pal["pole"])
        beam_y = max(12, y - ph)
        if beam_y >= 12 and beam_y < bottom_y:
            fb.fill_rect(max(0, lx), beam_y, min(W, rx) - max(0, lx), 2 if pct > 50 else 1, pal["pole"])

    # Double steel rails (smooth curve interpolation)
    for seg in range(10):
        p0 = seg * 10
        p1 = (seg + 1) * 10
        y0 = horizon_y + (p0 * (bottom_y - horizon_y)) // 100
        y1 = horizon_y + (p1 * (bottom_y - horizon_y)) // 100
        cx0 = vp_x + ((64 - vp_x) * p0) // 100
        cx1 = vp_x + ((64 - vp_x) * p1) // 100
        hw0 = 2 + (p0 * 28) // 100
        hw1 = 2 + (p1 * 28) // 100
        fb.line(cx0 - hw0, y0, cx1 - hw1, y1, pal["rail"])
        fb.line(cx0 + hw0, y0, cx1 + hw1, y1, pal["rail"])
        if p0 >= 40:
            fb.line(cx0 - hw0 + 1, y0, cx1 - hw1 + 1, y1, pal["rail"])
            fb.line(cx0 + hw0 - 1, y0, cx1 + hw1 - 1, y1, pal["rail"])

    # Approaching station platform with yellow tactile safety strip & 0m stop board
    leg = st.leg()
    rem_m = st.dist_rem_m()
    if -15 <= rem_m <= 230:
        near_pct = max(0, min(100, ((230 - rem_m) * 100) // 230))
        side_dir = -1 if leg["platform_side"] == 0 else 1
        plat_top = horizon_y - 2 + (near_pct * 12) // 100
        for y in range(max(horizon_y + 1, plat_top), bottom_y + 1):
            yp = ((y - horizon_y) * 100) // (bottom_y - horizon_y)
            cx = vp_x + ((64 - vp_x) * yp) // 100
            edge_x = cx + side_dir * (6 + (yp * 32) // 100)
            if side_dir < 0:
                if edge_x > 0:
                    fb.hline(0, y, min(W, edge_x), COL_PLAT)
                    fb.hline(max(0, edge_x - 3), y, min(3, edge_x), COL_TACTILE)
            else:
                if edge_x < W:
                    fb.hline(max(0, edge_x), y, W - max(0, edge_x), COL_PLAT)
                    fb.hline(max(0, edge_x), y, min(3, W - max(0, edge_x)), COL_TACTILE)

        # Classic 0m Stop Board inside final 65m
        if -12 <= rem_m <= 65:
            sp = max(0, min(100, ((65 - rem_m) * 100) // 65))
            sy = horizon_y + 3 + (sp * (bottom_y - horizon_y - 8)) // 100
            mx = 64 + side_dir * (18 + sp // 4)
            fb.fill_rect(mx - 4, sy - 9, 9, 10, COL_WHITE)
            fb.rect(mx - 4, sy - 9, 9, 10, COL_BLACK)
            _text_center(fb, mx, sy - 6, "0", COL_RED)
            # Yamanote green station stripe
            fb.fill_rect(mx - 3, sy - 1, 7, 2, COL_YAMANOTE)

    # Upcoming color-coded signal mast (right side)
    sig_idx = st.next_signal_idx()
    if sig_idx >= 0:
        sd = st.next_signal_dist_m()
        if 0 <= sd <= 240:
            sp = ((240 - sd) * 100) // 240
            sy = horizon_y + 2 + (sp * 16) // 100
            sx = 96 + sp // 8
            fb.fill_rect(sx, sy - 12, 2, 20, pal["pole"])
            fb.fill_rect(sx - 4, sy - 16, 10, 18, COL_BLACK)
            fb.rect(sx - 4, sy - 16, 10, 18, COL_GRAY)
            asp = st.signal_aspect[sig_idx]
            if asp == sim.SIG_RED:
                _circle_fill(fb, sx + 1, sy - 12, 2, COL_RED)
                fb.pixel(sx + 1, sy - 7, rgb565(60, 50, 20))
                fb.pixel(sx + 1, sy - 3, rgb565(20, 50, 20))
            elif asp == sim.SIG_YELLOW:
                fb.pixel(sx + 1, sy - 12, rgb565(60, 20, 20))
                _circle_fill(fb, sx + 1, sy - 7, 2, COL_YEL)
                fb.pixel(sx + 1, sy - 3, rgb565(20, 50, 20))
            else:
                fb.pixel(sx + 1, sy - 12, rgb565(60, 20, 20))
                fb.pixel(sx + 1, sy - 7, rgb565(60, 50, 20))
                _circle_fill(fb, sx + 1, sy - 3, 2, COL_GREEN)

    # Upcoming Whistle Sign "X" (left side)
    if -15 <= st.active_whistle_dist_m <= 120:
        wp = max(0, min(100, ((120 - st.active_whistle_dist_m) * 100) // 120))
        wx = 20 - wp // 10
        wy = 44 + wp // 12
        fb.fill_rect(wx + 4, wy + 8, 2, 12, pal["pole"])
        fb.fill_rect(wx, wy, 10, 10, COL_YEL)
        fb.rect(wx, wy, 10, 10, COL_BLACK)
        _text(fb, wx + 4, wy + 2, "X", COL_BLACK)
        if st.active_whistle_dist_m <= 65 and st.blink_ms < 500:
            fb.fill_rect(4, 15, 28, 8, COL_YEL)
            _text_center(fb, 18, 17, "HORN!", COL_BLACK)

    # Adjacent parallel track + rival train (VS Race!)
    if rival is not None:
        # Parallel right-hand steel rails
        for seg in range(8):
            p0 = seg * 100 // 8
            p1 = (seg + 1) * 100 // 8
            y0 = horizon_y + (p0 * (bottom_y - horizon_y)) // 100
            y1 = horizon_y + (p1 * (bottom_y - horizon_y)) // 100
            cx0 = vp_x + 12 + ((108 - (vp_x + 12)) * p0) // 100
            cx1 = vp_x + 12 + ((108 - (vp_x + 12)) * p1) // 100
            hw0 = 1 + (p0 * 14) // 100
            hw1 = 1 + (p1 * 14) // 100
            fb.line(cx0 - hw0, y0, cx1 - hw1, y1, pal["rail"])
            fb.line(cx0 + hw0, y0, cx1 + hw1, y1, pal["rail"])

        rel_m = (rival["pos_cm"] - st.pos_cm) // 100
        if -12 <= rel_m <= 180:
            # 0 = far horizon, 100 = right beside cab
            near = 100 - max(0, min(100, (rel_m * 100) // 180))
            if rel_m < 0:
                near = 100
            ty = horizon_y + 2 + (near * (bottom_y - horizon_y - 3)) // 100
            tx = vp_x + 12 + ((106 - (vp_x + 12)) * near) // 100
            tw = max(4, 3 + (near * 24) // 100)
            th = max(5, 4 + (near * 28) // 100)
            x0 = tx - tw // 2
            y0 = ty - th
            # Stainless-steel rival E231 rear body + Yamanote green stripe
            fb.fill_rect(x0, y0, tw, th, COL_BLACK)
            fb.fill_rect(x0 + 1, y0 + 1, max(1, tw - 2), max(1, th - 2), rgb565(198, 206, 218))
            win_h = max(1, th // 3)
            fb.fill_rect(x0 + 2, y0 + 2, max(1, tw - 4), win_h, rgb565(24, 38, 56))
            stripe_y = y0 + max(2, (th * 58) // 100)
            fb.fill_rect(x0 + 1, stripe_y, max(1, tw - 2), max(1, th // 5), COL_YAMANOTE)
            # Glowing red tail lights (extra bright on EB/braking!)
            tail_col = COL_RED if (rival.get("eb_on") or st.blink_ms < 700) else rgb565(180, 30, 30)
            fb.fill_rect(x0 + 2, ty - max(2, th // 5), 2, 2, tail_col)
            fb.fill_rect(x0 + tw - 4, ty - max(2, th // 5), 2, 2, tail_col)
            if rival.get("horn_on") and st.blink_ms < 500:
                _circle_fill(fb, tx, max(14, y0 - 4), 2, COL_WHITE)

        # Rival delta pill (top-left of cab window when clear of horn alert)
        dtxt = ("+%dM" % rel_m) if rel_m >= 0 else ("%dM" % rel_m)
        dcol = COL_RED if rel_m > 0 else COL_GREEN  # red if rival is ahead
        fb.fill_rect(3, 15, 34, 9, COL_PANEL)
        fb.rect(3, 15, 34, 9, dcol)
        _text_center(fb, 20, 17, "R:%s" % dtxt, dcol)

    # Upcoming lower speed limit sign preview (top-right cab window)
    if (
        0 <= st.next_limit_dist_m <= 180
        and st.next_limit_kmh < st.active_limit_kmh
        and st.blink_ms < 650
    ):
        lbl = ("%d<%d" % (st.next_limit_dist_m, st.next_limit_kmh)) if st.next_limit_dist_m >= 100 else ("%dM<%d" % (st.next_limit_dist_m, st.next_limit_kmh))
        fb.fill_rect(86, 15, 39, 10, COL_RED)
        fb.fill_rect(88, 17, 35, 6, COL_WHITE)
        _text_center(fb, 105, 18, lbl, COL_RED)

    # Center status banner
    if st.banner and st.banner_ms > 0:
        if not st.banner_bad or st.blink_ms < 700:
            bw = len(st.banner) * 4 + 8
            bx = 64 - bw // 2
            bg = COL_RED if st.banner_bad else COL_YAMANOTE
            fg = COL_WHITE if st.banner_bad else COL_BLACK
            fb.fill_rect(bx, 28, bw, 11, bg)
            fb.rect(bx, 28, bw, 11, COL_WHITE)
            _text_center(fb, 64, 31, st.banner, fg)
    elif st.ats_active and st.blink_ms < 450:
        fb.fill_rect(42, 28, 44, 11, COL_RED)
        fb.rect(42, 28, 44, 11, COL_YEL)
        _text_center(fb, 64, 31, "ATS!", COL_WHITE)
    elif role_hint and st.mode == sim.MODE_DRIVING:
        fb.fill_rect(3, 25, 42, 8, COL_PANEL)
        _text(fb, 5, 27, role_hint, COL_CYAN)


def _draw_top_bar(fb, st, rtc_hm):
    fb.fill_rect(0, 0, W, 12, COL_PANEL)
    fb.fill_rect(0, 11, W, 1, COL_YAMANOTE)
    leg = st.leg()
    # Route header (full destination name fits cleanly)
    _text(fb, 3, 3, leg["to"], COL_WHITE)

    # Schedule remaining or late
    tgt_rem = _tdiv_local(leg["target_ms"] - st.leg_elapsed_ms, 1000)
    if tgt_rem >= 0:
        _text(fb, 56, 3, "T-%02d" % tgt_rem, COL_CYAN)
    else:
        _text(fb, 56, 3, "+%02d" % (-tgt_rem), COL_RED)

    # Live RTC clock or score
    if rtc_hm:
        _text(fb, 105, 3, rtc_hm, COL_YEL)
    else:
        _text(fb, 94, 3, "%05d" % st.score, COL_YEL)


def _tdiv_local(a, b):
    return a // b if a >= 0 else -((-a) // b)


def _draw_cab_desk(fb, st):
    # Main PS1-style cab desk background (y = 82..127)
    fb.fill_rect(0, 82, W, 46, COL_DESK)
    fb.hline(0, 82, W, COL_DESK_HI)
    fb.hline(0, 83, W, COL_BLACK)

    # LEFT: Brake Handle Gauge (B0..B8, EB)
    fb.fill_rect(3, 86, 20, 39, COL_PANEL)
    fb.rect(3, 86, 20, 39, COL_DESK_HI)
    _text_center(fb, 13, 88, "BRK", COL_CYAN)
    for n in range(1, 10):
        ty = 95 + (n - 1) * 3
        active = n <= st.brake
        if n == 9:
            col = COL_RED if active else rgb565(70, 24, 24)
        else:
            col = COL_CYAN if active else rgb565(34, 48, 66)
        fb.fill_rect(6, ty, 14, 2, col)
    # Current brake readout
    lbl = "EB" if st.brake == sim.MAX_BRAKE else ("B%d" % st.brake)
    lcol = COL_RED if st.brake == sim.MAX_BRAKE else (COL_CYAN if st.brake > 0 else COL_GRAY)
    fb.fill_rect(5, 118, 16, 6, COL_BLACK)
    _text_center(fb, 13, 119, lbl, lcol)

    # RIGHT: Power Handle Gauge (N, P1..P5)
    fb.fill_rect(105, 86, 20, 39, COL_PANEL)
    fb.rect(105, 86, 20, 39, COL_DESK_HI)
    _text_center(fb, 115, 88, "PWR", COL_YEL)
    for n in range(1, 6):
        ty = 113 - (n - 1) * 4
        active = n <= st.power
        col = (COL_YEL if n >= 4 else COL_GREEN) if active else rgb565(38, 48, 38)
        fb.fill_rect(108, ty, 14, 3, col)
    plbl = "P%d" % st.power if st.power > 0 else "N"
    pcol = COL_GREEN if st.power > 0 else COL_GRAY
    fb.fill_rect(107, 118, 16, 6, COL_BLACK)
    _text_center(fb, 115, 119, plbl, pcol)

    # CENTER: Speedometer, Limit badge, Credit bar, Distance countdown
    fb.fill_rect(26, 86, 76, 39, COL_PANEL)
    fb.rect(26, 86, 76, 39, COL_DESK_HI)

    kmh = st.speed_kmh()
    spd_col = COL_RED if st.ats_active else (COL_YEL if kmh > st.active_limit_kmh - 5 else COL_GREEN)
    _text(fb, 30, 89, "%02d" % kmh, spd_col, scale=2)
    _text(fb, 47, 94, "KM", COL_GRAY)

    # Red-ring speed limit badge
    _circle_fill(fb, 87, 94, 8, COL_RED)
    _circle_fill(fb, 87, 94, 6, COL_WHITE)
    _text_center(fb, 87, 92, "%d" % st.active_limit_kmh, COL_BLACK)

    # Credit time life bar
    tl_s = max(0, (st.time_left_ms + 999) // 1000)
    _text(fb, 30, 102, "CR%02d" % tl_s, COL_WHITE)
    bar_x = 50
    bar_w = 48
    fb.fill_rect(bar_x, 102, bar_w, 5, rgb565(34, 34, 42))
    fill = min(bar_w, (st.time_left_ms * bar_w) // 45000)
    bcol = COL_GREEN if tl_s > 15 else (COL_YEL if tl_s > 7 else COL_RED)
    if fill > 0:
        fb.fill_rect(bar_x, 102, fill, 5, bcol)
    fb.rect(bar_x, 102, bar_w, 5, COL_GRAY)

    # Distance remaining + stop zone bar
    rem_cm = st.dist_rem_cm()
    if -10000 < rem_cm < 10000:
        abs_cm = abs(rem_cm)
        sign = "-" if rem_cm < 0 else ""
        dtxt = "%s%d.%dM" % (sign, abs_cm // 100, (abs_cm % 100) // 10)
    else:
        dtxt = "%dM" % (rem_cm // 100)
    _text(fb, 30, 111, dtxt, COL_WHITE)

    # Grade indicator
    if st.active_grade > 0:
        _text(fb, 66, 111, "+%d%%" % st.active_grade, COL_ORANGE)
    elif st.active_grade < 0:
        _text(fb, 66, 111, "%d%%" % st.active_grade, COL_CYAN)
    else:
        _text(fb, 66, 111, "LVL", COL_GRAY)

    # Precision stop-zone progress bar (0..60m)
    fb.fill_rect(30, 118, 68, 4, rgb565(30, 36, 48))
    if rem_cm <= 6000:
        sf = max(0, min(68, ((6000 - rem_cm) * 68) // 6000))
        fb.fill_rect(30, 118, sf, 4, COL_YAMANOTE if rem_cm >= -55 else COL_RED)
        # 0m marker tick at right edge
        fb.fill_rect(96, 117, 2, 6, COL_WHITE)
    else:
        leg_len = st.leg()["length_cm"]
        sf = max(0, min(68, (st.pos_cm * 68) // leg_len))
        fb.fill_rect(30, 118, sf, 4, COL_BLUE)


def _draw_conductor_desk(fb, st, horn_held, sig_warn, whistle_near):
    """Co-op P2 Conductor / Horn console (bottom 46 px)."""
    fb.fill_rect(0, 82, W, 46, COL_DESK)
    fb.hline(0, 82, W, COL_DESK_HI)
    fb.hline(0, 83, W, COL_BLACK)

    # Top row inside desk: P1 live speed + notch + credit time
    fb.fill_rect(3, 85, 122, 12, COL_PANEL)
    fb.rect(3, 85, 122, 12, COL_DESK_HI)
    _text(fb, 7, 89, "%02dKM" % st.speed_kmh(), COL_GREEN if not st.ats_active else COL_RED)
    nstr = "EB" if st.brake == sim.MAX_BRAKE else ("B%d" % st.brake if st.brake > 0 else ("P%d" % st.power if st.power > 0 else "N"))
    _text(fb, 34, 89, "P1:%s" % nstr, COL_CYAN)
    rem_m = st.dist_rem_m()
    _text(fb, 66, 89, "%dM" % rem_m, COL_WHITE)
    tl_s = max(0, (st.time_left_ms + 999) // 1000)
    _text(fb, 98, 89, "CR%02d" % tl_s, COL_YEL)

    # Big interactive HORN button lamp (A/L)
    horn_active = horn_held
    horn_alert = whistle_near and st.blink_ms < 550
    hbg = COL_YEL if (horn_active or horn_alert) else rgb565(48, 46, 32)
    hfg = COL_BLACK if (horn_active or horn_alert) else COL_YEL
    fb.fill_rect(4, 100, 58, 24, hbg)
    fb.rect(4, 100, 58, 24, COL_WHITE if horn_active else COL_DESK_HI)
    _text_center(fb, 33, 105, "A/L: HORN", hfg)
    _text_center(fb, 33, 114, "BLOW NOW!" if whistle_near else "KEITEKI", hfg)

    # Right side: CALL (B) & locked role indicator (no train controls for P2!)
    cbg = COL_CYAN if (sig_warn and st.blink_ms < 550) else rgb565(26, 46, 56)
    cfg = COL_BLACK if (sig_warn and st.blink_ms < 550) else COL_CYAN
    fb.fill_rect(66, 100, 58, 11, cbg)
    fb.rect(66, 100, 58, 11, COL_DESK_HI)
    _text_center(fb, 95, 103, "B: CALL", cfg)

    fb.fill_rect(66, 113, 58, 11, COL_PANEL)
    fb.rect(66, 113, 58, 11, COL_YAMANOTE)
    _text_center(fb, 95, 116, "ROLE: P2 LOCK", COL_YAMANOTE)


def draw_lobby(fb, pal, mp_label, is_host, connected, rtc_hm="17:30"):
    _draw_sky_and_city(fb, pal, 52, 0, top_y=0)
    fb.fill_rect(0, 52, W, H - 52, pal["ground"])
    fb.fill_rect(8, 14, 112, 22, COL_PANEL)
    fb.fill_rect(8, 14, 112, 3, COL_YAMANOTE)
    _text_center(fb, 64, 22, mp_label, COL_WHITE, scale=2)

    fb.fill_rect(10, 50, 108, 44, COL_PANEL)
    fb.rect(10, 50, 108, 44, COL_YAMANOTE if connected else COL_DESK_HI)
    if connected:
        role = "P1: DRIVER LOCK" if (is_host and mp_label == "CO-OP") else ("P2: CONDUCTOR" if mp_label == "CO-OP" else ("HOST (P1)" if is_host else "JOINED (P2)"))
        _text_center(fb, 64, 59, "LINKED!", COL_GREEN)
        _text_center(fb, 64, 71, role, COL_YEL)
        _text_center(fb, 64, 82, "A: GO!" if is_host else "WAIT HOST...", COL_CYAN)
    else:
        _text_center(fb, 64, 59, "LINKING...", COL_YEL)
        _text_center(fb, 64, 71, "PLUG USB-C", COL_WHITE)
        _text_center(fb, 64, 81, "LINK CABLE", COL_WHITE)

    _text_center(fb, 64, 109, "B: CANCEL  %s" % (rtc_hm or ""), COL_GRAY)


def _draw_title(fb, st, pal, rtc_hm, mp_mode=0):
    # Full atmospheric cab horizon behind title (edge-to-edge)
    _draw_sky_and_city(fb, pal, 58, 0, top_y=0)
    fb.fill_rect(0, 58, W, H - 58, pal["ground"])
    for y in range(59, H):
        pct = ((y - 58) * 100) // (H - 58)
        hw = 6 + (pct * 52) // 100
        fb.hline(max(0, 64 - hw), y, min(W, hw * 2), pal["ballast"])
    for k in range(8):
        y = 63 + k * 8
        hw = 6 + ((y - 58) * 44) // (H - 58)
        fb.fill_rect(64 - hw, y, hw * 2, 2, pal["sleeper"])
    fb.line(60, 58, 22, H - 1, pal["rail"])
    fb.line(68, 58, 106, H - 1, pal["rail"])

    # Yamanote emblem banner
    fb.fill_rect(8, 16, 112, 24, COL_PANEL)
    fb.fill_rect(8, 16, 112, 3, COL_YAMANOTE)
    fb.fill_rect(8, 37, 112, 3, COL_YAMANOTE)
    _text_center(fb, 64, 22, "THUMBY DE GO", COL_WHITE, scale=2)

    fb.fill_rect(22, 43, 84, 10, COL_PANEL)
    _text_center(fb, 64, 46, "COLOR EDITION", COL_YEL)

    # Sky mode pill + live RTC time
    sky_lbl = sim.SKY_LABELS[st.sky_pref]
    fb.fill_rect(14, 62, 100, 11, COL_PANEL)
    fb.rect(14, 62, 100, 11, COL_DESK_HI)
    _text_center(fb, 64, 65, "B:SKY %s %s" % (sky_lbl, rtc_hm or ""), COL_CYAN)

    # 3-mode selector pill (SOLO / VS RACE / CO-OP)
    modes = ("SOLO", "VS RACE", "CO-OP")
    mlbl = "< %s >" % modes[mp_mode]
    fb.fill_rect(18, 76, 92, 13, COL_PANEL)
    fb.rect(18, 76, 92, 13, COL_YEL if mp_mode > 0 else COL_YAMANOTE)
    _text_center(fb, 64, 80, mlbl, COL_YEL if mp_mode > 0 else COL_WHITE)

    # Controls hint
    _text_center(fb, 64, 94, "U/D:BRK LB/RB:PWR", COL_WHITE)
    _text_center(fb, 64, 101, "A/L:HORN  R:EB", COL_WHITE)

    if st.blink_ms < 650:
        fb.fill_rect(22, 110, 84, 13, COL_YAMANOTE)
        fb.rect(22, 110, 84, 13, COL_WHITE)
        _text_center(fb, 64, 114, "A: DEPART!" if mp_mode == 0 else "A: LINK 2P!", COL_BLACK)


def _draw_result(fb, st, rival=None):
    fb.fill_rect(0, 0, W, H, COL_PANEL)
    r = st.last_result
    leg = st.leg()
    grades = (
        ("EXCELLENT!", COL_YEL),
        ("GREAT!", COL_GREEN),
        ("GOOD", COL_CYAN),
        ("OK", COL_WHITE),
        ("OFF STOP", COL_ORANGE),
        ("OVERRUN!", COL_RED),
    )
    gstr, gcol = grades[r["grade"]]

    fb.fill_rect(0, 0, W, 22, gcol)
    _text_center(fb, 64, 7, gstr, COL_BLACK if gcol != COL_RED else COL_WHITE, scale=2 if len(gstr) <= 6 else 1)

    _text_center(fb, 64, 28, "ARRIVED: %s" % leg["to"], COL_YAMANOTE)
    fb.hline(10, 38, 108, COL_DESK_HI)

    abs_cm = abs(r["offset_cm"])
    sign = "-" if r["offset_cm"] < 0 else "+"
    _text(fb, 14, 46, "STOP POS:", COL_GRAY)
    _text(fb, 68, 46, "%s%d.%dM" % (sign, abs_cm // 100, (abs_cm % 100) // 10), COL_WHITE)

    _text(fb, 14, 58, "TIM DIFF:", COL_GRAY)
    _text(fb, 68, 58, "%+dS" % r["time_diff_s"], COL_CYAN if abs(r["time_diff_s"]) <= 1 else COL_ORANGE)

    _text(fb, 14, 70, "TIME BON:", COL_GRAY)
    tot_b = r["stop_bonus_s"] + r["time_bonus_s"]
    _text(fb, 68, 70, "%+dS" % tot_b, COL_GREEN if tot_b >= 0 else COL_RED)

    _text(fb, 14, 82, "LEG PTS:", COL_GRAY)
    _text(fb, 68, 82, "+%d" % r["points"], COL_YEL)

    if r["smooth_bonus"]:
        _text_center(fb, 64, 93, "SMOOTH STOP +300!", COL_CYAN)

    fb.hline(10, 102, 108, COL_DESK_HI)
    _text_center(fb, 64, 107, "TOTAL %d" % st.score, COL_WHITE)

    if rival is not None:
        if rival.get("finished"):
            rsc = rival["score"]
            verdict = "YOU WIN!" if st.score > rsc else ("YOU LOSE" if st.score < rsc else "TIE!")
            vcol = COL_GREEN if st.score > rsc else (COL_RED if st.score < rsc else COL_YEL)
            _text_center(fb, 64, 115, "%s (P2:%d)" % (verdict, rsc), vcol)
        else:
            _text_center(fb, 64, 115, "P2 RACING... %dM" % ((st.leg()["length_cm"] - rival["pos_cm"]) // 100), COL_CYAN)
    elif st.mode_timer_ms <= 0 and st.blink_ms < 650:
        _text_center(fb, 64, 117, "A: NEXT STATION", COL_YAMANOTE)


def _draw_gameover_or_clear(fb, st):
    cleared = st.mode == sim.MODE_CLEAR
    fb.fill_rect(0, 0, W, H, COL_PANEL)
    head_col = COL_YAMANOTE if cleared else COL_RED
    fb.fill_rect(0, 0, W, 24, head_col)
    _text_center(fb, 64, 8, "LINE CLEAR!" if cleared else "DELAY OVER", COL_BLACK if cleared else COL_WHITE)

    _text_center(fb, 64, 36, "FINAL SCORE", COL_GRAY)
    _text_center(fb, 64, 48, "%d" % st.score, COL_YEL, scale=2)

    if cleared:
        _text_center(fb, 64, 70, "RANK", COL_GRAY)
        _text_center(fb, 64, 80, st.rank_str(), COL_GREEN, scale=2)
        if st.best_abs_offset_cm < 999999:
            _text_center(fb, 64, 98, "BEST %d.%dM" % (st.best_abs_offset_cm // 100, (st.best_abs_offset_cm % 100) // 10), COL_CYAN)
    else:
        _text_center(fb, 64, 74, "AT: %s" % st.leg()["to"], COL_WHITE)
        _text_center(fb, 64, 86, "CREDIT EXPIRED", COL_ORANGE)

    if st.mode_timer_ms <= 0 and st.blink_ms < 650:
        _text_center(fb, 64, 112, "A: PLAY AGAIN", COL_YEL)


def render(fb, st, rtc_hour=17, rtc_hm="17:30", mp_mode=0, rival=None, conductor_view=False, horn_held=False, sig_warn=False, whistle_near=False, role_hint=None):
    pal_id = resolve_palette_id(st.sky_pref, rtc_hour)
    pal = PALETTES[pal_id]

    if st.mode == sim.MODE_TITLE:
        _draw_title(fb, st, pal, rtc_hm, mp_mode=mp_mode)
    elif st.mode == sim.MODE_RESULT:
        _draw_result(fb, st, rival=rival)
    elif st.mode in (sim.MODE_GAMEOVER, sim.MODE_CLEAR):
        _draw_gameover_or_clear(fb, st)
    else:
        _draw_track_scene(fb, st, pal, rival=rival, role_hint=role_hint)
        _draw_top_bar(fb, st, rtc_hm)
        if conductor_view:
            _draw_conductor_desk(fb, st, horn_held, sig_warn, whistle_near)
        else:
            _draw_cab_desk(fb, st)
        if st.mode == sim.MODE_PAUSED:
            fb.fill_rect(28, 44, 72, 26, COL_PANEL)
            fb.rect(28, 44, 72, 26, COL_WHITE)
            _text_center(fb, 64, 50, "PAUSED", COL_YEL)
            _text_center(fb, 64, 60, "A/MENU: GO", COL_CYAN)
