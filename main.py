#!/usr/bin/env python3
"""Caught Red-Pawed: The Guilty Dog Christmas Picture -- make.fun entry.

The brief: one funny picture of a dog caught red-handed beside a
ruined Christmas dinner, trying to look innocent. A judge model
weighs the instant laugh first, then the story at a glance, then how
well the dog's expression sells its fake innocence, then craft.
Gate: /output/entry.png is a whole PNG or JPEG, at most 1 MiB,
exactly 1024x1024.

Scene design (drawn programmatically, Python standard library only --
a tiny rasteriser over an RGB buffer plus a zlib/struct PNG encoder;
no external assets):

- Centre stage, caught in the warm dining-room light: a big brown
  dog sitting bolt upright beside the table, wearing a Santa hat
  knocked sideways and a strand of tinsel over one ear. Its eyes are
  huge and sliding sideways -- anywhere but at the evidence -- brows
  hoisted to maximum innocence, one front paw pressed to its chest
  in a "who, me?" gesture.
- The evidence convicts it anyway: a picked-clean turkey carcass on
  a platter at its feet (ribcage bare, one drumstick left), the
  other drumstick bone still sticking out of the corner of its
  mouth, gravy smeared across its muzzle and chest like a beard,
  and gravy paw prints trailing from the table to its paws.
- The ruined dinner behind it: the tablecloth dragged half off the
  table toward the dog (its other paw is still hooked in the cloth),
  a tipped gravy boat, a fallen candle, scattered peas, a cranberry
  splat and a plate sliding off the edge.
- Christmas setting, kept readable: a lit tree with baubles and a
  star on the left, garland along the top of the deep-green wall,
  presents under the tree, a red rug under the crime scene. Flat
  shapes, dark outlines, one clear focal dog: the laugh must land
  before any detail is even noticed.

The program validates the PNG it produced (signature, IHDR
dimensions 1024x1024, size within 1 MiB) before writing it to
``entry.png`` in the directory named by ``MAKEFUN_OUTPUT_DIR``
(default ``/output``), left world-readable (mode 0644).
"""

import math
import os
import stat
import struct
import sys
import zlib

W = H = 1024
MAX_BYTES = 1_048_576  # 1 MiB gate limit

# Palette (R, G, B).
INK = (40, 30, 28)
CREAM = (255, 244, 220)
WHITE = (255, 255, 255)
BROWN = (168, 108, 62)       # dog coat
BROWN_D = (122, 74, 40)
BROWN_L = (206, 152, 98)
PINK = (247, 150, 160)
RED = (200, 44, 52)
RED_D = (152, 30, 40)
GREEN = (44, 118, 70)
GREEN_D = (30, 88, 52)
GREEN_L = (84, 168, 104)
GOLD = (250, 198, 64)
GRAVY = (122, 72, 34)
GRAVY_L = (160, 102, 52)
TURKEY = (196, 124, 66)
TURKEY_D = (156, 90, 44)
BONE = (250, 240, 216)
WOOD = (146, 96, 58)
WOOD_D = (110, 68, 40)
TEAL_WALL = (38, 84, 78)

buf = bytearray(W * H * 3)


# ---------------------------------------------------------------- raster
def _idx(x, y):
    return (y * W + x) * 3


def put(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = _idx(x, y)
        if alpha >= 1.0:
            buf[i:i + 3] = bytes(color)
        else:
            for c in range(3):
                buf[i + c] = int(buf[i + c] * (1 - alpha)
                                 + color[c] * alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0, outline=0):
    if outline:
        rect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
             INK, alpha)
    x0, x1 = max(0, int(x0)), min(W - 1, int(x1))
    y0, y1 = max(0, int(y0)), min(H - 1, int(y1))
    if x1 < x0 or y1 < y0:
        return
    if alpha >= 1.0:
        row = bytes(color) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = _idx(x0, y)
            buf[i:i + len(row)] = row
    else:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                put(x, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, outline=0):
    if outline:
        ellipse(cx, cy, rx + outline, ry + outline, INK, alpha)
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        half = rx * math.sqrt(1 - t * t)
        rect(cx - half, y, cx + half, y, color, alpha)


def circle(cx, cy, r, color, alpha=1.0, outline=0):
    ellipse(cx, cy, r, r, color, alpha, outline)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK, alpha)
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color, alpha)


