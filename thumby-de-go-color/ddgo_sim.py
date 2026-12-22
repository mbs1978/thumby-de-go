# Thumby De Go Color — Shared fixed-point simulation core (MicroPython)
# Exact parity port of thumby_de_go/ddgo_core.cpp

MODE_TITLE = 0
MODE_DEPART = 1
MODE_DRIVING = 2
MODE_PAUSED = 3
MODE_RESULT = 4
MODE_GAMEOVER = 5
MODE_CLEAR = 6

SIG_GREEN = 0
SIG_YELLOW = 1
SIG_RED = 2

GRADE_EXCELLENT = 0
GRADE_GREAT = 1
GRADE_GOOD = 2
GRADE_OK = 3
GRADE_OFF = 4
GRADE_OVERRUN = 5

EVT_NONE = 0
EVT_NOTCH = 1 << 0
EVT_HORN = 1 << 1
EVT_WHISTLE_OK = 1 << 2
EVT_PENALTY = 1 << 3
EVT_ATS = 1 << 4
EVT_DEPART = 1 << 5
EVT_STOP_GREAT = 1 << 6
EVT_STOP_OK = 1 << 7
EVT_JOINT = 1 << 8
EVT_SIG_CLEAR = 1 << 9
EVT_EB_ENGAGE = 1 << 10
EVT_GAMEOVER = 1 << 11
EVT_CLEAR = 1 << 12

FIXED_DT_MS = 50
START_TIME_LEFT_MS = 30000
MAX_POWER = 5
MAX_BRAKE = 9

POWER_ACCEL = (0, 42, 64, 84, 102, 118)
BRAKE_DECEL = (0, 32, 54, 74, 94, 112, 130, 148, 166, 220)

# Canonical 3-station Yamanote-inspired route
LEGS = (
    {
        "from": "SHINJUKU",
        "to": "HARAJUKU",
        "length_cm": 100000,
        "target_ms": 62000,
        "limits": ((0, 70), (560, 60), (820, 45)),
        "signals": ((460, SIG_GREEN), (820, SIG_YELLOW)),
        "whistles": (300, 710),
        "grades": ((0, 0), (420, 8), (700, 0)),
        "curves": ((0, 0), (260, 14), (520, -12), (820, 0)),
        "platform_side": 0,
    },
    {
        "from": "HARAJUKU",
        "to": "SHIBUYA",
        "length_cm": 95000,
        "target_ms": 60000,
        "limits": ((0, 65), (360, 50), (740, 45)),
        "signals": ((380, SIG_YELLOW), (740, SIG_GREEN)),
        "whistles": (260, 640),
        "grades": ((0, -12), (520, -6), (760, 0)),
        "curves": ((0, 0), (200, -22), (480, 18), (720, 0)),
        "platform_side": 1,
    },
    {
        "from": "SHIBUYA",
        "to": "EBISU",
        "length_cm": 120000,
        "target_ms": 72000,
        "limits": ((0, 80), (520, 55), (860, 45)),
        "signals": ((480, SIG_RED), (920, SIG_YELLOW)),
        "whistles": (320, 760),
        "grades": ((0, 10), (400, -14), (820, 6), (1020, 0)),
        "curves": ((0, 0), (280, 12), (520, 26), (860, -16), (1040, 0)),
        "platform_side": 0,
    },
)

NUM_LEGS = len(LEGS)

SKY_LABELS = ("AUTO", "MORN", "DAY", "DUSK", "NIGHT")


