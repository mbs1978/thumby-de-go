#ifndef DDGO_ARDUBOY_RENDER_H
#define DDGO_ARDUBOY_RENDER_H

#include <stdint.h>
#include <stdio.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#define AB_STR(s) PSTR(s)
#define AB_SNPRINTF(buf, n, fmt, ...) snprintf_P(buf, n, PSTR(fmt), __VA_ARGS__)
#define AB_TEXT(fb, x, y, s, c, sc) ab_text_p(fb, x, y, PSTR(s), c, sc)
#define AB_TEXT_C(fb, cx, y, s, c, sc) ab_text_center_p(fb, cx, y, PSTR(s), c, sc)
#else
#define AB_STR(s) (s)
#define AB_SNPRINTF(buf, n, fmt, ...) snprintf(buf, n, fmt, __VA_ARGS__)
#define AB_TEXT(fb, x, y, s, c, sc) ab_text(fb, x, y, s, c, sc)
#define AB_TEXT_C(fb, cx, y, s, c, sc) ab_text_center(fb, cx, y, s, c, sc)
#endif
#include "ddgo_core.h"
#include "font3x5.h"

namespace ddgo {

static constexpr int AB_W = 128;
static constexpr int AB_H = 64;

// Minimal canvas adapter so arduboy_render.h renders directly into Arduboy2's
// built-in 1024-byte framebuffer (zero extra RAM!) OR into the desktop preview mock.
template <typename C>
static inline void ab_text(C& fb, int x, int y, const char* s, uint8_t color = 1, int scale = 1) {
    while (*s) {
        Glyph3x5 g = get_glyph3x5(*s++);
        for (int row = 0; row < 5; ++row) {
            uint8_t bits = g.r[row];
            for (int col = 0; col < 3; ++col) {
                if (bits & (4 >> col)) {
                    if (scale == 1) {
                        fb.set_px(x + col, y + row, color);
                    } else {
                        fb.fill_rect(x + col * scale, y + row * scale, scale, scale, color);
                    }
                }
            }
        }
        x += 4 * scale;
    }
}

template <typename C>
static inline void ab_text_center(C& fb, int cx, int y, const char* s, uint8_t color = 1, int scale = 1) {
    int len = 0;
    while (s[len]) ++len;
    int w = len > 0 ? len * 4 * scale - scale : 0;
    ab_text(fb, cx - w / 2, y, s, color, scale);
}

#ifdef __AVR__
template <typename C>
static inline void ab_text_p(C& fb, int x, int y, const char* ps, uint8_t color = 1, int scale = 1) {
    char c;
    while ((c = (char)pgm_read_byte(ps++)) != '\0') {
        Glyph3x5 g = get_glyph3x5(c);
        for (int row = 0; row < 5; ++row) {
            uint8_t bits = g.r[row];
            for (int col = 0; col < 3; ++col) {
                if (bits & (4 >> col)) {
                    if (scale == 1) fb.set_px(x + col, y + row, color);
                    else fb.fill_rect(x + col * scale, y + row * scale, scale, scale, color);
                }
            }
        }
        x += 4 * scale;
    }
}

template <typename C>
static inline void ab_text_center_p(C& fb, int cx, int y, const char* ps, uint8_t color = 1, int scale = 1) {
    int len = (int)strlen_P(ps);
    int w = len > 0 ? len * 4 * scale - scale : 0;
    ab_text_p(fb, cx - w / 2, y, ps, color, scale);
}
#endif

template <typename C>
static inline void ab_circle_fill(C& fb, int cx, int cy, int r, uint8_t color) {
    int rr = r * r;
    for (int dy = -r; dy <= r; ++dy) {
        int dx = 0;
        while ((dx + 1) * (dx + 1) + dy * dy <= rr) ++dx;
        fb.fill_rect(cx - dx, cy + dy, dx * 2 + 1, 1, color);
    }
}

template <typename C>
static inline void ab_draw_title(C& fb, const GameState& s) {
    fb.clear(0);

    // Dramatic perspective track beneath title
    fb.line(0, 63, 52, 33, 1);
    fb.line(127, 63, 76, 33, 1);
    for (int i = 0; i < 6; ++i) {
        int y = 36 + i * 5;
        int span = 12 + i * 10;
        fb.line(64 - span, y, 64 + span, y, 1);
    }

    // Crisp inverse banner header
    fb.fill_rect(6, 3, 116, 15, 1);
    AB_TEXT_C(fb, 64, 6, "ARDUBOY DE GO", 0, 2);

    fb.fill_rect(22, 20, 84, 8, 0);
    fb.rect(22, 20, 84, 8, 1);
    AB_TEXT_C(fb, 64, 22, "FX / MINI  YAMANOTE", 1, 1);

    // Controls hint
    fb.fill_rect(12, 38, 104, 13, 0);
    AB_TEXT_C(fb, 64, 40, "U/D:PWR L/R:BRK", 1, 1);
    AB_TEXT_C(fb, 64, 46, "A:HORN  B:N/PAUSE", 1, 1);

    if (s.blink_ms < 650) {
        fb.fill_rect(34, 53, 60, 10, 1);
        AB_TEXT_C(fb, 64, 56, "A: DEPART!", 0, 1);
    }
}

template <typename C>
static inline void ab_draw_track_view(C& fb, const GameState& s) {
    const int horizon_y = 20;
    const int bottom_y = 44;
    const int vp_shift = s.visual_curve_x10 / 20;
    const int vp_x = 64 + vp_shift;

    // Outlined Tokyo skyline wrapping seamlessly as the track curves
    static const uint8_t sky_h[16] = { 4,7,5,9,6,8,3,10,6,5,8,6,7,4,8,5 };
    int sky_off = (int)(((s.sky_scroll_x100 / 100) % 128 + 128) % 128);
    for (int i = 0; i < 16; ++i) {
        int bx = ((i * 8 - sky_off) % 128 + 128) % 128;
        int bh = sky_h[i];
        int top = horizon_y - bh;
        for (int rep = 0; rep < 2; ++rep) {
            int ox = rep == 0 ? bx : bx - 128;
            if (ox + 6 < 0 || ox >= AB_W) continue;
            fb.line(ox, top, ox + 6, top, 1);
            fb.line(ox, top, ox, horizon_y, 1);
            fb.line(ox + 6, top, ox + 6, horizon_y, 1);
            if (bh >= 7) fb.set_px(ox + 3, top + 2, 1);
            if (bh >= 9) fb.set_px(ox + 3, top + 5, 1);
        }
    }
    fb.line(0, horizon_y, 127, horizon_y, 1);

    // Overhead catenary wires
    fb.line(22, 9, vp_x - 2, horizon_y - 4, 1);
    fb.line(106, 9, vp_x + 2, horizon_y - 4, 1);

    // Perspective sleepers (scroll forward toward camera as pos_cm increases!)
    int phase = (int)((s.pos_cm / 20) % 10);
    for (int k = 0; k < 6; ++k) {
        int t = k * 10 + phase; // 0..59 monotonically increasing
        int y = horizon_y + (t * t * (bottom_y - horizon_y)) / 3600;
        if (y <= horizon_y || y > bottom_y) continue;
        int pct = ((y - horizon_y) * 100) / (bottom_y - horizon_y);
        int cx = vp_x + ((64 - vp_x) * pct) / 100;
        int hw = 3 + (pct * 32) / 100;
        fb.line(cx - hw, y, cx + hw, y, 1);
    }

    // Scrolling catenary gantry portals (forward toward camera!)
    int p_phase = (int)((s.pos_cm / 80) % 25);
    for (int k = 0; k < 2; ++k) {
        int t = k * 25 + p_phase;
        if (t <= 3 || t > 50) continue;
        int y = horizon_y + (t * t * (bottom_y - horizon_y)) / 2500;
        int pct = ((y - horizon_y) * 100) / (bottom_y - horizon_y);
        if (pct < 15 || pct > 100) continue;
        int cx = vp_x + ((64 - vp_x) * pct) / 100;
        int hw = 8 + (pct * 46) / 100;
        int ph = 6 + (pct * 11) / 100;
        int lx = cx - hw;
        int rx = cx + hw;
        int top = y - ph;
        if (top < 9) top = 9;
        fb.line(lx, y, lx, top, 1);
        fb.line(rx, y, rx, top, 1);
        if (top > 9) fb.line(lx, top, rx, top, 1);
    }

    // Double steel rails
    for (int seg = 0; seg < 8; ++seg) {
        int p0 = (seg * 100) / 8;
        int p1 = ((seg + 1) * 100) / 8;
        int y0 = horizon_y + (p0 * (bottom_y - horizon_y)) / 100;
        int y1 = horizon_y + (p1 * (bottom_y - horizon_y)) / 100;
        int cx0 = vp_x + ((64 - vp_x) * p0) / 100;
        int cx1 = vp_x + ((64 - vp_x) * p1) / 100;
        int hw0 = 2 + (p0 * 28) / 100;
        int hw1 = 2 + (p1 * 28) / 100;
        fb.line(cx0 - hw0, y0, cx1 - hw1, y1, 1);
        fb.line(cx0 + hw0, y0, cx1 + hw1, y1, 1);
        if (p0 >= 50) {
            fb.line(cx0 - hw0 + 1, y0, cx1 - hw1 + 1, y1, 1);
            fb.line(cx0 + hw0 - 1, y0, cx1 + hw1 - 1, y1, 1);
        }
    }

    // Approaching station platform & 0m stop board (final 230m)
    const LegDef& leg = get_leg(s.leg_idx);
    int32_t rem_m = s.dist_rem_m();
    if (rem_m <= 230 && rem_m >= -15) {
        int near_pct = (int)(((230 - rem_m) * 100) / 230);
        if (near_pct < 0) near_pct = 0;
        if (near_pct > 100) near_pct = 100;
        int side_dir = (leg.platform_side == 0) ? -1 : 1;
        int plat_top = horizon_y + (near_pct * 6) / 100;
        for (int y = plat_top; y <= bottom_y; ++y) {
            if (y <= horizon_y) continue;
            int yp = ((y - horizon_y) * 100) / (bottom_y - horizon_y);
            int cx = vp_x + ((64 - vp_x) * yp) / 100;
            int edge_x = cx + side_dir * (6 + (yp * 32) / 100);
            if (side_dir < 0) {
                if (edge_x > 0) {
                    // Subtle dithered concrete deck + bold double tactile edge
                    if ((y & 1) == 0) fb.line(0, y, edge_x - 2, y, 1);
                    fb.set_px(edge_x - 1, y, 1);
                    fb.set_px(edge_x, y, 1);
                }
            } else {
                if (edge_x < AB_W) {
                    if ((y & 1) == 0) fb.line(edge_x + 2, y, AB_W - 1, y, 1);
                    fb.set_px(edge_x, y, 1);
                    fb.set_px(edge_x + 1, y, 1);
                }
            }
        }
        // Classic 0m Stop Board inside final 65m
        if (rem_m <= 65 && rem_m >= -12) {
            int sp = (int)(((65 - rem_m) * 100) / 65);
            if (sp > 100) sp = 100;
            int sy = horizon_y + 2 + (sp * (bottom_y - horizon_y - 4)) / 100;
            int mx = 64 + side_dir * (18 + sp / 4);
            fb.fill_rect(mx - 4, sy - 7, 9, 8, 1);
            fb.rect(mx - 4, sy - 7, 9, 8, 0);
            ab_text_center(fb, mx, sy - 5, "0", 0, 1);
        }
    }

    // Upcoming Signal Mast (right side)
    int32_t sig_idx = s.next_signal_idx();
    if (sig_idx >= 0) {
        int32_t sd = s.next_signal_dist_m();
        if (sd >= 0 && sd <= 240) {
            int sp = (int)(((240 - sd) * 100) / 240);
            int sy = horizon_y + (sp * 11) / 100;
            int sx = 98 + sp / 10;
            fb.line(sx, sy + 9, sx, sy - 7, 1);
            fb.fill_rect(sx - 3, sy - 9, 7, 10, 0);
            fb.rect(sx - 3, sy - 9, 7, 10, 1);
            uint8_t asp = s.signal_aspect[sig_idx];
            if (asp == SIG_RED) {
                if (s.blink_ms < 550) fb.fill_rect(sx - 1, sy - 7, 3, 2, 1);
                ab_text(fb, sx - 8, sy - 8, "R", 1, 1);
            } else if (asp == SIG_YELLOW) {
                fb.fill_rect(sx - 1, sy - 5, 3, 2, 1);
                ab_text(fb, sx - 8, sy - 8, "Y", 1, 1);
            } else {
                fb.fill_rect(sx - 1, sy - 3, 3, 2, 1);
                ab_text(fb, sx - 8, sy - 8, "G", 1, 1);
            }
        }
    }

    // Upcoming Whistle Sign [X] (left side — only when sentinel != -999!)
    if (s.active_whistle_dist_m != -999 && s.active_whistle_dist_m >= -15 && s.active_whistle_dist_m <= 120) {
        int wp = (int)(((120 - s.active_whistle_dist_m) * 100) / 120);
        if (wp < 0) wp = 0;
        if (wp > 100) wp = 100;
        int wx = 18 - wp / 10;
        int wy = 24 + wp / 14;
        fb.line(wx + 4, wy + 7, wx + 4, wy + 13, 1);
        fb.fill_rect(wx, wy, 9, 8, 1);
        fb.rect(wx, wy, 9, 8, 0);
        ab_text(fb, wx + 3, wy + 2, "X", 0, 1);
        if (s.active_whistle_dist_m <= 65 && s.blink_ms < 500) {
            fb.fill_rect(3, 11, 24, 7, 1);
            AB_TEXT_C(fb, 15, 12, "HORN!", 0, 1);
        }
    }

    // Upcoming lower speed limit warning (top-right cab window)
    if (s.next_limit_dist_m >= 0 && s.next_limit_dist_m <= 180 &&
        s.next_limit_kmh < s.active_limit_kmh && s.blink_ms < 650) {
        char buf[16];
        if (s.next_limit_dist_m >= 100) {
            AB_SNPRINTF(buf, sizeof(buf), "%ld<%u", (long)s.next_limit_dist_m, (unsigned)s.next_limit_kmh);
        } else {
            AB_SNPRINTF(buf, sizeof(buf), "%ldM<%u", (long)s.next_limit_dist_m, (unsigned)s.next_limit_kmh);
        }
        fb.fill_rect(88, 10, 38, 8, 1);
        ab_text_center(fb, 107, 12, buf, 0, 1);
    }

    // Center status banner
    if (s.banner && s.banner_ms > 0) {
        if (!s.banner_bad || s.blink_ms < 700) {
            int len = 0;
            while (s.banner[len]) ++len;
            int bw = len * 4 + 7;
            int bx = 64 - bw / 2;
            fb.fill_rect(bx, 22, bw, 9, s.banner_bad ? 1 : 0);
            fb.rect(bx, 22, bw, 9, 1);
            ab_text_center(fb, 64, 24, s.banner, s.banner_bad ? 0 : 1, 1);
        }
    } else if (s.ats_active && s.blink_ms < 450) {
        fb.fill_rect(44, 22, 40, 9, 1);
        AB_TEXT_C(fb, 64, 24, "ATS!", 0, 1);
    }
}

template <typename C>
static inline void ab_draw_hud(C& fb, const GameState& s) {
    char buf[24];
    const LegDef& leg = get_leg(s.leg_idx);

    // Top bar (y = 0..8)
    fb.fill_rect(0, 0, AB_W, 9, 0);
    fb.line(0, 8, AB_W - 1, 8, 1);
    ab_text(fb, 2, 2, leg.to_name, 1, 1);

    int32_t tgt_rem = (leg.target_ms - s.leg_elapsed_ms) / 1000;
    if (tgt_rem >= 0) AB_SNPRINTF(buf, sizeof(buf), "T-%02ld", (long)tgt_rem);
    else AB_SNPRINTF(buf, sizeof(buf), "+%02ld", (long)(-tgt_rem));
    ab_text(fb, 56, 2, buf, 1, 1);

    if (s.active_grade > 0) {
        AB_SNPRINTF(buf, sizeof(buf), "+%d%%", (int)s.active_grade);
        ab_text(fb, 80, 2, buf, 1, 1);
    } else if (s.active_grade < 0) {
        AB_SNPRINTF(buf, sizeof(buf), "%d%%", (int)s.active_grade);
        ab_text(fb, 80, 2, buf, 1, 1);
    } else {
        AB_TEXT(fb, 80, 2, "LVL", 1, 1);
    }

    int32_t tl = (s.time_left_ms + 999) / 1000;
    if (tl < 0) tl = 0;
    AB_SNPRINTF(buf, sizeof(buf), "%02ldS", (long)tl);
    if (tl <= 7 && s.blink_ms < 450) {
        fb.fill_rect(108, 0, 19, 8, 1);
        ab_text(fb, 111, 2, buf, 0, 1);
    } else {
        ab_text(fb, 111, 2, buf, 1, 1);
    }

    // Bottom PS1-style two-handle cab desk (y = 45..63)
    fb.fill_rect(0, 45, AB_W, 19, 0);
    fb.line(0, 45, AB_W - 1, 45, 1);

    // LEFT: Brake Handle Gauge (B0..B8, EB)
    fb.rect(1, 46, 16, 18, 1);
    for (int n = 1; n <= 9; ++n) {
        int ty = 48 + (n - 1);
        if (n <= s.brake) fb.line(3, ty, 14, ty, 1);
        else if ((n & 1) == 1) fb.set_px(3, ty, 1);
    }
    if (s.brake == MAX_BRAKE) {
        fb.fill_rect(2, 57, 14, 6, 1);
        AB_TEXT_C(fb, 9, 58, "EB", 0, 1);
    } else {
        AB_SNPRINTF(buf, sizeof(buf), "B%u", (unsigned)s.brake);
        ab_text_center(fb, 9, 58, buf, 1, 1);
    }

    // RIGHT: Power Handle Gauge (N, P1..P5)
    fb.rect(111, 46, 16, 18, 1);
    for (int n = 1; n <= 5; ++n) {
        int ty = 55 - (n - 1) * 2;
        if (n <= s.power) fb.line(113, ty, 124, ty, 1);
        else fb.set_px(113, ty, 1);
    }
    if (s.power > 0) {
        AB_SNPRINTF(buf, sizeof(buf), "P%u", (unsigned)s.power);
        ab_text_center(fb, 119, 58, buf, 1, 1);
    } else {
        AB_TEXT_C(fb, 119, 58, "N", 1, 1);
    }

    // CENTER: 2x Speedometer + Circled Limit + Distance + Credit Bar
    int32_t kmh = s.speed_kmh();
    AB_SNPRINTF(buf, sizeof(buf), "%02ld", (long)kmh);
    if (s.ats_active && s.blink_ms < 400) {
        fb.fill_rect(20, 47, 18, 12, 1);
        ab_text(fb, 22, 48, buf, 0, 2);
    } else {
        ab_text(fb, 22, 48, buf, 1, 2);
    }
    AB_TEXT(fb, 39, 52, "KM", 1, 1);

    // Circled active speed limit badge
    ab_circle_fill(fb, 56, 52, 6, 1);
    ab_circle_fill(fb, 56, 52, 5, 0);
    AB_SNPRINTF(buf, sizeof(buf), "%u", (unsigned)s.active_limit_kmh);
    ab_text_center(fb, 56, 50, buf, 1, 1);

    // Distance remaining (0.1m inside final 100m!)
    int32_t rem_cm = s.dist_rem_cm();
    if (rem_cm < 10000 && rem_cm > -10000) {
        int32_t abs_cm = rem_cm < 0 ? -rem_cm : rem_cm;
        AB_SNPRINTF(buf, sizeof(buf), "%s%ld.%ldM",
                    rem_cm < 0 ? "-" : "",
                    (long)(abs_cm / 100), (long)((abs_cm % 100) / 10));
    } else {
        AB_SNPRINTF(buf, sizeof(buf), "%ldM", (long)(rem_cm / 100));
    }
    ab_text(fb, 66, 48, buf, 1, 1);

    // Score mini readout top-right of center
    AB_SNPRINTF(buf, sizeof(buf), "%ld", (long)s.score);
    ab_text(fb, 90, 48, buf, 1, 1);

    // Progress / precision 0m stop-zone bar
    fb.rect(66, 55, 42, 6, 1);
    if (rem_cm <= 6000) {
        int fill = (int)(((6000 - rem_cm) * 40) / 6000);
        if (fill < 0) fill = 0;
        if (fill > 40) fill = 40;
        if (fill > 0) fb.fill_rect(67, 56, fill, 4, 1);
        fb.fill_rect(106, 54, 2, 8, 1);
    } else {
        int fill = (int)((s.pos_cm * 40) / leg.length_cm);
        if (fill < 0) fill = 0;
        if (fill > 40) fill = 40;
        if (fill > 0) fb.fill_rect(67, 56, fill, 4, 1);
    }

    // Mini credit bar directly beneath speedometer
    fb.rect(20, 60, 42, 3, 1);
    int cfill = (int)((s.time_left_ms * 40) / 45000);
    if (cfill < 0) cfill = 0;
    if (cfill > 40) cfill = 40;
    if (cfill > 0) fb.fill_rect(21, 61, cfill, 1, 1);
}

template <typename C>
static inline void ab_draw_result(C& fb, const GameState& s) {
    fb.clear(0);
    const LegDef& leg = get_leg(s.leg_idx);
    const LegResult& r = s.last_result;
    const char* gstr = "OK";
    switch (r.grade) {
        case GRADE_EXCELLENT: gstr = "EXCELLENT!"; break;
        case GRADE_GREAT:     gstr = "GREAT!"; break;
        case GRADE_GOOD:      gstr = "GOOD"; break;
        case GRADE_OK:        gstr = "OK"; break;
        case GRADE_OFF:       gstr = "OFF STOP"; break;
        case GRADE_OVERRUN:   gstr = "OVERRUN!"; break;
    }

    fb.fill_rect(0, 0, AB_W, 13, 1);
    ab_text_center(fb, 64, 4, gstr, 0, (r.grade == GRADE_GREAT || r.grade == GRADE_GOOD || r.grade == GRADE_OK) ? 2 : 1);

    char buf[40];
    ab_text_center(fb, 64, 17, leg.to_name, 1, 1);

    int32_t abs_cm = r.offset_cm < 0 ? -r.offset_cm : r.offset_cm;
    AB_SNPRINTF(buf, sizeof(buf), "STOP: %c%ld.%ldM",
                r.offset_cm < 0 ? '-' : '+',
                (long)(abs_cm / 100), (long)((abs_cm % 100) / 10));
    ab_text_center(fb, 64, 26, buf, 1, 1);

    AB_SNPRINTF(buf, sizeof(buf), "TIME: %+ldS  BON: %+ldS",
                (long)r.time_diff_s, (long)(r.stop_bonus_s + r.time_bonus_s));
    ab_text_center(fb, 64, 34, buf, 1, 1);

    AB_SNPRINTF(buf, sizeof(buf), "PTS +%ld   TOT %ld", (long)r.points, (long)s.score);
    ab_text_center(fb, 64, 42, buf, 1, 1);

    if (r.smooth_bonus) AB_TEXT_C(fb, 64, 50, "SMOOTH STOP +300!", 1, 1);
    if (s.mode_timer_ms <= 0 && s.blink_ms < 650) {
        AB_TEXT_C(fb, 64, 57, "A: NEXT STATION", 1, 1);
    }
}

template <typename C>
static inline void ab_draw_end(C& fb, const GameState& s) {
    fb.clear(0);
    bool cleared = (s.mode == MODE_CLEAR);
    fb.fill_rect(0, 0, AB_W, 13, 1);
    if (cleared) AB_TEXT_C(fb, 64, 4, "LINE CLEAR!", 0, 1);
    else AB_TEXT_C(fb, 64, 4, "DELAY OVER", 0, 1);

    char buf[24];
    AB_SNPRINTF(buf, sizeof(buf), "%ld", (long)s.score);
    AB_TEXT_C(fb, 64, 20, "FINAL SCORE", 1, 1);
    ab_text_center(fb, 64, 28, buf, 1, 2);

    if (cleared) {
        AB_SNPRINTF(buf, sizeof(buf), "RANK: %s", s.rank_str());
        ab_text_center(fb, 64, 43, buf, 1, 1);
    } else {
        ab_text_center(fb, 64, 43, get_leg(s.leg_idx).to_name, 1, 1);
    }

    if (s.mode_timer_ms <= 0 && s.blink_ms < 650) {
        AB_TEXT_C(fb, 64, 55, "A: PLAY AGAIN", 1, 1);
    }
}

template <typename C>
static inline void render_arduboy(C& fb, const GameState& s) {
    if (s.mode == MODE_TITLE) {
        ab_draw_title(fb, s);
    } else if (s.mode == MODE_RESULT) {
        ab_draw_result(fb, s);
    } else if (s.mode == MODE_GAMEOVER || s.mode == MODE_CLEAR) {
        ab_draw_end(fb, s);
    } else {
        fb.clear(0);
        ab_draw_track_view(fb, s);
        ab_draw_hud(fb, s);
        if (s.mode == MODE_PAUSED) {
            fb.fill_rect(36, 22, 56, 16, 0);
            fb.rect(36, 22, 56, 16, 1);
            AB_TEXT_C(fb, 64, 28, "PAUSED", 1, 1);
        }
    }
}

} // namespace ddgo

#endif // DDGO_ARDUBOY_RENDER_H
