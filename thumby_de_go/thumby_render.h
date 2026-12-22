#ifndef DDGO_THUMBY_RENDER_H
#define DDGO_THUMBY_RENDER_H

#include <stdint.h>
#include <stdio.h>
#include "ddgo_core.h"
#include "font3x5.h"

namespace ddgo {

// 72x40 monochrome framebuffer wrapper (writes directly into Thumby's OLED buffer)
struct MonoCanvas {
    static constexpr int W = 72;
    static constexpr int H = 40;
    uint8_t px[W * H]; // 0 = black, 1 = white (packed into Thumby buffer on flush)

    void clear(uint8_t c = 0) {
        for (int i = 0; i < W * H; ++i) px[i] = c;
    }

    void set_px(int x, int y, uint8_t c = 1) {
        if (x >= 0 && x < W && y >= 0 && y < H) px[y * W + x] = c ? 1 : 0;
    }

    void fill_rect(int x, int y, int w, int h, uint8_t c = 1) {
        for (int dy = 0; dy < h; ++dy) {
            for (int dx = 0; dx < w; ++dx) set_px(x + dx, y + dy, c);
        }
    }

    void rect(int x, int y, int w, int h, uint8_t c = 1) {
        for (int dx = 0; dx < w; ++dx) {
            set_px(x + dx, y, c);
            set_px(x + dx, y + h - 1, c);
        }
        for (int dy = 0; dy < h; ++dy) {
            set_px(x, y + dy, c);
            set_px(x + w - 1, y + dy, c);
        }
    }

    void line(int x0, int y0, int x1, int y1, uint8_t c = 1) {
        int dx = x1 - x0; if (dx < 0) dx = -dx;
        int sx = x0 < x1 ? 1 : -1;
        int dy = y1 - y0; if (dy < 0) dy = -dy; dy = -dy;
        int sy = y0 < y1 ? 1 : -1;
        int err = dx + dy;
        for (;;) {
            set_px(x0, y0, c);
            if (x0 == x1 && y0 == y1) break;
            int e2 = 2 * err;
            if (e2 >= dy) { err += dy; x0 += sx; }
            if (e2 <= dx) { err += dx; y0 += sy; }
        }
    }