def _tdiv(a, b):
    """C-style truncation toward zero for exact parity with ddgo_core.cpp."""
    if a >= 0:
        return a // b
    return -((-a) // b)


def _trem(a, b):
    return a - _tdiv(a, b) * b


class GameState:
    def __init__(self):
        self.mode = MODE_TITLE
        self.leg_idx = 0
        self.sky_pref = 0  # 0=AUTO (RTC), 1=MORN, 2=DAY, 3=DUSK, 4=NIGHT
        self.pos_cm = 0
        self.pos_rem = 0
        self.speed_cms = 0
        self.speed_rem = 0
        self.power = 0
        self.brake = 5
        self.time_left_ms = START_TIME_LEFT_MS
        self.leg_elapsed_ms = 0
        self.mode_timer_ms = 0
        self.score = 0
        self.best_abs_offset_cm = 999999
        self.total_abs_time_err_s = 0
        self.blink_ms = 0

        self.active_limit_kmh = 70
        self.next_limit_dist_m = -1
        self.next_limit_kmh = 70
        self.active_grade = 0
        self.active_curve = 0
        self.visual_curve_x10 = 0
        self.sky_scroll_x100 = 0

        self.signal_aspect = [SIG_GREEN] * 4
        self.signal_passed = [False] * 4
        self.red_hold_ms = 0

        self.whistle_done = [False] * 4
        self.whistle_missed = [False] * 4
        self.active_whistle_dist_m = -999

        self.ats_active = False
        self.ats_timer_ms = 0
        self.harsh_eb_penalized = False
        self.max_brake_last_25m = 0
        self.departed = False

        self.joint_phase_cm = 0
        self.joint_pair_state = 0

        self.banner = None
        self.banner_ms = 0
        self.banner_bad = False
        self.horn_disabled = False
        self.last_alert_sig = -1
        self.last_alert_lim = -1

        self.last_result = {
            "grade": GRADE_OK,
            "offset_cm": 0,
            "time_diff_s": 0,
            "stop_bonus_s": 0,
            "time_bonus_s": 0,
            "points": 0,
            "smooth_bonus": False,
        }

        self.events = EVT_NONE
        self.start_leg(0)
        self.mode = MODE_TITLE
        self.events = EVT_NONE

    def leg(self):
        return LEGS[self.leg_idx if self.leg_idx < NUM_LEGS else NUM_LEGS - 1]

    def speed_kmh(self):
        return (self.speed_cms * 36) // 1000

    def speed_kmh_x10(self):
        return (self.speed_cms * 36) // 100

    def dist_rem_cm(self):
        return self.leg()["length_cm"] - self.pos_cm

    def dist_rem_m(self):
        return _tdiv(self.dist_rem_cm(), 100)

    def rank_str(self):
        if self.score >= 9500:
            return "S"
        if self.score >= 7200:
            return "A"
        if self.score >= 4800:
            return "B"
        return "C"

    def next_signal_idx(self):
        sigs = self.leg()["signals"]
        for i in range(len(sigs)):
            if not self.signal_passed[i]:
                return i
        return -1

    def next_signal_dist_m(self):
        idx = self.next_signal_idx()
        if idx < 0:
            return -1
        return self.leg()["signals"][idx][0] - (self.pos_cm // 100)

    def _set_banner(self, txt, ms, bad):
        self.banner = txt
        self.banner_ms = ms
        self.banner_bad = bad

    def _apply_penalty(self, sec, pts, txt):
        self.time_left_ms -= sec * 1000
        self.score -= pts
        if self.score < 0:
            self.score = 0
        self._set_banner(txt, 1300, True)
        self.events |= EVT_PENALTY

    def _update_track_context(self):
        leg = self.leg()
        pos_m = self.pos_cm // 100

        limits = leg["limits"]
        lim = limits[0][1]
        next_dist = -1
        next_lim = lim
        for start_m, val in limits:
            if pos_m >= start_m:
                lim = val
            else:
                next_dist = start_m - pos_m
                next_lim = val
                break
        self.active_limit_kmh = lim
        self.next_limit_dist_m = next_dist
        self.next_limit_kmh = next_lim

        grade = 0
        for start_m, val in leg["grades"]:
            if pos_m >= start_m:
                grade = val
        self.active_grade = grade

        curve = 0
        for start_m, val in leg["curves"]:
            if pos_m >= start_m:
                curve = val
        self.active_curve = curve

        w_dist = -999
        for i, wm in enumerate(leg["whistles"]):
            if not self.whistle_done[i] and not self.whistle_missed[i]:
                d = wm - pos_m
                if -15 <= d <= 120:
                    w_dist = d
                    break
        self.active_whistle_dist_m = w_dist

    def start_new_run(self):
        self.score = 0
        self.time_left_ms = START_TIME_LEFT_MS
        self.best_abs_offset_cm = 999999
        self.total_abs_time_err_s = 0
        self.start_leg(0)

    def start_leg(self, idx):
        self.leg_idx = idx
        leg = self.leg()
        self.mode = MODE_DEPART
        self.mode_timer_ms = 1400
        self.pos_cm = 0
        self.pos_rem = 0
        self.speed_cms = 0
        self.speed_rem = 0
        self.power = 0
        self.brake = 5
        self.leg_elapsed_ms = 0
        self.visual_curve_x10 = 0
        self.sky_scroll_x100 = 0
        self.red_hold_ms = 0
        self.ats_active = False
        self.ats_timer_ms = 0
        self.harsh_eb_penalized = False
        self.max_brake_last_25m = 0
        self.departed = False
        self.joint_phase_cm = 0
        self.joint_pair_state = 0
        self.last_alert_sig = -1
        self.last_alert_lim = -1

        sigs = leg["signals"]
        for i in range(4):
            self.signal_aspect[i] = sigs[i][1] if i < len(sigs) else SIG_GREEN
            self.signal_passed[i] = False
            self.whistle_done[i] = False
            self.whistle_missed[i] = False

        self._update_track_context()
        self._set_banner("DEPART!", 1300, False)
        self.events |= EVT_DEPART

    def trigger_horn(self):
        """Trigger Keiteki horn & whistle-zone check (used by P1 solo/VS or P2 in co-op)."""
        self.events |= EVT_HORN
        leg = self.leg()
        pos_m = self.pos_cm // 100
        for i, wm in enumerate(leg["whistles"]):
            if not self.whistle_done[i] and not self.whistle_missed[i]:
                if wm - 65 <= pos_m <= wm + 15:
                    self.whistle_done[i] = True
                    self.time_left_ms = min(99000, self.time_left_ms + 2000)
                    self.score += 300
                    self._set_banner("HORN OK!", 1100, False)
                    self.events |= EVT_WHISTLE_OK
                    return True
        return False

    def trigger_safety_call(self):
        """Co-op P2 Conductor safety callout near caution/red signal or speed limit drop."""
        sig_idx = self.next_signal_idx()
        if sig_idx >= 0 and sig_idx != self.last_alert_sig:
            sd = self.next_signal_dist_m()
            if 0 <= sd <= 220 and self.signal_aspect[sig_idx] in (SIG_YELLOW, SIG_RED):
                self.last_alert_sig = sig_idx
                self.time_left_ms = min(99000, self.time_left_ms + 1000)
                self.score += 150
                self._set_banner("SAFE OK!", 1000, False)
                self.events |= EVT_SIG_CLEAR
                return True
        if (
            0 <= self.next_limit_dist_m <= 180
            and self.next_limit_kmh < self.active_limit_kmh
            and self.next_limit_kmh != self.last_alert_lim
        ):
            self.last_alert_lim = self.next_limit_kmh
            self.time_left_ms = min(99000, self.time_left_ms + 1000)
            self.score += 150
            self._set_banner("LIM CALL!", 1000, False)
            self.events |= EVT_SIG_CLEAR
            return True
        return False

    def _finish_leg(self, forced_overrun):
        leg = self.leg()
        offset_cm = self.pos_cm - leg["length_cm"]
        abs_off = abs(offset_cm)
        time_diff_s = _tdiv(self.leg_elapsed_ms - leg["target_ms"], 1000)
        abs_dt = abs(time_diff_s)

        if forced_overrun or offset_cm > 1000:
            grade = GRADE_OVERRUN
            stop_bonus_s = -6
            pts = 0
        elif abs_off <= 25:
            grade = GRADE_EXCELLENT
            stop_bonus_s = 15
            pts = 2000
        elif abs_off <= 55:
            grade = GRADE_GREAT
            stop_bonus_s = 10
            pts = 1200
        elif abs_off <= 120:
            grade = GRADE_GOOD
            stop_bonus_s = 6
            pts = 600
        elif abs_off <= 400:
            grade = GRADE_OK
            stop_bonus_s = 2
            pts = 200
        else:
            grade = GRADE_OFF
            stop_bonus_s = -3
            pts = 0

        if abs_dt <= 1:
            time_bonus_s = 5
            pts += 1000
        elif abs_dt <= 3:
            time_bonus_s = 2
            pts += 400
        else:
            pen = (abs_dt - 2) // 2
            if pen < 1:
                pen = 1
            if pen > 10:
                pen = 10
            time_bonus_s = -pen

        smooth = False
        if grade <= GRADE_GOOD and self.max_brake_last_25m <= 3:
            smooth = True
            pts += 300

        self.score += pts
        self.time_left_ms += (stop_bonus_s + time_bonus_s) * 1000
        if self.time_left_ms > 99000:
            self.time_left_ms = 99000
        if abs_off < self.best_abs_offset_cm:
            self.best_abs_offset_cm = abs_off
        self.total_abs_time_err_s += abs_dt

        self.last_result = {
            "grade": grade,
            "offset_cm": offset_cm,
            "time_diff_s": time_diff_s,
            "stop_bonus_s": stop_bonus_s,
            "time_bonus_s": time_bonus_s,
            "points": pts,
            "smooth_bonus": smooth,
        }
        self.speed_cms = 0
        self.power = 0

        if grade in (GRADE_EXCELLENT, GRADE_GREAT):
            self.events |= EVT_STOP_GREAT
        elif grade in (GRADE_OFF, GRADE_OVERRUN):
            self.events |= EVT_PENALTY
        else:
            self.events |= EVT_STOP_OK

        if self.time_left_ms <= 0:
            self.time_left_ms = 0
            self.mode = MODE_GAMEOVER
            self.mode_timer_ms = 600
            self.events |= EVT_GAMEOVER
        else:
            self.mode = MODE_RESULT
            self.mode_timer_ms = 500

    def step(
        self,
        up=False,
        down=False,
        left=False,
        right=False,
        a=False,
        b=False,
        r=False,
        menu=False,
        horn_held=False,
        dt_ms=FIXED_DT_MS,
    ):
        self.events = EVT_NONE
        self.blink_ms = (self.blink_ms + dt_ms) % 1000

        if self.banner_ms > 0:
            self.banner_ms -= dt_ms
            if self.banner_ms <= 0:
                self.banner_ms = 0
                self.banner = None

        if self.mode == MODE_TITLE:
            if b:
                self.sky_pref = (self.sky_pref + 1) % 5
                self.events |= EVT_NOTCH
            if a:
                self.start_new_run()
            return

        if self.mode == MODE_PAUSED:
            if a or b or menu:
                self.mode = MODE_DRIVING
                self.events |= EVT_NOTCH
            return

        if self.mode == MODE_RESULT:
            if self.mode_timer_ms > 0:
                self.mode_timer_ms -= dt_ms
                return
            if a:
                if self.leg_idx + 1 < NUM_LEGS:
                    self.start_leg(self.leg_idx + 1)
                else:
                    self.mode = MODE_CLEAR
                    self.mode_timer_ms = 500
                    self.events |= EVT_CLEAR
            return

        if self.mode in (MODE_GAMEOVER, MODE_CLEAR):
            if self.mode_timer_ms > 0:
                self.mode_timer_ms -= dt_ms
                return
            if a:
                self.start_new_run()
            return

        if self.mode == MODE_DEPART:
            self.mode_timer_ms -= dt_ms
            if left and self.brake > 0:
                self.brake -= 1
                self.events |= EVT_NOTCH
            if right and self.brake < MAX_BRAKE:
                self.brake += 1
                self.events |= EVT_NOTCH
            if self.mode_timer_ms <= 0:
                self.mode = MODE_DRIVING
            return

        # MODE_DRIVING controls
        if menu:
            self.mode = MODE_PAUSED
            self.events |= EVT_NOTCH
            return
        if b:
            if self.power > 0:
                self.power = 0
                self.events |= EVT_NOTCH
            else:
                self.mode = MODE_PAUSED
                self.events |= EVT_NOTCH
                return

        if r:
            if self.brake == MAX_BRAKE:
                self.brake = 4
                self.events |= EVT_NOTCH
            else:
                self.brake = MAX_BRAKE
                self.power = 0
                self.events |= EVT_EB_ENGAGE

        if right and self.brake < MAX_BRAKE:
            self.brake += 1
            self.power = 0
            self.events |= EVT_EB_ENGAGE if self.brake == MAX_BRAKE else EVT_NOTCH
        if left and self.brake > 0:
            self.brake -= 1
            self.events |= EVT_NOTCH

        if up:
            if self.brake == 0 and self.power < MAX_POWER:
                self.power += 1
                self.events |= EVT_NOTCH
            elif self.brake > 0:
                self.events |= EVT_NOTCH
        if down and self.power > 0:
            self.power -= 1
            self.events |= EVT_NOTCH

        leg = self.leg()
        if a:
            if self.horn_disabled:
                self._set_banner("P2 HORN!", 700, False)
                self.events |= EVT_NOTCH
            else:
                self.trigger_horn()

        self.leg_elapsed_ms += dt_ms

        accel = 0
        if self.power > 0:
            base = POWER_ACCEL[self.power]
            factor = 100
            if self.speed_cms > 972:
                over = self.speed_cms - 972
                factor = 100 - (over * 65) // (2639 - 972)
                if factor < 35:
                    factor = 35
            accel += (base * factor) // 100

        brake_dec = BRAKE_DECEL[self.brake]
        drag = 3 + self.speed_cms // 180
        grade_acc = -self.active_grade

        if self.speed_cms > 0:
            accel += grade_acc - brake_dec - drag
        else:
            net = accel + grade_acc - brake_dec
            accel = net if net > 4 else 0

        dv_num = accel * dt_ms + self.speed_rem
        dv = _tdiv(dv_num, 1000)
        self.speed_rem = _trem(dv_num, 1000)
        self.speed_cms += dv
        if self.speed_cms < 0:
            self.speed_cms = 0
            self.speed_rem = 0
        if self.speed_cms > 3055:
            self.speed_cms = 3055

        if self.speed_cms > 20:
            self.departed = True

        dp_num = self.speed_cms * dt_ms + self.pos_rem
        dp = _tdiv(dp_num, 1000)
        self.pos_rem = _trem(dp_num, 1000)
        self.pos_cm += dp

        # Rail joint "clack-clack" every 25m
        if self.speed_cms > 80 and dp > 0:
            self.joint_phase_cm += dp
            if self.joint_pair_state == 0 and self.joint_phase_cm >= 2500:
                self.joint_phase_cm -= 2500
                self.joint_pair_state = 1
                self.events |= EVT_JOINT
            elif self.joint_pair_state == 1 and self.joint_phase_cm >= 250:
                self.joint_pair_state = 0
                self.events |= EVT_JOINT

        target_c = self.active_curve * 10
        self.visual_curve_x10 += _tdiv(target_c - self.visual_curve_x10, 8)
        self.sky_scroll_x100 += _tdiv(self.visual_curve_x10 * self.speed_cms, 3600)

        self._update_track_context()

        pos_m = self.pos_cm // 100
        kmh = self.speed_kmh()
        rem_cm = leg["length_cm"] - self.pos_cm

        if not self.harsh_eb_penalized and rem_cm < 15000 and self.brake == MAX_BRAKE and kmh > 10:
            self.harsh_eb_penalized = True
            self._apply_penalty(2, 150, "HARSH EB")

        if -200 <= rem_cm <= 2500 and self.brake > self.max_brake_last_25m:
            self.max_brake_last_25m = self.brake

        if kmh >= self.active_limit_kmh + 2:
            if not self.ats_active:
                self.ats_active = True
                self.ats_timer_ms = 800
                self.events |= EVT_ATS
            else:
                self.ats_timer_ms -= dt_ms
                if self.ats_timer_ms <= 0:
                    self.ats_timer_ms = 1000
                    self._apply_penalty(1, 100, "OVERSPD!")
                    self.events |= EVT_ATS
        else:
            self.ats_active = False
            self.ats_timer_ms = 0

        for i, (sd, _init) in enumerate(leg["signals"]):
            if self.signal_passed[i]:
                continue
            if self.signal_aspect[i] == SIG_RED:
                ahead = sd - pos_m
                if 0 <= ahead <= 90 and kmh <= 12:
                    self.red_hold_ms += dt_ms
                    if self.red_hold_ms >= 900 or kmh == 0:
                        self.signal_aspect[i] = SIG_YELLOW
                        self.red_hold_ms = 0
                        self._set_banner("SIG YEL", 1000, False)
                        self.events |= EVT_SIG_CLEAR
            if pos_m >= sd:
                self.signal_passed[i] = True
                if self.signal_aspect[i] == SIG_RED:
                    self._apply_penalty(8, 500, "RED SIG!")
                elif self.signal_aspect[i] == SIG_YELLOW and kmh > 48:
                    self._apply_penalty(3, 200, "CAUTION!")

        for i, wm in enumerate(leg["whistles"]):
            if not self.whistle_done[i] and not self.whistle_missed[i]:
                if pos_m > wm + 15:
                    self.whistle_missed[i] = True
                    self._apply_penalty(2, 100, "NO HORN!")

        if self.pos_cm > leg["length_cm"] + 1000:
            self._finish_leg(True)
            return

        if self.departed and self.speed_cms == 0 and rem_cm <= 1500:
            self._finish_leg(False)
            return

        if self.time_left_ms <= 0:
            self.time_left_ms = 0
            self.mode = MODE_GAMEOVER
            self.mode_timer_ms = 600
            self.events |= EVT_GAMEOVER
