import math
import os
import struct
import zlib

# One 1024x1024 picture, drawn with the standard library only and
# rendered at 2x then box-downsampled for clean storybook edges:
# a tiny sleepy owl barista, one eye half-shut, feathers ruffled,
# pouring steamed milk into a big mug whose latte heart has come
# out hilariously crooked -- one lobe huge, the other drooping,
# the tip bent sideways, while the owl stares at it in dismay.
SS = 2
W = 1024 * SS
H = 1024 * SS
px = bytearray(W * H * 3)


def C(hexs):
    return bytes((int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16)))


INK = C("#4a2e1f")
CREAM = C("#fff3dc")
PAPER = C("#fff8ea")


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = col * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    x = int(x * SS); y = int(y * SS); w = int(w * SS); h = int(h * SS)
    for yy in range(y, y + h):
        span(yy, x, x + w - 1, col)


def ellipse(cx, cy, rx, ry, col):
    cx *= SS; cy *= SS; rx *= SS; ry *= SS
    y0 = int(cy - ry); y1 = int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if -1 <= t <= 1:
            dx = rx * math.sqrt(1 - t * t)
            span(y, int(cx - dx), int(cx + dx), col)


def poly(pts, col):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(p)):
            x1, y1 = p[i]
            x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, int(nodes[i]), int(nodes[i + 1]), col)


def line(x1, y1, x2, y2, w, col):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS / 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, w / 2, col)


def curve(pts, w, col):
    # Catmull-Rom through pts, drawn as thick segments.
    p = [pts[0]] + list(pts) + [pts[-1]]
    prev = None
    for i in range(1, len(p) - 2):
        for j in range(25):
            t = j / 25
            x = 0.5 * ((2 * p[i][0]) + (-p[i - 1][0] + p[i + 1][0]) * t +
                       (2 * p[i - 1][0] - 5 * p[i][0] + 4 * p[i + 1][0] - p[i + 2][0]) * t * t +
                       (-p[i - 1][0] + 3 * p[i][0] - 3 * p[i + 1][0] + p[i + 2][0]) * t * t * t)
            y = 0.5 * ((2 * p[i][1]) + (-p[i - 1][1] + p[i + 1][1]) * t +
                       (2 * p[i - 1][1] - 5 * p[i][1] + 4 * p[i + 1][1] - p[i + 2][1]) * t * t +
                       (-p[i - 1][1] + 3 * p[i][1] - 3 * p[i + 1][1] + p[i + 2][1]) * t * t * t)
            if prev:
                line(prev[0], prev[1], x, y, w, col)
            prev = (x, y)


def ring(cx, cy, rx, ry, w, col, a0=0, a1=360):
    prev = None
    steps = max(24, int(abs(a1 - a0) * 1.2))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], pt[0], pt[1], w, col)
        prev = pt


def lerp(c1, c2, t):
    return bytes((int(c1[0] + (c2[0] - c1[0]) * t),
                  int(c1[1] + (c2[1] - c1[1]) * t),
                  int(c1[2] + (c2[2] - c1[2]) * t)))


def heart(cx, cy, s, col, skew=0.0, squash=1.0, rot=0.0):
    pts = []
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        x = x * s / 16
        y = -y * s / 16 * squash
        x += skew * y
        xr = x * math.cos(rot) - y * math.sin(rot)
        yr = x * math.sin(rot) + y * math.cos(rot)
        pts.append((cx + xr, cy + yr))
    poly(pts, col)
    return pts


# ---- cafe wall -------------------------------------------------------------
top = C("#ffe9c8"); bot = C("#ffc9a3")
for y in range(H):
    span(y, 0, W - 1, lerp(top, bot, y / H))
