"""Analytical vector SDF typography and crisp retro pixel glyph atlases.

Pure Python + NumPy: zero external font files or third-party dependencies,
deterministic across CPU/GPU compositors and background renders.
"""

import hashlib
import math

import bpy
import numpy as np

# High-resolution SDF cell dimensions (2:3 aspect ratio).
SDF_W, SDF_H = 32, 48
# Crisp retro pixel cell dimensions (2:3 aspect ratio).
PIX_W, PIX_H = 16, 24

# Curated character sets ordered from empty/lightest to densest ink.
CHAR_SETS = {
    'EDITORIAL': ' .,:;i1tfLCG08@',
    'STANDARD': ' .:-=+*#%@',
    'MINIMAL': ' .:+xX#',
    'TECHNICAL': ' .-+*/=#@',
    'DETAILED': " .`'^,:;Il!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    'BLOCKS': ' \u2591\u2592\u2593\u2588',
    'DOTS': ' \u00b7\u2022\u25e6\u25cb\u25ce\u25cf',
}

# Four directional contour strokes always appended to every atlas:
# 0: horizontal, 1: vertical, 2: diagonal /, 3: diagonal \
CONTOUR_CHARS = ('\u2500', '\u2502', '\u2571', '\u2572')

# Base stroke half-width in normalized cell width units (cell is [0,1] x [0,1.5]).
_R = 0.064


def _seg(px, py, x0, y0, x1, y1):
    """Exact Euclidean distance from grid (px, py) to segment (x0, y0)-(x1, y1)."""
    vx, vy = x1 - x0, y1 - y0
    wx, wy = px - x0, py - y0
    l2 = vx * vx + vy * vy
    if l2 < 1e-9:
        return np.hypot(wx, wy)
    t = np.clip((wx * vx + wy * vy) / l2, 0.0, 1.0)
    return np.hypot(wx - t * vx, wy - t * vy)


def _arc(px, py, cx, cy, rx, ry, a0_deg, a1_deg, steps=14):
    """Smooth polyline approximation of an elliptical arc (exact capsule segments)."""
    angles = np.linspace(math.radians(a0_deg), math.radians(a1_deg), steps + 1)
    xs = cx + rx * np.cos(angles)
    ys = cy + ry * np.sin(angles)
    d = np.full_like(px, 10.0)
    for i in range(steps):
        d = np.minimum(d, _seg(px, py, xs[i], ys[i], xs[i + 1], ys[i + 1]))
    return d


def _poly(px, py, pts):
    """Distance to connected polyline."""
    d = np.full_like(px, 10.0)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = np.minimum(d, _seg(px, py, x0, y0, x1, y1))
    return d


def _box_sdf(px, py, x0, y0, x1, y1):
    """Signed distance to axis-aligned box (positive inside, negative outside)."""
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    hx, hy = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
    dx = np.abs(px - cx) - hx
    dy = np.abs(py - cy) - hy
    out_d = np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0))
    in_d = np.minimum(np.maximum(dx, dy), 0.0)
    return -(out_d + in_d)


def _disc_sdf(px, py, cx, cy, r):
    """Signed distance to filled circle (positive inside)."""
    return r - np.hypot(px - cx, py - cy)


def _ring_sdf(px, py, cx, cy, r, thickness):
    """Signed distance to circular ring (positive inside)."""
    return thickness - np.abs(np.hypot(px - cx, py - cy) - r)


# Typographic guide constants (cell is x in [0, 1], y in [0, 1.5]):
_B = 0.26   # baseline
_D = 0.09   # descender
_X = 0.88   # x-height
_M = 0.76   # midline
_C = 1.24   # cap height
_L = 0.18   # left edge
_R_ = 0.82  # right edge
_CX = 0.50  # horizontal center


