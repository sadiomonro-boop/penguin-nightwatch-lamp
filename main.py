"""The Penguin on the Night Shift at the Tiny Lighthouse.

A stdlib-only picture program: it draws one 1024x1024 storybook scene
(a sleepy penguin keeping a barely-taller-than-him lighthouse lit for
drowsy boats) into a supersampled span buffer, box-downsamples it and
writes /output/entry.png with a hand-rolled PNG encoder.  No imports
beyond math, os, struct and zlib; no network, no site-packages.
"""

import math
import os
import struct
import zlib

W = 1024
SS = 2                      # supersample factor for smooth edges
SW = W * SS

# ---------------------------------------------------------------- palette
SKY_TOP = (10, 18, 48)
SKY_LOW = (27, 58, 95)
SEA_TOP = (13, 66, 84)
SEA_LOW = (6, 38, 56)
MOON = (250, 238, 198)
MOON_SHADE = (232, 214, 168)
STAR = (220, 232, 255)
ROCK = (38, 48, 72)
ROCK_DARK = (26, 34, 54)
ROCK_LIT = (64, 78, 104)
TOWER_RED = (206, 64, 58)
TOWER_CREAM = (246, 236, 214)
ROOF = (150, 44, 48)
LAMP_GLASS = (255, 196, 92)
LAMP_CORE = (255, 244, 196)
BEAM = (255, 205, 110)
INK = (16, 24, 44)          # penguin back / outlines
INK_SOFT = (34, 46, 74)
BELLY = (250, 246, 238)
BEAK = (245, 158, 52)
CHEEK = (248, 150, 140)
CAP_RED = (214, 70, 66)
CAP_CREAM = (250, 240, 220)
SCARF = (38, 150, 150)
SCARF_DARK = (26, 116, 120)
MUG = (214, 70, 66)
COCOA = (110, 66, 40)
HULL = (122, 78, 48)
HULL_DARK = (92, 56, 34)
SAIL = (244, 236, 218)
SAIL_SHADE = (214, 202, 180)
BLANKET = (96, 120, 196)
ZED = (196, 222, 255)
WAVE = (70, 150, 168)
SPARKLE = (255, 220, 150)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


# ---------------------------------------------------------------- canvas
class Canvas:
    """RGB span buffer at supersampled resolution."""

    def __init__(self):
        self.rows = [bytearray(SW * 3) for _ in range(SW)]
        self._tables = {}

    # -- low level span writers (coordinates already supersampled) --
    def span(self, y, x0, x1, color):
        if y < 0 or y >= SW:
            return
        x0 = max(0, x0)
        x1 = min(SW, x1)
        if x1 <= x0:
            return
        self.rows[y][x0 * 3:x1 * 3] = bytes(color) * (x1 - x0)

    def span_alpha(self, y, x0, x1, color, alpha):
        if y < 0 or y >= SW:
            return
        x0 = max(0, x0)
        x1 = min(SW, x1)
        if x1 <= x0:
            return
        key = (color, alpha)
        tables = self._tables.get(key)
        if tables is None:
            tables = []
            for c in range(3):
                src = color[c]
                tables.append(bytes(
                    int(round(src * alpha + d * (1.0 - alpha)))
                    for d in range(256)))
            self._tables[key] = tables
        row = self.rows[y]
        seg = bytes(row[x0 * 3:x1 * 3])
        for c in range(3):
            row[x0 * 3 + c:x1 * 3:3] = seg[c::3].translate(tables[c])

    # -- shapes (coordinates in 1024 space) --
    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0 * SS), int(y1 * SS)):
            if alpha >= 1.0:
                self.span(y, int(x0 * SS), int(x1 * SS), color)
            else:
                self.span_alpha(y, int(x0 * SS), int(x1 * SS), color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        y_lo = int((cy - ry) * SS)
        y_hi = int((cy + ry) * SS)
        for y in range(y_lo, y_hi + 1):
            t = ((y / SS) - cy) / ry
            if abs(t) >= 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            if alpha >= 1.0:
                self.span(y, int((cx - half) * SS), int((cx + half) * SS), color)
            else:
                self.span_alpha(y, int((cx - half) * SS),
                                int((cx + half) * SS), color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        y_lo = int(min(ys) * SS)
        y_hi = int(max(ys) * SS)
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            fy = y / SS
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= fy < yy2) or (yy2 <= fy < yy1):
                    nodes.append(x1 + (fy - yy1) * (x2 - x1) / (yy2 - yy1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                if alpha >= 1.0:
                    self.span(y, int(nodes[i] * SS), int(nodes[i + 1] * SS), color)
                else:
                    self.span_alpha(y, int(nodes[i] * SS),
                                    int(nodes[i + 1] * SS), color, alpha)

    def thick_line(self, x1, y1, x2, y2, width, color, alpha=1.0):
        """A capsule: stamp circles along the segment."""
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2.0, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0],
                            pts[i + 1][1], width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        """Elliptical arc stroke, angles in degrees (0 = east, ccw up)."""
        sweep = a1 - a0
        arc_len = abs(math.radians(sweep)) * max(rx, ry)
        steps = max(4, int(arc_len / max(1.5, width * 0.45)))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + sweep * i / steps)
            p = (cx + rx * math.cos(a), cy - ry * math.sin(a))
            if prev is not None:
                self.thick_line(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p

    def gradient(self, y0, y1, top, bottom):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1.0, y1 - y0)
            self.span(y, 0, SW, lerp(top, bottom, min(1.0, max(0.0, t))))

    # -- output --
    def downsample(self):
        out = []
        for y in range(W):
            r0 = self.rows[2 * y]
            r1 = self.rows[2 * y + 1]
            row = bytearray(W * 3)
            for x in range(W):
                i = 6 * x
                j = 3 * x
                row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3] + 2) // 4
                row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4] + 2) // 4
                row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5] + 2) // 4
            out.append(bytes(row))
        return out


