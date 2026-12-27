"""Paints the picture in the landing page's CTA: the founder and the seven agents on a hill, looking at the sky.

    python infra/blender/paint_hill.py [--out FILE]      (needs numpy, scipy and Pillow, not Blender)

Everything is drawn here, stroke by stroke, so the picture is ours to use. Writes client/public/landing/hill-team.webp.
Positions are in pixels of the finished picture (W x H); it is painted S times larger and then made smaller.
"""

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter

OUT = Path(__file__).resolve().parents[2] / "client/public/landing/hill-team.webp"
W, H, S = 2080, 936, 1.5
PW, PH = int(W * S), int(H * S)
rng = np.random.default_rng(7)


def noise(cell_x, cell_y=None, seed=0):
    """Smooth random field, about -1 to 1. Different cells for x and y give streaks, like a dry brush."""
    r = np.random.default_rng(seed)
    cell_y = cell_y or cell_x
    out = np.zeros((PH, PW), "float32")
    for i in range(3):
        cx, cy = max(cell_x * S / 2**i, 1), max(cell_y * S / 2**i, 1)
        small = Image.fromarray(r.normal(0, 1, (int(PH / cy) + 2, int(PW / cx) + 2)).astype("float32"))
        out += np.asarray(small.resize((PW, PH), Image.BICUBIC)) * 0.6**i
    return out / 1.6


def mix(a, b, t):
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def put(img, mask, color):
    """Covers the masked part (0 to 1) with a colour or a whole picture."""
    img[:] = img * (1 - mask[..., None]) + np.asarray(color, float) * mask[..., None]


def strokes(img, draw_on):
    layer = Image.new("RGBA", (PW, PH))
    draw_on(ImageDraw.Draw(layer))
    x0, y0, x1, y1 = layer.getbbox()
    layer = np.asarray(layer.crop((x0, y0, x1, y1)).convert("RGBa"), "float32")
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - layer[..., 3:] / 255) + layer[..., :3]


Y, X = (np.mgrid[0:PH, 0:PW] / S).astype("float32")

RAGGED = noise(6, 3, 40)


# ---------- sky and clouds ----------
def sky():
    t = (Y / H)[..., None]
    img = mix((36, 118, 190), (92, 170, 222), np.clip(t * 1.5, 0, 1) ** 1.2)
    return img + (noise(90, 14, 1) * 3.5)[..., None]


def cloud(img, puffs, floor, seed):
    """Puffs are (x, y, radius). The rim is torn by a dry brush; the shaded parts are lavender."""
    field = np.full((PH, PW), -9.0)
    light, weight = np.zeros((PH, PW)), np.full((PH, PW), 1e-9)
    for x, y, r in puffs:
        d = 1 - np.hypot(X - x, (Y - y) * 1.08) / r
        w = np.exp(np.clip(d, -4, 1) * 7)  # neighbouring puffs melt into each other
        light += ((x - X) / r * 0.75 + (y - Y) / r) * w
        weight += w
        field = np.maximum(field, d)
    rough = noise(22, 22, seed) * 0.10 + noise(5, 9, seed + 1) * 0.085 + noise(2.2, 7, seed + 2) * 0.05
    under = (floor - Y + noise(60, 5, seed + 3) * 9 + noise(3, 14, seed + 4) * 7) / 60
    body = np.clip(np.minimum(field + rough, under) * 26, 0, 1)
    shade = light / weight + noise(34, 26, seed + 5) * 0.55 + noise(5, 16, seed + 6) * 0.25
    paint = np.where((shade < -0.42)[..., None], (196, 208, 236), (250, 245, 238))
    paint = np.where((shade < -0.95)[..., None], (170, 190, 228), paint)
    paint = np.where((shade > 0.75)[..., None], (255, 253, 248), paint).astype(float)
    paint = gaussian_filter(paint, (1.2, 1.2, 0)) + (noise(3, 12, seed + 7) * 3)[..., None]
    put(img, body, paint)


# ---------- hills ----------
def near_hill(x):
    x = np.asarray(x, float) / W
    return H * (0.612 + np.where(x < 0.36, 0.42, 0.62) * np.abs(x - 0.36) ** 2.05)


