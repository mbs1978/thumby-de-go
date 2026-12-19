#ifndef DDGO_FONT3X5_H
#define DDGO_FONT3X5_H

#include <stdint.h>

namespace ddgo {

// Compact 3x5 bitmap font: each row is 3 bits (MSB = left pixel).
// Supports ASCII 32..90 (' '..'Z') plus lowercase mapped to uppercase.
struct Glyph3x5 {
    uint8_t r[5];
};

static inline Glyph3x5 get_glyph3x5(char c) {
    if (c >= 'a' && c <= 'z') c = (char)(c - 32);
    switch (c) {
        case '0': return {{7,5,5,5,7}};
        case '1': return {{2,6,2,2,7}};
        case '2': return {{7,1,7,4,7}};
        case '3': return {{7,1,7,1,7}};
        case '4': return {{5,5,7,1,1}};
        case '5': return {{7,4,7,1,7}};
        case '6': return {{7,4,7,5,7}};
        case '7': return {{7,1,2,2,2}};
        case '8': return {{7,5,7,5,7}};
        case '9': return {{7,5,7,1,7}};
        case 'A': return {{2,5,7,5,5}};
        case 'B': return {{6,5,6,5,6}};
        case 'C': return {{7,4,4,4,7}};
        case 'D': return {{6,5,5,5,6}};
        case 'E': return {{7,4,6,4,7}};
        case 'F': return {{7,4,6,4,4}};
        case 'G': return {{7,4,5,5,7}};
        case 'H': return {{5,5,7,5,5}};
        case 'I': return {{7,2,2,2,7}};
        case 'J': return {{1,1,1,5,7}};
        case 'K': return {{5,5,6,5,5}};
        case 'L': return {{4,4,4,4,7}};
        case 'M': return {{5,7,7,5,5}};
        case 'N': return {{7,5,5,5,5}};
        case 'O': return {{7,5,5,5,7}};
        case 'P': return {{7,5,7,4,4}};
        case 'Q': return {{7,5,5,7,1}};
        case 'R': return {{6,5,6,5,5}};
        case 'S': return {{7,4,7,1,7}};
        case 'T': return {{7,2,2,2,2}};
        case 'U': return {{5,5,5,5,7}};
        case 'V': return {{5,5,5,5,2}};
        case 'W': return {{5,5,7,7,5}};
        case 'X': return {{5,5,2,5,5}};
        case 'Y': return {{5,5,2,2,2}};
        case 'Z': return {{7,1,2,4,7}};
        case ':': return {{0,2,0,2,0}};
        case '.': return {{0,0,0,0,2}};
        case ',': return {{0,0,0,2,4}};
        case '!': return {{2,2,2,0,2}};
        case '-': return {{0,0,7,0,0}};
        case '+': return {{0,2,7,2,0}};
        case '/': return {{1,1,2,4,4}};
        case '<': return {{1,2,4,2,1}};
        case '>': return {{4,2,1,2,4}};
        case '=': return {{0,7,0,7,0}};
        case '[': return {{6,4,4,4,6}};
        case ']': return {{3,1,1,1,3}};
        case '(': return {{2,4,4,4,2}};
        case ')': return {{2,1,1,1,2}};
        case '>'+1: break;
        default:  return {{0,0,0,0,0}};
    }
    return {{0,0,0,0,0}};
}

// Minimal 1-bit canvas interface so thumby_render.h works on both Thumby.h and desktop mock
template <typename T>
static inline void draw_char3x5(T& fb, int x, int y, char c, uint8_t color = 1) {
    Glyph3x5 g = get_glyph3x5(c);
    for (int row = 0; row < 5; ++row) {
        uint8_t bits = g.r[row];
        for (int col = 0; col < 3; ++col) {
            if (bits & (4 >> col)) {
                fb.set_px(x + col, y + row, color);
            }
        }
    }
}

template <typename T>
static inline void draw_text3x5(T& fb, int x, int y, const char* s, uint8_t color = 1) {
    while (*s) {
        draw_char3x5(fb, x, y, *s++, color);
        x += 4;
    }
}

template <typename T>
static inline void draw_text3x5_center(T& fb, int cx, int y, const char* s, uint8_t color = 1) {
    int len = 0;
    while (s[len]) ++len;
    int w = len > 0 ? len * 4 - 1 : 0;
    draw_text3x5(fb, cx - w / 2, y, s, color);
}

} // namespace ddgo

#endif // DDGO_FONT3X5_H
