#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include "../thumby_de_go/ddgo_core.h"
#include "../thumby_de_go/thumby_render.h"

static void write_ppm_mono(const char* path, const ddgo::MonoCanvas& c) {
    FILE* f = std::fopen(path, "wb");
    assert(f != nullptr);
    std::fprintf(f, "P6\n%d %d\n255\n", ddgo::MonoCanvas::W, ddgo::MonoCanvas::H);
    for (int i = 0; i < ddgo::MonoCanvas::W * ddgo::MonoCanvas::H; ++i) {
        uint8_t v = c.px[i] ? 245 : 10;
        uint8_t rgb[3] = { v, (uint8_t)(c.px[i] ? 250 : 12), (uint8_t)(c.px[i] ? 255 : 16) };
        std::fwrite(rgb, 1, 3, f);
    }
    std::fclose(f);
}

static ddgo::Input no_input() {
    ddgo::Input in{};
    return in;
}

int main(int argc, char** argv) {
    const char* out_dir = (argc > 1) ? argv[1] : ".";
    char path[256];
    ddgo::GameState gs;
    ddgo::MonoCanvas fb;

    // 1. Title frame
    ddgo::init_game(gs);
    assert(gs.mode == ddgo::MODE_TITLE);
    ddgo::render_thumby(fb, gs);
    std::snprintf(path, sizeof(path), "%s/thumby_title.ppm", out_dir);
    write_ppm_mono(path, fb);

    // Verify SSD1306 buffer pack size (72 * 40 / 8 = 360 bytes)
    uint8_t packed[360];
    fb.pack_ssd1306(packed);

    // 2. Start run & interlock test
    ddgo::Input in = no_input();
    in.a_pressed = true;
    ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    assert(gs.mode == ddgo::MODE_DEPART);
    assert(gs.brake == 5 && gs.power == 0);

    // Advance past depart banner
    for (int i = 0; i < 30; ++i) ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    assert(gs.mode == ddgo::MODE_DRIVING);

    // Cannot add power while brake engaged
    in = no_input(); in.up_pressed = true;
    ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    assert(gs.power == 0);

    // Release brake to B0
    for (int i = 0; i < 5; ++i) {
        in = no_input(); in.left_pressed = true;
        ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    }
    assert(gs.brake == 0);

    // Notch up to P4
    for (int i = 0; i < 4; ++i) {
        in = no_input(); in.up_pressed = true;
        ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    }
    assert(gs.power == 4);

    // Applying brake immediately cuts power to N
    in = no_input(); in.right_pressed = true;
    ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    assert(gs.brake == 1 && gs.power == 0);

    // Release brake back to B0 and run deterministic parity trace (200 ticks = 10s)
    in = no_input(); in.left_pressed = true;
    ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    for (int i = 0; i < 4; ++i) {
        in = no_input(); in.up_pressed = true;
        ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    }
    for (int i = 0; i < 195; ++i) {
        ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    }
    std::printf("PARITY pos_cm=%d speed_cms=%d time_left_ms=%d score=%d\n",
                gs.pos_cm, gs.speed_cms, gs.time_left_ms, gs.score);

    // Drive to ~290m (whistle + curve visible) and capture driving frame
    while (gs.pos_cm < 28500 && gs.mode == ddgo::MODE_DRIVING) {
        in = no_input();
        if (gs.speed_kmh() > 62 && gs.power > 0) in.down_pressed = true;
        ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    }
    ddgo::render_thumby(fb, gs);
    std::snprintf(path, sizeof(path), "%s/thumby_driving.ppm", out_dir);
    write_ppm_mono(path, fb);

    // Blow horn inside whistle zone (300m)
    in = no_input(); in.a_pressed = true; in.horn_held = true;
    ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    assert(gs.whistle_done[0]);

    // Test station approach render frame (40m remaining, platform + 0m board)
    gs.pos_cm = 96000;
    gs.speed_cms = 720;
    gs.power = 0;
    gs.brake = 3;
    gs.whistle_done[1] = true;
    gs.signal_passed[0] = true;
    gs.signal_passed[1] = true;
    ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    ddgo::render_thumby(fb, gs);
    std::snprintf(path, sizeof(path), "%s/thumby_approach.ppm", out_dir);
    write_ppm_mono(path, fb);

    // Test EXCELLENT stop grading (±15cm)
    gs.pos_cm = 99985;
    gs.speed_cms = 0;
    gs.departed = true;
    gs.brake = 2;
    gs.max_brake_last_25m = 2;
    gs.leg_elapsed_ms = 62000;
    ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    assert(gs.mode == ddgo::MODE_RESULT);
    assert(gs.last_result.grade == ddgo::GRADE_EXCELLENT);
    assert(gs.last_result.smooth_bonus);
    ddgo::render_thumby(fb, gs);
    std::snprintf(path, sizeof(path), "%s/thumby_result.ppm", out_dir);
    write_ppm_mono(path, fb);

    // Test RED signal clears when stopping before it (Leg 2, 480m)
    ddgo::start_leg(gs, 2);
    for (int i = 0; i < 30; ++i) ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    gs.pos_cm = 45000;
    gs.speed_cms = 0;
    gs.brake = 4;
    ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    assert(gs.signal_aspect[0] == ddgo::SIG_YELLOW);

    // Test blowing red signal deducts 8s
    ddgo::start_leg(gs, 2);
    int32_t before_tl = gs.time_left_ms;
    for (int i = 0; i < 30; ++i) ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    gs.pos_cm = 48100;
    gs.speed_cms = 1200;
    gs.whistle_done[0] = true;
    ddgo::step_game(gs, no_input(), ddgo::FIXED_DT_MS);
    assert(gs.time_left_ms == before_tl - 8000);

    std::printf("ALL C++ TESTS PASSED!\n");
    return 0;
}