def _glyph_sdf(char, px, py):
    """Return signed distance field (positive inside ink) in normalized cell units."""
    sdf = np.full_like(px, -1.0)
    r = _R

    def stroke(d, radius=r):
        nonlocal sdf
        sdf = np.maximum(sdf, radius - d)

    def seg(x0, y0, x1, y1, radius=r):
        stroke(_seg(px, py, x0, y0, x1, y1), radius)

    def poly(pts, radius=r):
        stroke(_poly(px, py, pts), radius)

    def arc(cx, cy, rx, ry, a0, a1, radius=r, steps=14):
        stroke(_arc(px, py, cx, cy, rx, ry, a0, a1, steps), radius)

    def disc(cx, cy, rad):
        nonlocal sdf
        sdf = np.maximum(sdf, _disc_sdf(px, py, cx, cy, rad))

    def box(x0, y0, x1, y1):
        nonlocal sdf
        sdf = np.maximum(sdf, _box_sdf(px, py, x0, y0, x1, y1))

    # --- Special empty, blocks, dots, and seamless directional contours ---
    if char == ' ':
        return sdf

    if char == '\u2500':  # Horizontal contour ─
        seg(0.0, 0.75, 1.0, 0.75, r * 1.15)
        return sdf
    if char == '\u2502':  # Vertical contour │
        seg(0.5, 0.0, 0.5, 1.5, r * 1.15)
        return sdf
    if char == '\u2571':  # Slash contour ╱
        seg(0.0, 0.0, 1.0, 1.5, r * 1.15)
        return sdf
    if char == '\u2572':  # Backslash contour ╲
        seg(0.0, 1.5, 1.0, 0.0, r * 1.15)
        return sdf

    # Geometric blocks (░▒▓█)
    if char == '\u2591':  # ░ Light shade (25%)
        gx = np.mod(px * 4.0, 1.0)
        gy = np.mod(py * 4.0, 1.0)
        sdf = _disc_sdf(gx, gy, 0.5, 0.5, 0.24) * 0.25
        return sdf
    if char == '\u2592':  # ▒ Medium shade (50%)
        ix = np.floor(px * 4.0).astype(np.int32)
        iy = np.floor(py * 4.0).astype(np.int32)
        gx = np.mod(px * 4.0, 1.0)
        gy = np.mod(py * 4.0, 1.0)
        even = ((ix + iy) & 1) == 0
        d_in = np.minimum(np.minimum(gx, 1.0 - gx), np.minimum(gy, 1.0 - gy)) * 0.25
        return np.where(even, d_in + 0.02, -d_in - 0.02)
    if char == '\u2593':  # ▓ Dark shade (75%)
        gx = np.mod(px * 4.0, 1.0)
        gy = np.mod(py * 4.0, 1.0)
        sdf = -_disc_sdf(gx, gy, 0.5, 0.5, 0.26) * 0.25
        return sdf
    if char == '\u2588':  # █ Full block
        box(0.04, 0.06, 0.96, 1.44)
        return sdf

    # Geometric halftone dots (·•◦○◎●)
    if char == '\u00b7':  # · tiny dot
        disc(_CX, _M, 0.11)
        return sdf
    if char == '\u2022':  # • bullet
        disc(_CX, _M, 0.20)
        return sdf
    if char == '\u25e6':  # ◦ small ring
        sdf = np.maximum(sdf, _ring_sdf(px, py, _CX, _M, 0.23, 0.058))
        return sdf
    if char == '\u25cb':  # ○ large ring
        sdf = np.maximum(sdf, _ring_sdf(px, py, _CX, _M, 0.34, 0.072))
        return sdf
    if char == '\u25ce':  # ◎ bullseye
        sdf = np.maximum(sdf, _ring_sdf(px, py, _CX, _M, 0.36, 0.068))
        disc(_CX, _M, 0.16)
        return sdf
    if char == '\u25cf':  # ● solid circle
        disc(_CX, _M, 0.42)
        return sdf

    # --- Punctuation & Symbols ---
    if char == '.':
        disc(_CX, _B + 0.03, 0.085)
    elif char == ',':
        disc(_CX, _B + 0.05, 0.078)
        arc(_CX - 0.05, _B + 0.02, 0.10, 0.16, -75, 10, r * 0.85, 8)
    elif char == ':':
        disc(_CX, _B + 0.05, 0.082)
        disc(_CX, _X - 0.08, 0.082)
    elif char == ';':
        disc(_CX, _X - 0.08, 0.082)
        disc(_CX, _B + 0.06, 0.078)
        arc(_CX - 0.05, _B + 0.02, 0.10, 0.16, -75, 10, r * 0.85, 8)
    elif char == '!':
        seg(_CX, _C, _CX, _B + 0.28)
        disc(_CX, _B + 0.03, 0.08)
    elif char == '?':
        arc(_CX, _C - 0.20, 0.24, 0.20, -20, 190)
        poly([(_CX + 0.22, _C - 0.26), (_CX, _M - 0.05), (_CX, _B + 0.28)])
        disc(_CX, _B + 0.03, 0.08)
    elif char == "'":
        seg(_CX, _C + 0.02, _CX, _C - 0.24)
    elif char == '"':
        seg(0.36, _C + 0.02, 0.36, _C - 0.22)
        seg(0.64, _C + 0.02, 0.64, _C - 0.22)
    elif char == '`':
        seg(0.40, _C + 0.02, 0.58, _C - 0.18)
    elif char == '^':
        poly([(0.24, _C - 0.28), (_CX, _C + 0.02), (0.76, _C - 0.28)])
    elif char == '~':
        arc(0.34, _M, 0.16, 0.10, 0, 180, r, 10)
        arc(0.66, _M, 0.16, 0.10, 180, 360, r, 10)
    elif char == '-':
        seg(0.24, _M, 0.76, _M)
    elif char == '_':
        seg(0.14, _B - 0.08, 0.86, _B - 0.08)
    elif char == '=':
        seg(0.20, _M + 0.14, 0.80, _M + 0.14)
        seg(0.20, _M - 0.14, 0.80, _M - 0.14)
    elif char == '+':
        seg(0.20, _M, 0.80, _M)
        seg(_CX, _M - 0.30, _CX, _M + 0.30)
    elif char == '*':
        for k in range(3):
            a = math.radians(k * 60 + 30)
            dx, dy = 0.28 * math.cos(a), 0.28 * math.sin(a)
            seg(_CX - dx, _M + 0.06 - dy, _CX + dx, _M + 0.06 + dy, r * 0.92)
    elif char == '/':
        seg(0.24, _B - 0.06, 0.76, _C + 0.06)
    elif char == '\\':
        seg(0.24, _C + 0.06, 0.76, _B - 0.06)
    elif char == '|':
        seg(_CX, _D, _CX, _C + 0.08)
    elif char == '(':
        arc(0.70, _M, 0.32, 0.54, 120, 240)
    elif char == ')':
        arc(0.30, _M, 0.32, 0.54, -60, 60)
    elif char == '[':
        poly([(0.64, _C + 0.04), (0.38, _C + 0.04), (0.38, _B - 0.06), (0.64, _B - 0.06)])
    elif char == ']':
        poly([(0.36, _C + 0.04), (0.62, _C + 0.04), (0.62, _B - 0.06), (0.36, _B - 0.06)])
    elif char == '{':
        arc(0.56, _C - 0.10, 0.14, 0.14, 90, 180)
        seg(0.42, _C - 0.10, 0.42, _M + 0.14)
        arc(0.28, _M + 0.14, 0.14, 0.14, 270, 360)
        arc(0.28, _M - 0.14, 0.14, 0.14, 0, 90)
        seg(0.42, _M - 0.14, 0.42, _B + 0.08)
        arc(0.56, _B + 0.08, 0.14, 0.14, 180, 270)
    elif char == '}':
        arc(0.44, _C - 0.10, 0.14, 0.14, 0, 90)
        seg(0.58, _C - 0.10, 0.58, _M + 0.14)
        arc(0.72, _M + 0.14, 0.14, 0.14, 180, 270)
        arc(0.72, _M - 0.14, 0.14, 0.14, 90, 180)
        seg(0.58, _M - 0.14, 0.58, _B + 0.08)
        arc(0.44, _B + 0.08, 0.14, 0.14, 270, 360)
    elif char == '<':
        poly([(0.74, _M + 0.28), (0.24, _M), (0.74, _M - 0.28)])
    elif char == '>':
        poly([(0.26, _M + 0.28), (0.76, _M), (0.26, _M - 0.28)])
    elif char == '#':
        seg(0.35, _B, 0.43, _C)
        seg(0.57, _B, 0.65, _C)
        seg(0.16, _M + 0.16, 0.84, _M + 0.16)
        seg(0.14, _M - 0.16, 0.82, _M - 0.16)
    elif char == '%':
        seg(0.22, _B, 0.78, _C)
        arc(0.29, _C - 0.16, 0.12, 0.15, 0, 360, r * 0.85, 16)
        arc(0.71, _B + 0.16, 0.12, 0.15, 0, 360, r * 0.85, 16)
    elif char == '$':
        seg(_CX, _D + 0.04, _CX, _C + 0.10, r * 0.88)
        arc(_CX, _C - 0.22, 0.24, 0.18, 15, 270)
        arc(_CX, _B + 0.22, 0.25, 0.20, -165, 90)
    elif char == '&':
        arc(0.46, _C - 0.20, 0.18, 0.18, -30, 270)
        poly([(0.34, _C - 0.34), (0.80, _B)])
        arc(0.42, _B + 0.22, 0.24, 0.22, 110, 330)
        seg(0.62, _B + 0.12, 0.80, _M + 0.04)
    elif char == '@':
        arc(_CX, _M, 0.33, 0.45, -35, 345, r * 0.90, 26)
        arc(0.47, _M, 0.16, 0.21, 0, 360, r * 0.86, 18)
        seg(0.63, _M + 0.19, 0.63, _M - 0.12, r * 0.86)
        arc(0.73, _M - 0.12, 0.10, 0.10, 180, 360, r * 0.84, 10)

    # --- Digits 0-9 ---
    elif char == '0':
        arc(_CX, _M, 0.29, 0.49, 0, 360, r, 24)
        seg(0.32, _B + 0.20, 0.68, _C - 0.20, r * 0.85)
    elif char == '1':
        poly([(0.32, _C - 0.18), (_CX, _C), (_CX, _B)])
        seg(0.28, _B, 0.72, _B)
    elif char == '2':
        arc(_CX, _C - 0.22, 0.26, 0.22, -25, 180)
        poly([(0.74, _C - 0.30), (0.22, _B), (0.80, _B)])
    elif char == '3':
        arc(_CX, _C - 0.23, 0.25, 0.23, -90, 165)
        arc(_CX, _B + 0.25, 0.27, 0.25, -165, 90)
    elif char == '4':
        poly([(0.64, _B), (0.64, _C), (0.20, _M - 0.12), (0.82, _M - 0.12)])
    elif char == '5':
        poly([(0.76, _C), (0.26, _C), (0.24, _M + 0.06)])
        arc(0.48, _B + 0.27, 0.28, 0.27, -155, 115)
    elif char == '6':
        arc(_CX, _M + 0.06, 0.28, 0.44, 30, 200)
        arc(_CX, _B + 0.26, 0.28, 0.26, 0, 360, r, 20)
    elif char == '7':
        poly([(0.20, _C), (0.80, _C), (0.38, _B)])
    elif char == '8':
        arc(_CX, _C - 0.22, 0.24, 0.22, 0, 360, r, 18)
        arc(_CX, _B + 0.26, 0.27, 0.26, 0, 360, r, 20)
    elif char == '9':
        arc(_CX, _C - 0.26, 0.28, 0.26, 0, 360, r, 20)
        arc(_CX, _M - 0.04, 0.28, 0.44, -150, 20)

    # --- Uppercase A-Z ---
    elif char == 'A':
        poly([(_L, _B), (_CX, _C), (_R_, _B)])
        seg(0.28, _M - 0.14, 0.72, _M - 0.14)
    elif char == 'B':
        seg(0.24, _B, 0.24, _C)
        seg(0.24, _C, 0.54, _C)
        seg(0.24, _M + 0.02, 0.56, _M + 0.02)
        seg(0.24, _B, 0.56, _B)
        arc(0.54, _C - 0.23, 0.22, 0.23, -90, 90)
        arc(0.56, _B + 0.26, 0.24, 0.26, -90, 90)
    elif char == 'C':
        arc(0.54, _M, 0.30, 0.49, 40, 320, r, 22)
    elif char == 'D':
        seg(0.24, _B, 0.24, _C)
        seg(0.24, _C, 0.48, _C)
        seg(0.24, _B, 0.48, _B)
        arc(0.48, _M, 0.32, 0.49, -90, 90, r, 18)
    elif char == 'E':
        poly([(0.78, _C), (0.24, _C), (0.24, _B), (0.80, _B)])
        seg(0.24, _M + 0.02, 0.70, _M + 0.02)
    elif char == 'F':
        poly([(0.78, _C), (0.24, _C), (0.24, _B)])
        seg(0.24, _M + 0.02, 0.68, _M + 0.02)
    elif char == 'G':
        arc(0.52, _M, 0.30, 0.49, 40, 350, r, 22)
        poly([(0.54, _M), (0.82, _M), (0.82, _B)])
    elif char == 'H':
        seg(0.22, _B, 0.22, _C)
        seg(0.78, _B, 0.78, _C)
        seg(0.22, _M + 0.02, 0.78, _M + 0.02)
    elif char == 'I':
        seg(_CX, _B, _CX, _C)
        seg(0.28, _C, 0.72, _C)
        seg(0.28, _B, 0.72, _B)
    elif char == 'J':
        seg(0.32, _C, 0.76, _C)
        seg(0.66, _C, 0.66, _B + 0.24)
        arc(0.44, _B + 0.24, 0.22, 0.24, 180, 360)
    elif char == 'K':
        seg(0.24, _B, 0.24, _C)
        seg(0.78, _C, 0.24, _M - 0.04)
        seg(0.42, _M + 0.08, 0.80, _B)
    elif char == 'L':
        poly([(0.24, _C), (0.24, _B), (0.80, _B)])
    elif char == 'M':
        poly([(0.16, _B), (0.16, _C), (_CX, _M - 0.08), (0.84, _C), (0.84, _B)])
    elif char == 'N':
        poly([(0.22, _B), (0.22, _C), (0.78, _B), (0.78, _C)])
    elif char == 'O':
        arc(_CX, _M, 0.31, 0.49, 0, 360, r, 24)
    elif char == 'P':
        seg(0.24, _B, 0.24, _C)
        seg(0.24, _C, 0.56, _C)
        seg(0.24, _M - 0.02, 0.56, _M - 0.02)
        arc(0.56, _C - 0.25, 0.24, 0.25, -90, 90)
    elif char == 'Q':
        arc(_CX, _M, 0.31, 0.49, 0, 360, r, 24)
        seg(0.56, _B + 0.24, 0.84, _B - 0.08)
    elif char == 'R':
        seg(0.24, _B, 0.24, _C)
        seg(0.24, _C, 0.56, _C)
        seg(0.24, _M - 0.02, 0.56, _M - 0.02)
        arc(0.56, _C - 0.25, 0.24, 0.25, -90, 90)
        seg(0.54, _M - 0.02, 0.80, _B)
    elif char == 'S':
        arc(_CX, _C - 0.23, 0.26, 0.23, 20, 270)
        arc(_CX, _B + 0.25, 0.27, 0.25, -160, 90)
    elif char == 'T':
        seg(0.16, _C, 0.84, _C)
        seg(_CX, _C, _CX, _B)
    elif char == 'U':
        seg(0.22, _C, 0.22, _B + 0.28)
        seg(0.78, _C, 0.78, _B + 0.28)
        arc(_CX, _B + 0.28, 0.28, 0.28, 180, 360)
    elif char == 'V':
        poly([(0.18, _C), (_CX, _B), (0.82, _C)])
    elif char == 'W':
        poly([(0.14, _C), (0.30, _B), (_CX, _M + 0.12), (0.70, _B), (0.86, _C)])
    elif char == 'X':
        seg(0.20, _C, 0.80, _B)
        seg(0.80, _C, 0.20, _B)
    elif char == 'Y':
        poly([(0.18, _C), (_CX, _M), (0.82, _C)])
        seg(_CX, _M, _CX, _B)
    elif char == 'Z':
        poly([(0.20, _C), (0.80, _C), (0.20, _B), (0.80, _B)])

    # --- Lowercase a-z ---
    elif char == 'a':
        arc(0.48, _X - 0.16, 0.24, 0.16, 0, 150)
        seg(0.72, _X - 0.16, 0.72, _B)
        arc(0.48, _B + 0.16, 0.24, 0.16, 0, 360, r, 18)
    elif char == 'b':
        seg(0.24, _B, 0.24, _C)
        arc(0.49, 0.57, 0.25, 0.31, -155, 155, r, 20)
    elif char == 'c':
        arc(0.52, 0.57, 0.26, 0.31, 40, 320, r, 18)
    elif char == 'd':
        seg(0.76, _B, 0.76, _C)
        arc(0.51, 0.57, 0.25, 0.31, 25, 335, r, 20)
    elif char == 'e':
        arc(0.50, 0.57, 0.27, 0.31, 0, 320, r, 20)
        seg(0.24, 0.58, 0.77, 0.58)
    elif char == 'f':
        arc(0.62, _C - 0.16, 0.16, 0.16, 20, 180)
        seg(0.46, _C - 0.16, 0.46, _B)
        seg(0.26, _X, 0.74, _X)
    elif char == 'g':
        arc(0.50, 0.58, 0.26, 0.30, 0, 360, r, 20)
        seg(0.76, _X, 0.76, _D + 0.14)
        arc(0.50, _D + 0.14, 0.26, 0.14, 195, 360)
    elif char == 'h':
        seg(0.24, _B, 0.24, _C)
        arc(0.50, _X - 0.22, 0.26, 0.22, 0, 165)
        seg(0.76, _X - 0.22, 0.76, _B)
    elif char == 'i':
        seg(_CX, _B, _CX, _X)
        seg(0.34, _X, _CX, _X)
        seg(0.32, _B, 0.68, _B)
        disc(_CX, _C - 0.04, 0.08)
    elif char == 'j':
        seg(0.56, _X, 0.56, _D + 0.14)
        seg(0.38, _X, 0.56, _X)
        arc(0.40, _D + 0.14, 0.16, 0.14, 190, 360)
        disc(0.56, _C - 0.04, 0.08)
    elif char == 'k':
        seg(0.24, _B, 0.24, _C)
        seg(0.74, _X, 0.26, 0.54)
        seg(0.44, 0.64, 0.78, _B)
    elif char == 'l':
        seg(_CX, _B, _CX, _C)
        seg(0.34, _C, _CX, _C)
        seg(0.32, _B, 0.68, _B)
    elif char == 'm':
        seg(0.16, _B, 0.16, _X)
        arc(0.33, _X - 0.18, 0.17, 0.18, 0, 170)
        seg(0.50, _X - 0.18, 0.50, _B)
        arc(0.67, _X - 0.18, 0.17, 0.18, 0, 170)
        seg(0.84, _X - 0.18, 0.84, _B)
    elif char == 'n':
        seg(0.24, _B, 0.24, _X)
        arc(0.50, _X - 0.22, 0.26, 0.22, 0, 165)
        seg(0.76, _X - 0.22, 0.76, _B)
    elif char == 'o':
        arc(_CX, 0.57, 0.27, 0.31, 0, 360, r, 20)
    elif char == 'p':
        seg(0.24, _D, 0.24, _X)
        arc(0.49, 0.57, 0.25, 0.31, -155, 155, r, 20)
    elif char == 'q':
        seg(0.76, _D, 0.76, _X)
        arc(0.51, 0.57, 0.25, 0.31, 25, 335, r, 20)
    elif char == 'r':
        seg(0.30, _B, 0.30, _X)
        arc(0.54, _X - 0.20, 0.24, 0.20, 20, 165)
    elif char == 's':
        arc(_CX, _X - 0.15, 0.23, 0.15, 20, 270)
        arc(_CX, _B + 0.16, 0.24, 0.16, -160, 90)
    elif char == 't':
        seg(0.46, _C - 0.12, 0.46, _B + 0.16)
        arc(0.62, _B + 0.16, 0.16, 0.16, 180, 340)
        seg(0.26, _X, 0.72, _X)
    elif char == 'u':
        seg(0.24, _X, 0.24, _B + 0.22)
        seg(0.76, _X, 0.76, _B)
        arc(0.50, _B + 0.22, 0.26, 0.22, 180, 350)
    elif char == 'v':
        poly([(0.22, _X), (_CX, _B), (0.78, _X)])
    elif char == 'w':
        poly([(0.14, _X), (0.31, _B), (_CX, 0.72), (0.69, _B), (0.86, _X)])
    elif char == 'x':
        seg(0.22, _X, 0.78, _B)
        seg(0.78, _X, 0.22, _B)
    elif char == 'y':
        poly([(0.22, _X), (_CX, _B + 0.04), (0.78, _X)])
        seg(_CX, _B + 0.04, 0.34, _D)
    elif char == 'z':
        poly([(0.22, _X), (0.78, _X), (0.22, _B), (0.78, _B)])

    return sdf