def poly(points, color, alpha=1.0):
    """Filled polygon via scanline even-odd rule."""
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            ax, ay = points[i]
            bx, by = points[(i + 1) % n]
            if ay == by:
                continue
            if min(ay, by) <= y <= max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            rect(xs[i], y, xs[i + 1], y, color, alpha)


def tri(p1, p2, p3, color, alpha=1.0):
    poly([p1, p2, p3], color, alpha)


def quad(p1, p2, p3, p4, color, alpha=1.0):
    poly([p1, p2, p3, p4], color, alpha)


def line(x0, y0, x1, y1, color, width=4, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
    r = width / 2
    for s in range(steps + 1):
        t = s / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r,
                color, alpha)


def arc(cx, cy, rx, ry, a0, a1, color, width=4, alpha=1.0):
    steps = 72
    prev = None
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], color, width, alpha)
        prev = p


def star(cx, cy, r, color):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    poly(pts, color)


def sparkle(cx, cy, r, color):
    line(cx - r, cy, cx + r, cy, color, 5)
    line(cx, cy - r, cx, cy + r, color, 5)
    circle(cx, cy, 4, color)


def bone(x0, y0, x1, y1, width=20):
    """A cartoon bone from (x0,y0) to (x1,y1) with knobbly ends."""
    line(x0, y0, x1, y1, INK, width + 9)
    line(x0, y0, x1, y1, BONE, width)
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1
    px, py = -dy / n, dx / n
    for ex, ey in ((x0, y0), (x1, y1)):
        for sgn in (-1, 1):
            circle(ex + px * width * 0.42 * sgn,
                   ey + py * width * 0.42 * sgn, width * 0.52, BONE,
                   outline=4)


# ------------------------------------------------------------------ scene
def draw_room():
    # deep green dining-room wall, warmer toward the floor
    for y in range(0, 824):
        t = y / 824
        rect(0, y, W - 1, y,
             (int(38 + 26 * t), int(92 + 22 * t), int(84 + 10 * t)))
    # garland swagged along the top of the wall
    for gx in (170, 512, 854):
        arc(gx, -96, 196, 168, 0.35, math.pi - 0.35, GREEN_D, 17)
        arc(gx, -96, 196, 168, 0.35, math.pi - 0.35, GREEN, 9)
        for s in range(9):
            a = 0.45 + s * (math.pi - 0.9) / 8
            bx = gx + 196 * math.cos(a)
            by = -96 + 168 * math.sin(a)
            circle(bx, by, 8, RED if s % 2 else GOLD, outline=2)
    # wooden floor and a big red rug under the crime scene
    rect(0, 824, W - 1, H - 1, WOOD)
    rect(0, 818, W - 1, 826, INK)
    for py in (884, 948):
        rect(0, py, W - 1, py + 5, WOOD_D, alpha=0.6)
    ellipse(540, 934, 452, 82, RED_D)
    ellipse(540, 934, 452, 82, INK, alpha=0.0)
    arc(540, 934, 452, 82, 0, 2 * math.pi, (214, 154, 32), 6, 0.8)
    ellipse(540, 934, 398, 64, RED)
    # warm pool of lamplight over dog and table
    poly([(300, 60), (760, 60), (980, 900), (140, 900)],
         (255, 226, 160), alpha=0.10)


def draw_tree():
    # Christmas tree, left background
    rect(118, 742, 152, 838, WOOD_D, outline=4)
    for ty, tw in ((196, 96), (330, 138), (476, 178), (624, 214)):
        tri((135 - tw, ty + 190), (135 + tw, ty + 190), (135, ty),
            GREEN)
        tri((135 - tw, ty + 190), (135, ty + 190), (135, ty), GREEN_D)
    star(135, 168, 40, GOLD)
    sparkle(196, 140, 13, GOLD)
    baubles = [(110, 300, RED), (168, 352, GOLD), (84, 430, GOLD),
               (150, 470, RED), (216, 452, (90, 160, 230)),
               (60, 580, RED), (140, 606, GOLD), (232, 592, RED),
               (96, 706, (90, 160, 230)), (196, 716, GOLD),
               (280, 700, RED), (150, 540, (240, 130, 180))]
    for bx, by, bc in baubles:
        circle(bx, by, 15, bc, outline=3)
        circle(bx - 5, by - 5, 4, WHITE, alpha=0.85)
    # string of warm lights zig-zagging down the tree
    pts = [(135, 240), (80, 330), (196, 380), (66, 486), (226, 530),
           (48, 650), (262, 686), (90, 782), (300, 800)]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        line(ax, ay, bx, by, INK, 3, 0.6)
        for s in range(1, 5):
            t = s / 5
            circle(ax + (bx - ax) * t, ay + (by - ay) * t + 8, 7,
                   (255, 220, 130), outline=2)
    # presents under the tree
    rrect(28, 838, 128, 922, 8, RED, outline=5)
    rect(70, 838, 86, 922, GOLD)
    rect(28, 872, 128, 888, GOLD)
    rrect(140, 866, 228, 932, 8, TEAL_WALL, outline=5)
    rect(176, 866, 192, 932, CREAM)
    circle(184, 858, 13, CREAM, outline=3)


