#include <cassert>
#include <cstdio>
#include <cstdint>
#include "../arduboy_de_go/ddgo_core.h"
#include "../arduboy_de_go/arduboy_render.h"

struct MockAB {
    static constexpr int W = ddgo::AB_W;
    static constexpr int H = ddgo::AB_H;
    uint8_t px[W * H];

    void clear(uint8_t c = 0) {
        for (int i = 0; i < W * H; ++i) px[i] = c ? 1 : 0;
    }
    void set_px(int x, int y, uint8_t c = 1) {
        if (x >= 0 && x < W && y >= 0 && y < H) px[y * W + x] = c ? 1 : 0;
    }
    void fill_rect(int x, int y, int w, int h, uint8_t c = 1) {
        for (int dy = 0; dy < h; ++dy)
            for (int dx = 0; dx < w; ++dx) set_px(x + dx, y + dy, c);
    }
    void rect(int x, int y, int w, int h, uint8_t c = 1) {
        for (int dx = 0; dx < w; ++dx) { set_px(x + dx, y, c); set_px(x + dx, y + h - 1, c); }
        for (int dy = 0; dy < h; ++dy) { set_px(x, y + dy, c); set_px(x + w - 1, y + dy, c); }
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
};

static void write_ppm(const char* path, const MockAB& fb) {
    FILE* f = std::fopen(path, "wb");
    assert(f != nullptr);
    std::fprintf(f, "P6\n%d %d\n255\n", MockAB::W, MockAB::H);
    for (int i = 0; i < MockAB::W * MockAB::H; ++i) {
        uint8_t rgb[3] = {
            (uint8_t)(fb.px[i] ? 242 : 8),
            (uint8_t)(fb.px[i] ? 250 : 12),
            (uint8_t)(fb.px[i] ? 255 : 18)
        };
        std::fwrite(rgb, 1, 3, f);
    }
    std::fclose(f);
}

int main(int argc, char** argv) {
    const char* out = (argc > 1) ? argv[1] : ".";
    char p[256];
    ddgo::GameState gs;
    MockAB fb;

    ddgo::init_game(gs);
    assert(gs.active_whistle_dist_m == -999);
    ddgo::render_arduboy(fb, gs);
    std::snprintf(p, sizeof(p), "%s/arduboy_title.ppm", out);
    write_ppm(p, fb);

    // Exact same parity trace as test_cpp / test_color
    ddgo::Input in{};
    in.a_pressed = true;
    ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    for (int i = 0; i < 30; ++i) ddgo::step_game(gs, ddgo::Input{}, ddgo::FIXED_DT_MS);
    for (int i = 0; i < 5; ++i) { in = {}; in.left_pressed = true; ddgo::step_game(gs, in, ddgo::FIXED_DT_MS); }
    for (int i = 0; i < 4; ++i) { in = {}; in.up_pressed = true; ddgo::step_game(gs, in, ddgo::FIXED_DT_MS); }
    in = {}; in.right_pressed = true; ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    assert(gs.brake == 1 && gs.power == 0);
    in = {}; in.left_pressed = true; ddgo::step_game(gs, in, ddgo::FIXED_DT_MS);
    for (int i = 0; i < 4; ++i) { in = {}; in.up_pressed = true; ddgo::step_game(gs, in, ddgo::FIXED_DT_MS); }
    for (int i = 0; i < 195; ++i) ddgo::step_game(gs, ddgo::Input{}, ddgo::FIXED_DT_MS);
    std::printf("PARITY pos_cm=%d speed_cms=%d time_left_ms=%d score=%d\n",
                gs.pos_cm, gs.speed_cms, gs.time_left_ms, gs.score);
    assert(gs.pos_cm == 4919 && gs.speed_cms == 969);

    // Driving frame near whistle + curve + signal
    gs.pos_cm = 28500; gs.speed_cms = 1650; gs.power = 3; gs.brake = 0;
    gs.visual_curve_x10 = 140; gs.leg_elapsed_ms = 22000;
    ddgo::step_game(gs, ddgo::Input{}, ddgo::FIXED_DT_MS);
    ddgo::render_arduboy(fb, gs);
    std::snprintf(p, sizeof(p), "%s/arduboy_driving.ppm", out);
    write_ppm(p, fb);

    // Station approach frame (40m left, platform + 0m board!)
    gs.pos_cm = 96000; gs.speed_cms = 650; gs.power = 0; gs.brake = 3;
    gs.whistle_done[0] = true; gs.whistle_done[1] = true;
    gs.signal_passed[0] = true; gs.signal_passed[1] = true;
    ddgo::step_game(gs, ddgo::Input{}, ddgo::FIXED_DT_MS);
    ddgo::render_arduboy(fb, gs);
    std::snprintf(p, sizeof(p), "%s/arduboy_approach.ppm", out);
    write_ppm(p, fb);

    // Result frame
    gs.pos_cm = 99985; gs.speed_cms = 0; gs.departed = true;
    gs.brake = 2; gs.max_brake_last_25m = 2; gs.leg_elapsed_ms = 62000;
    ddgo::step_game(gs, ddgo::Input{}, ddgo::FIXED_DT_MS);
    assert(gs.mode == ddgo::MODE_RESULT && gs.last_result.grade == ddgo::GRADE_EXCELLENT);
    ddgo::render_arduboy(fb, gs);
    std::snprintf(p, sizeof(p), "%s/arduboy_result.ppm", out);
    write_ppm(p, fb);

    std::printf("ALL ARDUBOY DE GO TESTS PASSED!\n");
    return 0;
}