def far_hill(x):
    x = np.asarray(x, float) / W
    return H * (0.80 - 0.17 * np.exp(-(((x - 1.02) / 0.27) ** 2)))


def grass(img, top, bottom, palette, count, size, seed, dark):
    """`palette` runs from shade to light. `dark(x, y)` says how much shade there is at a place."""
    palette = np.array(palette, float)
    tone = noise(120, 40, seed) * 0.16 + noise(26, 9, seed + 1) * 0.13
    level = np.clip(0.62 + tone - dark(X, Y), 0, 1) * (len(palette) - 1)
    i = np.clip(level.astype(int), 0, len(palette) - 2)
    base = palette[i] + (palette[i + 1] - palette[i]) * (level - i)[..., None]
    put(img, np.clip((Y - top(X)) * S, 0, 1) * (Y < bottom), base)
    x = rng.uniform(0, W, count)
    y = top(x) + rng.random(count) ** 0.8 * (bottom - top(x)) + 1
    order = np.argsort(y)

    def blades(d):
        for x0, y0 in zip(x[order], y[order]):
            near = (y0 - H * 0.55) / (H * 0.45)
            h = size * (0.45 + 1.5 * max(near, 0)) * rng.uniform(0.6, 1.3)
            px, py = min(int(x0 * S), PW - 1), min(int(y0 * S), PH - 1)
            v = np.clip(level[py, px] / (len(palette) - 1) + rng.normal(0, 0.13), 0, 0.999) * (len(palette) - 1)
            c = mix(palette[int(v)], palette[int(v) + 1], v % 1)
            lean = rng.normal(0.12, 0.25) * h
            d.line([(x0 * S, y0 * S), ((x0 + lean) * S, (y0 - h) * S)], fill=(*c.astype(int), 235), width=int(rng.integers(1, 3)))

    strokes(img, blades)


def flowers(img, spots, top):
    def dabs(d):
        for cx, cy, spread, n in spots:
            for _ in range(n):
                x, y = cx + rng.normal(0, spread), cy + rng.normal(0, spread * 0.16)
                if y < top(x) + 5:
                    continue
                r = 1.0 + 2.6 * (y / H - 0.55) * rng.uniform(0.7, 1.5) + 0.7
                c = [(255, 252, 240), (255, 252, 240), (246, 238, 214), (255, 224, 130)][rng.integers(4)]
                d.ellipse([(x - r * 1.35) * S, (y - r * 0.8) * S, (x + r * 1.35) * S, (y + r * 0.8) * S], fill=(*c, 255))

    strokes(img, dabs)


# ---------- the tree ----------
LEAF = [(14, 52, 44), (22, 78, 48), (52, 116, 48), (112, 162, 54), (164, 198, 78)]


def tree(img, x, foot, scale):
    def wood(d):
        limbs = [((2, -70), (50, -130), (96, -200), 13), ((2, -84), (-40, -140), (-88, -200), 12), ((0, 6), (7, -80), (-2, -190), 21)]
        for a, b, c, w in limbs:
            mid = [mix(mix(a, b, t), mix(b, c, t), t) for t in np.linspace(0, 1, 30)]
            wide = [w * (1 - 0.5 * k / 29) + (13 * max(0, 1 - k / 5) ** 2 if w > 20 else 0) for k in range(30)]

            def strip(left, right, color, mid=mid, wide=wide):
                sides = [[((x + (px + q * r) * scale) * S, (foot + py * scale) * S) for (px, py), r in zip(mid, wide)] for q in (left, right)]
                d.polygon(sides[0] + sides[1][::-1], fill=color)

            strip(-1, 1, (46, 38, 42, 255))
            strip(-0.95, -0.35, (158, 94, 66, 255))
            strip(-0.35, 0.05, (92, 60, 52, 255))

    strokes(img, wood)
    clumps = [(-190, -205, 62), (-120, -250, 84), (-30, -305, 98), (75, -290, 92), (160, -235, 82), (215, -190, 54),
              (-65, -215, 74), (45, -220, 84), (125, -190, 56), (-235, -175, 36), (0, -365, 56), (-105, -320, 50), (115, -335, 48)]
    leaves = []
    for cx, cy, r in clumps:
        for _ in range(int(r * 26)):
            a, q = rng.uniform(0, math.tau), math.sqrt(rng.random()) * rng.uniform(0.85, 1.13)
            ux, uy = math.cos(a) * q, math.sin(a) * q * 0.82
            lx, ly = cx + ux * r, cy + uy * r
            light = -ux * 0.55 - uy * 0.8 - (ly + 270) / 210 - lx / 520 + rng.normal(0, 0.24)
            leaves.append((light + rng.normal(0, 0.15), lx, ly, light))
    leaves.sort()

    def dabs(d):
        for _, lx, ly, light in leaves:
            c = LEAF[int(np.clip((light + 0.75) * 2.5, 0, 4))]
            c = [int(np.clip(v + rng.normal(0, 6), 0, 255)) for v in c]
            px, py, a = (x + lx * scale) * S, (foot + ly * scale) * S, rng.uniform(0, math.tau)
            r1, r2 = rng.uniform(4, 9) * scale * S, rng.uniform(2.5, 5) * scale * S
            pts = [(px + math.cos(a + t) * r1 * math.cos(t) - math.sin(a) * r2 * math.sin(t),
                    py + math.sin(a) * r1 * math.cos(t) + math.cos(a) * r2 * math.sin(t)) for t in np.arange(6) / 6 * math.tau]
            d.polygon(pts, fill=(*c, 255))

    strokes(img, dabs)


