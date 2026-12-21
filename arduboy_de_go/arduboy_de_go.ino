// Arduboy De Go — Arduboy FX & Arduboy Mini (ATmega32u4, 128x64 OLED)
// Built with Arduboy2 + ArduboyTones (runs identically on both FX and Mini!).
//
// Controls (Two-Handle Mascon, interlocked):
//   UP / DOWN     : Power notch (N <-> P5) [requires brake B0]
//   RIGHT / LEFT  : Brake notch (B0 <-> B8 <-> EB) [auto-cuts power to N]
//   A             : Horn (Keiteki) / Confirm
//   B             : Cut power to N (or Pause when in N)

#include <Arduboy2.h>
#include <ArduboyTones.h>
#include "ddgo_core.h"
#include "arduboy_render.h"

Arduboy2Base arduboy;
ArduboyTones sound(arduboy.audio.enabled);
ddgo::GameState game;

// Direct adapter into Arduboy2's built-in 1024-byte sBuffer (zero extra SRAM!)
struct ArduboyCanvas {
    void clear(uint8_t c = 0) {
        if (c) arduboy.fillScreen(WHITE);
        else arduboy.clear();
    }
    void set_px(int x, int y, uint8_t c = 1) {
        arduboy.drawPixel(x, y, c ? WHITE : BLACK);
    }
    void fill_rect(int x, int y, int w, int h, uint8_t c = 1) {
        if (w > 0 && h > 0) arduboy.fillRect(x, y, w, h, c ? WHITE : BLACK);
    }
    void rect(int x, int y, int w, int h, uint8_t c = 1) {
        if (w > 0 && h > 0) arduboy.drawRect(x, y, w, h, c ? WHITE : BLACK);
    }
    void line(int x0, int y0, int x1, int y1, uint8_t c = 1) {
        arduboy.drawLine(x0, y0, x1, y1, c ? WHITE : BLACK);
    }
};

static ArduboyCanvas canvas;

// PROGMEM tone sequences tuned for the ATmega32u4 piezo sweet spot (660-2640 Hz)
static const uint16_t PROGMEM SEQ_DEPART[] = { 1047,110, 1319,110, 1568,110, 2093,210, TONES_END };
static const uint16_t PROGMEM SEQ_GREAT[]  = { 1319,100, 1568,100, 2093,220, TONES_END };
static const uint16_t PROGMEM SEQ_OK[]     = { 1047,100, 1319,150, TONES_END };
static const uint16_t PROGMEM SEQ_PEN[]    = { 660,150, 440,180, TONES_END };
static const uint16_t PROGMEM SEQ_ATS[]    = { 2640,80, 1760,80, TONES_END };
static const uint16_t PROGMEM SEQ_OVER[]   = { 880,180, 659,180, 494,300, TONES_END };

static uint8_t hornPhase = 0;

static void updateAudio(uint32_t events, bool hornHeld) {
    if (events & ddgo::EVT_GAMEOVER)         sound.tones(SEQ_OVER);
    else if (events & ddgo::EVT_STOP_GREAT)  sound.tones(SEQ_GREAT);
    else if (events & ddgo::EVT_DEPART)      sound.tones(SEQ_DEPART);
    else if (events & ddgo::EVT_PENALTY)     sound.tones(SEQ_PEN);
    else if (events & ddgo::EVT_ATS)         sound.tones(SEQ_ATS);
    else if (events & ddgo::EVT_WHISTLE_OK)  sound.tones(SEQ_GREAT);
    else if (events & ddgo::EVT_STOP_OK)     sound.tones(SEQ_OK);
    else if (events & ddgo::EVT_EB_ENGAGE)   sound.tones(SEQ_PEN);
    else if ((events & ddgo::EVT_NOTCH) && !sound.playing()) sound.tone(2200, 45);
    else if ((events & ddgo::EVT_JOINT) && !sound.playing() && !hornHeld) sound.tone(1400, 35);

    if (hornHeld && game.mode == ddgo::MODE_DRIVING && !sound.playing()) {
        hornPhase ^= 1;
        sound.tone(hornPhase ? 1175 : 988, 65);
    }
}

void setup() {
    arduboy.begin();
    arduboy.setFrameRate(20);
    arduboy.audio.on();
    ddgo::init_game(game);
}

void loop() {
    if (!arduboy.nextFrame()) return;

    arduboy.pollButtons();

    ddgo::Input in;
    in.up_pressed    = arduboy.justPressed(UP_BUTTON);
    in.down_pressed  = arduboy.justPressed(DOWN_BUTTON);
    in.left_pressed  = arduboy.justPressed(LEFT_BUTTON);
    in.right_pressed = arduboy.justPressed(RIGHT_BUTTON);
    in.a_pressed     = arduboy.justPressed(A_BUTTON);
    in.b_pressed     = arduboy.justPressed(B_BUTTON);
    in.r_pressed     = false;
    in.menu_pressed  = false;
    in.horn_held     = arduboy.pressed(A_BUTTON);

    ddgo::step_game(game, in, ddgo::FIXED_DT_MS);
    updateAudio(game.events, in.horn_held);

    ddgo::render_arduboy(canvas, game);
    arduboy.display();
}