def draw_table():
    # table legs and body, right side
    rect(668, 700, 700, 936, WOOD_D, outline=4)
    rect(946, 676, 978, 936, WOOD_D, outline=4)
    # tablecloth: top surface, dragged askew toward the dog
    quad((596, 612), (1024, 566), (1024, 668), (648, 712), CREAM)
    line(596, 612, 1024, 566, INK, 6)
    line(648, 712, 1024, 668, INK, 6)
    # hanging front of the cloth with a scalloped hem
    quad((648, 712), (1024, 668), (1024, 846), (680, 884), WHITE)
    for sx in range(700, 1024, 54):
        sy = 884 - (sx - 680) * 38 / 344
        ellipse(sx, sy, 28, 17, WHITE)
        arc(sx, sy, 28, 17, 0.15, math.pi - 0.15, INK, 4, 0.55)
    # red stripe near the hem, following the skew
    quad((662, 812), (1024, 772), (1024, 800), (668, 842), RED,
         alpha=0.9)
    # the cloth corner stretched out to the dog's hooked paw
    poly([(596, 612), (648, 712), (566, 668)], CREAM)
    line(596, 612, 566, 668, INK, 5)
    line(566, 668, 648, 712, INK, 5)
    # ruined dinner on top: tipped gravy boat with a gravy lake
    ellipse(852, 640, 118, 26, GRAVY)
    ellipse(836, 634, 76, 17, GRAVY_L, alpha=0.8)
    ellipse(806, 612, 58, 34, (168, 196, 214), outline=5)
    ellipse(790, 602, 32, 20, GRAVY)
    tri((856, 592), (900, 610), (852, 630), (168, 196, 214))
    line(856, 592, 900, 610, INK, 4)
    arc(758, 616, 24, 20, 1.4, 4.4, INK, 8)
    ellipse(812, 640, 40, 10, (140, 170, 192))       # boat's foot
    # fallen candle, wax puddle, flame out (a sad wisp of smoke)
    quad((884, 634), (958, 614), (964, 638), (890, 658), RED)
    line(884, 634, 958, 614, INK, 4)
    line(884, 634, 890, 658, INK, 4)
    ellipse(872, 652, 30, 11, (255, 236, 200))
    arc(972, 592, 15, 28, 3.4, 6.0, (200, 204, 210), 6, 0.8)
    arc(984, 548, 18, 32, 3.4, 6.0, (200, 204, 210), 6, 0.55)
    # plate sliding off the near edge, peas escaping
    ellipse(676, 694, 66, 24, WHITE, outline=5)
    ellipse(676, 690, 42, 15, (226, 232, 238))
    for px, py in ((640, 676), (700, 668), (724, 692), (612, 700),
                   (756, 640), (700, 736), (648, 764), (596, 724)):
        circle(px, py, 9, GREEN_L, outline=3)
    # cranberry splat and a toppled glass
    ellipse(952, 690, 44, 15, (168, 26, 56))
    for dx, dy, r in ((-58, 6, 9), (52, 10, 8), (16, 20, 7)):
        ellipse(952 + dx, 690 + dy, r, r * 0.6, (168, 26, 56))
    quad((742, 596), (786, 584), (792, 616), (750, 628),
         (190, 226, 240), alpha=0.75)
    line(792, 602, 828, 592, (190, 226, 240), 7, 0.9)
    ellipse(712, 622, 34, 10, (150, 40, 60), alpha=0.8)
    # gravy dripping off the cloth edge onto the rug
    for dx, dl in ((760, 54), (856, 84), (946, 44)):
        line(dx, 700, dx, 700 + dl, GRAVY, 11)
        ellipse(dx, 706 + dl, 12, 9, GRAVY)