def _optical_density(char):
    """Approximate visual ink coverage of a character for sorting."""
    if char == ' ':
        return 0.0
    yy, xx = np.mgrid[:24, :16].astype(np.float32)
    px = (xx + 0.5) / 16.0
    py = (yy + 0.5) / 24.0 * 1.5
    sdf = _glyph_sdf(char, px, py)
    return float(np.mean(sdf > 0.0))


def is_supported_char(char):
    return char in ('\u2591', '\u2592', '\u2593', '\u2588', '\u00b7', '\u2022',
                    '\u25e6', '\u25cb', '\u25ce', '\u25cf') or (32 <= ord(char) <= 126)


def character_ramp(settings):
    """Return active fill character ramp (without contour glyphs)."""
    if settings.ascii_charset == 'CUSTOM':
        raw = ''.join(c for c in settings.ascii_custom_chars[:128] if is_supported_char(c))
        chars = raw if raw else CHAR_SETS['EDITORIAL']
        if settings.ascii_sort_density:
            chars = ''.join(sorted(chars, key=_optical_density))
        return chars
    return CHAR_SETS.get(settings.ascii_charset, CHAR_SETS['EDITORIAL'])


def _build_sdf_atlas(characters):
    """Generate a packed 32-bit float OpenEXR SDF atlas for Modern Mono."""
    digest = hashlib.sha256(('SDF2:' + characters).encode('utf-8')).hexdigest()[:16]
    name = f'.ASCII2 SDF {digest}'
    existing = bpy.data.images.get(name)
    if existing is not None and existing.get('ascii_characters') == characters:
        return existing

    w, h = SDF_W, SDF_H
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    px = (xx + 0.5) / w
    py = (yy + 0.5) / h * 1.5

    pixels = np.ones((h, w * len(characters), 4), dtype=np.float32)
    for idx, ch in enumerate(characters):
        sdf = _glyph_sdf(ch, px, py)
        pixels[:, idx * w:(idx + 1) * w, :3] = sdf[:, :, None]

    image = bpy.data.images.new(name, width=w * len(characters), height=h, alpha=True, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.file_format = 'OPEN_EXR'
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image['ascii_render_owned'] = True
    image['ascii_characters'] = characters
    image.pack()
    return image


def _build_pixel_atlas(characters):
    """Generate a crisp 8x12-upscaled-to-16x24 hard-edged retro terminal atlas."""
    digest = hashlib.sha256(('PIX2:' + characters).encode('utf-8')).hexdigest()[:16]
    name = f'.ASCII2 Pixel {digest}'
    existing = bpy.data.images.get(name)
    if existing is not None and existing.get('ascii_characters') == characters:
        return existing

    # Rasterize clean 8x12 bitmap grid (snapped to crisp pixels) then upscale 2x -> 16x24
    gw, gh = 8, 12
    yy, xx = np.mgrid[:gh, :gw].astype(np.float32)
    px = (xx + 0.5) / gw
    py = (yy + 0.5) / gh * 1.5

    w, h = PIX_W, PIX_H
    pixels = np.zeros((h, w * len(characters), 4), dtype=np.float32)
    pixels[:, :, 3] = 1.0

    for idx, ch in enumerate(characters):
        if ch == ' ':
            continue
        if ch in ('\u2591', '\u2592', '\u2593', '\u2588'):
            # Authentic pixel-aligned block shade patterns on 8x12 grid
            iy, ix = np.mgrid[:gh, :gw]
            if ch == '\u2591':
                mask = ((ix % 2 == 0) & (iy % 2 == 0))
            elif ch == '\u2592':
                mask = ((ix + iy) % 2 == 0)
            elif ch == '\u2593':
                mask = ~((ix % 2 == 0) & (iy % 2 == 0))
            else:
                mask = np.ones((gh, gw), dtype=bool)
        else:
            sdf = _glyph_sdf(ch, px, py)
            # Slightly thicker threshold ensures clean unbroken 1-pixel stems at 8x12
            mask = sdf > -0.012
            # Guarantee non-space punctuation stays visible at 8x12
            if not np.any(mask):
                best = np.unravel_index(np.argmax(sdf), sdf.shape)
                mask[best] = True

        # Upscale 2x cleanly for crisp 16x24 atlas texels
        up = np.repeat(np.repeat(mask.astype(np.float32), 2, axis=0), 2, axis=1)
        pixels[:, idx * w:(idx + 1) * w, :3] = up[:, :, None]

    image = bpy.data.images.new(name, width=w * len(characters), height=h, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image['ascii_render_owned'] = True
    image['ascii_characters'] = characters
    image.pack()
    return image


def atlases_for(ramp):
    """Return (sdf_atlas, pixel_atlas) for a given fill character ramp."""
    full_chars = ramp + ''.join(CONTOUR_CHARS)
    return _build_sdf_atlas(full_chars), _build_pixel_atlas(full_chars)
