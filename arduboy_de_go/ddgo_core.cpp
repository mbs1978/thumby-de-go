#include "ddgo_core.h"

namespace ddgo {

// ---------------------------------------------------------------------------
// Canonical 3-station Yamanote-inspired route
// ---------------------------------------------------------------------------
static const LimitZone LEG0_LIMITS[] = { {0, 70}, {560, 60}, {820, 45} };
static const SignalDef LEG0_SIGS[]   = { {460, SIG_GREEN}, {820, SIG_YELLOW} };
static const int16_t   LEG0_WHIST[]  = { 300, 710 };
static const GradeZone LEG0_GRADES[] = { {0, 0}, {420, 8}, {700, 0} };
static const CurveZone LEG0_CURVES[] = { {0, 0}, {260, 14}, {520, -12}, {820, 0} };

static const LimitZone LEG1_LIMITS[] = { {0, 65}, {360, 50}, {740, 45} };
static const SignalDef LEG1_SIGS[]   = { {380, SIG_YELLOW}, {740, SIG_GREEN} };
static const int16_t   LEG1_WHIST[]  = { 260, 640 };
static const GradeZone LEG1_GRADES[] = { {0, -12}, {520, -6}, {760, 0} };
static const CurveZone LEG1_CURVES[] = { {0, 0}, {200, -22}, {480, 18}, {720, 0} };

static const LimitZone LEG2_LIMITS[] = { {0, 80}, {520, 55}, {860, 45} };
static const SignalDef LEG2_SIGS[]   = { {480, SIG_RED}, {920, SIG_YELLOW} };
static const int16_t   LEG2_WHIST[]  = { 320, 760 };
static const GradeZone LEG2_GRADES[] = { {0, 10}, {400, -14}, {820, 6}, {1020, 0} };
static const CurveZone LEG2_CURVES[] = { {0, 0}, {280, 12}, {520, 26}, {860, -16}, {1040, 0} };

static const LegDef LEGS[NUM_LEGS] = {
    {
        "SHINJUKU", "HARAJUKU", 100000, 62000,
        3, LEG0_LIMITS, 2, LEG0_SIGS, 2, LEG0_WHIST,
        3, LEG0_GRADES, 4, LEG0_CURVES, 0
    },
    {
        "HARAJUKU", "SHIBUYA", 95000, 60000,
        3, LEG1_LIMITS, 2, LEG1_SIGS, 2, LEG1_WHIST,
        3, LEG1_GRADES, 4, LEG1_CURVES, 1
    },
    {
        "SHIBUYA", "EBISU", 120000, 72000,
        3, LEG2_LIMITS, 2, LEG2_SIGS, 2, LEG2_WHIST,
        4, LEG2_GRADES, 5, LEG2_CURVES, 0
    }
};

static const int16_t POWER_ACCEL[6] = { 0, 42, 64, 84, 102, 118 };
static const int16_t BRAKE_DECEL[10] = { 0, 32, 54, 74, 94, 112, 130, 148, 166, 220 };

const LegDef& get_leg(uint8_t idx) {
    if (idx >= NUM_LEGS) idx = NUM_LEGS - 1;
    return LEGS[idx];
}

static int32_t iabs(int32_t v) { return v < 0 ? -v : v; }

static void set_banner(GameState& s, const char* txt, int32_t ms, bool bad) {
    s.banner = txt;
    s.banner_ms = ms;
    s.banner_bad = bad;
}

static void apply_penalty(GameState& s, int32_t sec, int32_t pts, const char* txt) {
    s.time_left_ms -= sec * 1000;
    s.score -= pts;
    if (s.score < 0) s.score = 0;
    set_banner(s, txt, 1300, true);
    s.events |= EVT_PENALTY;
}

static void update_track_context(GameState& s) {
    const LegDef& leg = get_leg(s.leg_idx);
    int32_t pos_m = s.pos_cm / 100;

    // Speed limit active + upcoming lower limit warning
    uint8_t lim = leg.limits[0].limit_kmh;
    int32_t next_dist = -1;
    uint8_t next_lim = lim;
    for (uint8_t i = 0; i < leg.limit_count; ++i) {
        if (pos_m >= leg.limits[i].start_m) {
            lim = leg.limits[i].limit_kmh;
        } else {
            next_dist = leg.limits[i].start_m - pos_m;
            next_lim = leg.limits[i].limit_kmh;
            break;
        }
    }
    s.active_limit_kmh = lim;
    s.next_limit_dist_m = next_dist;
    s.next_limit_kmh = next_lim;

    // Grade
    int8_t grade = 0;
    for (uint8_t i = 0; i < leg.grade_count; ++i) {
        if (pos_m >= leg.grades[i].start_m) grade = leg.grades[i].permille;
    }
    s.active_grade = grade;

    // Curve
    int8_t curve = 0;
    for (uint8_t i = 0; i < leg.curve_count; ++i) {
        if (pos_m >= leg.curves[i].start_m) curve = leg.curves[i].amount;
    }
    s.active_curve = curve;

    // Nearest upcoming whistle zone (-999 when none in range)
    int32_t w_dist = -999;
    for (uint8_t i = 0; i < leg.whistle_count; ++i) {
        if (!s.whistle_done[i] && !s.whistle_missed[i]) {
            int32_t d = leg.whistles_m[i] - pos_m;
            if (d <= 120 && d >= -15) {
                w_dist = d;
                break;
            }
        }
    }
    s.active_whistle_dist_m = w_dist;
}

const char* GameState::rank_str() const {
    if (score >= 9500) return "S";
    if (score >= 7200) return "A";
    if (score >= 4800) return "B";
    return "C";
}

int32_t GameState::next_signal_idx() const {
    const LegDef& leg = get_leg(leg_idx);
    for (uint8_t i = 0; i < leg.signal_count; ++i) {
        if (!signal_passed[i]) return (int32_t)i;
    }
    return -1;
}

int32_t GameState::next_signal_dist_m() const {
    int32_t idx = next_signal_idx();
    if (idx < 0) return -1;
    return get_leg(leg_idx).signals[idx].dist_m - (pos_cm / 100);
}

void init_game(GameState& s) {
    s.mode = MODE_TITLE;
    s.leg_idx = 0;
    s.sky_pref = 0;
    s.pos_cm = 0;
    s.pos_rem = 0;
    s.speed_cms = 0;
    s.speed_rem = 0;
    s.power = 0;
    s.brake = 5;
    s.time_left_ms = START_TIME_LEFT_MS;
    s.leg_elapsed_ms = 0;
    s.mode_timer_ms = 0;
    s.score = 0;
    s.best_abs_offset_cm = 999999;
    s.total_abs_time_err_s = 0;
    s.blink_ms = 0;
    s.visual_curve_x10 = 0;
    s.sky_scroll_x100 = 0;
    s.banner = nullptr;
    s.banner_ms = 0;
    s.banner_bad = false;
    s.events = EVT_NONE;
    start_leg(s, 0);
    s.mode = MODE_TITLE;
    s.events = EVT_NONE;
}

void start_new_run(GameState& s) {
    s.score = 0;
    s.time_left_ms = START_TIME_LEFT_MS;
    s.best_abs_offset_cm = 999999;
    s.total_abs_time_err_s = 0;
    start_leg(s, 0);
}

void start_leg(GameState& s, uint8_t leg_idx) {
    const LegDef& leg = get_leg(leg_idx);
    s.leg_idx = leg_idx;
    s.mode = MODE_DEPART;
    s.mode_timer_ms = 1400;
    s.pos_cm = 0;
    s.pos_rem = 0;
    s.speed_cms = 0;
    s.speed_rem = 0;
    s.power = 0;
    s.brake = 5; // Parked with B5 holding at platform
    s.leg_elapsed_ms = 0;
    s.visual_curve_x10 = 0;
    s.sky_scroll_x100 = 0;
    s.red_hold_ms = 0;
    s.ats_active = false;
    s.ats_timer_ms = 0;
    s.harsh_eb_penalized = false;
    s.max_brake_last_25m = 0;
    s.departed = false;
    s.joint_phase_cm = 0;
    s.joint_pair_state = 0;

    for (uint8_t i = 0; i < 4; ++i) {
        s.signal_aspect[i] = (i < leg.signal_count) ? leg.signals[i].initial_aspect : (uint8_t)SIG_GREEN;
        s.signal_passed[i] = false;
        s.whistle_done[i] = false;
        s.whistle_missed[i] = false;
    }

    update_track_context(s);
    set_banner(s, "DEPART!", 1300, false);
    s.events |= EVT_DEPART;
}

static void finish_leg(GameState& s, bool forced_overrun) {
    const LegDef& leg = get_leg(s.leg_idx);
    int32_t offset_cm = s.pos_cm - leg.length_cm;
    int32_t abs_off = iabs(offset_cm);
    int32_t time_diff_s = (s.leg_elapsed_ms - leg.target_ms) / 1000;
    int32_t abs_dt = iabs(time_diff_s);

    LegResult res;
    res.offset_cm = offset_cm;
    res.time_diff_s = time_diff_s;
    res.stop_bonus_s = 0;
    res.time_bonus_s = 0;
    res.points = 0;
    res.smooth_bonus = false;

    if (forced_overrun || offset_cm > 1000) {
        res.grade = GRADE_OVERRUN;
        res.stop_bonus_s = -6;
        res.points = 0;
    } else if (abs_off <= 25) {
        res.grade = GRADE_EXCELLENT;
        res.stop_bonus_s = 15;
        res.points = 2000;
    } else if (abs_off <= 55) {
        res.grade = GRADE_GREAT;
        res.stop_bonus_s = 10;
        res.points = 1200;
    } else if (abs_off <= 120) {
        res.grade = GRADE_GOOD;
        res.stop_bonus_s = 6;
        res.points = 600;
    } else if (abs_off <= 400) {
        res.grade = GRADE_OK;
        res.stop_bonus_s = 2;
        res.points = 200;
    } else {
        res.grade = GRADE_OFF;
        res.stop_bonus_s = -3;
        res.points = 0;
    }

    if (abs_dt <= 1) {
        res.time_bonus_s = 5;
        res.points += 1000;
    } else if (abs_dt <= 3) {
        res.time_bonus_s = 2;
        res.points += 400;
    } else {
        int32_t pen = (abs_dt - 2) / 2;
        if (pen < 1) pen = 1;
        if (pen > 10) pen = 10;
        res.time_bonus_s = -pen;
    }

    if (res.grade <= GRADE_GOOD && s.max_brake_last_25m <= 3) {
        res.smooth_bonus = true;
        res.points += 300;
    }

    s.score += res.points;
    s.time_left_ms += (res.stop_bonus_s + res.time_bonus_s) * 1000;
    if (s.time_left_ms > 99000) s.time_left_ms = 99000;
    if (abs_off < s.best_abs_offset_cm) s.best_abs_offset_cm = abs_off;
    s.total_abs_time_err_s += abs_dt;

    s.last_result = res;
    s.speed_cms = 0;
    s.power = 0;

    if (res.grade == GRADE_EXCELLENT || res.grade == GRADE_GREAT) {
        s.events |= EVT_STOP_GREAT;
    } else if (res.grade == GRADE_OFF || res.grade == GRADE_OVERRUN) {
        s.events |= EVT_PENALTY;
    } else {
        s.events |= EVT_STOP_OK;
    }

    if (s.time_left_ms <= 0) {
        s.time_left_ms = 0;
        s.mode = MODE_GAMEOVER;
        s.mode_timer_ms = 600;
        s.events |= EVT_GAMEOVER;
    } else {
        s.mode = MODE_RESULT;
        s.mode_timer_ms = 500;
    }
}

static void handle_driving_controls(GameState& s, const Input& in) {
    // Pause via menu button (Thumby Color) or B when already in N
    if (in.menu_pressed) {
        s.mode = MODE_PAUSED;
        s.events |= EVT_NOTCH;
        return;
    }
    if (in.b_pressed) {
        if (s.power > 0) {
            s.power = 0;
            s.events |= EVT_NOTCH;
        } else {
            s.mode = MODE_PAUSED;
            s.events |= EVT_NOTCH;
            return;
        }
    }

    // Optional R shoulder bumper: quick EB toggle
    if (in.r_pressed) {
        if (s.brake == MAX_BRAKE) {
            s.brake = 4;
            s.events |= EVT_NOTCH;
        } else {
            s.brake = MAX_BRAKE;
            s.power = 0;
            s.events |= EVT_EB_ENGAGE;
        }
    }

    // Brake handle: RIGHT applies more brake (interlocks power to N), LEFT releases
    if (in.right_pressed && s.brake < MAX_BRAKE) {
        s.brake++;
        s.power = 0;
        s.events |= (s.brake == MAX_BRAKE) ? EVT_EB_ENGAGE : EVT_NOTCH;
    }
    if (in.left_pressed && s.brake > 0) {
        s.brake--;
        s.events |= EVT_NOTCH;
    }

    // Power handle: UP adds power (only if brake released), DOWN cuts power
    if (in.up_pressed) {
        if (s.brake == 0 && s.power < MAX_POWER) {
            s.power++;
            s.events |= EVT_NOTCH;
        } else if (s.brake > 0) {
            // Interlock feedback click
            s.events |= EVT_NOTCH;
        }
    }
    if (in.down_pressed && s.power > 0) {
        s.power--;
        s.events |= EVT_NOTCH;
    }

    // Horn (Keiteki) + whistle zone check
    if (in.a_pressed) {
        s.events |= EVT_HORN;
        const LegDef& leg = get_leg(s.leg_idx);
        int32_t pos_m = s.pos_cm / 100;
        for (uint8_t i = 0; i < leg.whistle_count; ++i) {
            if (!s.whistle_done[i] && !s.whistle_missed[i]) {
                int32_t w = leg.whistles_m[i];
                if (pos_m >= w - 65 && pos_m <= w + 15) {
                    s.whistle_done[i] = true;
                    s.time_left_ms += 2000;
                    if (s.time_left_ms > 99000) s.time_left_ms = 99000;
                    s.score += 300;
                    set_banner(s, "HORN OK!", 1100, false);
                    s.events |= EVT_WHISTLE_OK;
                    break;
                }
            }
        }
    }
}

void step_game(GameState& s, const Input& in, int32_t dt_ms) {
    s.events = EVT_NONE;
    s.blink_ms = (s.blink_ms + dt_ms) % 1000;

    if (s.banner_ms > 0) {
        s.banner_ms -= dt_ms;
        if (s.banner_ms <= 0) {
            s.banner_ms = 0;
            s.banner = nullptr;
        }
    }

    if (s.mode == MODE_TITLE) {
        if (in.b_pressed) {
            s.sky_pref = (uint8_t)((s.sky_pref + 1) % 5);
            s.events |= EVT_NOTCH;
        }
        if (in.a_pressed) {
            start_new_run(s);
        }
        return;
    }

    if (s.mode == MODE_PAUSED) {
        if (in.a_pressed || in.b_pressed || in.menu_pressed) {
            s.mode = MODE_DRIVING;
            s.events |= EVT_NOTCH;
        }
        return;
    }

    if (s.mode == MODE_RESULT) {
        if (s.mode_timer_ms > 0) {
            s.mode_timer_ms -= dt_ms;
            return;
        }
        if (in.a_pressed) {
            if (s.leg_idx + 1 < NUM_LEGS) {
                start_leg(s, (uint8_t)(s.leg_idx + 1));
            } else {
                s.mode = MODE_CLEAR;
                s.mode_timer_ms = 500;
                s.events |= EVT_CLEAR;
            }
        }
        return;
    }

    if (s.mode == MODE_GAMEOVER || s.mode == MODE_CLEAR) {
        if (s.mode_timer_ms > 0) {
            s.mode_timer_ms -= dt_ms;
            return;
        }
        if (in.a_pressed) {
            start_new_run(s);
        }
        return;
    }

    if (s.mode == MODE_DEPART) {
        s.mode_timer_ms -= dt_ms;
        // Let player pre-release brake during departure banner
        if (in.left_pressed && s.brake > 0) {
            s.brake--;
            s.events |= EVT_NOTCH;
        }
        if (in.right_pressed && s.brake < MAX_BRAKE) {
            s.brake++;
            s.events |= EVT_NOTCH;
        }
        if (s.mode_timer_ms <= 0) {
            s.mode = MODE_DRIVING;
        }
        return;
    }

    // -----------------------------------------------------------------------
    // MODE_DRIVING
    // -----------------------------------------------------------------------
    handle_driving_controls(s, in);
    if (s.mode != MODE_DRIVING) return;

    const LegDef& leg = get_leg(s.leg_idx);
    s.leg_elapsed_ms += dt_ms;

    // Power curve with electric motor taper above 35 km/h (972 cm/s)
    int32_t accel = 0;
    if (s.power > 0) {
        int32_t base = POWER_ACCEL[s.power];
        int32_t factor = 100;
        if (s.speed_cms > 972) {
            int32_t over = s.speed_cms - 972;
            factor = 100 - (over * 65) / (2639 - 972);
            if (factor < 35) factor = 35;
        }
        accel += (base * factor) / 100;
    }

    // Braking + rolling/aero drag + track grade
    int32_t brake_dec = BRAKE_DECEL[s.brake];
    int32_t drag = 3 + s.speed_cms / 180;
    int32_t grade_acc = -(int32_t)s.active_grade;

    if (s.speed_cms > 0) {
        accel += grade_acc - brake_dec - drag;
    } else {
        // Holding at standstill unless net forward accel overcomes brake
        int32_t net = accel + grade_acc - brake_dec;
        accel = (net > 4) ? net : 0;
    }

    // Fixed-point velocity integration
    int32_t dv_num = accel * dt_ms + s.speed_rem;
    int32_t dv = dv_num / 1000;
    s.speed_rem = dv_num % 1000;
    s.speed_cms += dv;
    if (s.speed_cms < 0) {
        s.speed_cms = 0;
        s.speed_rem = 0;
    }
    if (s.speed_cms > 3055) { // ~110 km/h cap
        s.speed_cms = 3055;
    }

    if (s.speed_cms > 20) {
        s.departed = true;
    }

    // Fixed-point position integration
    int32_t dp_num = s.speed_cms * dt_ms + s.pos_rem;
    int32_t dp = dp_num / 1000;
    s.pos_rem = dp_num % 1000;
    s.pos_cm += dp;

    // Rail joint "clack-clack" every 25m (pair separated by 2.5m)
    if (s.speed_cms > 80 && dp > 0) {
        s.joint_phase_cm += dp;
        if (s.joint_pair_state == 0 && s.joint_phase_cm >= 2500) {
            s.joint_phase_cm -= 2500;
            s.joint_pair_state = 1;
            s.events |= EVT_JOINT;
        } else if (s.joint_pair_state == 1 && s.joint_phase_cm >= 250) {
            s.joint_pair_state = 0;
            s.events |= EVT_JOINT;
        }
    }

    // Smooth visual curve interpolation + skyline horizontal parallax
    int32_t target_c = (int32_t)s.active_curve * 10;
    int32_t diff_c = target_c - s.visual_curve_x10;
    s.visual_curve_x10 += diff_c / 8;
    s.sky_scroll_x100 += (s.visual_curve_x10 * s.speed_cms) / 3600;

    update_track_context(s);

    int32_t pos_m = s.pos_cm / 100;
    int32_t kmh = s.speed_kmh();
    int32_t rem_cm = leg.length_cm - s.pos_cm;

    // Harsh EB inside station area
    if (!s.harsh_eb_penalized && rem_cm < 15000 && s.brake == MAX_BRAKE && kmh > 10) {
        s.harsh_eb_penalized = true;
        apply_penalty(s, 2, 150, "HARSH EB");
    }

    // Track max brake in final 25m for smooth stop bonus
    if (rem_cm <= 2500 && rem_cm >= -200 && s.brake > s.max_brake_last_25m) {
        s.max_brake_last_25m = s.brake;
    }

    // Speed limit ATS check
    if (kmh >= (int32_t)s.active_limit_kmh + 2) {
        if (!s.ats_active) {
            s.ats_active = true;
            s.ats_timer_ms = 800; // grace window
            s.events |= EVT_ATS;
        } else {
            s.ats_timer_ms -= dt_ms;
            if (s.ats_timer_ms <= 0) {
                s.ats_timer_ms = 1000;
                apply_penalty(s, 1, 100, "OVERSPD!");
                s.events |= EVT_ATS;
            }
        }
    } else {
        s.ats_active = false;
        s.ats_timer_ms = 0;
    }

    // Signal logic & pass check
    for (uint8_t i = 0; i < leg.signal_count; ++i) {
        if (s.signal_passed[i]) continue;
        int32_t sd = leg.signals[i].dist_m;
        if (s.signal_aspect[i] == SIG_RED) {
            // Red clears to Yellow if approaching slowly or stopping before it
            int32_t ahead = sd - pos_m;
            if (ahead <= 90 && ahead >= 0 && kmh <= 12) {
                s.red_hold_ms += dt_ms;
                if (s.red_hold_ms >= 900 || kmh == 0) {
                    s.signal_aspect[i] = SIG_YELLOW;
                    s.red_hold_ms = 0;
                    set_banner(s, "SIG YEL", 1000, false);
                    s.events |= EVT_SIG_CLEAR;
                }
            }
        }
        if (pos_m >= sd) {
            s.signal_passed[i] = true;
            if (s.signal_aspect[i] == SIG_RED) {
                apply_penalty(s, 8, 500, "RED SIG!");
            } else if (s.signal_aspect[i] == SIG_YELLOW && kmh > 48) {
                apply_penalty(s, 3, 200, "CAUTION!");
            }
        }
    }

    // Missed whistle signs
    for (uint8_t i = 0; i < leg.whistle_count; ++i) {
        if (!s.whistle_done[i] && !s.whistle_missed[i]) {
            if (pos_m > leg.whistles_m[i] + 15) {
                s.whistle_missed[i] = true;
                apply_penalty(s, 2, 100, "NO HORN!");
            }
        }
    }

    // Overrun forced stop
    if (s.pos_cm > leg.length_cm + 1000) {
        finish_leg(s, true);
        return;
    }

    // Normal station stop
    if (s.departed && s.speed_cms == 0 && rem_cm <= 1500) {
        finish_leg(s, false);
        return;
    }

    // Out of credit time
    if (s.time_left_ms <= 0) {
        s.time_left_ms = 0;
        s.mode = MODE_GAMEOVER;
        s.mode_timer_ms = 600;
        s.events |= EVT_GAMEOVER;
    }
}

} // namespace ddgo
