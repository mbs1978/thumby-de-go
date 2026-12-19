#!/usr/bin/env python3
"""Verify MicroPython ddgo_sim.py parity with C++ ddgo_core.cpp and export PNG previews."""

import os
import re
import struct
import subprocess
import sys
import zlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "thumby-de-go-color"))

import ddgo_sim as sim
import ddgo_gfx as gfx
from ddgo_audio import Feedback


def rgb565_to_rgb888(c):
    r = ((c >> 11) & 0x1F) * 255 // 31
    g = ((c >> 5) & 0x3F) * 255 // 63
    b = (c & 0x1F) * 255 // 31
    return r, g, b


def write_png(path, width, height, rgb_bytes):
    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


class SoftwareFB:
    def __init__(self, w=128, h=128):
        self.w = w
        self.h = h
        self.buf = [0] * (w * h)

    def pixel(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.buf[y * self.w + x] = c

    def hline(self, x, y, w, c):
        if y < 0 or y >= self.h or w <= 0:
            return
        x0 = max(0, x)
        x1 = min(self.w, x + w)
        row = y * self.w
        for xx in range(x0, x1):
            self.buf[row + xx] = c

    def fill_rect(self, x, y, w, h, c):
        if w <= 0 or h <= 0:
            return
        x0 = max(0, x)
        x1 = min(self.w, x + w)
        y0 = max(0, y)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            row = yy * self.w
            for xx in range(x0, x1):
                self.buf[row + xx] = c

    def rect(self, x, y, w, h, c):
        self.hline(x, y, w, c)
        self.hline(x, y + h - 1, w, c)
        for yy in range(y, y + h):
            self.pixel(x, yy, c)
            self.pixel(x + w - 1, yy, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.pixel(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def to_rgb_bytes(self, scale=1):
        out = bytearray(self.w * scale * self.h * scale * 3)
        for y in range(self.h):
            for x in range(self.w):
                r, g, b = rgb565_to_rgb888(self.buf[y * self.w + x])
                for sy in range(scale):
                    base = ((y * scale + sy) * (self.w * scale) + x * scale) * 3
                    for sx in range(scale):
                        i = base + sx * 3
                        out[i] = r
                        out[i + 1] = g
                        out[i + 2] = b
        return bytes(out)


def ppm_to_png_scaled(ppm_path, png_path, scale=4):
    with open(ppm_path, "rb") as f:
        header = f.readline()
        assert header.strip() == b"P6"
        w, h = map(int, f.readline().split())
        assert f.readline().strip() == b"255"
        data = f.read()
    out = bytearray(w * scale * h * scale * 3)
    for y in range(h):
        for x in range(w):
            si = (y * w + x) * 3
            r, g, b = data[si], data[si + 1], data[si + 2]
            for sy in range(scale):
                base = ((y * scale + sy) * (w * scale) + x * scale) * 3
                for sx in range(scale):
                    di = base + sx * 3
                    out[di] = r
                    out[di + 1] = g
                    out[di + 2] = b
    write_png(png_path, w * scale, h * scale, bytes(out))


class MockIO:
    def __init__(self):
        self.last_rumble = 0.0
        self.rumble_hits = 0

    def rumble(self, s):
        self.last_rumble = s
        if s > 0:
            self.rumble_hits += 1


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "out")
    os.makedirs(out_dir, exist_ok=True)

    # 1. Exact parity check against C++ test binary output if provided
    gs = sim.GameState()
    gs.step(a=True)
    for _ in range(30):
        gs.step()
    gs.step(up=True)
    assert gs.power == 0
    for _ in range(5):
        gs.step(left=True)
    for _ in range(4):
        gs.step(up=True)
    gs.step(right=True)
    assert gs.brake == 1 and gs.power == 0
    gs.step(left=True)
    for _ in range(4):
        gs.step(up=True)
    for _ in range(195):
        gs.step()

    py_trace = f"PARITY pos_cm={gs.pos_cm} speed_cms={gs.speed_cms} time_left_ms={gs.time_left_ms} score={gs.score}"
    print("PYTHON:", py_trace)

    cpp_bin = os.path.join(out_dir, "test_cpp")
    if os.path.exists(cpp_bin):
        res = subprocess.run([cpp_bin, out_dir], capture_output=True, text=True, check=True)
        print("CPP:   ", res.stdout.strip().splitlines()[0])
        assert res.stdout.strip().splitlines()[0] == py_trace, "C++ / MicroPython physics parity mismatch!"
        print("PARITY CHECK PASSED (BIT-EXACT)!")
        for name in ("thumby_title", "thumby_driving", "thumby_approach", "thumby_result"):
            ppm = os.path.join(out_dir, name + ".ppm")
            if os.path.exists(ppm):
                ppm_to_png_scaled(ppm, os.path.join(out_dir, name + ".png"), scale=4)

    # 2. Feedback / haptics test
    io = MockIO()
    fb_audio = Feedback(io, None)
    fb_audio.update(sim.EVT_JOINT, False, sim.MODE_DRIVING, 0, 50)
    assert io.rumble_hits >= 1

    # 3. Export 128x128 RGB565 previews (scaled 3x for crisp inspection)
    sfb = SoftwareFB(128, 128)
    title_gs = sim.GameState()
    title_gs.sky_pref = 3  # Sunset title
    gfx.render(sfb, title_gs, rtc_hour=17, rtc_hm="17:42")
    write_png(os.path.join(out_dir, "color_title.png"), 384, 384, sfb.to_rgb_bytes(scale=3))

    # Driving previews across Dusk, Night, Day
    drv_gs = sim.GameState()
    drv_gs.start_new_run()
    for _ in range(30):
        drv_gs.step()
    drv_gs.pos_cm = 28500
    drv_gs.speed_cms = 1680
    drv_gs.power = 3
    drv_gs.brake = 0
    drv_gs.active_curve = 18
    drv_gs.visual_curve_x10 = 160
    drv_gs.active_grade = 8
    drv_gs.leg_elapsed_ms = 22000
    drv_gs.step()

    for pref, hr, hm, fname in (
        (3, 17, "17:42", "color_driving_dusk.png"),
        (4, 21, "21:15", "color_driving_night.png"),
        (2, 13, "13:05", "color_driving_day.png"),
    ):
        drv_gs.sky_pref = pref
        gfx.render(sfb, drv_gs, rtc_hour=hr, rtc_hm=hm)
        write_png(os.path.join(out_dir, fname), 384, 384, sfb.to_rgb_bytes(scale=3))

    # Station approach preview (40m left, platform + 0m board!)
    drv_gs.sky_pref = 1  # Morning
    drv_gs.pos_cm = 96000
    drv_gs.speed_cms = 650
    drv_gs.power = 0
    drv_gs.brake = 3
    drv_gs.whistle_done[0] = True
    drv_gs.whistle_done[1] = True
    drv_gs.signal_passed[0] = True
    drv_gs.signal_passed[1] = True
    drv_gs.step()
    gfx.render(sfb, drv_gs, rtc_hour=7, rtc_hm="07:38")
    write_png(os.path.join(out_dir, "color_approach_morn.png"), 384, 384, sfb.to_rgb_bytes(scale=3))

    # Result screen preview
    drv_gs.pos_cm = 99985
    drv_gs.speed_cms = 0
    drv_gs.departed = True
    drv_gs.brake = 2
    drv_gs.max_brake_last_25m = 2
    drv_gs.leg_elapsed_ms = 62000
    drv_gs.step()
    gfx.render(sfb, drv_gs, rtc_hour=7, rtc_hm="07:39")
    write_png(os.path.join(out_dir, "color_result.png"), 384, 384, sfb.to_rgb_bytes(scale=3))

    print("ALL THUMBY COLOR TESTS & PNG EXPORTS PASSED!")


if __name__ == "__main__":
    main()