# ---------- the team, seen from behind ----------
def smooth_shape(points, n=14):
    """A closed soft line through the points (Catmull-Rom)."""
    p = np.array(points, float)
    out = []
    for i in range(len(p)):
        a, b, c, e = p[i - 1], p[i], p[(i + 1) % len(p)], p[(i + 2) % len(p)]
        for t in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t**2 + (3 * b - a - 3 * c + e) * t**3))
    return out


def body(img, x, foot, size, shapes, color, fur=True, soft=0.11):
    """Paints a round body lit from the left. Shapes are in units of `size`; y goes up from the ground."""
    mask = Image.new("L", (PW, PH))
    d = ImageDraw.Draw(mask)
    for shape in shapes:
        d.polygon([((x + px * size) * S, (foot - py * size) * S) for px, py in smooth_shape(shape)], fill=255)
    y0, y1 = int((foot - size * 1.9) * S), min(PH, int((foot + size * 0.3) * S))
    x0, x1 = max(0, int((x - size * 1.1) * S)), int((x + size * 1.1) * S)
    box = (slice(max(y0, 0), y1), slice(x0, x1))
    m = np.asarray(mask.crop((x0, max(y0, 0), min(x1, PW), y1)), "float32") / 255
    round_ = gaussian_filter(m, size * soft * S)
    gy, gx = np.gradient(round_)
    lit = (gx * 0.85 + gy * 0.55) * size * S * soft * 8 + gaussian_filter(rng.normal(0, 1, m.shape), 5) * (1.6 if fur else 0.5)
    color = np.array(color, float)
    tones = [mix(color, (24, 34, 92), 0.42), mix(color, (30, 40, 100), 0.17), color, mix(color, (255, 238, 196), 0.36)]
    pick = np.digitize(lit, [-0.5, -0.1, 0.42])
    paint = gaussian_filter(np.array(tones)[pick], (1.3, 1.3, 0))
    img[box] = img[box] * (1 - m[..., None]) + paint * m[..., None]
    if not fur:
        return
    ys, xs = np.nonzero(m > 0.5)
    layer = Image.new("RGBA", (m.shape[1], m.shape[0]))
    d = ImageDraw.Draw(layer)
    for k in rng.integers(0, len(ys), int(size * 42)):
        py, px = ys[k], xs[k]
        c = tones[int(np.clip(pick[py, px] + rng.choice([0, 0, 0, 0, 1, -1]), 0, 3))] + rng.normal(0, 5)
        slope = np.array([-gx[py, px], -gy[py, px]])
        slope = slope / (np.hypot(*slope) + 1e-6)
        h = size * S * rng.uniform(0.03, 0.065)
        d.line([(px, py), (px + slope[0] * h * 0.9 + rng.normal(0, 1), py + slope[1] * h * 0.6 + h * 0.35)],
               fill=(*np.clip(c, 0, 255).astype(int), 235), width=2)
    fur_px = np.asarray(layer.convert("RGBa"), float)
    a = fur_px[..., 3:] / 255
    img[box] = img[box] * (1 - a) + fur_px[..., :3]


