#!/usr/bin/env python3
"""Generate a crisp 64x64 16-bit RGB565 icon.bmp for Thumby De Go Color.

Matches Thumby Color's launcher icon spec:
  - 64 x 64 pixels
  - 16-bit RGB565 (BI_BITFIELDS, BITMAPV5HEADER = 138 bytes + 8192 bytes = 8330 bytes)
  - Bottom-up row order (standard positive BMP height)
"""

import os
import struct
import zlib

W = 64
H = 64


def rgb(r, g, b):
    return (r, g, b)


def to_rgb565(c):
    r, g, b = c
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xF8) >> 3)


def lerp(c0, c1, t):
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


class Canvas:
    def __init__(self, w=W, h=H):
        self.w = w
        self.h = h
        self.px = [[(0, 0, 0)] * w for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def fill_rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, c)

    def hline(self, x0, x1, y, c):
        for xx in range(min(x0, x1), max(x0, x1) + 1):
            self.set(xx, y, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle_fill(self, cx, cy, r, c):
        rr = r * r
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= rr:
                    self.set(cx + dx, cy + dy, c)


def draw_icon():
    cv = Canvas(W, H)

    # 1. Iconic PS1 Densha de GO! sunset sky gradient
    sky_top = rgb(44, 42, 108)
    sky_mid = rgb(168, 76, 104)
    sky_low = rgb(248, 166, 76)
    for y in range(0, 42):
        if y < 20:
            col = lerp(sky_top, sky_mid, y / 19.0)
        else:
            col = lerp(sky_mid, sky_low, (y - 20) / 21.0)
        cv.hline(0, W - 1, y, col)

    # Warm dusk sun behind the train's right shoulder
    cv.circle_fill(48, 22, 7, rgb(255, 224, 128))
    cv.circle_fill(48, 22, 5, rgb(255, 244, 188))

    # Distant Tokyo skyline silhouettes on both sides
    city_col = rgb(40, 32, 62)
    win_col = rgb(255, 214, 118)
    buildings = [
        (0, 26, 9, 16), (8, 20, 7, 22), (14, 30, 8, 12),
        (44, 29, 7, 13), (50, 22, 8, 20), (57, 27, 7, 15),
    ]
    for bx, by, bw, bh in buildings:
        cv.fill_rect(bx, by, bw, bh, city_col)
        for wy in range(by + 3, by + bh - 3, 4):
            for wx in range(bx + 2, bx + bw - 2, 3):
                if ((wx + wy) & 1) == 0:
                    cv.set(wx, wy, win_col)

    # 2. Ground, ballast bed & perspective steel rails
    ground_col = rgb(42, 42, 52)
    ballast_col = rgb(86, 78, 76)
    sleeper_col = rgb(52, 38, 30)
    rail_col = rgb(224, 232, 242)
    cv.fill_rect(0, 42, W, H - 42, ground_col)

    for y in range(42, H):
        t = (y - 42) / 21.0
        hw = int(14 + t * 18)
        cv.hline(32 - hw, 32 + hw, y, ballast_col)

    for sy in (49, 53, 57, 61):
        t = (sy - 42) / 21.0
        hw = int(11 + t * 15)
        cv.fill_rect(32 - hw, sy, hw * 2, 2, sleeper_col)

    # Twin steel rails leading forward
    for off in (0, 1):
        cv.line(21 - off, 46, 11 - off, 63, rail_col)
        cv.line(42 + off, 46, 52 + off, 63, rail_col)

    # 3. Overhead catenary wire
    wire_col = rgb(58, 52, 74)
    cv.line(0, 8, 63, 8, wire_col)
    cv.line(0, 13, 63, 13, wire_col)

    # Pantograph (diamond arms reaching up to wire)
    panto_col = rgb(92, 102, 118)
    panto_hi = rgb(196, 206, 222)
    cv.line(25, 13, 39, 13, panto_hi)   # collector strip
    cv.line(27, 14, 24, 17, panto_col)
    cv.line(37, 14, 40, 17, panto_col)
    cv.line(24, 17, 29, 20, panto_hi)
    cv.line(40, 17, 35, 20, panto_hi)
    cv.fill_rect(26, 19, 12, 2, rgb(70, 78, 92))

    # 4. Hero Yamanote Line Commuter Train (front view, bold silhouette)
    outline = rgb(20, 24, 34)
    steel_hi = rgb(232, 238, 246)
    steel_mid = rgb(196, 206, 218)
    steel_sh = rgb(146, 158, 174)
    yama_green = rgb(126, 198, 42)
    yama_hi = rgb(164, 232, 74)
    yama_sh = rgb(78, 138, 22)
    glass_dark = rgb(22, 34, 52)
    glass_mid = rgb(40, 62, 92)
    glass_glint = rgb(138, 186, 226)

    # Outer cab silhouette with rounded top corners
    cv.fill_rect(18, 19, 28, 29, outline)
    cv.fill_rect(16, 21, 32, 26, outline)
    cv.fill_rect(17, 20, 30, 28, outline)

    # Brushed stainless steel body
    cv.fill_rect(18, 21, 28, 25, steel_mid)
    cv.fill_rect(19, 20, 26, 2, steel_hi)
    cv.fill_rect(18, 22, 3, 24, steel_hi)     # left sunlit edge
    cv.fill_rect(43, 22, 3, 24, steel_sh)     # right shaded edge
    cv.fill_rect(19, 34, 26, 2, steel_hi)     # mid bevel highlight

    # Roof ac pod / forehead strip
    cv.fill_rect(21, 18, 22, 2, steel_mid)
    cv.fill_rect(23, 18, 18, 1, steel_hi)

    # Upper Yamanote green accent trim
    cv.fill_rect(18, 22, 28, 2, yama_green)
    cv.fill_rect(19, 22, 26, 1, yama_hi)

    # Panoramic cab windshield
    cv.fill_rect(20, 25, 24, 10, outline)
    cv.fill_rect(21, 26, 22, 8, glass_dark)
    # Upper-half sky tint reflection
    cv.fill_rect(21, 26, 22, 3, glass_mid)
    # Diagonal specular window glint
    cv.line(23, 33, 29, 26, glass_glint)
    cv.line(24, 33, 30, 26, glass_glint)
    # Center windshield divider pillar
    cv.fill_rect(31, 25, 2, 10, outline)
    # Tiny amber destination sign inside top-center window
    cv.fill_rect(25, 26, 5, 2, rgb(252, 188, 48))

    # Iconic bold Yamanote Line green front belt!
    cv.fill_rect(18, 37, 28, 6, yama_green)
    cv.fill_rect(18, 37, 28, 1, yama_hi)
    cv.fill_rect(18, 42, 28, 1, yama_sh)

    # Front black stripe divider inside green band
    cv.fill_rect(26, 38, 12, 3, rgb(28, 34, 42))
    cv.fill_rect(27, 39, 10, 1, rgb(236, 242, 248))  # subtle front plate bar

    # Twin glowing warm headlights
    glow = rgb(255, 198, 92)
    head = rgb(255, 252, 220)
    for hx in (21, 41):
        cv.fill_rect(hx - 1, 38, 4, 4, glow)
        cv.fill_rect(hx, 39, 2, 2, head)

    # Tiny red marker lights near outer bottom corners
    cv.set(19, 43, rgb(236, 56, 56))
    cv.set(44, 43, rgb(236, 56, 56))

    # Dark skirt / coupler plow at bottom of front face
    cv.fill_rect(19, 44, 26, 4, rgb(44, 48, 58))
    cv.fill_rect(22, 46, 20, 2, rgb(26, 30, 38))
    # Coupler block
    cv.fill_rect(29, 44, 6, 5, rgb(84, 90, 102))
    cv.fill_rect(30, 45, 4, 3, rgb(126, 134, 148))
    cv.fill_rect(28, 48, 8, 2, outline)

    # 5. Subtle bold Yamanote-green outer frame (clean launcher pop!)
    for i in range(W):
        cv.set(i, 0, yama_green)
        cv.set(i, H - 1, yama_green)
        cv.set(i, 1, yama_sh)
        cv.set(i, H - 2, yama_sh)
    for i in range(H):
        cv.set(0, i, yama_green)
        cv.set(W - 1, i, yama_green)
        cv.set(1, i, yama_sh)
        cv.set(W - 2, i, yama_sh)

    # Rounded corner cutout (subtle dark border corners)
    dark_corner = rgb(14, 18, 26)
    for cx, cy in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)):
        cv.set(cx, cy, dark_corner)
    cv.set(1, 1, yama_green)
    cv.set(W - 2, 1, yama_green)
    cv.set(1, H - 2, yama_green)
    cv.set(W - 2, H - 2, yama_green)

    return cv


