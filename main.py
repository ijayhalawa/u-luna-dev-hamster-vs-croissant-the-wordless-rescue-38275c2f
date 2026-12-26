#!/usr/bin/env python3
"""Hamster vs. Croissant: The Wordless Rescue.

One wordless comedy picture, drawn procedurally with the Python standard
library only: a tiny determined hamster straining to drag an enormous
bakery croissant across a cozy kitchen counter. No text anywhere in the
image. Rendered at 2x and box-downsampled for smooth edges; fully
deterministic (no randomness, no network, no clock).
"""
import math
import os
import struct
import sys
import zlib

W, H = 1024, 768
SS = 2  # supersampling factor


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# Warm storybook palette
INK = C("4a2c1a")        # soft brown outline
WALL_TOP = C("f7e3c3")
WALL_BOT = C("f2cf9f")
TILE_A = C("bfe0d8")
TILE_B = C("eaf4ee")
TILE_LINE = C("9fc6ba")
WOOD = C("c98a52")
WOOD_D = C("a96f3d")
WOOD_L = C("e0aa6e")
SKY = C("a8dcf0")
SKY_D = C("7cc4e8")
SUN = C("ffd94d")
HILL = C("8fce7a")
CURTAIN = C("e2604f")
CURTAIN_D = C("c44a3a")
CRUST = C("e59a35")      # croissant golden
CRUST_L = C("f7bc5e")
CRUST_XL = C("ffd98a")
CRUST_D = C("b96f1e")
CRUST_XD = C("8f5212")
FUR = C("f2a65a")        # hamster orange
FUR_L = C("ffc98a")
CREAM = C("fff3e0")
PINK = C("f49ac1")
PINK_D = C("e06a9b")
RED = C("d64541")
TEAL = C("2e8b8b")
WHITE = C("ffffff")
SHADOW = C("7a4a21")


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def rect(self, x, y, w, h, color, alpha=255):
        for yy in range(int(y), int(y + h)):
            self.span(yy, x, x + w - 1, color, alpha)

    def vgrad(self, x, y, w, h, top, bot):
        for i in range(int(h)):
            t = i / max(1, h - 1)
            col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            self.span(int(y) + i, x, x + w - 1, col)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        if rx <= 0 or ry <= 0:
            return
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def rellipse(self, cx, cy, rx, ry, deg, color, alpha=255):
        """Rotated ellipse (per-pixel; used for modest shapes)."""
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.sqrt(rx * rx + ry * ry)
        for y in range(int(cy - ext), int(cy + ext) + 1):
            if y < 0 or y >= self.h:
                continue
            dy = y - cy
            run = None
            for x in range(int(cx - ext), int(cx + ext) + 1):
                dx = x - cx
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                inside = u * u + v * v <= 1.0
                if inside and run is None:
                    run = x
                elif not inside and run is not None:
                    self.span(y, run, x - 1, color, alpha)
                    run = None
            if run is not None:
                self.span(y, run, int(cx + ext), color, alpha)

    def poly(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if y1 == y2:
                    continue
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        """Elliptical arc stroke, angles in degrees (0=east, 90=south)."""
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 40))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p

    def rrect(self, x, y, w, h, r, color, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, color, alpha)
        self.rect(x, y + r, w, h - 2 * r, color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color, alpha)


def S(v):
    return v * SS