def shadow(img, x, foot, wide, long):
    """The long soft shadow on the grass, to the right."""
    slope = 0.10
    box = (slice(int((foot - wide) * S), int((foot + wide * 2) * S)), slice(int((x - long) * S), int((x + long * 1.4) * S)))
    u = (X[box] - x) / long
    v = (Y[box] - foot - (X[box] - x) * slope) / wide
    m = np.clip(1.1 - np.hypot((u - 0.42) * 1.9, v * 2.2) + RAGGED[box] * 0.1, 0, 0.2) * 5
    put(img[box], m * 0.72, (18, 70, 52))


def dome(w, h):
    return [(-w, 0), (-w * 1.03, h * 0.35), (-w * 0.8, h * 0.78), (0, h), (w * 0.8, h * 0.78), (w * 1.03, h * 0.35), (w, 0), (0, -0.03)]


def arm(side, w, y=0.36):
    return [(side * w * 0.8, y + 0.13), (side * (w + 0.09), y + 0.03), (side * (w + 0.13), y - 0.17), (side * (w + 0.03), y - 0.25), (side * w * 0.8, y - 0.12)]


def cap(img, x, foot, size, kind):
    def at(px, py):
        return ((x + px * size) * S, (foot - py * size) * S)

    if kind == "canvas":
        body(img, x, foot, size, [[(-0.35, 0.80), (-0.31, 1.0), (-0.15, 1.15), (0.0, 1.18), (0.15, 1.15), (0.31, 1.0), (0.35, 0.80), (0, 0.74)]], (236, 208, 160), fur=False)

        def seams(d):
            d.line([at(0, 1.18), at(0.02, 0.98), at(0.02, 0.77)], fill=(176, 138, 100, 255), width=3)
            d.ellipse([*at(-0.03, 1.21), *at(0.03, 1.15)], fill=(214, 180, 130, 255))
            d.arc([*at(-0.12, 0.93), *at(0.12, 0.70)], 180, 360, fill=(150, 112, 82, 255), width=4)
        strokes(img, seams)
        return

    def beanie(d):
        parts = [(226, 84, 78), (94, 170, 96), (248, 206, 74), (72, 132, 214), (232, 96, 84)]
        edge = np.linspace(-1, 1, 6)
        for i, c in enumerate(parts):
            pts = [at(e * 0.42 * math.cos(t), 0.72 + 0.36 * math.sin(t)) for e, ts in
                   ((edge[i], np.linspace(0, math.pi / 2, 12)), (edge[i + 1], np.linspace(math.pi / 2, 0, 12))) for t in ts]
            d.polygon(pts, fill=(*c, 255))
        d.line([at(-0.43, 0.72), at(0, 0.68), at(0.43, 0.72)], fill=(58, 112, 196, 255), width=int(size * 0.07 * S), joint="curve")
        d.line([at(0, 1.06), at(0, 1.2)], fill=(58, 84, 140, 255), width=5)
        d.ellipse([*at(-0.27, 1.235), *at(0.0, 1.165)], fill=(236, 92, 84, 255))
        d.ellipse([*at(0.0, 1.225), *at(0.27, 1.155)], fill=(250, 206, 80, 255))
    strokes(img, beanie)


