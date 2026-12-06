#!/usr/bin/env python3
"""news-image-20261206: sum up Sunday 6 December 2026's world news in one image.

Pure standard library. Draws a 1024x1024 flat vector-style editorial poster
into a pixel buffer and writes it as a PNG to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png). Fully deterministic: no randomness, no time,
no network, no fonts from disk -- the glyphs below are drawn from a small
built-in 5x7 bitmap font.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
NAVY_TOP = (7, 13, 36)
NAVY_MID = (16, 34, 74)
NAVY_LOW = (24, 52, 104)
PANEL_BG = (20, 38, 74)
PANEL_EDGE = (46, 74, 122)
WHITE = (255, 255, 255)
INK_SOFT = (199, 211, 232)
INK_MUTE = (143, 163, 196)
RED = (230, 57, 70)
GOLD = (244, 185, 66)
GOLD_DARK = (122, 74, 0)
OCEAN = (42, 111, 194)
LAND = (62, 155, 95)
FLAME = (255, 122, 26)
FLAME_Y = (255, 210, 63)
STEEL = (61, 90, 128)
STEEL_LT = (120, 150, 190)
CHIP = (27, 42, 74)

# ------------------------------------------------------- 5x7 bitmap font
# Each glyph: 7 rows of 5 characters, '#' = ink, '.' = empty.
FONT = {
    "A": (" .###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}


# ------------------------------------------------------------- PNG output
def encode_png(w, h, rgb):
    """Encode raw RGB bytes as a PNG (filter 0 on every row, zlib level 9)."""
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    return png


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def vgrad(self, top, bottom):
        """Vertical gradient, top colour to bottom colour."""
        for y in range(self.h):
            t = y / max(1, self.h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = bytes((r, g, b)) * self.w

    def vgrad_from(self, y0, top, bottom):
        """Repaint rows y0..H-1 with the same vertical gradient."""
        for y in range(y0, self.h):
            t = y / max(1, self.h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = bytes((r, g, b)) * self.w

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rect(self, x, y, w, h, color, t=1):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            if t <= 1:
                self.set(x0, y0, color)
            else:
                self.fill_rect(x0 - t // 2, y0 - t // 2, t, t, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def fill_circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            span = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - span, yy, span * 2 + 1, 1, color)

    def circle(self, cx, cy, r, color, t=1):
        for yy in range(cy - r - t, cy + r + t + 1):
            dy = yy - cy
            for xx in range(cx - r - t, cx + r + t + 1):
                dx = xx - cx
                d = (dx * dx + dy * dy) ** 0.5
                if abs(d - r) <= t / 2.0 + 0.4:
                    self.set(xx, yy, color)

    def fill_poly(self, pts, color):
        """Scanline fill for a simple polygon given as [(x, y), ...]."""
        if not pts:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(int(x0 + (y - y0) * (x1 - x0) / (y1 - y0)))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(xs[i], y, xs[i + 1] - xs[i] + 1, 1, color)


# Punctuation glyphs, same 5x7 grid.
FONT.update({
    ".": (".....", ".....", ".....", ".....", ".....", ".....", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".....", ".##..", ".#..."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ";": (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "'": ("..#..", "..#..", "..#..", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "$": ("..#..", ".####", "#.#.#", ".###.", "..#.#", "####.", "..#.."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"),
    "&": (".##..", "#..#.", "#..#.", ".#...", "#.#.#", "#..#.", ".##.#"),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "/": ("....#", "....#", "...#.", "...#.", "..#..", ".#...", "#...."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    ">": ("#....", ".#...", "..#..", "...#.", "..#..", ".#...", "#...."),
    "<": ("....#", "...#.", "..#..", ".#...", "..#..", "...#.", "....#"),
    "*": (".....", ".#.#.", "..#..", "#####", "..#..", ".#.#.", "....."),
    # Bullet: a solid 3x3 block, used as a separator dot.
    "\u2022": (".....", ".....", ".###.", ".###.", ".###.", ".....", "....."),
})


# -------------------------------------------------------------------- text
def text_width(s, scale):
    """Pixel width of s at the given scale (6 units per glyph, 1 trailing)."""
    if not s:
        return 0
    return len(s) * 6 * scale - scale


def draw_text(cv, x, y, s, scale, color):
    """Draw uppercase text (unknown chars render as space) at (x, y)."""
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "#":
                    cv.fill_rect(cx + col * scale, y + row * scale,
                                 scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_centered(cv, cx, y, s, scale, color):
    draw_text(cv, cx - text_width(s, scale) // 2, y, s, scale, color)


def wrap_text(s, max_w, scale):
    """Greedy word wrap; returns a list of lines fitting max_w pixels."""
    lines = []
    for word in s.split(" "):
        if not lines:
            lines.append(word)
            continue
        trial = lines[-1] + " " + word
        if text_width(trial, scale) <= max_w:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines


# ------------------------------------------------------------ scene pieces
STARS = [
    (60, 170), (150, 210), (240, 168), (330, 250), (410, 170), (500, 230),
    (590, 168), (660, 250), (740, 170), (860, 260), (950, 170), (990, 300),
    (90, 320), (200, 380), (300, 330), (560, 330), (640, 390), (920, 360),
    (40, 250), (980, 230), (700, 320), (130, 300), (470, 190), (830, 320),
]


def sparkle(cv, x, y, r, color):
    cv.fill_rect(x - r, y, 2 * r + 1, 1, color)
    cv.fill_rect(x, y - r, 1, 2 * r + 1, color)
    cv.set(x, y, color)


def draw_stars(cv):
    for i, (x, y) in enumerate(STARS):
        if i % 5 == 0:
            sparkle(cv, x, y, 4, WHITE)
        elif i % 5 == 1:
            sparkle(cv, x, y, 3, INK_SOFT)
        else:
            cv.set(x, y, WHITE)
            cv.set(x + 1, y, INK_SOFT)


def draw_earth(cv):
    """Earth's curve rising across the bottom of the hero, with land/clouds."""
    cx, cy, r = 512, 1420, 1000
    cv.fill_circle(cx, cy, r, OCEAN)
    # Landmasses peeking above the caption bar, like hills on the horizon.
    for (lx, ly, lr) in [(300, 472, 40), (360, 482, 24), (640, 474, 34),
                         (700, 484, 20), (250, 482, 22), (770, 476, 26)]:
        cv.fill_circle(lx, ly, lr, LAND)
    # Cloud streaks, kept near the centre where the arc is highest.
    for (x0, y0, ln) in [(420, 440, 90), (560, 446, 110), (700, 440, 70)]:
        cv.fill_rect(x0, y0, ln, 3, WHITE)
        cv.fill_rect(x0 + 18, y0 + 5, ln // 2, 2, INK_SOFT)


def draw_satellite(cv, x, y):
    """A satellite with solar wings, top right of the hero."""
    # Solar wings.
    cv.fill_rect(x - 118, y - 12, 84, 24, (38, 88, 168))
    cv.fill_rect(x + 34, y - 12, 84, 24, (38, 88, 168))
    for gx in range(x - 118, x - 30, 14):
        cv.fill_rect(gx, y - 12, 2, 24, (120, 170, 230))
    for gx in range(x + 34, x + 122, 14):
        cv.fill_rect(gx, y - 12, 2, 24, (120, 170, 230))
    cv.rect(x - 118, y - 12, 84, 24, STEEL_LT, 2)
    cv.rect(x + 34, y - 12, 84, 24, STEEL_LT, 2)
    # Body.
    cv.fill_rect(x - 34, y - 18, 68, 36, (200, 205, 215))
    cv.rect(x - 34, y - 18, 68, 36, STEEL, 2)
    cv.fill_rect(x - 34, y - 18, 68, 8, GOLD)
    # Dish + antenna.
    cv.fill_circle(x - 8, y + 26, 10, WHITE)
    cv.circle(x - 8, y + 26, 10, STEEL, 2)
    cv.line(x + 20, y - 18, x + 30, y - 34, WHITE, 2)
    cv.fill_circle(x + 30, y - 35, 3, RED)


def draw_missile(cv, x0, y0, x1, y1):
    """Ground-launched missile climbing to the intercept point, with smoke."""
    # Smoke trail: a row of small fading puffs along the path.
    steps = 12
    for i in range(steps):
        t = i / (steps - 1)
        px = int(x0 + (x1 - x0) * t)
        py = int(y0 + (y1 - y0) * t)
        r = 3 + int(3 * (1 - t))
        cv.fill_circle(px, py, r, (210, 216, 228) if i % 2 else (180, 188, 204))
    # Missile body: a dart pointing along the path.
    dx, dy = x1 - x0, y1 - y0
    L = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / L, dy / L
    px, py = -uy, ux  # perpendicular
    nose = (x1, y1)
    tail = (int(x1 - ux * 46), int(y1 - uy * 46))
    left = (int(tail[0] + px * 9), int(tail[1] + py * 9))
    right = (int(tail[0] - px * 9), int(tail[1] - py * 9))
    cv.fill_poly([nose, left, right], WHITE)
    cv.fill_poly([tail, left, right], STEEL_LT)
    # Flame at the tail.
    fx = int(tail[0] - ux * 20)
    fy = int(tail[1] - uy * 20)
    cv.fill_poly([(tail[0] + int(px * 7), tail[1] + int(py * 7)),
                  (fx, fy),
                  (tail[0] - int(px * 7), tail[1] - int(py * 7))], FLAME)
    cv.fill_poly([(tail[0] + int(px * 4), tail[1] + int(py * 4)),
                  (int(tail[0] - ux * 12), int(tail[1] - uy * 12)),
                  (tail[0] - int(px * 4), tail[1] - int(py * 4))], FLAME_Y)


def draw_interceptor(cv, sx, sy, tx, ty):
    """The satellite's shot: a bright streak down to the intercept point."""
    cv.line(sx, sy, tx, ty, (120, 220, 255), 3)
    cv.line(sx, sy, tx, ty, WHITE, 1)
    mx, my = (sx + tx) // 2, (sy + ty) // 2
    cv.fill_poly([(mx, my - 7), (mx + 5, my), (mx, my + 7), (mx - 5, my)],
                 FLAME_Y)
    cv.fill_poly([(mx, my - 4), (mx + 3, my), (mx, my + 4), (mx - 3, my)],
                 WHITE)


def draw_burst(cv, x, y):
    """Starburst explosion at the intercept point."""
    outer = []
    inner = []
    for i in range(12):
        ang = i * 3.141592653589793 / 6
        r = 58 if i % 2 == 0 else 24
        outer.append((int(x + r * math.cos(ang)),
                      int(y + r * math.sin(ang))))
    cv.fill_poly(outer, FLAME)
    for i in range(8):
        ang = i * 3.141592653589793 / 4 + 0.39
        r = 38 if i % 2 == 0 else 16
        inner.append((int(x + r * math.cos(ang)),
                      int(y + r * math.sin(ang))))
    cv.fill_poly(inner, FLAME_Y)
    cv.fill_circle(x, y, 13, WHITE)
    cv.fill_circle(x, y, 6, FLAME_Y)


# ------------------------------------------------------------------- header
def draw_header(cv):
    # Red kicker tag.
    cv.fill_rect(16, 18, 208, 32, RED)
    draw_text(cv, 28, 26, "WORLD NEWS", 3, WHITE)
    # The date, huge.
    draw_text(cv, 16, 58, "DECEMBER 6, 2026", 9, WHITE)
    draw_text(cv, 16, 126, "SUNDAY \u2022 THE WORLD IN ONE PICTURE", 3, INK_SOFT)
    # Small globe at the top right.
    cv.fill_circle(946, 66, 42, OCEAN)
    cv.circle(946, 66, 42, WHITE, 2)
    cv.fill_circle(932, 56, 12, LAND)
    cv.fill_circle(960, 78, 9, LAND)
    cv.line(946, 24, 946, 108, INK_SOFT, 1)
    cv.line(904, 66, 988, 66, INK_SOFT, 1)
    # Gold rule under the header.
    cv.fill_rect(16, 150, 992, 4, GOLD)


def draw_hero(cv):
    draw_stars(cv)
    draw_earth(cv)
    draw_satellite(cv, 800, 205)
    draw_missile(cv, 190, 462, 430, 300)
    draw_interceptor(cv, 770, 222, 430, 300)
    draw_burst(cv, 430, 300)
    # Caption bar across the bottom of the hero.
    cv.fill_rect(0, 464, 1024, 64, (7, 13, 36))
    cv.fill_rect(0, 464, 1024, 3, GOLD)
    draw_text(cv, 16, 476, "CHINA TESTS SATELLITE MISSILE INTERCEPT", 4, WHITE)
    draw_text(cv, 16, 504, "SATELLITE IN ORBIT INTERCEPTS GROUND-LAUNCHED MISSILE",
              3, GOLD)


# -------------------------------------------------------------- panel icons
def icon_fab(cv, cx, y):
    """A chip fab: factory block with lit windows and a crane."""
    cv.fill_rect(cx - 58, y + 18, 116, 52, STEEL)
    cv.rect(cx - 58, y + 18, 116, 52, STEEL_LT, 2)
    cv.fill_rect(cx - 58, y + 18, 116, 8, GOLD)
    for row in range(3):
        for col in range(6):
            cv.fill_rect(cx - 48 + col * 18, y + 34 + row * 11, 10, 6, FLAME_Y)
    cv.line(cx + 66, y + 70, cx + 66, y + 8, INK_SOFT, 2)
    cv.line(cx + 66, y + 8, cx + 96, y + 8, INK_SOFT, 2)
    cv.line(cx + 92, y + 8, cx + 92, y + 22, INK_SOFT, 2)
    cv.fill_rect(cx + 88, y + 22, 8, 8, GOLD)
    cv.fill_rect(cx - 70, y + 70, 140, 3, INK_MUTE)


def icon_chip(cv, cx, y):
    """A processor chip with pins."""
    cv.fill_rect(cx - 30, y + 10, 60, 60, CHIP)
    cv.rect(cx - 30, y + 10, 60, 60, GOLD, 3)
    cv.fill_rect(cx - 14, y + 26, 28, 28, (46, 74, 122))
    cv.rect(cx - 14, y + 26, 28, 28, GOLD, 2)
    for i in range(4):
        off = -21 + i * 14
        cv.fill_rect(cx + off, y + 2, 6, 8, GOLD)
        cv.fill_rect(cx + off, y + 70, 6, 8, GOLD)
        cv.fill_rect(cx - 38, y + 16 + i * 14, 8, 6, GOLD)
        cv.fill_rect(cx + 30, y + 16 + i * 14, 8, 6, GOLD)


def icon_bitcoin(cv, cx, y):
    """A gold coin with a B, and a falling red arrow."""
    cv.fill_circle(cx - 6, y + 42, 32, GOLD)
    cv.circle(cx - 6, y + 42, 32, GOLD_DARK, 2)
    draw_text(cv, cx - 19, y + 24, "B", 5, GOLD_DARK)
    cv.fill_rect(cx + 34, y + 14, 6, 34, RED)
    cv.fill_poly([(cx + 26, y + 44), (cx + 46, y + 44), (cx + 37, y + 60)], RED)


def icon_jet(cv, cx, y):
    """An F-16 over wavy sea, nose down."""
    cv.fill_poly([(cx - 52, y + 34), (cx + 52, y + 26), (cx + 44, y + 36),
                  (cx - 40, y + 44)], (200, 205, 215))
    cv.fill_poly([(cx - 10, y + 26), (cx + 6, y + 12), (cx + 14, y + 28)],
                 STEEL_LT)
    cv.fill_poly([(cx - 28, y + 40), (cx - 6, y + 58), (cx + 2, y + 42)],
                 STEEL_LT)
    cv.fill_poly([(cx + 44, y + 30), (cx + 58, y + 44), (cx + 46, y + 40)],
                 FLAME)
    for i, wy in enumerate((y + 66, y + 72, y + 78)):
        cv.line(cx - 56 + (i % 2) * 8, wy, cx + 56 - (i % 2) * 8, wy,
                (80, 140, 210), 2)


def icon_tunnel(cv, cx, y):
    """A tunnel mouth in a hillside, flames inside, smoke above."""
    cv.fill_circle(cx, y + 92, 62, (52, 74, 58))
    cv.fill_circle(cx, y + 46, 26, (10, 10, 14))
    cv.circle(cx, y + 46, 26, STEEL_LT, 2)
    cv.fill_poly([(cx - 16, y + 66), (cx - 6, y + 34), (cx + 2, y + 66)],
                 FLAME)
    cv.fill_poly([(cx - 2, y + 66), (cx + 8, y + 40), (cx + 16, y + 66)],
                 FLAME_Y)
    cv.fill_circle(cx - 20, y + 4, 5, (180, 188, 204))
    cv.fill_circle(cx - 6, y + 2, 5, (210, 216, 228))
    cv.fill_circle(cx + 10, y + 4, 4, (180, 188, 204))
    # Cut the hill off at the icon zone's bottom edge so it reads as a dome
    # and never touches the caption text below.
    cv.fill_rect(cx - 62, y + 92, 124, 26, PANEL_BG)


def icon_ukraine(cv, cx, y):
    """Ukraine's blue-over-yellow flag with a red falling arrow."""
    cv.fill_rect(cx - 52, y + 14, 104, 24, (42, 111, 194))
    cv.fill_rect(cx - 52, y + 38, 104, 24, FLAME_Y)
    cv.rect(cx - 52, y + 14, 104, 48, WHITE, 2)
    cv.fill_rect(cx + 58, y + 10, 6, 40, RED)
    cv.fill_poly([(cx + 50, y + 46), (cx + 70, y + 46), (cx + 61, y + 62)],
                 RED)


PANELS = [
    (icon_fab, ["TSMC BREAKS", "GROUND ON 5TH", "ARIZONA FAB", "TRUMP ATTENDS"]),
    (icon_chip, ["NVIDIA DELAYS", "10-Q FILING", "WEAK CONTROLS;", "TAIWAN SHIPMENTS"]),
    (icon_bitcoin, ["BITCOIN BELOW", "$42,000", "FIRST TIME IN", "THREE YEARS"]),
    (icon_jet, ["F-16 DOWN OVER", "STRAIT OF HORMUZ", "FRIENDLY FIRE?", "PILOT RESCUED"]),
    (icon_tunnel, ["TUNNEL FIRE IN", "EASTERN CHINA", "26 KILLED ON", "EXPRESSWAY"]),
    (icon_ukraine, ["UKRAINE TOLL:", "600,000+ RUSSIAN", "TROOPS KILLED,", "UK SPY CHIEF"]),
]


def draw_panels(cv):
    x0, y0 = 16, 540
    pw, ph = 322, 179
    gap = 12
    for i, (icon, lines) in enumerate(PANELS):
        col, row = i % 3, i // 3
        px = x0 + col * (pw + gap)
        py = y0 + row * (ph + gap)
        cv.fill_rect(px, py, pw, ph, PANEL_BG)
        cv.rect(px, py, pw, ph, PANEL_EDGE, 2)
        cv.fill_rect(px, py, pw, 4, GOLD)
        icon(cv, px + pw // 2, py + 6)
        ty = py + 92
        for j, line in enumerate(lines):
            color = WHITE if j == 0 else INK_SOFT
            draw_text(cv, px + 14, ty + j * 22, line, 3, color)


# ------------------------------------------------------------------- footer
FOOTER = ("ALSO TODAY: TRUMP WARNS FIRMS NOT BUILDING IN THE U.S. FACE 300% "
          "TARIFFS \u2022 U.S. STOCKS BEGIN 23-HOUR TRADING \u2022 NIDAL HASAN "
          "EXECUTED BY FIRING SQUAD AT FORT HOOD \u2022 SAUDI COALITION DOWNS "
          "HOUTHI MISSILE AIMED AT RIYADH")


def draw_footer(cv):
    cv.fill_rect(16, 934, 992, 74, PANEL_BG)
    cv.rect(16, 934, 992, 74, PANEL_EDGE, 2)
    lines = wrap_text(FOOTER, 992 - 28, 2)
    for i, line in enumerate(lines[:3]):
        draw_text(cv, 30, 944 + i * 19, line, 2, INK_SOFT)


# --------------------------------------------------------------------- main
def build():
    cv = Canvas(W, H)
    cv.vgrad(NAVY_TOP, NAVY_LOW)
    draw_header(cv)
    draw_hero(cv)
    # Keep Earth's ocean inside the hero: repaint the navy gradient below it.
    cv.vgrad_from(528, NAVY_TOP, NAVY_LOW)
    draw_panels(cv)
    draw_footer(cv)
    return encode_png(W, H, bytes(cv.px))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    png = build()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes)" % (path, len(png)))


if __name__ == "__main__":
    main()
