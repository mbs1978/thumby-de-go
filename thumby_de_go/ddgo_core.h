#ifndef DDGO_CORE_H
#define DDGO_CORE_H

#include <stdint.h>

namespace ddgo {

// ---------------------------------------------------------------------------
// Game modes & enums
// ---------------------------------------------------------------------------
enum Mode : uint8_t {
    MODE_TITLE = 0,
    MODE_DEPART = 1,   // Brief departure chime / "DEPART!" banner
    MODE_DRIVING = 2,
    MODE_PAUSED = 3,
    MODE_RESULT = 4,   // Station stop judgment card
    MODE_GAMEOVER = 5, // Delay credit hit 0
    MODE_CLEAR = 6     // All 3 stations cleared
};

enum SignalAspect : uint8_t {
    SIG_GREEN = 0,
    SIG_YELLOW = 1,
    SIG_RED = 2
};

enum StopGrade : uint8_t {
    GRADE_EXCELLENT = 0,
    GRADE_GREAT = 1,
    GRADE_GOOD = 2,
    GRADE_OK = 3,
    GRADE_OFF = 4,
    GRADE_OVERRUN = 5
};

// One-shot audio/haptic event bitmask emitted by tick()
enum EventBits : uint32_t {
    EVT_NONE       = 0,
    EVT_NOTCH      = 1u << 0,
    EVT_HORN       = 1u << 1,
    EVT_WHISTLE_OK = 1u << 2,
    EVT_PENALTY    = 1u << 3,
    EVT_ATS        = 1u << 4,
    EVT_DEPART     = 1u << 5,
    EVT_STOP_GREAT = 1u << 6,
    EVT_STOP_OK    = 1u << 7,
    EVT_JOINT      = 1u << 8,   // Rail joint "clack"
    EVT_SIG_CLEAR  = 1u << 9,
    EVT_EB_ENGAGE  = 1u << 10,
    EVT_GAMEOVER   = 1u << 11,
    EVT_CLEAR      = 1u << 12
};

// ---------------------------------------------------------------------------
// Static route definition structs (shared verbatim with Thumby Color)
// ---------------------------------------------------------------------------
struct LimitZone {
    int16_t start_m;
    uint8_t limit_kmh;
};

struct SignalDef {
    int16_t dist_m;
    uint8_t initial_aspect; // SignalAspect
};

struct GradeZone {
    int16_t start_m;
    int8_t  permille; // + uphill, - downhill
};

struct CurveZone {
    int16_t start_m;
    int8_t  amount; // -127 left .. +127 right
};

struct LegDef {
    const char* from_name;
    const char* to_name;
    int32_t length_cm;
    int32_t target_ms;
    uint8_t limit_count;
    const LimitZone* limits;
    uint8_t signal_count;
    const SignalDef* signals;
    uint8_t whistle_count;
    const int16_t* whistles_m;
    uint8_t grade_count;
    const GradeZone* grades;
    uint8_t curve_count;
    const CurveZone* curves;
    uint8_t platform_side; // 0 = left, 1 = right
};

static constexpr uint8_t NUM_LEGS = 3;
static constexpr int32_t FIXED_DT_MS = 50;
static constexpr int32_t START_TIME_LEFT_MS = 30000;
static constexpr uint8_t MAX_POWER = 5;
static constexpr uint8_t MAX_BRAKE = 9; // 0=B0, 1..8=B1..B8, 9=EB

const LegDef& get_leg(uint8_t idx);

// ---------------------------------------------------------------------------
// Input snapshot (edge flags are per-call, horn_held is level)
// ---------------------------------------------------------------------------
struct Input {
    bool up_pressed;
    bool down_pressed;
    bool left_pressed;
    bool right_pressed;
    bool a_pressed;
    bool b_pressed;
    bool r_pressed;     // Optional shoulder (Thumby Color): toggle EB
    bool menu_pressed;  // Optional menu (Thumby Color): pause
    bool horn_held;
};

// ---------------------------------------------------------------------------
// Game state
// ---------------------------------------------------------------------------
struct LegResult {
    StopGrade grade;
    int32_t offset_cm;      // pos_cm - length_cm (+ overrun, - short)
    int32_t time_diff_s;    // (elapsed_ms - target_ms) / 1000
    int32_t stop_bonus_s;
    int32_t time_bonus_s;
    int32_t points;
    bool smooth_bonus;
};

struct GameState {
    Mode mode;
    uint8_t leg_idx;
    uint8_t sky_pref; // Optional cosmetic pref (0=AUTO,1=MORN,2=DAY,3=DUSK,4=NIGHT)

    // Train kinematics (fixed-point integers)
    int32_t pos_cm;
    int32_t pos_rem;        // sub-cm remainder accumulator
    int32_t speed_cms;
    int32_t speed_rem;      // sub-cms remainder accumulator
    uint8_t power;          // 0..5 (N, P1..P5)
    uint8_t brake;          // 0..9 (B0, B1..B8, EB)

    // Timing & score
    int32_t time_left_ms;   // Credit / delay meter (game over <= 0)
    int32_t leg_elapsed_ms;
    int32_t mode_timer_ms;
    int32_t score;
    int32_t best_abs_offset_cm;
    int32_t total_abs_time_err_s;
    int32_t blink_ms;

    // Active track hazards / state
    uint8_t active_limit_kmh;
    int32_t next_limit_dist_m;  // -1 if none ahead
    uint8_t next_limit_kmh;
    int8_t  active_grade;       // permille
    int8_t  active_curve;       // -127..127
    int32_t visual_curve_x10;   // smoothed curve for rendering
    int32_t sky_scroll_x100;    // horizontal skyline parallax offset (px * 100)

    // Signals (max 4 per leg)
    uint8_t signal_aspect[4];
    bool    signal_passed[4];
    int32_t red_hold_ms;

    // Whistles (max 4 per leg)
    bool    whistle_done[4];
    bool    whistle_missed[4];
    int32_t active_whistle_dist_m; // -999 if none near

    // Penalties & comfort
    bool    ats_active;
    int32_t ats_timer_ms;
    bool    harsh_eb_penalized;
    uint8_t max_brake_last_25m;
    bool    departed;

    // Rail joint clack tracking (bogie hits every 25m: 0m & 2.5m)
    int32_t joint_phase_cm;
    uint8_t joint_pair_state; // 0 waiting for 0m, 1 waiting for 2.5m

    // Banner popup
    const char* banner;
    int32_t banner_ms;
    bool banner_bad;

    // Last completed leg result
    LegResult last_result;

    // One-shot audio/haptic events cleared at start of each tick()
    uint32_t events;

    // Helpers
    int32_t speed_kmh() const { return (speed_cms * 36) / 1000; }
    int32_t speed_kmh_x10() const { return (speed_cms * 36) / 100; }
    int32_t dist_rem_cm() const { return get_leg(leg_idx).length_cm - pos_cm; }
    int32_t dist_rem_m() const { return dist_rem_cm() / 100; }
    const char* rank_str() const;
    int32_t next_signal_idx() const;
    int32_t next_signal_dist_m() const;
};

void init_game(GameState& s);
void start_new_run(GameState& s);
void start_leg(GameState& s, uint8_t leg_idx);
void step_game(GameState& s, const Input& in, int32_t dt_ms);

} // namespace ddgo

#endif // DDGO_CORE_H