def agent(img, who, x, foot, size):
    if who == "rox":
        body(img, x, foot, size, [dome(0.47, 0.98), arm(-1, 0.47), arm(1, 0.47)], (62, 104, 236))
    if who == "riya":
        hat = [(-0.45, 0), (-0.42, 0.3), (-0.24, 0.72), (-0.13, 1.08), (0.0, 1.27), (0.17, 1.27), (0.24, 1.13), (0.17, 1.03),
               (0.12, 1.1), (0.10, 0.98), (0.2, 0.72), (0.42, 0.3), (0.45, 0), (0, -0.03)]
        body(img, x, foot, size, [hat, arm(-1, 0.40, 0.3), arm(1, 0.40, 0.3)], (164, 122, 232), soft=0.13)
    if who == "karan":
        body(img, x, foot, size, [[(-0.5, 0), (-0.5, 0.2), (-0.33, 0.68), (0, 1.02), (0.33, 0.68), (0.5, 0.2), (0.5, 0), (0, -0.03)], arm(-1, 0.45, 0.3), arm(1, 0.45, 0.3)], (150, 208, 78))
        cap(img, x, foot, size, "canvas")
    if who == "sara":
        leaf = lambda s: [(s * 0.01, 0.92), (s * 0.12, 1.16), (s * 0.3, 1.27), (s * 0.37, 1.16), (s * 0.27, 1.0), (s * 0.1, 0.9)]
        body(img, x, foot, size, [leaf(-1), leaf(1)], (240, 112, 54), soft=0.08)
        body(img, x, foot, size, [[(-0.47, 0), (-0.48, 0.25), (-0.32, 0.72), (0, 0.98), (0.32, 0.72), (0.48, 0.25), (0.47, 0), (0, -0.03)], arm(-1, 0.44, 0.32), arm(1, 0.44, 0.32)], (240, 112, 54))
    if who == "dev":
        body(img, x, foot, size, [dome(0.45, 0.95), arm(-1, 0.45), arm(1, 0.45)], (246, 194, 62))
        cap(img, x, foot, size, "beanie")
    if who == "maya":
        puff = lambda px, py, r: [(px + math.cos(t) * r, py + math.sin(t) * r) for t in np.arange(8) / 8 * math.tau]
        body(img, x, foot, size, [puff(0, 0.68, 0.32), puff(-0.3, 0.36, 0.27), puff(0.3, 0.36, 0.27), dome(0.36, 0.7), puff(-0.2, 0.12, 0.17), puff(0.2, 0.12, 0.17)], (238, 122, 160))
    if who == "simran":
        body(img, x, foot, size, [dome(0.5, 1.0), arm(-1, 0.5), arm(1, 0.5)], (84, 190, 170))


def founder(img, x, foot, size):
    """Sits cross-legged in a white shirt."""
    navy, shirt, skin, hair = (52, 78, 128), (246, 240, 232), (196, 132, 96), (40, 27, 32)
    body(img, x, foot, size, [[(-0.56, 0.02), (-0.55, 0.13), (-0.3, 0.25), (0, 0.22), (0.3, 0.25), (0.55, 0.13), (0.56, 0.02), (0, -0.05)]], navy, fur=False, soft=0.08)
    body(img, x, foot, size, [[(-0.09, 0.8), (-0.085, 1.03), (0.085, 1.03), (0.09, 0.8)]], skin, fur=False, soft=0.05)
    for s in (-1, 1):  # forearms resting on the knees
        body(img, x, foot, size, [[(s * 0.33, 0.44), (s * 0.47, 0.3), (s * 0.5, 0.17), (s * 0.41, 0.15), (s * 0.33, 0.26)]], skin, fur=False, soft=0.05)
    torso = [(-0.27, 0.04), (-0.28, 0.35), (-0.33, 0.62), (-0.27, 0.79), (-0.1, 0.88), (0, 0.86), (0.1, 0.88), (0.27, 0.79), (0.33, 0.62), (0.28, 0.35), (0.27, 0.04), (0, 0.0)]
    sleeve = lambda s: [(s * 0.2, 0.8), (s * 0.34, 0.72), (s * 0.44, 0.44), (s * 0.4, 0.36), (s * 0.3, 0.38), (s * 0.24, 0.55)]
    body(img, x, foot, size, [torso, sleeve(-1), sleeve(1)], shirt, fur=False, soft=0.10)
    for s in (-1, 1):
        body(img, x, foot, size, [[(s * 0.14, 1.17), (s * 0.2, 1.19), (s * 0.2, 1.1), (s * 0.14, 1.06)]], skin, fur=False, soft=0.04)
    curls = [(-0.15, 1.02), (-0.19, 1.16), (-0.2, 1.3), (-0.12, 1.41), (0, 1.43), (0.12, 1.41), (0.2, 1.3), (0.19, 1.16), (0.15, 1.02), (0.05, 0.99), (-0.05, 0.99)]
    body(img, x, foot, size, [curls], hair, soft=0.08)


