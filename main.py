#!/usr/bin/env python3
"""Deny Everything - one editorial cartoon, drawn from scratch.

A golden retriever sits proudly, chin up and eyes closed, in the middle of
a sofa cushion that has exploded: torn fabric flaps, a burst seam, a popping
spring and white fluff absolutely everywhere. A speech bubble insists
"NOT ME."

Pure standard library. Shapes are rasterised at 2x and box-downscaled for
anti-aliasing, then written as a PNG with zlib. Deterministic, no network.
Writes entry.png into $MAKEFUN_OUTPUT_DIR (default /output).
"""
import math
import os
import struct
import zlib

S = 2
W = H = 1024
CW, CH = W * S, H * S


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


INK = C("#33231a")
WALL_T = C("#f6dca8")
WALL_B = C("#eebd7d")
FLOOR = C("#96683c")
FLOOR_D = C("#7c522c")
RUG = C("#b84a39")
RUG_D = C("#9c3a2c")
SOFA = C("#2e7d7b")
SOFA_L = C("#3a9791")
SOFA_D = C("#22605e")
SOFA_XD = C("#174644")
FLUFF = C("#fffdf6")
FLUFF_SH = C("#e7ddc9")
GOLD = C("#e8a83e")
GOLD_L = C("#f6c15c")
GOLD_D = C("#c97f22")
CREAM = C("#fbe8c4")
NOSE = C("#402a20")
PINK = C("#e88ca0")
WHITE = C("#ffffff")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _set(self, x, y, col):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            self.px[i:i + 3] = bytes(col)

    def fill_all(self, top, bottom):
        for y in range(CH):
            t = y / CH
            col = bytes(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
            row = col * CW
            self.px[y * CW * 3:(y + 1) * CW * 3] = row

    def rect(self, x0, y0, x1, y1, col):
        x0, y0, x1, y1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
        row = bytes(col) * max(0, x1 - x0)
        for y in range(max(0, y0), min(CH, y1)):
            i = (y * CW + x0) * 3
            self.px[i:i + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, col, outline=None, ow=5):
        if outline is not None:
            self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            if y < 0 or y >= CH:
                continue
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            x0, x1 = max(0, int(cx - dx)), min(CW - 1, int(cx + dx))
            i = (y * CW + x0) * 3
            self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def circle(self, cx, cy, r, col, outline=None, ow=5):
        self.ellipse(cx, cy, r, r, col, outline, ow)

    def capsule(self, x1, y1, x2, y2, r, col):
        x1, y1, x2, y2, r = x1 * S, y1 * S, x2 * S, y2 * S, r * S
        lo_x, hi_x = int(min(x1, x2) - r), int(max(x1, x2) + r)
        lo_y, hi_y = int(min(y1, y2) - r), int(max(y1, y2) + r)
        vx, vy = x2 - x1, y2 - y1
        vv = vx * vx + vy * vy or 1
        for y in range(max(0, lo_y), min(CH - 1, hi_y) + 1):
            for x in range(max(0, lo_x), min(CW - 1, hi_x) + 1):
                t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / vv))
                dx, dy = x - (x1 + t * vx), y - (y1 + t * vy)
                if dx * dx + dy * dy <= r * r:
                    self._set(x, y, col)

    def poly(self, pts, col, outline=None, ow=5):
        P = [(x * S, y * S) for x, y in pts]
        lo_y = max(0, int(min(p[1] for p in P)))
        hi_y = min(CH - 1, int(max(p[1] for p in P)))
        n = len(P)
        for y in range(lo_y, hi_y + 1):
            xs = []
            for i in range(n):
                x1, y1 = P[i]
                x2, y2 = P[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                x0 = max(0, int(xs[k]))
                x1 = min(CW - 1, int(xs[k + 1]))
                if x1 >= x0:
                    i = (y * CW + x0) * 3
                    self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
        if outline is not None:
            for i in range(n):
                a, b = pts[i], pts[(i + 1) % n]
                self.capsule(a[0], a[1], b[0], b[1], ow / 2, outline)

    def rrect(self, x0, y0, x1, y1, r, col, outline=None, ow=5):
        if outline is not None:
            self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
        self.rect(x0 + r, y0, x1 - r, y1, col)
        self.rect(x0, y0 + r, x1, y1 - r, col)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col):
        steps = 40
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], r, col)
            prev = p

    def fluff(self, cx, cy, r):
        """One puff of cushion stuffing: shadowed white cloud blob."""
        for dx, dy, rr in ((-0.55, 0.18, 0.62), (0.55, 0.18, 0.62),
                           (0, -0.28, 0.72), (-0.3, 0.32, 0.55),
                           (0.32, 0.32, 0.55), (0, 0.05, 0.8)):
            self.circle(cx + dx * r, cy + dy * r + 4, rr * r, FLUFF_SH)
        for dx, dy, rr in ((-0.55, 0.18, 0.62), (0.55, 0.18, 0.62),
                           (0, -0.28, 0.72), (-0.3, 0.32, 0.55),
                           (0.32, 0.32, 0.55), (0, 0.05, 0.8)):
            self.circle(cx + dx * r, cy + dy * r, rr * r, FLUFF)