def write_png(path, rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---------------------------------------------------------------- helpers
def rng(seed):
    """Tiny deterministic LCG so the picture is identical every run."""
    state = seed & 0x7FFFFFFF
    while True:
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        yield state / 0x7FFFFFFF


def draw_zed(cv, x, y, size, width, alpha=0.95):
    """A sleepy floating Z: top bar, diagonal, bottom bar."""
    cv.polyline([(x, y), (x + size, y), (x, y + size), (x + size, y + size)],
                width, ZED, alpha)


def draw_boat(cv, cx, cy, scale, blanket=False, flip=False):
    """One drowsy little boat; cy is the waterline."""
    s = scale
    f = -1 if flip else 1
    # hull
    cv.polygon([(cx - 62 * s, cy - 26 * s), (cx + 62 * s, cy - 26 * s),
                (cx + 42 * s, cy + 16 * s), (cx - 42 * s, cy + 16 * s)], HULL)
    cv.polygon([(cx - 62 * s, cy - 26 * s), (cx + 62 * s, cy - 26 * s),
                (cx + 56 * s, cy - 12 * s), (cx - 56 * s, cy - 12 * s)], HULL_DARK)
    # reflection smudge
    cv.ellipse(cx, cy + 30 * s, 58 * s, 7 * s, WAVE, 0.35)
    if blanket:
        # tucked in: a striped blanket draped over the whole boat,
        # only the mast tip and a pillow corner peek out
        cv.ellipse(cx, cy - 30 * s, 58 * s, 34 * s, BLANKET)
        cv.ellipse(cx, cy - 30 * s, 58 * s, 34 * s, BLANKET)
        for i, dx in enumerate((-38, -14, 10, 34)):
            cv.arc(cx + dx * s, cy - 30 * s, 7 * s, 30 * s, 90, 270,
                   5 * s, lerp(BLANKET, (255, 255, 255), 0.35), 0.8)
        cv.ellipse(cx - 44 * s * f, cy - 52 * s, 20 * s, 11 * s, SAIL)
        cv.thick_line(cx + 30 * s * f, cy - 58 * s, cx + 30 * s * f,
                      cy - 92 * s, 6 * s, HULL_DARK)
        cv.polygon([(cx + 30 * s * f, cy - 92 * s),
                    (cx + 52 * s * f, cy - 84 * s),
                    (cx + 30 * s * f, cy - 76 * s)], CAP_RED)
    else:
        # mast leaning with sleep, sail sagging like a nodding head
        top_x = cx + 16 * s * f
        cv.thick_line(cx, cy - 24 * s, top_x, cy - 128 * s, 7 * s, HULL_DARK)
        cv.polygon([(top_x, cy - 126 * s),
                    (cx + 58 * s * f, cy - 66 * s),
                    (cx + 44 * s * f, cy - 34 * s),
                    (cx + 4 * s, cy - 30 * s)], SAIL)
        cv.polygon([(top_x, cy - 126 * s),
                    (cx + 30 * s * f, cy - 70 * s),
                    (cx + 4 * s, cy - 30 * s)], SAIL_SHADE)
        # droopy pennant
        cv.polygon([(top_x, cy - 128 * s), (top_x + 30 * s * f, cy - 118 * s),
                    (top_x + 2 * s, cy - 112 * s)], CAP_RED)
        # warm cabin porthole
        cv.circle(cx - 30 * s * f, cy - 16 * s, 7 * s, LAMP_GLASS)
        cv.circle(cx - 30 * s * f, cy - 16 * s, 3.5 * s, LAMP_CORE)


# ---------------------------------------------------------------- scene
def draw():
    cv = Canvas()
    rand = rng(20261227)

    # sky and sea
    cv.gradient(0, 648, SKY_TOP, SKY_LOW)
    cv.gradient(648, W, SEA_TOP, SEA_LOW)

    # stars
    for _ in range(150):
        x = next(rand) * W
        y = next(rand) * 600
        r = 1.2 + next(rand) * 2.0
        cv.circle(x, y, r, STAR, 0.35 + next(rand) * 0.6)
    for sx, sy in ((300, 120), (560, 80), (905, 300), (120, 330), (720, 170)):
        cv.thick_line(sx - 11, sy, sx + 11, sy, 3.5, STAR, 0.85)
        cv.thick_line(sx, sy - 11, sx, sy + 11, 3.5, STAR, 0.85)
        cv.circle(sx, sy, 4, (255, 255, 255), 0.95)

    # moon, top left, with a soft halo
    for i in range(9):
        cv.circle(158, 148, 140 - i * 9, MOON, 0.028 + i * 0.011)
    cv.circle(158, 148, 57, MOON)
    cv.circle(138, 130, 11, MOON_SHADE, 0.8)
    cv.circle(176, 166, 8, MOON_SHADE, 0.8)
    cv.circle(150, 182, 6, MOON_SHADE, 0.7)
    # sleepy moon face: one closed eye arc and a tiny smile
    cv.arc(140, 146, 12, 8, 200, 340, 4.5, (176, 150, 96))
    cv.arc(172, 158, 10, 7, 200, 330, 4, (176, 150, 96))

    # distant headland silhouette, far right
    cv.polygon([(820, 648), (900, 596), (975, 612), (1024, 590),
                (1024, 648)], (16, 34, 58))

    # ---- the beam, first pass (under boats and rock) ----
    lamp_x, lamp_y = 618, 402
    cv.polygon([(lamp_x, lamp_y - 26), (1024, 560), (1024, 880),
                (lamp_x, lamp_y + 30)], BEAM, 0.20)
    cv.polygon([(lamp_x, lamp_y - 14), (1024, 640), (1024, 820),
                (lamp_x, lamp_y + 18)], BEAM, 0.16)

    # ---- rocky islet ----
    cv.polygon([(96, 760), (150, 690), (300, 664), (520, 664), (700, 690),
                (782, 752), (760, 828), (560, 862), (300, 862), (130, 828)],
               ROCK)
    cv.polygon([(96, 760), (150, 690), (300, 664), (420, 664), (380, 760),
                (240, 820), (130, 828)], ROCK_DARK)
    cv.ellipse(470, 690, 240, 26, ROCK_LIT, 0.55)
    # warm pool of lamplight spilled across the rock top
    cv.ellipse(500, 700, 300, 34, BEAM, 0.16)
    cv.ellipse(540, 698, 200, 24, BEAM, 0.14)
    for fx, fy, fr in ((210, 790, 26), (640, 806, 34), (420, 830, 22)):
        cv.ellipse(fx, fy, fr, fr * 0.45, ROCK_DARK, 0.8)

    # ---- the tiny lighthouse (barely taller than the penguin) ----
    tx = 618                       # tower centre x
    # tapered tower with three bands, base y=700, gallery y=452
    bands = [(700, 618, TOWER_RED), (618, 536, TOWER_CREAM),
             (536, 452, TOWER_RED)]
    for y_bot, y_top, col in bands:
        w_bot = 74 - (700 - y_bot) * 0.075
        w_top = 74 - (700 - y_top) * 0.075
        cv.polygon([(tx - w_bot, y_bot), (tx + w_bot, y_bot),
                    (tx + w_top, y_top), (tx - w_top, y_top)], col)
    # warm shading down the lamp side, cool shade away from it
    cv.polygon([(tx + 18, 700), (tx + 74, 700), (tx + 55, 452), (tx + 14, 452)],
               (255, 190, 110), 0.20)
    cv.polygon([(tx - 74, 700), (tx - 34, 700), (tx - 28, 452), (tx - 55, 452)],
               (20, 30, 70), 0.28)
    # little arched door and a round window, both glowing
    cv.rect(tx - 17, 640, tx + 17, 700, (84, 48, 34))
    cv.ellipse(tx, 640, 17, 15, (84, 48, 34))
    cv.circle(tx, 652, 4, LAMP_GLASS)
    cv.circle(tx, 574, 15, (84, 48, 34))
    cv.circle(tx, 574, 11, LAMP_GLASS)
    cv.thick_line(tx - 11, 574, tx + 11, 574, 3.5, (84, 48, 34))
    cv.thick_line(tx, 563, tx, 585, 3.5, (84, 48, 34))
    # gallery platform + railing
    cv.ellipse(tx, 452, 96, 17, (52, 60, 84))
    cv.ellipse(tx, 446, 96, 15, (76, 88, 116))
    for dx in range(-84, 85, 21):
        cv.thick_line(tx + dx, 446, tx + dx, 420, 5, (40, 48, 72))
    cv.arc(tx, 446, 88, 15, 0, 180, 5, (40, 48, 72))
    # lamp room: glass box, mullions, the lamp itself
    cv.rect(tx - 47, 362, tx + 47, 446, (52, 60, 84))
    cv.rect(tx - 40, 369, tx + 40, 439, LAMP_GLASS)
    cv.ellipse(tx, 404, 30, 34, (255, 222, 140))
    cv.circle(tx, 404, 19, LAMP_CORE)
    for dx in (-20, 0, 20):
        cv.thick_line(tx + dx, 369, tx + dx, 439, 5, (52, 60, 84))
    cv.thick_line(tx - 40, 404, tx + 40, 404, 5, (52, 60, 84))
    # roof cone + finial
    cv.polygon([(tx - 62, 366), (tx + 62, 366), (tx, 300)], ROOF)
    cv.polygon([(tx, 300), (tx + 62, 366), (tx + 8, 366)], lerp(ROOF, (0, 0, 0), 0.25))
    cv.circle(tx, 294, 10, TOWER_RED)
    cv.thick_line(tx, 300, tx, 284, 5, (52, 60, 84))
    # glow halo around the lamp
    for i in range(8):
        cv.circle(lamp_x, lamp_y, 158 - i * 13, BEAM, 0.035 + i * 0.016)
    # crank wheel on the side facing the penguin
    crank_x, crank_y = 552, 428
    cv.circle(crank_x, crank_y, 27, (52, 60, 84))
    cv.circle(crank_x, crank_y, 20, (120, 132, 160))
    cv.circle(crank_x, crank_y, 7, (52, 60, 84))
    for ang in (20, 140, 260):
        a = math.radians(ang)
        cv.thick_line(crank_x, crank_y, crank_x + 19 * math.cos(a),
                      crank_y + 19 * math.sin(a), 6, (52, 60, 84))
    knob_x, knob_y = crank_x - 24, crank_y - 20
    cv.thick_line(crank_x - 14, crank_y - 12, knob_x, knob_y, 7, (52, 60, 84))
    cv.circle(knob_x, knob_y, 11, TOWER_RED)

    # ---- the penguin, big in frame, squeezed beside his tower ----
    px = 352                       # body centre x
    # feet first (behind belly bottom)
    cv.ellipse(px - 62, 712, 52, 17, BEAK)
    cv.ellipse(px + 66, 712, 52, 17, BEAK)
    cv.ellipse(px - 62, 706, 52, 14, lerp(BEAK, (255, 255, 255), 0.18))
    cv.ellipse(px + 66, 706, 52, 14, lerp(BEAK, (255, 255, 255), 0.18))
    # body: tall egg, head merged like a real penguin silhouette
    cv.ellipse(px, 528, 138, 188, INK)
    cv.ellipse(px, 408, 104, 102, INK)
    # warm rim light down the lamp side
    cv.arc(px, 528, 136, 186, -44, 50, 6, (255, 190, 110), 0.3)
    cv.arc(px, 408, 102, 100, -34, 54, 5, (255, 190, 110), 0.28)
    # belly
    cv.ellipse(px - 6, 566, 94, 138, BELLY)
    cv.ellipse(px - 6, 486, 72, 62, BELLY)
    # face: one broad white mask so no dark wedge splits the eyes
    cv.ellipse(px - 4, 412, 82, 66, BELLY)
    cv.ellipse(px - 52, 404, 40, 52, BELLY)
    cv.ellipse(px + 44, 404, 40, 52, BELLY)
    cv.ellipse(px - 4, 440, 58, 44, BELLY)
    # blush
    cv.ellipse(px - 74, 448, 20, 12, CHEEK, 0.55)
    cv.ellipse(px + 66, 448, 20, 12, CHEEK, 0.55)
    # droopy eyes: only the lower crescent of each bead shows under a
    # heavy lid that has slid most of the way down
    for ex in (px - 42, px + 36):
        cv.ellipse(ex, 410, 13, 15, (10, 12, 24))
        cv.ellipse(ex, 398, 15, 12, BELLY)                 # lid covers top
        cv.arc(ex, 404, 16, 11, 195, 345, 7, INK)          # lid edge line
        cv.circle(ex + 4, 416, 3.5, (255, 255, 255))       # sleepy glint
        cv.arc(ex, 432, 14, 8, 205, 335, 4, (150, 140, 130), 0.8)  # eye bag
    # beak: small, slightly open with a yawn
    cv.polygon([(px - 26, 436), (px + 22, 436), (px - 2, 466)], BEAK)
    cv.ellipse(px - 2, 452, 13, 9, (146, 62, 44))
    cv.ellipse(px - 2, 456, 9, 5, (214, 110, 100))
    # nightcap: striped, flopping over to his left, pompom at the tip
    cv.polygon([(px - 92, 356), (px + 84, 348), (px + 40, 272),
                (px - 30, 252), (px - 118, 300), (px - 150, 380),
                (px - 108, 396)], CAP_RED)
    cv.polygon([(px - 60, 348), (px - 18, 346), (px - 34, 258),
                (px - 76, 276)], CAP_CREAM)
    cv.polygon([(px + 28, 346), (px + 62, 344), (px + 44, 282),
                (px + 8, 268)], CAP_CREAM)
    cv.polygon([(px - 118, 300), (px - 150, 380), (px - 108, 396),
                (px - 88, 330)], CAP_CREAM)
    # cap brim
    cv.ellipse(px - 4, 356, 96, 24, CAP_CREAM)
    cv.ellipse(px - 4, 350, 96, 22, lerp(CAP_CREAM, (255, 255, 255), 0.4))
    cv.circle(px - 138, 392, 24, CAP_CREAM)
    cv.circle(px - 146, 384, 9, (255, 255, 255), 0.8)
    # scarf: wrapped twice, tail fluttering toward the lamp
    cv.ellipse(px - 2, 492, 102, 30, SCARF)
    cv.ellipse(px - 2, 484, 102, 26, lerp(SCARF, (255, 255, 255), 0.16))
    for dx in (-72, -36, 0, 36, 72):
        cv.arc(px + dx, 488, 9, 24, 90, 270, 6, SCARF_DARK, 0.75)
    # (the scarf tail is drawn later, over the raised flipper)
    # left flipper cradling the cocoa mug against his belly
    cv.polygon([(px - 118, 520), (px - 178, 596), (px - 150, 648),
                (px - 92, 612), (px - 84, 548)], INK)
    cv.arc(px - 118, 520, 60, 74, 150, 265, 10, INK_SOFT, 0.7)
    mug_x, mug_y = px - 152, 612
    cv.rect(mug_x - 34, mug_y - 30, mug_x + 34, mug_y + 34, MUG)
    cv.ellipse(mug_x, mug_y + 34, 34, 10, lerp(MUG, (0, 0, 0), 0.22))
    cv.ellipse(mug_x, mug_y - 30, 34, 11, lerp(MUG, (255, 255, 255), 0.25))
    cv.ellipse(mug_x, mug_y - 30, 27, 8, COCOA)
    cv.ellipse(mug_x - 8, mug_y - 31, 12, 4, lerp(COCOA, (255, 255, 255), 0.35))
    cv.arc(mug_x - 40, mug_y + 2, 17, 22, 90, 270, 9, MUG)   # handle
    cv.circle(mug_x + 6, mug_y + 8, 11, CAP_CREAM, 0.9)      # mug motif
    # flipper tip wrapped over the mug's near side
    cv.ellipse(mug_x + 30, mug_y + 16, 17, 30, INK)
    # steam curls: two gentle parallel wisps, never crossing
    for sx, phase in ((mug_x - 15, 0.0), (mug_x + 13, 0.9)):
        pts = []
        for i in range(13):
            t = i / 12.0
            pts.append((sx + 8 * math.sin(phase + t * 4.4),
                        mug_y - 44 - t * 70))
        cv.polyline(pts, 6.5, (235, 244, 255), 0.65)
    # right flipper stretched up to the crank knob, keeping it turning
    cv.polygon([(px + 104, 500), (knob_x - 6, knob_y + 26),
                (knob_x + 22, knob_y + 44), (px + 128, 576)], INK)
    cv.arc(px + 116, 538, 52, 66, -60, 60, 10, (255, 190, 110), 0.45)
    cv.ellipse(knob_x + 4, knob_y + 12, 24, 17, INK)        # grip over knob
    cv.circle(knob_x, knob_y, 10, TOWER_RED)                 # knob peeks out
    # scarf tail drooping toward the lamp, over the raised flipper
    cv.polygon([(px + 84, 496), (px + 158, 536), (px + 144, 584),
                (px + 88, 544)], SCARF)
    cv.polygon([(px + 124, 518), (px + 146, 530), (px + 138, 572),
                (px + 118, 558)], SCARF_DARK)
    for i in range(3):
        fx = px + 146 - i * 13
        cv.thick_line(fx, 582, fx - 3, 600, 5, SCARF)
    # one small z escaping the penguin himself
    draw_zed(cv, px - 196, 300, 30, 8, 0.9)
    draw_zed(cv, px - 232, 252, 20, 6, 0.7)

    # ---- sleepy boats in the beam ----
    draw_boat(cv, 848, 726, 0.92)
    draw_zed(cv, 900, 560, 38, 10)
    draw_zed(cv, 946, 516, 26, 8, 0.8)
    draw_boat(cv, 742, 852, 1.12, blanket=True)
    draw_zed(cv, 690, 712, 40, 11)
    # one far-off boat under the moon, small and already fast asleep
    draw_boat(cv, 78, 738, 0.45)
    draw_zed(cv, 104, 652, 22, 7, 0.75)
    draw_boat(cv, 946, 918, 0.8, flip=True)
    draw_zed(cv, 962, 786, 34, 9)

    # ---- beam, second pass: warm wash over boats and water ----
    cv.polygon([(lamp_x, lamp_y - 20), (1024, 600), (1024, 860),
                (lamp_x, lamp_y + 24)], BEAM, 0.13)
    cv.circle(lamp_x, lamp_y, 46, BEAM, 0.35)
    cv.circle(lamp_x, lamp_y, 24, LAMP_CORE, 0.8)

    # ---- water detail: moon path left, lamp sparkles right ----
    for i in range(46):
        x = 60 + next(rand) * 300
        y = 668 + next(rand) * 320
        ln = 14 + next(rand) * 30
        cv.thick_line(x, y, x + ln, y, 4, WAVE, 0.30 + next(rand) * 0.3)
    for i in range(52):
        x = 620 + next(rand) * 390
        y = 680 + next(rand) * 320
        ln = 12 + next(rand) * 34
        cv.thick_line(x, y, x + ln, y, 4.5, SPARKLE, 0.25 + next(rand) * 0.4)
    for i in range(26):
        x = next(rand) * W
        y = 880 + next(rand) * 130
        ln = 18 + next(rand) * 36
        cv.thick_line(x, y, x + ln, y, 5, WAVE, 0.22)

    # foreground wave humps along the bottom edge
    for cx, cy, rx in ((90, 1046, 210), (420, 1060, 260), (780, 1048, 240),
                       (1010, 1062, 190)):
        cv.ellipse(cx, cy, rx, 74, (5, 30, 46), 0.85)
        cv.arc(cx, cy, rx, 74, 18, 162, 6, WAVE, 0.4)

    return cv


def main():
    canvas = draw()
    rows = canvas.downsample()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
    size = write_png(path, rows)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, W, W))


if __name__ == "__main__":
    main()
