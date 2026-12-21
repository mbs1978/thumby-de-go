// Thumby De Go — Original Thumby (RP2040, 72x40 Monochrome OLED)
// Built with Arduino IDE + TinyCircuits-Thumby-Lib (Thumby.h)
//
// Controls (Two-Handle Mascon, interlocked):
//   UP / DOWN     : Power notch (N <-> P5) [requires brake B0]
//   RIGHT / LEFT  : Brake notch (B0 <-> B8 <-> EB) [auto-cuts power to N]
//   A             : Horn (Keiteki) / Confirm
//   B             : Cut power to N (or Pause when in N)

#include <Thumby.h>
#include <string.h>
#include "ddgo_core.h"
#include "thumby_render.h"

Thumby thumby;
ddgo::GameState game;
ddgo::MonoCanvas canvas;
uint8_t prevButtons = 0;

// Non-blocking piezo tone sequencer
struct NoteStep {
    uint16_t freq;
    uint16_t ms;
};

static const NoteStep* activeSeq = nullptr;
static uint8_t activeSeqLen = 0;
static uint8_t activeSeqIdx = 0;
static int32_t noteTimerMs = 0;
static bool playingHorn = false;
static uint32_t hornPhaseMs = 0;

static const NoteStep SEQ_DEPART[] = { {1047,110},{1319,110},{1568,110},{2093,210} };
static const NoteStep SEQ_GREAT[]  = { {1319,100},{1568,100},{2093,220} };
static const NoteStep SEQ_OK[]     = { {1047,100},{1319,150} };
static const NoteStep SEQ_PEN[]    = { {660,150},{440,180} };
static const NoteStep SEQ_ATS[]    = { {2640,80},{1760,80} };
static const NoteStep SEQ_NOTCH[]  = { {2200,45} };
static const NoteStep SEQ_JOINT[]  = { {1400,35} };
static const NoteStep SEQ_OVER[]   = { {880,180},{659,180},{494,300} };

static void playSeq(const NoteStep* seq, uint8_t len) {
    activeSeq = seq;
    activeSeqLen = len;
    activeSeqIdx = 0;
    noteTimerMs = seq[0].ms;
    if (seq[0].freq > 0) thumby.play(seq[0].freq, 32768);
    else thumby.stopPlay();
}

static void updateAudio(uint32_t events, bool hornHeld, int32_t dtMs) {
    // Priority one-shot events
    if (events & ddgo::EVT_GAMEOVER)      playSeq(SEQ_OVER, 3);
    else if (events & ddgo::EVT_STOP_GREAT) playSeq(SEQ_GREAT, 3);
    else if (events & ddgo::EVT_DEPART)   playSeq(SEQ_DEPART, 4);
    else if (events & ddgo::EVT_PENALTY)  playSeq(SEQ_PEN, 2);
    else if (events & ddgo::EVT_ATS)      playSeq(SEQ_ATS, 2);
    else if (events & ddgo::EVT_WHISTLE_OK) playSeq(SEQ_GREAT, 3);
    else if (events & ddgo::EVT_STOP_OK)  playSeq(SEQ_OK, 2);
    else if (events & ddgo::EVT_EB_ENGAGE) playSeq(SEQ_PEN, 1);
    else if ((events & ddgo::EVT_NOTCH) && !activeSeq) playSeq(SEQ_NOTCH, 1);
    else if ((events & ddgo::EVT_JOINT) && !activeSeq && !hornHeld) playSeq(SEQ_JOINT, 1);

    if (activeSeq) {
        noteTimerMs -= dtMs;
        if (noteTimerMs <= 0) {
            activeSeqIdx++;
            if (activeSeqIdx < activeSeqLen) {
                noteTimerMs = activeSeq[activeSeqIdx].ms;
                uint16_t f = activeSeq[activeSeqIdx].freq;
                if (f > 0) thumby.play(f, 32768);
                else thumby.stopPlay();
            } else {
                activeSeq = nullptr;
                thumby.stopPlay();
            }
        }
        playingHorn = false;
        return;
    }

    // Two-tone Japanese train horn while A is held during driving
    if (hornHeld && game.mode == ddgo::MODE_DRIVING) {
        hornPhaseMs += dtMs;
        uint16_t f = ((hornPhaseMs / 60) & 1) ? 1175 : 988;
        thumby.play(f, 32768);
        playingHorn = true;
    } else if (playingHorn) {
        thumby.stopPlay();
        playingHorn = false;
        hornPhaseMs = 0;
    }
}

static uint8_t pollButtons() {
    uint8_t m = 0;
    if (thumby.isPressed(BUTTON_L)) m |= BUTTON_L;
    if (thumby.isPressed(BUTTON_R)) m |= BUTTON_R;
    if (thumby.isPressed(BUTTON_U)) m |= BUTTON_U;
    if (thumby.isPressed(BUTTON_D)) m |= BUTTON_D;
    if (thumby.isPressed(BUTTON_A)) m |= BUTTON_A;
    if (thumby.isPressed(BUTTON_B)) m |= BUTTON_B;
    return m;
}

static uint32_t lastTickMs = 0;
static uint32_t accumMs = 0;

void setup() {
    thumby.begin();
    ddgo::init_game(game);
    lastTickMs = millis();
}

void loop() {
    uint32_t now = millis();
    uint32_t elapsed = now - lastTickMs;
    if (elapsed > 200) elapsed = 200;
    lastTickMs = now;
    accumMs += elapsed;

    // Sample inputs once per fixed 50ms tick so rapid taps aren't missed
    if (accumMs >= (uint32_t)ddgo::FIXED_DT_MS) {
        accumMs -= ddgo::FIXED_DT_MS;

        uint8_t cur = pollButtons();
        uint8_t edge = (uint8_t)(cur & ~prevButtons);
        prevButtons = cur;

        ddgo::Input in;
        in.up_pressed    = (edge & BUTTON_U) != 0;
        in.down_pressed  = (edge & BUTTON_D) != 0;
        in.left_pressed  = (edge & BUTTON_L) != 0;
        in.right_pressed = (edge & BUTTON_R) != 0;
        in.a_pressed     = (edge & BUTTON_A) != 0;
        in.b_pressed     = (edge & BUTTON_B) != 0;
        in.r_pressed     = false;
        in.menu_pressed  = false;
        in.horn_held     = (cur & BUTTON_A) != 0;

        ddgo::step_game(game, in, ddgo::FIXED_DT_MS);
        updateAudio(game.events, in.horn_held, ddgo::FIXED_DT_MS);

        ddgo::render_thumby(canvas, game);
        uint8_t* dst = thumby.getBuffer();
        canvas.pack_ssd1306(dst);
        thumby.writeBuffer(dst, thumby.getBufferSize());
    }
}