def tuck(img, x, foot, wide):
    """Grass in front of somebody's feet, so they sit in it and not on it."""
    def blades(d):
        for _ in range(int(wide * 1.9)):
            off = float(np.clip(rng.normal(0, 0.36), -0.95, 0.95))
            bx, by, h = x + off * wide, foot + rng.uniform(3, 15), rng.uniform(6, 21) * (1.1 - abs(off) * 0.7)
            px, py = int(np.clip(bx * S, 0, PW - 1)), int(min((by + 6) * S, PH - 1))
            c = np.clip(img[py, px] * rng.uniform(0.85, 1.35), 0, 255).astype(int)  # the colour of the grass right there
            d.line([(bx * S, by * S), ((bx + rng.normal(1, 4)) * S, (by - h) * S)], fill=(*c, 255), width=int(rng.integers(2, 4)))

    strokes(img, blades)


def gull(img, x, y, r):
    strokes(img, lambda d: d.line([((x - r) * S, (y - r * 0.35) * S), ((x - r * 0.4) * S, (y - r * 0.42) * S), (x * S, y * S),
            ((x + r * 0.5) * S, (y - r * 0.6) * S), ((x + r) * S, (y - r * 0.55) * S)], fill=(255, 252, 246, 255), width=4, joint="curve"))


def paint():
    img = sky()
    cloud(img, [(1010, 470, 95), (1110, 400, 120), (1235, 440, 130), (1180, 290, 98), (1255, 190, 82), (1345, 500, 120),
                (1225, 105, 56), (1480, 540, 95), (905, 520, 78), (1590, 570, 60)], 610, 10)
    cloud(img, [(40, 500, 78), (130, 450, 66), (215, 510, 62), (-20, 420, 60)], 560, 30)
    cloud(img, [(1890, 520, 70), (1980, 470, 86), (2080, 500, 90), (1800, 555, 42)], 600, 50)
    gull(img, 850, 236, 17)
    gull(img, 908, 272, 11)
    # the far hill is bluer: there is more air in front of it
    grass(img, far_hill, H, [(30, 92, 84), (58, 130, 86), (96, 162, 88), (134, 186, 96)], 16000, 7, 60, lambda x, y: 0.1 + 0 * x)
    tree_x, tree_y = 430, float(near_hill(430)) + 34

    def shade(x, y):
        side = np.clip((x / W - 0.62) * 0.9, 0, 0.42)  # the hill turns away from the sun on the right
        under = np.clip(1.25 - np.hypot((x - tree_x - 130) / 250, (y - tree_y - 26) / 30), 0, 0.5)
        return side + under + np.clip((y / H - 0.86) * 1.3, 0, 0.3)

    grass(img, near_hill, H, [(20, 78, 52), (56, 122, 52), (116, 168, 54), (158, 196, 66), (196, 214, 94)], 62000, 11, 70, shade)
    flowers(img, [(rng.uniform(0, W), rng.uniform(0.66, 0.99) * H, rng.uniform(30, 110), int(rng.integers(6, 26))) for _ in range(46)], near_hill)
    tree(img, tree_x, tree_y, 1.12)
    tuck(img, tree_x, tree_y + 8, 46)

    # back row first, so the ones in front cover them
    seats = [("riya", 742, 688, 152), ("maya", 1012, 690, 146), ("dev", 1262, 706, 142),
             ("rox", 640, 722, 158), ("karan", 1138, 726, 150), ("simran", 1376, 744, 154)]
    for who, x, foot, size in seats:
        shadow(img, x, foot, size * 0.42, size * 1.7)
        agent(img, who, x, foot, size)
        tuck(img, x, foot, size)
    shadow(img, 890, 742, 74, 300)
    founder(img, 890, 742, 178)
    tuck(img, 890, 742, 180)
    shadow(img, 1500, 764, 60, 240)
    agent(img, "sara", 1500, 764, 144)
    tuck(img, 1500, 764, 144)

    img += (rng.normal(0, 4.5, (PH, PW)) + noise(1.6, 1.6, 90) * 2.5)[..., None]  # canvas grain
    out = Image.fromarray(np.clip(img, 0, 255).astype("uint8"))
    return out.resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.2, 45, 2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    out = ap.parse_args().out
    paint().save(out, quality=84, method=6)
    print(out, out.stat().st_size // 1024, "KB")
