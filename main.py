#!/usr/bin/env python3
"""Cat Crime Scene: Wordless Comedy.

Draws one wordless comic illustration (1024x1024 PNG) with the Python
standard library only: an orange tabby sits proudly, chin lifted and eyes
looking anywhere but at the overturned flowerpot its paw is still resting
on, with a muddy pawprint trail, a leaf still falling, and blank evidence
markers giving it away. No text anywhere: the picture carries the joke.

Usage: python3 main.py [flowerpot|coffee]   (default: flowerpot)
Writes /output/entry.png when /output exists, else ./entry.png.
"""
import math
import os
import struct
import sys
import zlib

SS = 2                      # supersampling factor for smooth edges
W = H = 1024 * SS

INK = (43, 33, 24)          # warm near-black outline


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(W - 1, int(round(x1)))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def poly(self, pts, color):
        """Scanline polygon fill. Points are in 1024-space."""
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = p[i]
                bx, by = p[(i + 1) % n]
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(56):
            t = 2 * math.pi * i / 56
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, color)

    def disc(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, a, b, width, color):
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(ax + nx, ay + ny), (bx + nx, by + ny),
                   (bx - nx, by - ny), (ax - nx, ay - ny)], color)
        self.disc(ax, ay, width / 2, color)
        self.disc(bx, by, width / 2, color)

    def stroke(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color)

    def outlined_poly(self, pts, fill, width=7):
        self.poly(pts, fill)
        self.stroke(pts + [pts[0]], width, INK)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, width=7, rot=0.0):
        self.ellipse(cx, cy, rx + width / 2, ry + width / 2, INK, rot)
        self.ellipse(cx, cy, rx, ry, fill, rot)

    def bezier(self, p0, p1, p2, p3, steps=28):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        return pts

    def curve(self, p0, p1, p2, p3, width, color):
        self.stroke(self.bezier(p0, p1, p2, p3), width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = 26
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.stroke(pts, width, color)

    def leaf(self, cx, cy, length, width, angle, color):
        """Pointed leaf shape centred at (cx, cy), tip toward angle."""
        pts = []
        ca, sa = math.cos(angle), math.sin(angle)
        for i in range(21):
            t = i / 20
            along = (t - 0.5) * length
            half = width / 2 * math.sin(math.pi * t) ** 0.8
            pts.append((cx + along * ca - half * sa, cy + along * sa + half * ca))
        for i in range(20, -1, -1):
            t = i / 20
            along = (t - 0.5) * length
            half = width / 2 * math.sin(math.pi * t) ** 0.8
            pts.append((cx + along * ca + half * sa, cy + along * sa - half * ca))
        self.outlined_poly(pts, color, 5)
        tip = (cx + length / 2 * ca, cy + length / 2 * sa)
        base = (cx - length / 2 * ca, cy - length / 2 * sa)
        self.line(base, tip, 4, (34, 84, 44))

    def blob(self, cx, cy, rx, ry, color, wobble, seed=0.0):
        pts = []
        for i in range(44):
            t = 2 * math.pi * i / 44
            r = 1 + wobble * math.sin(3 * t + seed) + wobble * 0.6 * math.sin(5 * t + seed * 2)
            pts.append((cx + rx * r * math.cos(t), cy + ry * r * math.sin(t)))
        self.poly(pts, color)
        return pts


def rot_rect(cx, cy, w, h, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    return [(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)
            for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]


# ---------------------------------------------------------------- room
def room(c, wall, floor, rug, rug_ring):
    c.poly([(0, 0), (1024, 0), (1024, 700), (0, 700)], wall)
    c.poly([(0, 700), (1024, 700), (1024, 1024), (0, 1024)], floor)
    for x in range(-200, 1200, 170):            # floor boards
        c.line((x, 1024), (x + 90, 700), 5, (0, 0, 0))
    # repaint boards in a softer tone by overlaying floor colour lines
    for x in range(-200, 1200, 170):
        c.line((x, 1024), (x + 90, 700), 4, tuple(max(0, v - 28) for v in floor))
    c.line((0, 700), (1024, 700), 8, INK)
    c.ellipse(512, 430, 400, 370, tuple(min(255, v + 14) for v in wall))
    # rug
    c.outlined_ellipse(512, 872, 478, 138, rug, 8)
    c.ellipse(512, 872, 408, 104, rug_ring)
    c.ellipse(512, 872, 340, 76, rug)
    for i in range(18):
        t = 2 * math.pi * i / 18
        c.disc(512 + 374 * math.cos(t), 872 + 90 * math.sin(t), 9, rug_ring)


def tilted_picture(c):
    ang = math.radians(9)
    c.outlined_poly(rot_rect(150, 168, 216, 168, ang), (122, 78, 46), 7)
    c.poly(rot_rect(150, 168, 184, 136, ang), (168, 216, 228))
    ca, sa = math.cos(ang), math.sin(ang)

    def place(dx, dy):
        return (150 + dx * ca - dy * sa, 168 + dx * sa + dy * ca)
    sun = place(-52, -34)
    c.disc(sun[0], sun[1], 24, (250, 205, 80))
    hill = [place(-92, 68), place(-30, 6), place(28, 44), place(70, 0), place(92, 68)]
    c.poly(hill, (96, 168, 96))


def shelf_plant(c):
    """The one plant that survived, trembling on its shelf."""
    c.outlined_poly([(806, 252), (992, 252), (992, 272), (806, 272)], (122, 78, 46), 6)
    c.outlined_poly([(858, 196), (940, 196), (928, 252), (870, 252)], (176, 92, 58), 6)
    c.poly([(858, 196), (940, 196), (936, 216), (862, 216)], (196, 112, 72))
    for ang, ln in ((-2.2, 96), (-1.57, 116), (-0.95, 96), (-1.9, 76), (-1.25, 76)):
        cx = 899 + math.cos(ang) * ln * 0.42
        cy = 196 + math.sin(ang) * ln * 0.42
        c.leaf(cx, cy, ln, 34, ang, (70, 160, 84))
    for dx in (-72, 72):                        # trembling ticks
        for dy in (-26, 6):
            c.line((899 + dx, 150 + dy), (899 + dx + (10 if dx > 0 else -10), 166 + dy),
                   6, (140, 120, 96))


def evidence_tent(c, cx, cy, s=1.0):
    """Blank yellow crime-scene marker (no numbers: wordless)."""
    front = [(cx - 44 * s, cy), (cx, cy - 74 * s), (cx + 30 * s, cy)]
    side = [(cx, cy - 74 * s), (cx + 52 * s, cy - 58 * s), (cx + 66 * s, cy), (cx + 30 * s, cy)]
    c.outlined_poly(side, (214, 164, 32), 6)
    c.outlined_poly(front, (250, 204, 48), 6)
    c.line((cx, cy - 74 * s), (cx - 6 * s, cy - 6 * s), 5, (190, 140, 24))


def pawprint(c, cx, cy, angle, color, s=1.0):
    ca, sa = math.cos(angle), math.sin(angle)

    def place(dx, dy):
        return (cx + (dx * ca - dy * sa) * s, cy + (dx * sa + dy * ca) * s)
    pad = place(0, 8)
    c.ellipse(pad[0], pad[1], 17 * s, 14 * s, color, angle)
    for dx, dy in ((-20, -12), (0, -20), (20, -12)):
        toe = place(dx, dy)
        c.ellipse(toe[0], toe[1], 8.5 * s, 11 * s, color, angle)


# ---------------------------------------------------------------- cat
def draw_cat(c, fur, fur_dark, cream, paw_target, leaf_on_head=False,
             cheek_smudge=None, chest_splash=None):
    """Proud sitting cat, chin up, gaze averted. One front leg reaches out
    to paw_target (the paw itself is drawn later, on top of the mess)."""
    cx = 392
    # tail curling around the front, striped, cream tip
    tail = c.bezier((238, 780), (84, 700), (78, 470), (196, 352))
    c.stroke(tail, 64, INK)
    c.stroke(tail, 50, fur)
    for i in (6, 11, 16, 21):
        x, y = tail[i]
        c.line((x - 24, y - 8), (x + 24, y + 10), 13, fur_dark)
    c.stroke(tail[26:], 50, cream)
    # body: proud pear with puffed chest
    c.outlined_ellipse(cx, 648, 208, 238, fur, 8)
    c.outlined_ellipse(cx - 168, 806, 96, 104, fur, 8)      # haunch
    c.ellipse(cx - 6, 668, 118, 178, cream)                  # chest
    for i, (dx, dy, ln) in enumerate(((-186, 560, 52), (-196, 640, 58), (-186, 724, 52))):
        c.arc(cx + dx + 40, dy, 46, 30, 2.5, 3.9, 13, fur_dark)
    # straight front leg, planted like a statue
    c.line((cx - 78, 716), (cx - 84, 884), 84, INK)
    c.line((cx - 78, 716), (cx - 84, 884), 68, fur)
    c.outlined_ellipse(cx - 84, 902, 58, 34, cream, 7)
    for dx in (-20, 2, 24):
        c.line((cx - 84 + dx, 884), (cx - 84 + dx, 910), 5, INK)
    # hind paw peeking out
    c.outlined_ellipse(cx - 196, 902, 62, 32, cream, 7)
    for dx in (-22, 0, 22):
        c.line((cx - 196 + dx, 886), (cx - 196 + dx, 910), 5, INK)
    if chest_splash:
        for dx, dy, r in chest_splash:
            c.blob(cx + dx, 640 + dy, r, r * 0.8, (107, 58, 31), 0.25, dx)
    # ears (one cocked, listening for trouble)
    ear_l = [(cx - 158, 300), (cx - 188, 128), (cx - 52, 206)]
    ear_r = [(cx + 158, 300), (cx + 196, 142), (cx + 56, 204)]
    c.outlined_poly(ear_l, fur, 8)
    c.outlined_poly(ear_r, fur, 8)
    c.poly([(cx - 146, 272), (cx - 164, 168), (cx - 82, 218)], (244, 164, 164))
    c.poly([(cx + 146, 272), (cx + 172, 180), (cx + 84, 216)], (244, 164, 164))
    # head held high
    c.outlined_ellipse(cx, 368, 188, 162, fur, 8)
    c.ellipse(cx, 440, 112, 76, cream)                       # muzzle
    for dx in (-56, 0, 56):                                  # forehead stripes
        c.line((cx + dx, 226), (cx + dx * 1.15, 282), 14, fur_dark)
    for side in (-1, 1):                                     # cheek stripes
        c.line((cx + side * 168, 392), (cx + side * 122, 404), 12, fur_dark)
        c.line((cx + side * 164, 440), (cx + side * 120, 444), 12, fur_dark)
    # innocent wide eyes, pupils averted up-and-away from the mess
    for side in (-1, 1):
        ex = cx + side * 76
        c.outlined_ellipse(ex, 366, 42, 48, (255, 252, 244), 6)
        c.disc(ex - 18, 342, 21, (52, 96, 64))               # iris
        c.disc(ex - 18, 342, 11, INK)                        # pupil
        c.disc(ex - 24, 334, 6, (255, 255, 255))             # glint
        c.arc(ex, 352, 46, 50, math.pi * 1.08, math.pi * 1.92, 8, INK)  # lid
        c.arc(ex - 6, 300, 40, 26, math.pi * 1.15, math.pi * 1.85, 9, fur_dark)  # brow up
    # nose + tiny flat "nothing happened" mouth
    c.outlined_poly([(cx - 20, 428), (cx + 20, 428), (cx, 452)], (232, 116, 128), 5)
    c.line((cx, 452), (cx, 466), 6, INK)
    c.arc(cx - 20, 462, 20, 13, 0.15 * math.pi, 0.95 * math.pi, 6, INK)
    c.arc(cx + 20, 462, 20, 13, 0.05 * math.pi, 0.85 * math.pi, 6, INK)
    # whiskers, stiff with dignity
    for side in (-1, 1):
        for dy, tilt in ((-16, -26), (2, -4), (20, 20)):
            c.line((cx + side * 84, 438 + dy),
                   (cx + side * 216, 438 + dy + tilt), 5, (120, 96, 72))
    if cheek_smudge:
        for dx, dy, r in cheek_smudge:
            c.blob(cx + dx, 430 + dy, r, r * 0.75, (92, 60, 38), 0.3, dx * 0.1)
    if leaf_on_head:
        c.leaf(cx + 96, 196, 104, 44, -0.7, (70, 160, 84))


def draw_reaching_leg(c, fur, fur_dark, paw):
    shoulder = (545, 672)
    dx, dy = paw[0] - shoulder[0], paw[1] - shoulder[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * 30, dx / length * 30
    c.poly([(shoulder[0] + nx, shoulder[1] + ny), (paw[0] + nx, paw[1] + ny),
            (paw[0] - nx, paw[1] - ny), (shoulder[0] - nx, shoulder[1] - ny)], fur)
    c.line((shoulder[0] + nx, shoulder[1] + ny), (paw[0] + nx, paw[1] + ny), 7, INK)
    c.line((shoulder[0] - nx, shoulder[1] - ny), (paw[0] - nx, paw[1] - ny), 7, INK)
    mx = shoulder[0] + (paw[0] - shoulder[0]) * 0.4
    my = shoulder[1] + (paw[1] - shoulder[1]) * 0.4
    c.line((mx - 24, my - 18), (mx + 18, my + 24), 13, fur_dark)


def draw_paw_on(c, pos, cream):
    c.outlined_ellipse(pos[0], pos[1], 56, 38, cream, 7, rot=0.35)
    for dx, dy in ((-30, 16), (-6, 26), (20, 22)):
        c.line((pos[0] + dx, pos[1] + dy - 18), (pos[0] + dx + 4, pos[1] + dy + 8), 5, INK)
    for dx, dy, r in ((-18, -12, 13), (14, -18, 10), (30, 2, 8)):   # soil on the paw
        c.blob(pos[0] + dx, pos[1] + dy, r, r * 0.8, (92, 60, 38), 0.3, dx)


# ---------------------------------------------------------------- scenes
def scene_flowerpot(c):
    room(c, (246, 226, 196), (178, 124, 82), (38, 122, 116), (232, 196, 120))
    tilted_picture(c)
    shelf_plant(c)
    paw = (692, 620)
    draw_cat(c, (240, 148, 64), (196, 104, 40), (253, 240, 218), paw,
             leaf_on_head=True,
             cheek_smudge=[(132, 16, 20), (150, 42, 13), (108, 46, 10)])
    # soil spill spreading from the pot toward the viewer
    c.ellipse(730, 866, 246, 70, (28, 96, 90))               # contact shadow on rug
    c.blob(706, 856, 238, 76, (84, 54, 34), 0.16, 1.3)
    c.blob(672, 836, 190, 58, (104, 70, 44), 0.18, 4.0)
    for i in range(46):                                      # soil crumbs
        ang = i * 2.39996
        rr = 30 + (i * 37) % 210
        x = 690 + rr * math.cos(ang)
        y = 852 + rr * 0.32 * math.sin(ang)
        c.disc(x, y, 4 + (i % 4) * 2, (66, 42, 26) if i % 2 else (128, 90, 58))
    # overturned terracotta pot, mouth toward the cat
    c.outlined_poly([(640, 598), (852, 648), (852, 836), (640, 792)],
                    (196, 102, 62), 8)
    c.poly([(640, 730), (852, 776), (852, 836), (640, 792)], (168, 82, 48))
    c.poly([(676, 610), (716, 618), (716, 796), (676, 786)], (222, 138, 92))
    c.ellipse(852, 742, 40, 94, INK)
    c.ellipse(852, 742, 32, 86, (176, 92, 56))
    c.outlined_ellipse(640, 695, 52, 102, (210, 118, 74), 8)
    c.ellipse(640, 695, 36, 84, (84, 54, 34))                # soil in the mouth
    c.curve((806, 676), (772, 716), (800, 744), (766, 792), 6, (120, 58, 34))  # crack
    # the plant, sprawled in defeat, one flower face-down
    for ang, ln, gx, gy in ((-2.75, 124, 562, 778), (-2.2, 112, 592, 820),
                            (-1.75, 100, 648, 848), (-3.05, 98, 556, 722),
                            (-1.35, 92, 706, 856)):
        c.line((640, 720), (gx, gy), 9, (44, 110, 58))
        c.leaf(gx, gy, ln, 52, ang, (70, 160, 84))
    for i in range(6):
        t = 2 * math.pi * i / 6
        c.outlined_ellipse(520 + 30 * math.cos(t), 842 + 24 * math.sin(t),
                           26, 20, (244, 150, 178), 5, rot=t)
    c.outlined_ellipse(520, 842, 20, 17, (250, 205, 80), 5)
    c.leaf(756, 520, 62, 30, -2.4, (70, 160, 84))            # one leaf still falling
    c.leaf(700, 452, 46, 24, -1.9, (92, 178, 100))           # and a second, higher up
    c.arc(640, 560, 60, 34, -2.6, -0.5, 6, (150, 128, 100))  # pot still rocking
    c.arc(640, 552, 84, 46, -2.5, -0.6, 5, (176, 152, 120))  # fainter echo of the rock
    # broken shard + muddy pawprint trail back to the culprit
    c.outlined_poly([(928, 948), (986, 922), (974, 966)], (196, 102, 62), 6)
    pawprint(c, 452, 758, 0.5, (146, 104, 70), 0.85)         # soil print on the chest
    pawprint(c, 532, 960, -0.55, (70, 44, 28), 0.95)
    pawprint(c, 452, 978, -0.95, (70, 44, 28), 0.9)
    pawprint(c, 376, 982, -1.3, (70, 44, 28), 0.85)
    evidence_tent(c, 706, 958, 0.92)
    evidence_tent(c, 946, 902, 0.8)
    draw_reaching_leg(c, (240, 148, 64), (196, 104, 40), paw)
    draw_paw_on(c, paw, (253, 240, 218))                     # paw still on the pot


def scene_coffee(c):
    room(c, (222, 232, 206), (164, 116, 80), (178, 84, 64), (246, 220, 180))
    tilted_picture(c)
    shelf_plant(c)
    paw = (660, 700)
    draw_cat(c, (58, 56, 66), (34, 32, 40), (250, 248, 242), paw,
             chest_splash=[(30, -60, 30), (64, 10, 20), (-6, 44, 16)])
    # coffee flood with a tendril pointing at the culprit
    c.blob(724, 856, 262, 84, (94, 52, 28), 0.15, 2.1)
    c.blob(696, 838, 200, 62, (116, 66, 36), 0.17, 5.0)
    c.stroke(c.bezier((560, 880), (480, 906), (430, 896), (392, 916)), 34, (106, 60, 32))
    for x, y, ln in ((640, 820, 120), (760, 884, 150), (560, 884, 80)):
        c.line((x, y), (x + ln, y - 8), 10, (196, 150, 104))  # glossy streaks
    for i in range(18):
        ang = i * 2.39996
        rr = 120 + (i * 53) % 190
        c.disc(716 + rr * math.cos(ang), 856 + rr * 0.34 * math.sin(ang),
               5 + (i % 3) * 3, (94, 52, 28))
    # toppled mug, handle up, coffee still pouring out
    c.arc(884, 640, 62, 74, -1.9, 1.5, 30, INK)
    c.arc(884, 640, 62, 74, -1.9, 1.5, 18, (198, 64, 56))
    c.outlined_poly([(656, 606), (866, 648), (866, 820), (656, 780)],
                    (222, 84, 72), 8)
    c.poly([(656, 716), (866, 754), (866, 820), (656, 780)], (196, 64, 56))
    c.poly([(700, 616), (866, 648), (866, 690), (700, 660)], (246, 238, 224))
    c.ellipse(866, 734, 38, 86, INK)
    c.ellipse(866, 734, 30, 78, (198, 64, 56))
    c.outlined_ellipse(656, 693, 50, 92, (246, 238, 224), 8)
    c.ellipse(656, 693, 36, 76, (84, 44, 24))
    c.stroke(c.bezier((640, 752), (606, 806), (620, 836), (596, 862)), 22, (106, 60, 32))
    # spoon + sugar cubes scattered
    c.line((806, 934), (896, 886), 16, INK)
    c.line((806, 934), (896, 886), 9, (196, 202, 208))
    c.outlined_ellipse(918, 876, 34, 22, (214, 220, 226), 6, rot=-0.5)
    for x, y, a in ((540, 806, 0.4), (952, 790, -0.3), (606, 758, 0.9)):
        c.outlined_poly(rot_rect(x, y, 44, 44, a), (252, 250, 246), 6)
    # steam curls rising from the flood
    for x in (620, 730, 826):
        c.curve((x, 780), (x - 34, 716), (x + 34, 668), (x - 8, 596),
                9, (168, 178, 170))
    pawprint(c, 596, 922, -0.5, (196, 150, 104))
    pawprint(c, 506, 962, -0.9, (94, 52, 28), 0.95)
    pawprint(c, 420, 972, -1.25, (94, 52, 28), 0.9)
    evidence_tent(c, 648, 968, 0.92)
    evidence_tent(c, 946, 838, 0.8)
    draw_reaching_leg(c, (58, 56, 66), (34, 32, 40), paw)
    draw_paw_on(c, paw, (250, 248, 242))


SCENES = {"flowerpot": scene_flowerpot, "coffee": scene_coffee}


def downsample(px):
    """Box-average the 2x supersampled buffer to 1024x1024 RGB rows."""
    out = bytearray(1024 * 1024 * 3)
    row = W * 3
    for y in range(1024):
        top = (2 * y) * row
        bot = top + row
        dst = y * 1024 * 3
        for x in range(1024):
            i = top + 6 * x
            j = bot + 6 * x
            o = dst + 3 * x
            out[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            out[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
            out[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    scene = sys.argv[1] if len(sys.argv) > 1 else "flowerpot"
    if scene not in SCENES:
        raise SystemExit("unknown scene: " + scene)
    canvas = Canvas()
    SCENES[scene](canvas)
    rgb = downsample(canvas.px)
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, rgb)
    print("wrote %s (%d bytes, 1024x1024, scene=%s)" % (path, size, scene))


if __name__ == "__main__":
    main()