def write_bmp_rgb565_v5(path, cv):
    """Write 64x64 16-bit RGB565 BMP with BITMAPV5HEADER (138 + 8192 = 8330 bytes)."""
    pixel_bytes = bytearray()
    # Bottom-up row order
    for y in range(cv.h - 1, -1, -1):
        for x in range(cv.w):
            v = to_rgb565(cv.px[y][x])
            pixel_bytes.extend(struct.pack("<H", v))

    offset = 14 + 124
    file_size = offset + len(pixel_bytes)

    file_header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, offset)

    # BITMAPV5HEADER (124 bytes)
    v5_header = struct.pack(
        "<IiiHHIIiiIIIII",
        124,            # bV5Size
        cv.w,           # bV5Width
        cv.h,           # bV5Height (positive = bottom-up)
        1,              # bV5Planes
        16,             # bV5BitCount
        3,              # bV5Compression = BI_BITFIELDS
        len(pixel_bytes),  # bV5SizeImage
        2835,           # bV5XPelsPerMeter (~72 DPI)
        2835,           # bV5YPelsPerMeter
        0,              # bV5ClrUsed
        0,              # bV5ClrImportant
        0xF800,         # bV5RedMask
        0x07E0,         # bV5GreenMask
        0x001F,         # bV5BlueMask
    )
    # AlphaMask (4) + CSType "sRGB" (4) + Endpoints (36) + GammaRGB (12) + Intent (4) + ProfileData (4) + ProfileSize (4) + Reserved (4) = 72 bytes
    v5_tail = struct.pack("<II", 0, 0x73524742) + (b"\x00" * 36) + struct.pack("<IIIIIII", 0, 0, 0, 0, 0, 0, 0)
    assert len(v5_header) + len(v5_tail) == 124

    with open(path, "wb") as f:
        f.write(file_header)
        f.write(v5_header)
        f.write(v5_tail)
        f.write(pixel_bytes)