    // Export to Thumby SSD1306 vertical-page buffer (72 * 5 = 360 bytes)
    void pack_ssd1306(uint8_t* out) const {
        for (int page = 0; page < 5; ++page) {
            for (int x = 0; x < W; ++x) {
                uint8_t b = 0;
                for (int bit = 0; bit < 8; ++bit) {
                    int y = page * 8 + bit;
                    if (px[y * W + x]) b |= (uint8_t)(1u << bit);
                }
                out[page * W + x] = b;
            }
        }
    }
};

static inline void draw_title(MonoCanvas& fb, const GameState& s) {
    fb.clear(0);
    // Decorative track horizon behind title
    fb.line(0, 39, 30, 21, 1);
    fb.line(71, 39, 42, 21, 1);
    for (int i = 0; i < 4; ++i) {
        int y = 24 + i * 4;
        int span = 8 + i * 10;
        fb.line(36 - span, y, 36 + span, y, 1);
    }

    // Crisp inverse header bar
    fb.fill_rect(2, 2, 68, 9, 1);
    draw_text3x5_center(fb, 36, 4, "THUMBY DE GO", 0);
    draw_text3x5_center(fb, 36, 13, "YAMANOTE 72X40", 1);

    // Blinking prompt
    if (s.blink_ms < 650) {
        fb.fill_rect(12, 28, 48, 8, 0);
        fb.rect(12, 28, 48, 8, 1);
        draw_text3x5_center(fb, 36, 30, "A: DEPART!", 1);
    }
}

static inline void draw_track_view(MonoCanvas& fb, const GameState& s) {
    // Cab window spans y = 8..31 (24px tall)
    const int horizon_y = 14;
    const int bottom_y = 31;
    const int vp_shift = s.visual_curve_x10 / 28; // curve bends vanishing point
    const int vp_x = 36 + vp_shift;

    // Outlined skyline wrapping seamlessly as the track curves
    const int sky_h[12] = { 2,4,3,5,2,5,3,4,2,4,3,2 };
    int sky_off = (int)(((s.sky_scroll_x100 / 100) % 72 + 72) % 72);
    for (int i = 0; i < 12; ++i) {
        int bx = ((i * 6 - sky_off) % 72 + 72) % 72;
        int bh = sky_h[i];
        for (int rep = 0; rep < 2; ++rep) {
            int ox = rep == 0 ? bx : bx - 72;
            if (ox + 4 < 0 || ox >= 72) continue;
            fb.line(ox, horizon_y - bh, ox + 4, horizon_y - bh, 1);
            fb.line(ox, horizon_y - bh, ox, horizon_y, 1);
            fb.line(ox + 4, horizon_y - bh, ox + 4, horizon_y, 1);
        }
    }
    // Horizon line
    fb.line(0, horizon_y, 71, horizon_y, 1);

    // Overhead catenary wire
    fb.line(18, 8, vp_x - 1, horizon_y - 3, 1);
    fb.line(54, 8, vp_x + 1, horizon_y - 3, 1);

    // Perspective sleepers (scroll forward toward camera as pos_cm increases)
    int phase = (s.pos_cm / 20) % 10; // 0..9
    for (int k = 0; k < 5; ++k) {
        int t = k * 10 + phase; // 0..49, increases with pos_cm
        int y = horizon_y + (t * t * (bottom_y - horizon_y)) / 2500;
        if (y <= horizon_y || y > bottom_y) continue;
        int pct = ((y - horizon_y) * 100) / (bottom_y - horizon_y);
        int cx = vp_x + ((36 - vp_x) * pct) / 100;
        int half_w = 2 + (pct * 21) / 100;
        if (k % 2 == 0) fb.line(cx - half_w, y, cx + half_w, y, 1);

        // Catenary pole pairs every 2 sleepers
        if (k == 1 || k == 3) {
            int ph = 3 + (pct * 9) / 100;
            int px_l = cx - half_w - 3 - pct / 12;
            int px_r = cx + half_w + 3 + pct / 12;
            fb.line(px_l, y, px_l, y - ph, 1);
            fb.line(px_r, y, px_r, y - ph, 1);
            if (pct > 30) fb.line(px_l, y - ph, px_r, y - ph, 1);
        }
    }

    // Two main steel rails (drawn double-thick near camera)
    for (int seg = 0; seg < 6; ++seg) {
        int y0 = horizon_y + (seg * (bottom_y - horizon_y)) / 6;
        int y1 = horizon_y + ((seg + 1) * (bottom_y - horizon_y)) / 6;
        int p0 = (seg * 100) / 6;
        int p1 = ((seg + 1) * 100) / 6;
        int cx0 = vp_x + ((36 - vp_x) * p0) / 100;
        int cx1 = vp_x + ((36 - vp_x) * p1) / 100;
        int hw0 = 2 + (p0 * 19) / 100;
        int hw1 = 2 + (p1 * 19) / 100;
        fb.line(cx0 - hw0, y0, cx1 - hw1, y1, 1);
        fb.line(cx0 + hw0, y0, cx1 + hw1, y1, 1);
    }

    // Approaching station platform & 0m stop board (within 220m)
    const LegDef& leg = get_leg(s.leg_idx);
    int32_t rem_m = s.dist_rem_m();
    if (rem_m <= 220 && rem_m >= -15) {
        int near_pct = ((220 - rem_m) * 100) / 220;
        if (near_pct > 100) near_pct = 100;
        if (near_pct < 0) near_pct = 0;
        int side_dir = (leg.platform_side == 0) ? -1 : 1;
        int plat_top = horizon_y + 2 + (near_pct * 8) / 100;
        int plat_bot = bottom_y;
        int inner_far = vp_x + side_dir * 4;
        int inner_near = 36 + side_dir * 26;
        int outer_x = (side_dir < 0) ? 0 : 71;
        fb.line(inner_far, plat_top, inner_near, plat_bot, 1);
        fb.line(outer_x, plat_top, inner_far, plat_top, 1);

        // Stop marker bar ("0m") inside final 60m
        if (rem_m <= 60 && rem_m >= -12) {
            int sp = ((60 - rem_m) * 100) / 60;
            if (sp > 100) sp = 100;
            int sy = horizon_y + 2 + (sp * (bottom_y - horizon_y - 3)) / 100;
            int mx = 36 + side_dir * (10 + sp / 5);
            fb.fill_rect(mx - 2, sy - 4, 5, 5, 1);
            fb.set_px(mx, sy - 2, 0); // diamond/0m dot
        }
    }

    // Upcoming Signal Mast (right side)
    int32_t sig_idx = s.next_signal_idx();
    if (sig_idx >= 0) {
        int32_t sd = s.next_signal_dist_m();
        if (sd >= 0 && sd <= 240) {
            int sp = ((240 - sd) * 100) / 240;
            int sy = horizon_y + (sp * 11) / 100;
            int sx = 57 + sp / 12;
            fb.line(sx, sy + 6, sx, sy - 5, 1);
            fb.fill_rect(sx - 2, sy - 7, 5, 6, 0);
            fb.rect(sx - 2, sy - 7, 5, 6, 1);
            uint8_t asp = s.signal_aspect[sig_idx];
            if (asp == SIG_RED) {
                if (s.blink_ms < 500) fb.set_px(sx, sy - 6, 1);
                draw_char3x5(fb, sx - 6, sy - 7, 'R', 1);
            } else if (asp == SIG_YELLOW) {
                fb.set_px(sx, sy - 4, 1);
                draw_char3x5(fb, sx - 6, sy - 7, 'Y', 1);
            } else {
                fb.set_px(sx, sy - 3, 1);
            }
        }
    }

    // Upcoming Whistle Sign "X" (left side)
    if (s.active_whistle_dist_m >= -15 && s.active_whistle_dist_m <= 120) {
        int wp = ((120 - s.active_whistle_dist_m) * 100) / 120;
        if (wp < 0) wp = 0;
        if (wp > 100) wp = 100;
        int wx = 12 - wp / 16;
        int wy = 18 + wp / 20;
        fb.fill_rect(wx - 1, wy - 1, 7, 7, 0);
        fb.rect(wx - 1, wy - 1, 7, 7, 1);
        draw_char3x5(fb, wx + 1, wy, 'X', 1);
        if (s.active_whistle_dist_m <= 65 && s.blink_ms < 500) {
            draw_text3x5(fb, 2, 10, "HRN", 1);
        }
    }

    // Upcoming lower speed limit warning banner
    if (s.next_limit_dist_m >= 0 && s.next_limit_dist_m <= 180 &&
        s.next_limit_kmh < s.active_limit_kmh && s.blink_ms < 600) {
        char buf[12];
        snprintf(buf, sizeof(buf), "<%u", (unsigned)s.next_limit_kmh);
        fb.fill_rect(54, 9, 17, 7, 1);
        draw_text3x5(fb, 56, 10, buf, 0);
    }

    // Flashing status banner (center cab)
    if (s.banner && s.banner_ms > 0) {
        if (!s.banner_bad || s.blink_ms < 700) {
            int len = 0;
            while (s.banner[len]) ++len;
            int bw = len * 4 + 3;
            int bx = 36 - bw / 2;
            fb.fill_rect(bx, 18, bw, 8, s.banner_bad ? 1 : 0);
            fb.rect(bx, 18, bw, 8, 1);
            draw_text3x5_center(fb, 36, 20, s.banner, s.banner_bad ? 0 : 1);
        }
    } else if (s.ats_active && s.blink_ms < 450) {
        fb.fill_rect(22, 18, 28, 8, 1);
        draw_text3x5_center(fb, 36, 20, "ATS!", 0);
    }
}

static inline void draw_hud(MonoCanvas& fb, const GameState& s) {
    char buf[36];

    // Top bar (y = 0..7): Speed | Limit | Power/Brake notch | Credit Time
    fb.fill_rect(0, 0, 72, 8, 0);
    fb.line(0, 7, 71, 7, 1);

    // Speed
    int32_t kmh = s.speed_kmh();
    snprintf(buf, sizeof(buf), "%02ld", (long)kmh);
    if (s.ats_active && s.blink_ms < 400) {
        fb.fill_rect(0, 0, 10, 7, 1);
        draw_text3x5(fb, 1, 1, buf, 0);
    } else {
        draw_text3x5(fb, 1, 1, buf, 1);
    }

    // Active speed limit
    snprintf(buf, sizeof(buf), "L%u", (unsigned)s.active_limit_kmh);
    draw_text3x5(fb, 12, 1, buf, 1);

    // Notch readout
    if (s.brake == MAX_BRAKE) {
        fb.fill_rect(29, 0, 11, 7, 1);
        draw_text3x5(fb, 31, 1, "EB", 0);
    } else if (s.brake > 0) {
        snprintf(buf, sizeof(buf), "B%u", (unsigned)s.brake);
        draw_text3x5(fb, 31, 1, buf, 1);
    } else if (s.power > 0) {
        snprintf(buf, sizeof(buf), "P%u", (unsigned)s.power);
        draw_text3x5(fb, 31, 1, buf, 1);
    } else {
        draw_text3x5(fb, 33, 1, "N", 1);
    }

    // Grade arrow (up/down)
    if (s.active_grade > 0) {
        fb.line(46, 5, 48, 2, 1);
        fb.line(48, 2, 50, 5, 1);
    } else if (s.active_grade < 0) {
        fb.line(46, 2, 48, 5, 1);
        fb.line(48, 5, 50, 2, 1);
    }

    // Credit time remaining (seconds)
    int32_t tl = (s.time_left_ms + 999) / 1000;
    if (tl < 0) tl = 0;
    snprintf(buf, sizeof(buf), "%02ldS", (long)tl);
    draw_text3x5(fb, 59, 1, buf, 1);

    // Bottom bar (y = 32..39): Distance remaining + progress/stop gauge + target diff
    fb.fill_rect(0, 32, 72, 8, 0);
    fb.line(0, 32, 71, 32, 1);

    int32_t rem_cm = s.dist_rem_cm();
    if (rem_cm < 10000 && rem_cm > -10000) {
        // Precise 0.1m countdown in final 100m!
        int32_t m_whole = rem_cm / 100;
        int32_t m_tenth = (rem_cm < 0 ? -rem_cm : rem_cm) % 100 / 10;
        if (rem_cm < 0) {
            snprintf(buf, sizeof(buf), "-%ld.%ldM", (long)(-m_whole), (long)m_tenth);
        } else {
            snprintf(buf, sizeof(buf), "%ld.%ldM", (long)m_whole, (long)m_tenth);
        }
    } else {
        snprintf(buf, sizeof(buf), "%ldM", (long)(rem_cm / 100));
    }
    draw_text3x5(fb, 1, 34, buf, 1);

    // Schedule countdown (remaining time to target)
    const LegDef& leg = get_leg(s.leg_idx);
    int32_t tgt_rem_s = (leg.target_ms - s.leg_elapsed_ms) / 1000;
    if (tgt_rem_s >= 0) {
        snprintf(buf, sizeof(buf), "T%02ld", (long)tgt_rem_s);
    } else {
        snprintf(buf, sizeof(buf), "+%ld", (long)(-tgt_rem_s));
    }
    draw_text3x5(fb, 30, 34, buf, 1);

    // Mini station name / brake meter bar (right side)
    if (rem_cm <= 6000) {
        // Precision stop-zone bar (60m -> 0m)
        fb.rect(46, 34, 25, 5, 1);
        int fill = ((6000 - rem_cm) * 23) / 6000;
        if (fill < 0) fill = 0;
        if (fill > 23) fill = 23;
        fb.fill_rect(47, 35, fill, 3, 1);
    } else {
        // Short 6-char station dest tag
        char tag[7];
        const char* to = leg.to_name;
        int i = 0;
        for (; i < 6 && to[i]; ++i) tag[i] = to[i];
        tag[i] = '\0';
        draw_text3x5(fb, 47, 34, tag, 1);
    }
}

static inline void draw_result(MonoCanvas& fb, const GameState& s) {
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

    fb.fill_rect(0, 0, 72, 8, 1);
    draw_text3x5_center(fb, 36, 1, gstr, 0);

    char buf[36];
    draw_text3x5_center(fb, 36, 10, leg.to_name, 1);

    int32_t abs_cm = r.offset_cm < 0 ? -r.offset_cm : r.offset_cm;
    snprintf(buf, sizeof(buf), "POS %c%ld.%ldM",
             r.offset_cm < 0 ? '-' : '+',
             (long)(abs_cm / 100), (long)((abs_cm % 100) / 10));
    draw_text3x5_center(fb, 36, 17, buf, 1);

    snprintf(buf, sizeof(buf), "TIM %+ldS %+ldS",
             (long)r.time_diff_s, (long)(r.stop_bonus_s + r.time_bonus_s));
    draw_text3x5_center(fb, 36, 24, buf, 1);

    if (s.mode_timer_ms <= 0 && s.blink_ms < 650) {
        draw_text3x5_center(fb, 36, 33, "A: NEXT", 1);
    } else {
        snprintf(buf, sizeof(buf), "SCR %ld", (long)s.score);
        draw_text3x5_center(fb, 36, 33, buf, 1);
    }
}

static inline void draw_gameover_or_clear(MonoCanvas& fb, const GameState& s) {
    fb.clear(0);
    bool cleared = (s.mode == MODE_CLEAR);
    fb.fill_rect(0, 0, 72, 8, 1);
    draw_text3x5_center(fb, 36, 1, cleared ? "LINE CLEAR!" : "DELAY OVER", 0);

    char buf[36];
    snprintf(buf, sizeof(buf), "SCORE %ld", (long)s.score);
    draw_text3x5_center(fb, 36, 12, buf, 1);

    if (cleared) {
        snprintf(buf, sizeof(buf), "RANK: %s", s.rank_str());
        draw_text3x5_center(fb, 36, 20, buf, 1);
    } else {
        draw_text3x5_center(fb, 36, 20, get_leg(s.leg_idx).to_name, 1);
    }

    if (s.mode_timer_ms <= 0 && s.blink_ms < 650) {
        draw_text3x5_center(fb, 36, 31, "A: RETRY", 1);
    }
}

static inline void render_thumby(MonoCanvas& fb, const GameState& s) {
    if (s.mode == MODE_TITLE) {
        draw_title(fb, s);
    } else if (s.mode == MODE_RESULT) {
        draw_result(fb, s);
    } else if (s.mode == MODE_GAMEOVER || s.mode == MODE_CLEAR) {
        draw_gameover_or_clear(fb, s);
    } else {
        fb.clear(0);
        draw_track_view(fb, s);
        draw_hud(fb, s);
        if (s.mode == MODE_PAUSED) {
            fb.fill_rect(14, 15, 44, 11, 0);
            fb.rect(14, 15, 44, 11, 1);
            draw_text3x5_center(fb, 36, 18, "PAUSED", 1);
        }
    }
}

} // namespace ddgo

#endif // DDGO_THUMBY_RENDER_H