def draw_carcass():
    # the picked-clean turkey on its platter, at the dog's feet
    ellipse(688, 922, 196, 52, WHITE, outline=6)
    ellipse(688, 916, 158, 40, (226, 232, 238))
    ellipse(688, 920, 150, 36, GRAVY, alpha=0.55)
    # bare ribcage: a dome of curved ribs over the platter, inked
    # underneath so the pale bone reads against the white tablecloth
    for i in range(6):
        rx = 118 - i * 9
        arc(672, 918, rx, 66 - i * 4, math.pi * 1.08, math.pi * 1.92,
            INK, 16)
        arc(672, 918, rx, 66 - i * 4, math.pi * 1.08, math.pi * 1.92,
            BONE, 9)
    line(566, 884, 778, 884, INK, 18)                # spine
    line(566, 884, 778, 884, BONE, 11)
    # scraps of meat clinging on, stuffing spilling out
    ellipse(610, 884, 42, 26, TURKEY)
    ellipse(742, 888, 38, 24, TURKEY_D)
    for dx, dy, r in ((-70, 22, 17), (-30, 30, 14), (24, 30, 16),
                      (66, 24, 13)):
        circle(672 + dx, 896 + dy, r, (222, 178, 104), outline=3)
    # the one surviving drumstick, untouched -- for now
    ellipse(806, 884, 52, 40, TURKEY, outline=5)
    ellipse(788, 868, 26, 17, TURKEY_D, alpha=0.7)
    bone(842, 902, 892, 934, 17)
    # stray peas and a cranberry or two on the rug
    for px, py in ((540, 952), (586, 972), (826, 966), (884, 942)):
        circle(px, py, 9, GREEN_L, outline=3)
    circle(622, 966, 10, (168, 26, 56), outline=3)