# wall dots / wallpaper sprigs
for gx in range(60, 1024, 120):
    for gy in range(70, 720, 120):
        ellipse(gx + (30 if (gy // 120) % 2 else 0), gy, 5, 5, C("#f7c489"))

# arched morning window, left
wx, wy, ww, wh = 58, 96, 252, 452
for y in range(wy, wy + wh):
    t = (y - wy) / wh
    col = lerp(C("#bfe6f2"), C("#fff0bd"), t)
    if y < wy + ww // 2:
        dy = (wy + ww // 2 - y) / (ww // 2)
        dx = ww // 2 * math.sqrt(max(0, 1 - dy * dy))
        span(int(y * SS), int((wx + ww // 2 - dx) * SS), int((wx + ww // 2 + dx) * SS), col)
        span(int(y * SS) + 1, int((wx + ww // 2 - dx) * SS), int((wx + ww // 2 + dx) * SS), col)
    else:
        rect(wx, y, ww, 1, col)
ellipse(wx + 178, wy + 128, 44, 44, C("#ffd95e"))
ellipse(wx + 178, wy + 128, 34, 34, C("#ffe98a"))
poly([(wx, wy + wh), (wx + 90, wy + 330), (wx + 170, wy + wh)], C("#9fd0a8"))
poly([(wx + 110, wy + wh), (wx + 205, wy + 356), (wx + ww, wy + wh)], C("#7fb98d"))
rect(wx + ww // 2 - 5, wy + 20, 10, wh - 20, C("#8a5a3b"))
rect(wx, wy + 250, ww, 10, C("#8a5a3b"))
ring(wx + ww // 2, wy + ww // 2, ww // 2, ww // 2, 13, C("#8a5a3b"), 180, 360)
line(wx, wy + ww // 2, wx, wy + wh, 13, C("#8a5a3b"))
line(wx + ww, wy + ww // 2, wx + ww, wy + wh, 13, C("#8a5a3b"))
line(wx - 8, wy + wh, wx + ww + 8, wy + wh, 16, C("#8a5a3b"))
# curtains
poly([(wx + 4, wy + 60), (wx + 58, wy + 96), (wx + 40, wy + 300), (wx + 6, wy + 330)], C("#e4574d"))
poly([(wx + ww - 4, wy + 60), (wx + ww - 58, wy + 96), (wx + ww - 40, wy + 300), (wx + ww - 6, wy + 330)], C("#e4574d"))

# bunting across the top
curve([(0, 34), (260, 92), (520, 44), (790, 96), (1024, 30)], 5, INK)
flag_cols = ["#e4574d", "#2e8b84", "#f2b134", "#7fb98d", "#e88bb0"]
for i, fx in enumerate(range(56, 1000, 92)):
    fy = 62 + 26 * math.sin(fx / 170)
    poly([(fx, fy), (fx + 54, fy + 4), (fx + 27, fy + 58)], C(flag_cols[i % 5]))

# shelf with jars, right
rect(716, 238, 262, 14, C("#8a5a3b"))
for jx, jc, jh in [(736, "#2e8b84", 74), (806, "#f2b134", 92), (880, "#e88bb0", 66)]:
    rect(jx, 238 - jh, 52, jh, C(jc))
    rect(jx - 3, 238 - jh - 12, 58, 14, INK)
    ellipse(jx + 26, 238 - jh // 2, 13, 13, PAPER)
rect(716, 356, 262, 14, C("#8a5a3b"))
for cx2 in (752, 832, 912):
    poly([(cx2 - 26, 316), (cx2 + 26, 316), (cx2 + 19, 356), (cx2 - 19, 356)], PAPER)
    ring(cx2 + 30, 336, 13, 15, 7, PAPER, -80, 80)
    ellipse(cx2, 318, 24, 6, C("#c68a4b"))
# hanging lamp, clear of the shelf
line(968, 0, 968, 84, 6, INK)
poly([(922, 140), (1014, 140), (988, 84), (948, 84)], C("#2e8b84"))
ellipse(968, 148, 22, 14, C("#ffe98a"))

# ---- counter ---------------------------------------------------------------
rect(0, 742, 1024, 282, C("#9c6642"))
rect(0, 726, 1024, 34, C("#b57e52"))
line(0, 726, 1024, 726, 7, INK)
for gx in range(40, 1024, 150):
    line(gx, 790, gx - 26, 1010, 5, C("#86552f"))
ellipse(800, 902, 215, 34, C("#86552f"))          # mug shadow
ellipse(432, 806, 235, 30, C("#86552f"))          # owl shadow

# ---- the owl ---------------------------------------------------------------
ox, oy = 432, 512                                  # body centre
# ruffled tail / side feathers behind body
for sx, sy, ex, ey in [(268, 560, 196, 640), (276, 620, 210, 716), (596, 560, 668, 636)]:
    poly([(sx, sy), (ex, ey), (sx + 34, sy + 74)], C("#71452a"))
# body
ellipse(ox, oy + 118, 196, 238, C("#8a5a3b"))
ellipse(ox, oy + 118, 196, 238, C("#8a5a3b"))
ring(ox, oy + 118, 194, 236, 9, INK)
# belly
ellipse(ox, oy + 196, 128, 150, C("#f7e3c3"))
for fy in range(oy + 118, oy + 300, 44):
    ring(ox - 52, fy, 30, 20, 6, C("#e3c491"), 15, 165)
    ring(ox + 52, fy, 30, 20, 6, C("#e3c491"), 15, 165)
# head
ellipse(ox, oy - 118, 208, 186, C("#96633d"))
ring(ox, oy - 118, 206, 184, 9, INK)
# ear tufts + one bent ruffled feather
poly([(ox - 168, oy - 238), (ox - 226, oy - 342), (ox - 92, oy - 282)], C("#71452a"))
poly([(ox + 168, oy - 238), (ox + 232, oy - 330), (ox + 92, oy - 282)], C("#71452a"))
curve([(ox + 30, oy - 296), (ox + 66, oy - 366), (ox + 128, oy - 356)], 17, C("#71452a"))
curve([(ox - 40, oy - 300), (ox - 84, oy - 352), (ox - 130, oy - 330)], 15, C("#71452a"))
# ruffled cheek spikes
for sx, sy in [(ox - 196, oy - 150), (ox - 204, oy - 84), (ox + 196, oy - 150), (ox + 204, oy - 84)]:
    d = -1 if sx < ox else 1
    poly([(sx, sy), (sx + d * 52, sy + 22), (sx, sy + 48)], C("#71452a"))
# face discs
ellipse(ox - 84, oy - 128, 92, 104, C("#fff1d6"))
ellipse(ox + 84, oy - 128, 92, 104, C("#fff1d6"))
ellipse(ox, oy - 58, 74, 62, C("#fff1d6"))
# barista cap, tilted
poly([(ox - 150, oy - 262), (ox + 128, oy - 292), (ox + 162, oy - 238), (ox - 118, oy - 212)], C("#fff8ea"))
line(ox - 118, oy - 212, ox + 162, oy - 238, 10, INK)
ellipse(ox - 8, oy - 292, 104, 42, PAPER)
ring(ox - 8, oy - 292, 102, 40, 7, C("#e3c491"), 180, 360)
heart(ox + 22, oy - 252, 26, C("#e4574d"))
# wide eye (viewer left), staring down-right at the mug
ellipse(ox - 84, oy - 138, 47, 55, PAPER)
ring(ox - 84, oy - 138, 46, 54, 7, INK)
ellipse(ox - 62, oy - 118, 25, 30, INK)
ellipse(ox - 70, oy - 130, 9, 11, PAPER)
ellipse(ox - 52, oy - 104, 5, 6, PAPER)
# half-shut eye (viewer right): heavy lid, lashes, sleepy pupil peeking
ellipse(ox + 84, oy - 138, 47, 55, PAPER)
ring(ox + 84, oy - 138, 46, 54, 7, INK)
ellipse(ox + 92, oy - 104, 17, 18, INK)
ellipse(ox + 86, oy - 110, 6, 7, PAPER)
# heavy curved lid drooping over the top half of the eye
lid = []
for i in range(25):
    a = math.pi + math.pi * i / 24
    lid.append((ox + 84 + 52 * math.cos(a), oy - 138 + 60 * math.sin(a)))
for i in range(25):
    t = i / 24
    lid.append((ox + 136 - 104 * t, oy - 138 + 26 * math.sin(math.pi * t)))
poly(lid, C("#b57e52"))
curve([(ox + 38, oy - 136), (ox + 84, oy - 108), (ox + 130, oy - 136)], 9, INK)
for lx, ly in [(ox + 56, oy - 122), (ox + 84, oy - 112), (ox + 112, oy - 122)]:
    line(lx, ly, lx - 2, ly + 12, 6, INK)
# brows: one raised in alarm, one drooping
curve([(ox - 132, oy - 216), (ox - 84, oy - 238), (ox - 36, oy - 220)], 11, INK)
curve([(ox + 40, oy - 224), (ox + 88, oy - 210), (ox + 130, oy - 220)], 11, INK)
# beak: small open "o" of concentration
ellipse(ox, oy - 56, 30, 22, C("#f2a03d"))
ring(ox, oy - 56, 29, 21, 6, INK)
ellipse(ox, oy - 50, 13, 10, C("#8a3b2e"))
ellipse(ox, oy - 44, 9, 6, C("#e88bb0"))
# blush
ellipse(ox - 150, oy - 62, 34, 19, C("#f2a49a"))
ellipse(ox + 152, oy - 62, 34, 19, C("#f2a49a"))
# Zzz drifting from the sleepy side
for zx, zy, zs in [(ox - 262, oy - 330, 24), (ox - 306, oy - 382, 34)]:
    line(zx - zs // 2, zy - zs // 2, zx + zs // 2, zy - zs // 2, 10, C("#2e8b84"))
    line(zx + zs // 2, zy - zs // 2, zx - zs // 2, zy + zs // 2, 10, C("#2e8b84"))
    line(zx - zs // 2, zy + zs // 2, zx + zs // 2, zy + zs // 2, 10, C("#2e8b84"))

# apron over belly
poly([(ox - 118, oy + 66), (ox + 118, oy + 66), (ox + 142, oy + 330), (ox - 142, oy + 330)], C("#2e8b84"))
line(ox - 118, oy + 66, ox - 142, oy + 330, 8, INK)
line(ox + 118, oy + 66, ox + 142, oy + 330, 8, INK)
line(ox - 142, oy + 330, ox + 142, oy + 330, 8, INK)
curve([(ox - 118, oy + 66), (ox, oy + 108), (ox + 118, oy + 66)], 16, C("#256f69"))
rect(ox - 58, oy + 216, 116, 86, C("#256f69"))
line(ox - 58, oy + 216, ox + 58, oy + 216, 7, INK)
heart(ox, oy + 258, 30, C("#ffd95e"))
# name tag
rect(ox + 58, oy + 116, 74, 40, PAPER)
heart(ox + 95, oy + 136, 17, C("#e4574d"))
# feet on the counter
for fx in (ox - 96, ox + 96):
    ellipse(fx, oy + 352, 52, 20, C("#f2a03d"))
    for tx in (-30, 0, 30):
        line(fx + tx, oy + 340, fx + tx, oy + 364, 6, INK)

# left wing resting on counter, feathers splayed
poly([(ox - 178, oy + 96), (ox - 268, oy + 252), (ox - 196, oy + 300), (ox - 118, oy + 196)], C("#71452a"))
for i in range(4):
    line(ox - 238 + i * 22, oy + 262, ox - 252 + i * 26, oy + 306, 8, INK)

# ---- mug with the crooked heart -------------------------------------------
mx, my = 792, 742                                  # mug centre / rim centre
ellipse(mx, my + 158, 196, 36, PAPER)              # saucer
ring(mx, my + 158, 194, 34, 7, C("#d9c8ae"))
ellipse(mx, my + 150, 150, 26, C("#efe0c8"))
# handle
ring(mx + 168, my + 66, 58, 66, 30, C("#e4574d"), -78, 78)
ring(mx + 168, my + 66, 58, 66, 8, INK, -78, 78)
# body
poly([(mx - 168, my), (mx + 168, my), (mx + 138, my + 148), (mx - 138, my + 148)], C("#e4574d"))
ellipse(mx, my + 148, 138, 26, C("#e4574d"))
line(mx - 168, my, mx - 138, my + 148, 9, INK)
line(mx + 168, my, mx + 138, my + 148, 9, INK)
ring(mx, my + 148, 136, 24, 8, INK, 8, 172)
# polka dots + a hopeful little star
for dx, dy in [(-104, 58), (-36, 96), (44, 62), (104, 102), (0, 128)]:
    ellipse(mx + dx, my + dy, 13, 13, C("#ffb3ab"))
heart(mx + 2, my + 92, 30, PAPER)
# latte surface
ellipse(mx, my, 168, 54, PAPER)
ellipse(mx, my, 154, 46, C("#c68a4b"))
ellipse(mx, my, 138, 39, C("#d99e5f"))
ring(mx, my, 166, 52, 8, INK)
# THE crooked heart: big left lobe, drooping right lobe, bent tip.
# Drawn as one skewed, rotated, squashed heart plus a droop blob and
# a sideways flick, in foam white with a caramel outline pass first.
hpts = heart(mx - 10, my - 4, 92, CREAM, skew=0.42, squash=0.55, rot=-0.20)
for i in range(len(hpts)):
    a = hpts[i]; b = hpts[(i + 1) % len(hpts)]
    line(a[0], a[1], b[0], b[1], 6, C("#a96a33"))
# notch carved back in so the two unequal lobes read as a heart
poly([(mx - 30, my - 44), (mx + 4, my - 42), (mx - 18, my - 16)], C("#d99e5f"))
ellipse(mx - 58, my - 22, 24, 10, PAPER)           # foam highlight
for dx, dy, r in [(-118, 8, 9), (122, -6, 8), (-92, -20, 7), (96, 26, 7)]:
    ellipse(mx + dx, my + dy, r, r // 2 + 2, CREAM)
# a drip escaping over the rim -- the gag's punctuation
curve([(mx - 148, my + 6), (mx - 158, my + 44), (mx - 150, my + 78)], 17, C("#d99e5f"))
ellipse(mx - 150, my + 86, 12, 15, C("#d99e5f"))

# ---- pitcher + pouring wing -------------------------------------------------
# wing reaching right and up to the pitcher handle
poly([(ox + 150, oy + 70), (612, 470), (652, 528), (ox + 168, oy + 196)], C("#71452a"))
for i in range(3):
    line(616 + i * 16, 500 + i * 8, 646 + i * 14, 536 + i * 6, 8, INK)
# pitcher body, tilted toward the mug
poly([(618, 420), (724, 392), (756, 520), (700, 586), (628, 566), (606, 478)], C("#c9d4d8"))
line(618, 420, 606, 478, 8, INK)
line(606, 478, 628, 566, 8, INK)
line(628, 566, 700, 586, 8, INK)
line(700, 586, 756, 520, 8, INK)
ellipse(671, 406, 58, 20, C("#e8f0f2"))
ring(671, 406, 56, 18, 7, INK)
ellipse(671, 406, 44, 13, PAPER)                   # steamed milk inside
poly([(724, 392), (782, 428), (748, 462), (716, 436)], C("#c9d4d8"))   # spout
line(724, 392, 782, 428, 8, INK)
line(782, 428, 748, 462, 8, INK)
ring(612, 492, 34, 52, 15, C("#9fb4ba"), 96, 264)  # handle
ellipse(656, 486, 20, 62, C("#e8f0f2"))            # steel highlight
# wing-tip feathers gripping the handle
for i in range(3):
    ellipse(600 + i * 8, 462 + i * 30, 26, 15, C("#71452a"))
# milk stream: one careful ribbon from spout to the crooked heart
curve([(776, 436), (792, 520), (782, 612), (788, 688)], 15, PAPER)
curve([(776, 436), (792, 520), (782, 612), (788, 688)], 7, CREAM)
for dx, dy in [(-26, 700), (30, 706), (-6, 722)]:
    ellipse(mx + dx, dy, 8, 6, PAPER)

# steam curls (heart-shaped, of course)
curve([(mx + 132, my - 52), (mx + 160, my - 110), (mx + 122, my - 160), (mx + 150, my - 210)], 12, C("#ffffff"))

# croissant on a plate, left of the owl
ellipse(150, 806, 104, 26, PAPER)
ring(150, 806, 102, 24, 6, C("#d9c8ae"))
for dx, r in [(-58, 26), (-28, 36), (6, 42), (40, 34), (66, 24)]:
    ellipse(150 + dx, 782 - abs(dx) // 6, r, r - 8, C("#e0a458"))
    ring(150 + dx, 782 - abs(dx) // 6, r - 4, r - 12, 5, C("#b57e3a"), 200, 340)
# scattered coffee beans
for bx, by in [(286, 856), (330, 892), (620, 902), (668, 866), (206, 912), (946, 920)]:
    ellipse(bx, by, 17, 12, C("#6b3f24"))
    curve([(bx - 12, by), (bx, by - 5), (bx + 12, by)], 5, C("#4a2a16"))

# ---- downsample 2x and write PNG -------------------------------------------
MASK = int.from_bytes(b"\xfe" * (W * 3), "big")
rows = []
for oy2 in range(1024):
    r0 = bytes(px[(2 * oy2 * W) * 3:(2 * oy2 * W + W) * 3])
    r1 = bytes(px[((2 * oy2 + 1) * W) * 3:((2 * oy2 + 1) * W + W) * 3])
    a = int.from_bytes(r0, "big")
    b = int.from_bytes(r1, "big")
    v = ((a & MASK) >> 1) + ((b & MASK) >> 1)
    h = ((v & MASK) >> 1) + (((v >> 24) & MASK) >> 1)
    hb = h.to_bytes(W * 3, "big")
    out = bytearray(1024 * 3)
    out[0::3] = hb[3::6]
    out[1::3] = hb[4::6]
    out[2::3] = hb[5::6]
    rows.append(b"\x00" + bytes(out))
raw = b"".join(rows)


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))


png = (b"\x89PNG\r\n\x1a\n" +
       chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
       chunk(b"IDAT", zlib.compress(raw, 9)) +
       chunk(b"IEND", b""))
os.makedirs("/output", exist_ok=True)
with open("/output/entry.png", "wb") as f:
    f.write(png)