def draw():
    cv = Canvas(W * SS, H * SS)

    def E(cx, cy, rx, ry, col, a=255):
        cv.ellipse(S(cx), S(cy), S(rx), S(ry), col, a)

    def RE(cx, cy, rx, ry, deg, col, a=255):
        cv.rellipse(S(cx), S(cy), S(rx), S(ry), deg, col, a)

    def LN(x1, y1, x2, y2, wdt, col, a=255):
        cv.line(S(x1), S(y1), S(x2), S(y2), S(wdt), col, a)

    def AR(cx, cy, rx, ry, a0, a1, wdt, col, a=255):
        cv.arc(S(cx), S(cy), S(rx), S(ry), a0, a1, S(wdt), col, a)

    def PL(pts, col, a=255):
        cv.poly([(S(x), S(y)) for x, y in pts], col, a)

    def RR(x, y, w, h, r, col, a=255):
        cv.rrect(S(x), S(y), S(w), S(h), S(r), col, a)

    # ---------- wall ----------
    cv.vgrad(0, 0, W * SS, S(512), WALL_TOP, WALL_BOT)
    # backsplash tiles
    tile = 64
    for row in range(3):
        for col_i in range(W // tile + 1):
            x = col_i * tile + (32 if row % 2 else 0) - 32
            y = 320 + row * 64
            RR(x + 3, y + 3, tile - 6, 58, 8,
               TILE_A if (row + col_i) % 2 == 0 else TILE_B)
    cv.rect(0, S(508), W * SS, S(6), TILE_LINE)

    # ---------- window (top left) ----------
    RR(56, 44, 300, 262, 18, INK)
    RR(66, 54, 280, 242, 12, SKY)
    cv.vgrad(S(66), S(54), S(280), S(150), SKY, SKY_D)
    E(282, 108, 34, 34, SUN)
    E(282, 108, 44, 44, SUN, 70)
    for cx, cy, r in ((120, 104, 26), (152, 96, 32), (186, 106, 24),
                       (238, 150, 20), (264, 144, 24)):
        E(cx, cy, r, r * 0.55, WHITE, 235)
    # rolling hills, clipped to the window opening by construction
    PL([(66, 296), (66, 262), (120, 238), (190, 256), (250, 244),
        (346, 268), (346, 296)], HILL)
    PL([(66, 296), (150, 268), (240, 282), (346, 262), (346, 296)],
       C("74bd63"))
    E(120, 252, 7, 12, C("4da653"))   # tiny trees on the hill
    E(292, 258, 6, 10, C("4da653"))
    # window cross frame + sill
    cv.rect(S(198), S(54), S(14), S(242), C("8a5a33"))
    cv.rect(S(66), S(168), S(280), S(14), C("8a5a33"))
    RR(44, 300, 324, 20, 8, C("8a5a33"))
    RR(44, 300, 324, 8, 4, C("a87447"))
    # curtains
    for sx, flip in ((66, 1), (346, -1)):
        PL([(sx, 54), (sx + flip * 58, 54), (sx + flip * 34, 150),
            (sx + flip * 52, 238), (sx, 250)], CURTAIN)
        PL([(sx + flip * 20, 54), (sx + flip * 34, 54),
            (sx + flip * 22, 150), (sx + flip * 32, 232),
            (sx + flip * 16, 240)], CURTAIN_D)
    LN(52, 48, 360, 48, 8, C("8a5a33"))
    E(50, 48, 9, 9, C("8a5a33"))
    E(362, 48, 9, 9, C("8a5a33"))
    # sun rays spilling onto the counter
    PL([(120, 306), (330, 306), (560, 640), (300, 660)], SUN, 36)
    PL([(200, 306), (300, 306), (640, 620), (500, 648)], SUN, 30)

    # ---------- shelf with jars (top right, no labels) ----------
    RR(600, 150, 380, 16, 6, C("8a5a33"))
    RR(600, 150, 380, 6, 3, C("a87447"))
    LN(636, 166, 636, 196, 8, INK)
    LN(944, 166, 944, 196, 8, INK)
    jars = [(648, 92, 52, 58, C("f6d8a8"), C("d64541")),
            (714, 76, 58, 74, C("f9e7c8"), C("2e8b8b")),
            (786, 98, 46, 52, C("e8b06a"), C("e59a35"))]
    for jx, jy, jw, jh, fill, lid in jars:
        RR(jx, jy, jw, jh, 10, INK)
        RR(jx + 4, jy + 4, jw - 8, jh - 8, 8, fill)
        RR(jx - 2, jy - 12, jw + 4, 16, 6, lid)
        LN(jx + 12, jy + 14, jx + 12, jy + jh - 16, 7, WHITE, 150)
    # little potted herb on the shelf
    PL([(872, 150), (884, 112), (928, 112), (940, 150)], C("c65b39"))
    RR(880, 104, 52, 14, 5, C("a84a2e"))
    for dx, dy, r, deg in ((-18, -34, 22, -35), (0, -46, 26, 0),
                           (20, -34, 22, 35), (-8, -24, 18, -15),
                           (12, -22, 18, 18)):
        RE(906 + dx, 104 + dy, r * 0.45, r, deg, C("4da653"))
        RE(906 + dx, 104 + dy, r * 0.28, r * 0.8, deg, C("67c46e"))
    # hanging mugs under the shelf
    for mx, col in ((660, RED), (742, TEAL), (824, C("e8a13a"))):
        LN(mx, 166, mx, 190, 5, INK)
        RR(mx - 24, 190, 48, 42, 9, INK)
        RR(mx - 20, 194, 40, 34, 7, col)
        AR(mx + 26, 211, 13, 13, -80, 80, 7, INK)
        LN(mx - 12, 200, mx - 12, 220, 6, WHITE, 130)

    # ---------- counter ----------
    PL([(0, 512), (1024, 512), (1024, 706), (0, 706)], WOOD)
    PL([(0, 512), (1024, 512), (1024, 540), (0, 540)], WOOD_L)
    for i, gy in enumerate((566, 606, 648, 684)):
        LN(-10, gy, 1034, gy - 6, 3, WOOD_D, 90)
    for gx, gy, ln in ((90, 590, 150), (420, 628, 190), (760, 586, 170),
                       (180, 668, 220), (640, 672, 200)):
        LN(gx, gy, gx + ln, gy - 3, 3, WOOD_D, 70)
    cv.rect(0, S(706), W * SS, S(62), C("8a5a33"))
    cv.rect(0, S(706), W * SS, S(8), C("6f4525"))
    for dx in (150, 512, 874):  # drawer knobs on the counter front
        RR(dx - 130, 718, 260, 40, 10, C("7c4f2a"))
        E(dx, 738, 9, 9, C("e8c07a"))

    # gingham cloth the croissant is being dragged off
    cloth = [(500, 612), (972, 586), (1004, 668), (540, 694)]
    PL([(x, y + 8) for x, y in cloth], SHADOW, 70)
    PL(cloth, WHITE)
    for i in range(7):
        t = i / 6.0
        x_top = 500 + (972 - 500) * t
        x_bot = 540 + (1004 - 540) * t
        LN(x_top, 612 - 26 * t, x_bot, 694 - 26 * t, 26, RED, 90)
    for i in range(3):
        t = i / 2.0
        LN(500 + 40 * t, 612 + 82 * t, 972 + 32 * t, 586 + 82 * t, 22, RED, 90)
    return cv, (E, RE, LN, AR, PL, RR)


def draw_croissant(E, RE, LN, AR, PL, RR):
    """The enormous croissant: overlapping golden segments along a crescent.

    Segment centres ride an elliptical arc; the middle segment is huge and
    the tips taper and curl down, which is what makes it read as a
    croissant rather than a loaf. Width ~560px against the hamster's ~180.
    """
    # soft shadow + drag trail of crumbs behind it (to the right)
    E(716, 656, 300, 40, SHADOW, 90)
    E(716, 650, 270, 34, SHADOW, 70)
    for cx, cy, rx in ((880, 664, 60), (950, 656, 46), (1002, 648, 32)):
        E(cx, cy, rx, 9, C("e8c07a"), 120)
    crumbs = [(896, 640, 9), (930, 662, 7), (962, 636, 6), (990, 660, 8),
              (864, 668, 6), (1010, 640, 5), (918, 626, 5), (978, 622, 5),
              (640, 676, 7), (700, 686, 6), (580, 664, 5), (770, 680, 6)]
    for cx, cy, r in crumbs:
        E(cx, cy, r, r * 0.7, CRUST_D)
        E(cx - r * 0.3, cy - r * 0.3, r * 0.55, r * 0.4, CRUST_L)

    # segment table: (centre x, centre y, rx, ry, tilt degrees)
    segs = [
        (452, 592, 46, 52, 38),    # left tip, curling down
        (500, 530, 68, 82, 26),
        (572, 480, 92, 114, 14),
        (668, 458, 112, 138, 2),   # giant middle
        (772, 470, 100, 124, -12),
        (858, 510, 80, 96, -24),
        (920, 566, 56, 64, -36),   # right tip
        (952, 612, 36, 40, -48),
    ]
    # solid pastry body behind the segments so the croissant sits on the
    # counter as one heavy mass instead of arching hollow over it
    RE(706, 544, 282, 104, -2, INK)
    RE(706, 540, 274, 97, -2, CRUST)
    RE(700, 524, 258, 88, -2, CRUST_L)
    # dark outline pass: every segment slightly larger, behind the fill
    for cx, cy, rx, ry, tilt in segs:
        RE(cx, cy + 4, rx + 7, ry + 7, tilt, INK)
    # golden fill, tips first so the middle overlaps them
    for cx, cy, rx, ry, tilt in segs:
        RE(cx, cy, rx, ry, tilt, CRUST)
        RE(cx - rx * 0.12, cy - ry * 0.16, rx * 0.78, ry * 0.72, tilt, CRUST_L)
        RE(cx - rx * 0.2, cy - ry * 0.34, rx * 0.48, ry * 0.38, tilt, CRUST_XL)
    # toasted underside shading
    for cx, cy, rx, ry, tilt in segs:
        AR(cx, cy, rx * 0.92, ry * 0.92, 32, 132, 13, CRUST_D, 130)
    # segment separation ridges: curved dark lines between segments
    ridges = [(482, 560, 54, 80), (540, 502, 72, 106), (624, 466, 84, 128),
              (724, 462, 88, 130), (818, 488, 78, 112), (894, 536, 60, 84),
              (940, 588, 42, 56)]
    for cx, cy, rx, ry in ridges:
        AR(cx, cy, rx, ry, -58, 104, 8, CRUST_XD, 200)
        AR(cx - 9, cy - 4, rx, ry, -52, 92, 5, CRUST_XL, 150)
    # flaky layer strokes on the big middle segments
    for cx, cy, rx, ry in ((668, 458, 112, 138), (572, 480, 92, 114),
                           (772, 470, 100, 124)):
        for f in (0.72, 0.5):
            AR(cx, cy, rx * f, ry * f, -140, -28, 6, CRUST_D, 110)
            AR(cx, cy, rx * f, ry * f, -132, -36, 3, WHITE, 55)
    # glossy highlights
    RE(628, 372, 52, 20, -18, WHITE, 150)
    RE(742, 384, 36, 14, -12, WHITE, 120)
    RE(540, 402, 30, 12, -22, WHITE, 110)
    # a few loose flakes on top
    for cx, cy, r, deg in ((610, 340, 13, -20), (700, 330, 11, 15),
                           (800, 366, 12, -10), (520, 392, 10, 25)):
        RE(cx, cy, r, r * 0.45, deg, CRUST_L)
        RE(cx, cy, r * 0.6, r * 0.26, deg, CRUST_XL)
    # steam wisps: soft vertical sine strokes, fresh from the bakery
    for sx, phase in ((590, 0.0), (690, 1.6), (790, 3.1)):
        prev = None
        for i in range(25):
            t = i / 24.0
            x = sx + 13 * math.sin(phase + t * 5.2) * (0.4 + t)
            y = 316 - t * 104
            if prev is not None:
                LN(prev[0], prev[1], x, y, 6, WHITE, int(150 * (1 - t) + 30))
            prev = (x, y)


def draw_hamster(E, RE, LN, AR, PL, RR):
    """Tiny hamster leaning away, hauling on a rope tied to the croissant."""
    # skid marks + shadow under braced feet
    E(252, 682, 118, 20, SHADOW, 95)
    for sx in (176, 238):
        LN(sx + 66, 684, sx, 690, 7, C("8a5a33"), 150)
        LN(sx + 56, 694, sx + 4, 698, 5, C("8a5a33"), 110)
    # motion / strain lines behind the hamster
    for y, ln in ((500, 58), (548, 76), (596, 62)):
        LN(96, y, 96 + ln, y, 7, INK, 120)

    # tail
    E(338, 624, 24, 20, INK)
    E(338, 622, 18, 15, FUR_L)
    # body, leaning back (top toward the left, away from the croissant)
    RE(268, 588, 86, 74, 24, INK)
    RE(268, 586, 79, 67, 24, FUR)
    RE(246, 612, 52, 44, 24, CREAM)          # belly
    RE(292, 548, 44, 30, 24, FUR_L, 200)     # back highlight
    # back foot braced flat, front foot digging in with toes
    RE(322, 666, 34, 14, -8, INK)
    RE(322, 664, 28, 10, -8, FUR_L)
    RE(322, 670, 26, 6, -8, PINK)
    RE(198, 670, 36, 14, 10, INK)
    RE(198, 668, 30, 10, 10, FUR_L)
    RE(198, 674, 28, 6, 10, PINK)
    for tx in (172, 186, 200):
        LN(tx, 662, tx - 5, 650, 5, PINK_D)
    # legs
    LN(300, 628, 320, 656, 30, FUR)
    LN(222, 630, 204, 656, 30, FUR)

    # head, low and forward, muzzle pointing left-down with effort
    E(196, 508, 66, 60, INK)
    E(196, 506, 59, 53, FUR)
    E(172, 532, 44, 36, CREAM)               # muzzle / cheek mass
    E(150, 518, 30, 26, CREAM)
    # ear, flattened back with effort
    RE(238, 458, 26, 30, 28, INK)
    RE(238, 458, 20, 24, 28, FUR)
    RE(240, 460, 11, 15, 28, PINK)
    # puffed cheek
    E(168, 540, 30, 24, FUR_L)
    E(150, 548, 17, 12, PINK, 160)           # blush of effort
    # nose + gritted teeth
    E(126, 528, 11, 9, PINK_D)
    E(122, 524, 4, 3, WHITE, 200)
    RR(132, 552, 34, 20, 6, INK)
    RR(135, 555, 28, 14, 4, WHITE)
    LN(149, 555, 149, 569, 3, INK)
    LN(135, 562, 163, 562, 3, INK)
    # squeezed-shut determined eye + angled brow
    AR(188, 500, 17, 13, 15, 165, 7, INK)
    LN(168, 472, 210, 486, 10, INK)
    # whiskers swept back
    for wy, tilt in ((524, -8), (538, 2), (550, 12)):
        LN(138, wy, 84, wy + tilt, 3, INK, 170)
    # sweat drops flying off
    for cx, cy, r, deg in ((128, 452, 11, -30), (168, 428, 13, -12),
                           (216, 424, 10, 14), (104, 492, 9, -42)):
        RE(cx, cy, r * 0.62, r, deg, C("7cc4e8"))
        RE(cx - r * 0.2, cy - r * 0.3, r * 0.26, r * 0.42, deg, WHITE, 220)

    # red harness band across the body, small scarf tails streaming left
    PL([(262, 542), (312, 574), (302, 598), (252, 568)], RED)
    PL([(262, 542), (312, 574), (306, 586), (256, 556)], C("b8352f"))
    E(258, 574, 13, 11, C("b8352f"))  # harness knot where the rope ties on

    # the rope: taut from harness + paws to the croissant's left tip,
    # with a knot and a wrap around the tip segment
    LN(292, 566, 448, 572, 13, INK)
    LN(292, 566, 448, 572, 8, C("d9b380"))
    for t in (0.16, 0.34, 0.52, 0.7, 0.86):
        x = 292 + (448 - 292) * t
        y = 566 + (572 - 566) * t
        LN(x - 5, y - 6, x + 5, y + 6, 4, C("b08d57"))
    AR(452, 592, 42, 48, -60, 170, 8, C("d9b380"))
    AR(452, 592, 42, 48, -60, 170, 3, C("b08d57"))
    E(444, 570, 15, 13, INK)
    E(444, 569, 11, 9, C("d9b380"))
    # paws gripping the rope over the shoulder (fur paws, pink pads)
    LN(258, 584, 316, 558, 30, INK)
    LN(258, 582, 316, 556, 24, FUR)
    E(324, 555, 16, 14, INK)
    E(324, 554, 12, 10, FUR_L)
    E(326, 558, 6, 5, PINK)
    LN(242, 606, 298, 574, 28, INK)
    LN(242, 604, 298, 572, 22, FUR)
    E(304, 571, 14, 12, INK)
    E(304, 570, 10, 8, FUR_L)
    E(306, 574, 5, 4, PINK)
    for px, py in ((324, 555), (304, 571)):
        LN(px - 6, py - 8, px - 6, py + 4, 3, PINK_D)
        LN(px + 2, py - 9, px + 2, py + 4, 3, PINK_D)


def downsample(cv):
    """Box-downsample the 2x canvas to final size, returning RGB rows."""
    w, h, px = cv.w, cv.h, cv.px
    rows = []
    for y in range(H):
        row = bytearray(W * 3)
        base0 = (2 * y) * w * 3
        base1 = (2 * y + 1) * w * 3
        for x in range(W):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            row[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            row[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    if len(png) > 1024 * 1024:
        raise SystemExit("entry.png exceeds the 1 MiB gate")
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    cv, helpers = draw()
    draw_croissant(*helpers)
    draw_hamster(*helpers)
    size = write_png(out, downsample(cv))
    print("wrote %s (%dx%d, %d bytes)" % (out, W, H, size))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