def draw_dog():
    cx = 402
    # tail thumping guiltily behind, tip blurred with wagging
    arc(cx - 150, 830, 120, 66, 2.6, 4.4, BROWN, 44)
    ellipse(cx - 252, 756, 30, 44, BROWN_L, alpha=0.75)
    ellipse(cx - 228, 726, 24, 36, BROWN_L, alpha=0.5)
    # haunches and sitting body
    ellipse(cx - 138, 828, 92, 108, BROWN, outline=6)
    ellipse(cx + 138, 828, 92, 108, BROWN, outline=6)
    ellipse(cx, 714, 164, 202, BROWN, outline=6)
    ellipse(cx, 752, 104, 152, CREAM)               # cream chest
    # gravy beard smeared down the chest
    ellipse(cx + 6, 668, 66, 84, GRAVY, alpha=0.9)
    ellipse(cx - 26, 716, 34, 52, GRAVY_L, alpha=0.85)
    for dx, dl in ((-40, 66), (2, 96), (44, 58)):
        line(cx + dx, 724, cx + dx, 724 + dl, GRAVY, 13)
        ellipse(cx + dx, 730 + dl, 11, 9, GRAVY)
    # left front leg down, paw planted; right paw pressed to chest
    rrect(cx - 92, 736, cx - 22, 902, 32, BROWN, outline=6)
    ellipse(cx - 57, 906, 46, 25, BROWN_L, outline=5)
    for tx in (-76, -57, -38):
        line(cx + tx, 894, cx + tx, 912, INK, 4)
    # right leg bent up, paw flat on the chest: "who, me?"
    line(cx + 108, 700, cx + 158, 800, BROWN, 62)
    line(cx + 158, 800, cx + 66, 712, BROWN, 56)
    ellipse(cx + 58, 704, 40, 34, BROWN_L, outline=5)
    for tx in (38, 58, 78):
        line(cx + tx, 684, cx + tx, 700, INK, 4)
    # gravy paw prints from the table to the planted paw
    for px, py, s in ((560, 946, 1.0), (486, 968, 0.95),
                      (420, 950, 0.9)):
        ellipse(px, py, 18 * s, 14 * s, GRAVY)
        for tx, ty in ((-17, -16), (0, -22), (17, -16)):
            ellipse(px + tx * s, py + ty * s, 8 * s, 10 * s, GRAVY)
    # floppy ears, pinned back in submission
    ellipse(cx - 138, 478, 52, 118, BROWN_D, outline=6)
    ellipse(cx + 138, 478, 52, 118, BROWN_D, outline=6)
    ellipse(cx - 138, 500, 28, 82, BROWN, alpha=0.8)
    ellipse(cx + 138, 500, 28, 82, BROWN, alpha=0.8)
    # strand of tinsel draped over the right ear
    arc(cx + 138, 420, 56, 96, -0.4, 2.6, GOLD, 9)
    for s in range(7):
        a = -0.2 + s * 0.42
        sparkle(cx + 138 + 56 * math.cos(a), 420 + 96 * math.sin(a),
                9, GOLD)
    # head
    circle(cx, 452, 142, BROWN, outline=6)
    ellipse(cx, 392, 104, 62, BROWN_L, alpha=0.55)   # forehead light
    # cream muzzle with a gravy-smeared chin
    ellipse(cx, 536, 86, 60, CREAM)
    ellipse(cx + 8, 572, 62, 30, GRAVY, alpha=0.92)
    ellipse(cx - 38, 552, 26, 18, GRAVY_L, alpha=0.9)
    # nose, and a small guilty grin around the bone
    ellipse(cx, 500, 34, 25, (52, 38, 36), outline=4)
    ellipse(cx - 11, 491, 11, 7, WHITE, alpha=0.75)
    arc(cx - 30, 548, 44, 30, 0.25, 2.2, INK, 7)
    # the drumstick bone sticking out of the mouth's corner
    bone(cx + 44, 556, cx + 148, 612, 21)
    ellipse(cx + 52, 566, 17, 12, GRAVY)
    line(cx + 96, 592, cx + 96, 626, GRAVY, 9)
    ellipse(cx + 96, 632, 9, 8, GRAVY)
    # huge wide eyes sliding sideways, away from the evidence
    for sgn in (-1, 1):
        ex = cx + sgn * 60
        ellipse(ex, 438, 37, 42, WHITE, outline=5)
        circle(ex - 17, 428, 15, INK)                # pupils flee left
        circle(ex - 22, 422, 5, WHITE)
    # brows hoisted to maximum innocence, one higher than the other
    arc(cx - 60, 384, 40, 20, 3.55, 5.85, BROWN_D, 11)
    arc(cx + 60, 372, 40, 20, 3.55, 5.85, BROWN_D, 11)
    # blush of shame
    ellipse(cx - 104, 510, 27, 16, PINK, alpha=0.6)
    ellipse(cx + 104, 510, 27, 16, PINK, alpha=0.6)
    # Santa hat knocked sideways, pompom flopped over one ear
    poly([(cx - 118, 352), (cx + 66, 316), (cx - 168, 238),
          (cx - 196, 330)], RED)
    line(cx - 118, 352, cx - 196, 330, INK, 5)
    line(cx - 196, 330, cx - 168, 238, INK, 5)
    line(cx - 168, 238, cx + 66, 316, INK, 5)
    quad((cx - 132, 376), (cx + 84, 332), (cx + 72, 292),
         (cx - 120, 334), WHITE)
    line(cx - 132, 376, cx + 84, 332, INK, 5)
    line(cx - 120, 334, cx + 72, 292, INK, 5)
    circle(cx - 188, 352, 34, WHITE, outline=5)
    circle(cx - 200, 340, 12, (226, 232, 238))
    # one bead of nervous sweat
    ellipse(cx + 158, 396, 13, 19, (150, 205, 240), outline=3)
    tri((cx + 146, 388), (cx + 170, 388), (cx + 158, 362),
        (150, 205, 240))


def draw_scene():
    draw_room()
    draw_tree()
    draw_table()
    draw_carcass()
    draw_dog()


# ------------------------------------------------------------------- png
def encode_png():
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw_scene()
    png = encode_png()
    if len(png) > MAX_BYTES:
        sys.exit(f"PNG too large: {len(png)} bytes > {MAX_BYTES}")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR
             | stat.S_IRGRP | stat.S_IROTH)  # 0644
    with open(path, "rb") as f:
        back = f.read()
    if back[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit("read-back check failed: bad PNG signature")
    w, h = struct.unpack(">II", back[16:24])
    if (w, h) != (W, H):
        sys.exit(f"read-back check failed: {w}x{h}, want {W}x{H}")
    print(f"wrote {path}: {w}x{h}, {len(back)} bytes")


if __name__ == "__main__":
    main()