# tiny 5x7 bitmap font, only the glyphs the bubble needs
GLYPHS = {
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, cx, cy, px, col):
    w = len(text) * 6 * px - px
    x = cx - w / 2
    y = cy - 7 * px / 2
    for ch in text:
        glyph = GLYPHS[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] == "1":
                    cv.rect(x + col_i * px, y + row * px,
                            x + (col_i + 1) * px, y + (row + 1) * px, col)
        x += 6 * px


def draw():
    cv = Canvas()
    cv.fill_all(WALL_T, WALL_B)
    # floor + planks
    cv.rect(0, 712, 1024, 1024, FLOOR)
    cv.rect(0, 712, 1024, 724, FLOOR_D)
    for x in range(-200, 1200, 170):
        cv.capsule(x, 1024, x + 90, 724, 3, FLOOR_D)
    # rug
    cv.ellipse(512, 892, 440, 118, RUG_D)
    cv.ellipse(512, 886, 440, 118, RUG)
    cv.ellipse(512, 886, 372, 92, RUG_D)
    cv.ellipse(512, 886, 356, 84, RUG)

    # tilted picture frame, knocked askew by the blast
    cv.poly([(96, 96), (286, 66), (310, 238), (120, 268)], C("#8a5a2b"), INK, 6)
    cv.poly([(118, 112), (272, 88), (290, 224), (136, 248)], C("#fdf3d8"))
    cv.ellipse(204, 176, 44, 36, GOLD)          # portrait of the accused
    cv.ellipse(204, 196, 24, 16, CREAM)
    cv.circle(188, 166, 6, INK)
    cv.circle(220, 166, 6, INK)
    cv.ellipse(204, 190, 10, 7, NOSE)
    cv.ellipse(158, 182, 16, 34, GOLD_D)
    cv.ellipse(250, 182, 16, 34, GOLD_D)

    # sofa back + cushions
    cv.rrect(150, 318, 874, 660, 70, SOFA, INK, 6)
    cv.rrect(196, 356, 492, 612, 48, SOFA_L, SOFA_XD, 5)
    cv.rrect(532, 356, 828, 612, 48, SOFA_L, SOFA_XD, 5)
    # seat base
    cv.rrect(176, 618, 848, 792, 36, SOFA_D, INK, 6)
    # intact left seat cushion
    cv.rrect(216, 592, 486, 700, 34, SOFA_L, INK, 6)
    cv.capsule(240, 646, 462, 646, 4, SOFA_D)
    # exploded right cushion: torn shell
    cv.rrect(514, 592, 812, 700, 34, SOFA_XD, INK, 6)
    # sofa arms
    cv.rrect(104, 478, 238, 792, 56, SOFA, INK, 6)
    cv.rrect(786, 478, 920, 792, 56, SOFA, INK, 6)
    cv.ellipse(171, 520, 58, 40, SOFA_L)
    cv.ellipse(853, 520, 58, 40, SOFA_L)
    # legs
    cv.rect(196, 792, 232, 842, INK)
    cv.rect(792, 792, 828, 842, INK)

    # torn fabric flaps bursting outward from the right cushion
    flaps = [
        [(560, 620), (470, 540), (540, 560), (500, 500), (600, 590)],
        [(700, 600), (720, 480), (760, 560), (830, 500), (790, 620)],
        [(790, 660), (900, 640), (830, 700), (910, 730), (780, 710)],
        [(540, 690), (440, 730), (530, 740), (470, 790), (600, 720)],
    ]
    for f in flaps:
        cv.poly(f, SOFA_L, INK, 6)
        cv.poly([((x + 640) / 2 + (x - 640) * 0.18,
                  (y + 650) / 2 + (y - 650) * 0.18) for x, y in f], CREAM)

    # popping spring, escaped from the cushion
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((838 + 46 * math.sin(t * math.pi * 7), 640 - 150 * t))
    for a, b in zip(pts, pts[1:]):
        cv.capsule(a[0], a[1], b[0], b[1], 6, C("#9aa3ab"))
    cv.circle(838, 478, 13, C("#9aa3ab"), INK, 4)

    # the great mound of fluff the dog has claimed as a throne
    for cx, cy, r in ((470, 668, 95), (600, 652, 110), (716, 672, 88),
                      (540, 700, 100), (668, 706, 92), (402, 706, 66),
                      (780, 716, 60)):
        cv.fluff(cx, cy, r)

    # ---- the golden retriever, sitting proudly ----
    # tail sweeping out to the left, tip buried in fluff
    cv.capsule(420, 680, 300, 730, 34, GOLD_D)
    cv.capsule(420, 672, 306, 718, 30, GOLD)
    cv.fluff(292, 724, 34)
    # haunches
    cv.ellipse(408, 632, 78, 96, GOLD, INK, 6)
    cv.ellipse(640, 632, 78, 96, GOLD, INK, 6)
    # body, upright and regal
    cv.ellipse(524, 556, 138, 168, GOLD, INK, 6)
    cv.ellipse(524, 592, 86, 122, CREAM)        # chest
    # front legs planted straight down, very proper
    cv.rrect(452, 596, 502, 748, 24, GOLD, INK, 6)
    cv.rrect(546, 596, 596, 748, 24, GOLD, INK, 6)
    cv.ellipse(477, 752, 40, 24, GOLD_L, INK, 5)   # paws
    cv.ellipse(571, 752, 40, 24, GOLD_L, INK, 5)
    for px in (462, 482, 556, 576):
        cv.capsule(px, 738, px, 756, 3, GOLD_D)
    # hind paws peeking out sideways
    cv.ellipse(392, 734, 52, 28, GOLD_L, INK, 5)
    cv.ellipse(656, 734, 52, 28, GOLD_L, INK, 5)

    # head, chin up
    cv.ellipse(524, 348, 132, 122, GOLD, INK, 6)
    # floppy ears
    cv.ellipse(406, 362, 48, 86, GOLD_D, INK, 6)
    cv.ellipse(642, 362, 48, 86, GOLD_D, INK, 6)
    cv.ellipse(412, 374, 25, 60, GOLD)
    cv.ellipse(636, 374, 25, 60, GOLD)
    # forehead blaze + muzzle
    cv.ellipse(524, 306, 62, 52, GOLD_L)
    cv.ellipse(524, 420, 78, 58, CREAM, INK, 5)
    cv.ellipse(524, 392, 34, 24, NOSE)
    cv.ellipse(512, 384, 12, 7, C("#7a5a4a"))
    # smug little smirk
    cv.capsule(524, 416, 524, 434, 5, INK)
    cv.arc(500, 428, 26, 18, math.radians(15), math.radians(140), 5, INK)
    cv.arc(548, 428, 26, 18, math.radians(40), math.radians(165), 5, INK)
    # eyes serenely closed: he saw nothing
    cv.arc(462, 340, 30, 20, math.radians(15), math.radians(165), 7, INK)
    cv.arc(586, 340, 30, 20, math.radians(15), math.radians(165), 7, INK)
    # one brow raised in mild offence at the accusation
    cv.arc(586, 306, 34, 16, math.radians(195), math.radians(335), 6, GOLD_D)
    cv.arc(462, 312, 34, 16, math.radians(205), math.radians(345), 6, GOLD_D)
    # blush of innocence
    cv.ellipse(430, 408, 26, 15, PINK)
    cv.ellipse(618, 408, 26, 15, PINK)
    # a puff of fluff worn as a wig, and one on the nose
    cv.fluff(524, 238, 52)
    cv.fluff(458, 262, 34)
    cv.fluff(592, 260, 36)
    cv.fluff(560, 380, 20)

    # stuffing spilling over the front edge of the wrecked cushion
    for cx, cy, r in ((300, 756, 58), (420, 778, 64), (640, 778, 66),
                      (758, 752, 60), (524, 792, 56)):
        cv.fluff(cx, cy, r)
    # a torn flap of cushion fabric draped over the sofa front, jagged hem
    cv.poly([(688, 700), (806, 692), (818, 786), (776, 748), (742, 800),
             (712, 750), (676, 792)], SOFA_L, INK, 6)
    cv.poly([(706, 712), (788, 706), (794, 762), (764, 734), (740, 772),
             (722, 736), (700, 764)], CREAM)

    # fluff everywhere: airborne, on the arms, drifting to the floor
    airborne = ((300, 300, 30), (716, 268, 36), (820, 380, 28),
                (232, 470, 26), (660, 150, 24), (380, 150, 22),
                (880, 560, 30), (150, 640, 28))
    for cx, cy, r in airborne:
        cv.arc(cx - r - 26, cy + 16, 30, 20,
               math.radians(200), math.radians(320), 4, C("#c99a55"))
        cv.fluff(cx, cy, r)
    cv.fluff(171, 486, 40)      # on the left arm
    cv.fluff(853, 486, 40)      # on the right arm
    cv.fluff(330, 620, 36)      # on the innocent cushion
    for cx, cy, r in ((180, 880, 52), (330, 930, 64), (700, 920, 70),
                      (862, 862, 54), (520, 956, 58), (96, 786, 40),
                      (930, 786, 42), (452, 852, 44), (624, 846, 46)):
        cv.fluff(cx, cy, r)
    # stray single puffs
    for cx, cy, r in ((262, 806, 20), (788, 806, 22), (410, 796, 18),
                      (96, 360, 20), (936, 300, 22)):
        cv.fluff(cx, cy, r)

    # speech bubble: the official statement
    cv.poly([(672, 176), (628, 272), (740, 196)], WHITE, INK, 6)
    cv.rrect(596, 44, 980, 200, 56, WHITE, INK, 6)
    draw_text(cv, "NOT ME.", 788, 122, 8, INK)

    return cv


def write_png(cv, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(S):
                base = ((y * S + dy) * CW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    acc[0] += cv.px[i]
                    acc[1] += cv.px[i + 1]
                    acc[2] += cv.px[i + 2]
            n = S * S
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(draw(), os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
