"""Draws faces/makeup.webp, faces/makeup2.webp and faces/iris.webp: where make-up, freckles and eye colour go.
All heads share one layout, so one drawing fits every face."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'figden_motion_studio_pro', 'faces')
W, H, S = 1387, 738, 4
CX = 693.5
X0, Y0, X1, Y1 = 500, 300, 888, 640        # only this part is drawn


def layer(blur, *shapes):
    im = Image.new('L', ((X1 - X0) * S, (Y1 - Y0) * S))
    d = ImageDraw.Draw(im)
    for kind, pts, value in shapes:
        for sign in (1, -1):
            p = [((CX + sign * x - X0) * S, (y - Y0) * S) for x, y in pts]
            if kind == 'dot':
                (x, y), r = p[0], pts[1][0] * S if len(pts) > 1 else 2
                d.ellipse((x - r, y - r, x + r, y + r), fill=value)
            else:
                d.polygon(p, fill=value)
    im = im.filter(ImageFilter.GaussianBlur(blur * S)).resize((X1 - X0, Y1 - Y0), Image.LANCZOS)
    full = Image.new('L', (W, H))
    full.paste(im, (X0, Y0))
    return full


def smooth(points, n=12):
    """A soft curve through the points."""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return [tuple(q) for q in out] + [tuple(p[-2])]


lips = smooth([(0, 533), (9, 529), (21, 531), (33, 540), (46, 553)]) + smooth([(46, 554), (38, 570), (25, 586), (12, 593), (0, 594)])
lid = [(44, 412), (52, 402), (63, 397), (76, 397), (90, 402), (102, 410)]
shadow = smooth(lid) + smooth([(116, 398), (104, 386), (86, 380), (66, 380), (50, 388), (43, 402)])
liner = smooth(lid) + smooth([(117, 401), (101, 405), (90, 398.5), (76, 393.5), (62, 393.5), (50, 400), (44, 411)])
under = smooth([(52, 419), (68, 421.5), (84, 420), (102, 411)]) + smooth([(103, 412.5), (85, 422), (68, 423.5), (52, 420.5)])
t = np.linspace(0, 2 * np.pi, 40)
blush = [(92 + 34 * np.cos(a) * .92 + 13 * np.sin(a), 478 + 19 * np.sin(a) - 13 * np.cos(a)) for a in t]

rng = np.random.default_rng(12)
spots = []
while len(spots) < 210:
    x, y = rng.uniform(0, 128), rng.uniform(415, 535)
    near = np.exp(-((x - 70) / 42) ** 2 - ((y - 466) / 26) ** 2) + .8 * np.exp(-(x / 22) ** 2 - ((y - 455) / 20) ** 2)
    if rng.random() < near and not (x < 60 and y > 505):
        spots.append((x, y, rng.uniform(.7, 1.7), int(rng.uniform(110, 255))))
one = Image.new('L', ((X1 - X0) * S, (Y1 - Y0) * S))
d = ImageDraw.Draw(one)
for i, (x, y, r, v) in enumerate(spots):         # different on both sides
    x = CX + (x if i % 2 else -x) - X0
    d.ellipse(((x - r) * S, (y - Y0 - r) * S, (x + r) * S, (y - Y0 + r) * S), fill=v)
freckles = Image.new('L', (W, H))
freckles.paste(one.filter(ImageFilter.GaussianBlur(.45 * S)).resize((X1 - X0, Y1 - Y0), Image.LANCZOS), (X0, Y0))
mole = Image.new('L', (W, H))
m = Image.new('L', (40 * S, 40 * S))
ImageDraw.Draw(m).ellipse((17.4 * S, 17.4 * S, 22.6 * S, 22.6 * S), fill=255)
mole.paste(m.filter(ImageFilter.GaussianBlur(.6 * S)).resize((40, 40), Image.LANCZOS), (int(CX + 52 - 20), 513 - 20))

for name, parts in (('makeup', (layer(1.6, ('p', lips, 255)), layer(4.5, ('p', shadow, 255)), layer(11, ('p', blush, 255)))),
                    ('makeup2', (layer(.7, ('p', liner, 255), ('p', under, 150)), freckles, mole))):
    im = Image.merge('RGB', parts).transpose(Image.ROTATE_90)
    im.save(os.path.join(OUT, name + '.webp'), lossless=True, method=6)
y, x = np.mgrid[:512, :512] / 512
ring = lambda cx, cy: np.clip((.1215 - np.hypot(x - cx, y - cy)) / .006, 0, 1) * np.clip((np.hypot(x - cx, y - cy) - .030) / .006, 0, 1)
a = np.stack([ring(.7065, .2965), ring(.2935, .7015), 0 * x], 2)
Image.fromarray((a * 255).astype(np.uint8)).save(os.path.join(OUT, 'iris.webp'), lossless=True, method=6)
if 'show' in sys.argv:
    a = Image.open(os.path.join(OUT, 'lena_skin.webp')).convert('RGB').transpose(Image.ROTATE_270).resize((W, H))
    b = np.array(a).astype(int)
    for n in ('makeup', 'makeup2'):
        m = np.array(Image.open(os.path.join(OUT, n + '.webp')).convert('RGB').transpose(Image.ROTATE_270)).astype(int)
        b += m // 2
    Image.fromarray(b.clip(0, 255).astype(np.uint8)).crop((X0, Y0, X1, Y1)).resize((776 * 3 // 2, 1020)).save(sys.argv[-1])
