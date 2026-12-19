#!/usr/bin/env python3
"""Interactive dual-device preview for Thumby De Go & Thumby De Go Color.

Shows Original Thumby (72x40 mono OLED) and Thumby Color (128x128 RGB565)
running the exact shared simulation side by side!

Controls:
  Up / Down     : Power notch (N <-> P5) [release brake first]
  Right / Left  : Brake notch (B0 <-> B8 <-> EB) [cuts power to N]
  A or Space    : Horn (Keiteki) / Confirm
  B or N        : Cut power to N / Cycle Sky Palette on title
  R             : Toggle Emergency Brake (EB)
  P or Esc      : Pause / Resume
"""

import datetime
import os
import sys
import tkinter as tk

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "thumby-de-go-color"))

import ddgo_sim as sim
import ddgo_gfx as gfx
from test_color import SoftwareFB, rgb565_to_rgb888


def _draw_mono_preview(canvas, st, scale=5):
    """Compact mirror of thumby_de_go/thumby_render.h layout inside Tkinter."""
    w, h = 72, 40
    img = tk.PhotoImage(width=w * scale, height=h * scale)
    # Render using exact same layout proportions via ddgo_gfx 3x5 font
    fb = [[0] * w for _ in range(h)]

    def px(x, y, c=1):
        if 0 <= x < w and 0 <= y < h:
            fb[y][x] = 1 if c else 0

    def fill(x, y, rw, rh, c=1):
        for dy in range(rh):
            for dx in range(rw):
                px(x + dx, y + dy, c)

    def line(x0, y0, x1, y1, c=1):
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            px(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def text(x, y, s, c=1):
        cx = x
        for ch in s.upper():
            g = gfx._FONT3X5.get(ch)
            if g:
                for r in range(5):
                    for col in range(3):
                        if g[r] & (4 >> col):
                            px(cx + col, y + r, c)
            cx += 4

    def text_c(cx, y, s, c=1):
        tw = len(s) * 4 - 1 if s else 0
        text(cx - tw // 2, y, s, c)

    if st.mode == sim.MODE_TITLE:
        line(0, 39, 30, 21)
        line(71, 39, 42, 21)
        fill(2, 2, 68, 9, 1)
        text_c(36, 4, "THUMBY DE GO", 0)
        text_c(36, 13, "YAMANOTE 72X40", 1)
        if st.blink_ms < 650:
            text_c(36, 30, "A: DEPART!", 1)
    elif st.mode == sim.MODE_RESULT:
        names = ("EXCELLENT!", "GREAT!", "GOOD", "OK", "OFF STOP", "OVERRUN!")
        r = st.last_result
        fill(0, 0, 72, 8, 1)
        text_c(36, 1, names[r["grade"]], 0)
        text_c(36, 10, st.leg()["to"], 1)
        ac = abs(r["offset_cm"])
        text_c(36, 17, "POS %s%d.%dM" % ("-" if r["offset_cm"] < 0 else "+", ac // 100, (ac % 100) // 10), 1)
        text_c(36, 24, "TIM %+dS %+dS" % (r["time_diff_s"], r["stop_bonus_s"] + r["time_bonus_s"]), 1)
        text_c(36, 33, "A: NEXT" if st.mode_timer_ms <= 0 else "SCR %d" % st.score, 1)
    elif st.mode in (sim.MODE_GAMEOVER, sim.MODE_CLEAR):
        cl = st.mode == sim.MODE_CLEAR
        fill(0, 0, 72, 8, 1)
        text_c(36, 1, "LINE CLEAR!" if cl else "DELAY OVER", 0)
        text_c(36, 12, "SCORE %d" % st.score, 1)
        text_c(36, 20, ("RANK: " + st.rank_str()) if cl else st.leg()["to"], 1)
        text_c(36, 31, "A: RETRY", 1)
    else:
        hy, by = 14, 31
        vp = 36 + st.visual_curve_x10 // 28
        line(0, hy, 71, hy)
        for seg in range(6):
            p0, p1 = seg * 100 // 6, (seg + 1) * 100 // 6
            y0 = hy + seg * (by - hy) // 6
            y1 = hy + (seg + 1) * (by - hy) // 6
            c0 = vp + (36 - vp) * p0 // 100
            c1 = vp + (36 - vp) * p1 // 100
            line(c0 - (2 + p0 * 19 // 100), y0, c1 - (2 + p1 * 19 // 100), y1)
            line(c0 + (2 + p0 * 19 // 100), y0, c1 + (2 + p1 * 19 // 100), y1)
        phase = (st.pos_cm // 20) % 10
        for k in range(5):
            t = k * 10 + (10 - phase)
            y = hy + (t * t * (by - hy)) // 2500
            if hy < y <= by and k % 2 == 0:
                pct = (y - hy) * 100 // (by - hy)
                cx = vp + (36 - vp) * pct // 100
                hw = 2 + pct * 21 // 100
                line(cx - hw, y, cx + hw, y)
        fill(0, 0, 72, 8, 0)
        line(0, 7, 71, 7)
        text(1, 1, "%02d" % st.speed_kmh(), 1)
        text(12, 1, "L%d" % st.active_limit_kmh, 1)
        nstr = "EB" if st.brake == 9 else ("B%d" % st.brake if st.brake > 0 else ("P%d" % st.power if st.power > 0 else "N"))
        text(31, 1, nstr, 1)
        text(59, 1, "%02dS" % max(0, (st.time_left_ms + 999) // 1000), 1)
        fill(0, 32, 72, 8, 0)
        line(0, 32, 71, 32)
        rem_cm = st.dist_rem_cm()
        dstr = ("%d.%dM" % (rem_cm // 100, abs(rem_cm) % 100 // 10)) if abs(rem_cm) < 10000 else ("%dM" % (rem_cm // 100))
        text(1, 34, dstr, 1)
        text(47, 34, st.leg()["to"][:6], 1)
        if st.banner and st.banner_ms > 0:
            bw = len(st.banner) * 4 + 3
            fill(36 - bw // 2, 18, bw, 8, 1 if st.banner_bad else 0)
            text_c(36, 20, st.banner, 0 if st.banner_bad else 1)

    rows = []
    for y in range(h):
        line_str = " ".join("#f0f6ff" if fb[y][x] else "#0a0e14" for x in range(w) for _ in range(scale))
        row = "{" + line_str + "}"
        for _ in range(scale):
            rows.append(row)
    img.put(" ".join(rows))
    canvas.itemconfig(canvas.img_id, image=img)
    canvas.img_ref = img


def main():
    root = tk.Tk()
    root.title("Thumby De Go & Thumby De Go Color — Preview")
    root.configure(bg="#141820")

    state = sim.GameState()
    sfb = SoftwareFB(128, 128)
    pending = {"up": False, "down": False, "left": False, "right": False, "a": False, "b": False, "r": False, "menu": False}
    horn_held = {"v": False}

    frame = tk.Frame(root, bg="#141820", padx=16, pady=12)
    frame.pack()

    tk.Label(frame, text="Thumby De Go Color (128×128 RGB565)", fg="#7ec62a", bg="#141820", font=("monospace", 11, "bold")).grid(row=0, column=0, pady=(0, 6))
    tk.Label(frame, text="Thumby De Go (72×40 OLED)", fg="#e6eef8", bg="#141820", font=("monospace", 11, "bold")).grid(row=0, column=1, padx=(20, 0), pady=(0, 6))

    c_scale = 4
    color_img = tk.PhotoImage(width=128 * c_scale, height=128 * c_scale)
    color_canvas = tk.Canvas(frame, width=128 * c_scale, height=128 * c_scale, bg="#000", highlightthickness=2, highlightbackground="#3a4252")
    color_canvas.img_id = color_canvas.create_image(0, 0, anchor="nw", image=color_img)
    color_canvas.grid(row=1, column=0)

    m_scale = 5
    mono_img = tk.PhotoImage(width=72 * m_scale, height=40 * m_scale)
    mono_canvas = tk.Canvas(frame, width=72 * m_scale, height=40 * m_scale, bg="#000", highlightthickness=2, highlightbackground="#3a4252")
    mono_canvas.img_id = mono_canvas.create_image(0, 0, anchor="nw", image=mono_img)
    mono_canvas.grid(row=1, column=1, padx=(20, 0))

    info = tk.Label(
        frame,
        text="UP/DN: Power (release brake first)   LEFT/RIGHT: Brake (B0..B8..EB)   A/SPACE: Horn / Start   B: N / Sky   R: EB   P: Pause",
        fg="#9aa6ba",
        bg="#141820",
        font=("monospace", 9),
    )
    info.grid(row=2, column=0, columnspan=2, pady=(12, 0))

    def on_key(ev):
        k = ev.keysym.lower()
        if k == "up": pending["up"] = True
        elif k == "down": pending["down"] = True
        elif k == "left": pending["left"] = True
        elif k == "right": pending["right"] = True
        elif k in ("a", "space", "return"):
            pending["a"] = True
            horn_held["v"] = True
        elif k in ("b", "n"): pending["b"] = True
        elif k == "r": pending["r"] = True
        elif k in ("p", "escape"): pending["menu"] = True

    def on_release(ev):
        if ev.keysym.lower() in ("a", "space", "return"):
            horn_held["v"] = False

    root.bind("<KeyPress>", on_key)
    root.bind("<KeyRelease>", on_release)

    def tick():
        state.step(
            up=pending["up"], down=pending["down"],
            left=pending["left"], right=pending["right"],
            a=pending["a"], b=pending["b"],
            r=pending["r"], menu=pending["menu"],
            horn_held=horn_held["v"], dt_ms=sim.FIXED_DT_MS,
        )
        for k in pending:
            pending[k] = False

        now = datetime.datetime.now()
        gfx.render(sfb, state, rtc_hour=now.hour, rtc_hm=now.strftime("%H:%M"))
        hex_cache = {}
        rows = []
        for y in range(128):
            row_px = []
            for x in range(128):
                c = sfb.buf[y * 128 + x]
                hx = hex_cache.get(c)
                if hx is None:
                    r, g, b = rgb565_to_rgb888(c)
                    hx = f"#{r:02x}{g:02x}{b:02x}"
                    hex_cache[c] = hx
                row_px.extend([hx] * c_scale)
            rstr = "{" + " ".join(row_px) + "}"
            rows.extend([rstr] * c_scale)
        color_img.put(" ".join(rows))

        _draw_mono_preview(mono_canvas, state, scale=m_scale)
        root.after(sim.FIXED_DT_MS, tick)

    tick()
    root.mainloop()


if __name__ == "__main__":
    main()