def write_png_preview(path, cv, scale=6):
    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    # Quantize through RGB565 so preview matches exact hardware colors!
    sw = cv.w * scale
    sh = cv.h * scale
    raw = bytearray()
    for y in range(cv.h):
        row = bytearray([0])
        for x in range(cv.w):
            v = to_rgb565(cv.px[y][x])
            r = ((v >> 11) & 0x1F) * 255 // 31
            g = ((v >> 5) & 0x3F) * 255 // 63
            b = (v & 0x1F) * 255 // 31
            row.extend(bytes((r, g, b)) * scale)
        raw.extend(row * scale)

    ihdr = struct.pack(">IIBBBBB", sw, sh, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    bmp_path = os.path.join(root, "thumby-de-go-color", "icon.bmp")
    png_dir = os.path.join(os.path.dirname(__file__), "out")
    os.makedirs(png_dir, exist_ok=True)
    png_path = os.path.join(png_dir, "icon_preview.png")

    cv = draw_icon()
    write_bmp_rgb565_v5(bmp_path, cv)
    write_png_preview(png_path, cv, scale=6)
    print(f"Wrote {bmp_path} ({os.path.getsize(bmp_path)} bytes)")
    print(f"Wrote {png_path} ({os.path.getsize(png_path)} bytes)")


if __name__ == "__main__":
    main()
