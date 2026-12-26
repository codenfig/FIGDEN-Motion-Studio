"""Draws the tailoring of every garment: seams, plackets, buttons, pockets, belts, stripes, badges, laces.
One small see-through picture per style, laid over the fabric (see wardrobe.tailor_map for the layout).

All drawing is in millimetres on an adult: x sideways from the middle (plus is the wearer's left, which is
the right side of the picture seen from the front), z upwards from the hip joints; shoulders are at 520.
"""
import math
import os
import sys

import cairocffi as cairo
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'figden_motion_studio_pro', 'tailoring')
sys.path.insert(0, os.path.join(HERE, '..', 'figden_motion_studio_pro'))
import styles                                                                   # noqa: E402

W, H = 1000, 1000
LOW, HIGH, HALF = -920, 660, 320
DARK, LIGHT, METAL, WHITE = (0, 0, 0, .42), (1, 1, 1, .5), (.72, .70, .66, 1), (1, 1, 1, .95)
BLACK = (.01, .01, .012, .96)


class Sheet:
    def __init__(self):
        self.s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        self.c = cairo.Context(self.s)
        self.used = False

    def side(self, which):
        """front, back: millimetres. sleeve: x 0..100 round the arm, z 0 shoulder .. -100 wrist."""
        c = self.c
        c.identity_matrix()
        c.reset_clip()
        self.used = True
        if which == 'sleeve':
            c.rectangle(800, 0, 200, 1000)
            c.clip()
            c.translate(800, 0)
            c.scale(2, -10)
            return self
        left = 0 if which == 'front' else 400
        c.rectangle(left, 0, 400, 1000)
        c.clip()
        c.translate(left + 200, 1000 * HIGH / (HIGH - LOW))
        c.scale(200 / HALF, -1000 / (HIGH - LOW))
        return self

    def line(self, pts, width=2.6, color=DARK, dash=None, close=False):
        c = self.c
        c.set_line_width(width)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_line_cap(cairo.LINE_CAP_ROUND if not dash else cairo.LINE_CAP_BUTT)
        c.set_dash(dash or [])
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        if close:
            c.close_path()
        c.set_source_rgba(*color)
        c.stroke()

    def curve(self, a, b, d, e, width=2.6, color=DARK, dash=None):
        c = self.c
        c.set_line_width(width)
        c.set_dash(dash or [])
        c.move_to(*a)
        c.curve_to(*b, *d, *e)
        c.set_source_rgba(*color)
        c.stroke()

    def area(self, pts, color):
        c = self.c
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.close_path()
        c.set_source_rgba(*color)
        c.fill()

    def box(self, x, z, w, h, color):
        self.area(((x, z), (x + w, z), (x + w, z + h), (x, z + h)), color)

    def dot(self, x, z, r, color):
        self.c.arc(x, z, r, 0, 2 * math.pi)
        self.c.set_source_rgba(*color)
        self.c.fill()

    def button(self, x, z, r=5.5, color=(.9, .89, .85, 1)):
        self.dot(x + .8, z - 1.6, r + 1.2, (0, 0, 0, .4))
        self.dot(x, z, r, color)
        if r > 4:
            shade = tuple(v * .45 for v in color[:3]) + (1,)
            for a in (45, 135, 225, 315):
                self.dot(x + 1.8 * math.cos(math.radians(a)), z + 1.8 * math.sin(math.radians(a)), .9, shade)

    def text(self, word, x, z, size, color, bold=True):
        c = self.c
        c.save()
        c.select_font_face('DejaVu Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        c.translate(x, z)
        c.scale(1, -1)
        c.set_font_size(size)
        e = c.text_extents(word)
        c.move_to(-e[0] - e[2] / 2, -e[1] - e[3] / 2)
        c.set_source_rgba(*color)
        c.show_text(word)
        c.restore()

    # -- Parts of clothes
    def placket(self, top, low, buttons=6, color=(.9, .89, .85, 1), x=0, width=16, r=5.5):
        for k in (-1, 1):
            self.line(((x + k * width, top), (x + k * width, low)), 2)
        self.line(((x - width + 3.5, top), (x - width + 3.5, low)), 1, LIGHT, [5, 3])
        for i in range(buttons):
            self.button(x, top - 14 - (top - low - 45) * i / max(buttons - 1, 1), r, color)

    def zip(self, x, top, low, color=METAL):
        self.line(((x, top), (x, low)), 11, (0, 0, 0, .55))
        self.line(((x, top), (x, low)), 5, color, [2.2, 1.6])
        self.box(x - 4, top - 26, 8, 22, color)

    def patch(self, x, z, w, h, flap=0, button=None, stitch=LIGHT, point=0, fill=(0, 0, 0, .06)):
        """Patch pocket, x and z are its top middle."""
        a = ((x - w / 2, z), (x + w / 2, z), (x + w / 2, z - h), (x, z - h - point), (x - w / 2, z - h))
        self.area(a, fill)
        self.line(a, 2.8, DARK, close=True)
        i = 4.5
        self.line(((x - w / 2 + i, z - i), (x - w / 2 + i, z - h + i), (x, z - h - point + i), (x + w / 2 - i, z - h + i), (x + w / 2 - i, z - i)), 1.2, stitch, [5, 3])
        if flap:
            f = ((x - w / 2 - 2, z + 4), (x + w / 2 + 2, z + 4), (x + w / 2 + 2, z - flap * .7), (x, z - flap), (x - w / 2 - 2, z - flap * .7))
            self.area(f, (0, 0, 0, .12))
            self.line(f, 3, DARK, close=True)
            self.line([(p[0] * .94 + x * .06, p[1] + 3.5) for p in f[2:]], 1.2, stitch, [5, 3])
        if button:
            self.button(x, z - (flap * .62 if flap else 14), 4.6, button)

    def welt(self, x, z, w, tilt=0, h=11):
        d = math.sin(math.radians(tilt)) * w / 2
        self.area(((x - w / 2, z - d), (x + w / 2, z + d), (x + w / 2, z + d - h), (x - w / 2, z - d - h)), (0, 0, 0, .16))
        self.line(((x - w / 2, z - d), (x + w / 2, z + d), (x + w / 2, z + d - h), (x - w / 2, z - d - h)), 2.4, DARK, close=True)

    def band(self, z, h, color, grey=None):
        """All the way round."""
        for side in ('front', 'back'):
            self.side(side).box(-HALF, z - h, 2 * HALF, h, color)
            if grey:
                self.box(-HALF, z - h * .68, 2 * HALF, h * .36, grey)

    def cuff(self, at=95, color=DARK, button=None):
        self.side('sleeve').line(((-10, -at), (110, -at)), .45, color)
        if button:
            self.c.save()
            self.c.translate(50, -(at + 100) / 2)
            self.c.scale(.45, .10)
            self.button(0, 0, 5.5, button)
            self.c.restore()

    def seams(self, low, top=505, yoke=True):
        """Shoulder yoke behind, soft shade under the arms and a double stitched hem."""
        self.side('back')
        if yoke:
            self.curve((-190, 445), (-80, 425), (80, 425), (190, 445), 2.2)
        for side in ('front', 'back'):
            self.side(side)
            self.line(((-HALF, low + 17), (HALF, low + 17)), 1.3, DARK, [6, 3])

    def jeans(self, waist, stitch=(.86, .52, .18, .95), button=METAL, back=True):
        """Waistband, fly, slanted pockets in front, yoke and patch pockets behind."""
        for side in ('front', 'back'):
            self.side(side)
            self.line(((-HALF, waist - 36), (HALF, waist - 36)), 2.8)
            self.line(((-HALF, waist - 32), (HALF, waist - 32)), 1.4, stitch, [6, 3])
            for x in (-112, -58, 58, 112) if side == 'front' else (-105, 0, 105):
                self.box(x - 6, waist - 40, 12, 38, (0, 0, 0, .20))
                self.line(((x - 5, waist - 40), (x - 5, waist - 3)), 1.1, stitch)
                self.line(((x + 5, waist - 40), (x + 5, waist - 3)), 1.1, stitch)
        self.side('front')
        self.line(((0, waist - 36), (0, 20), (0, -25)), 2.6)
        self.curve((26, waist - 36), (26, 60), (24, 36), (0, 22), 1.6, stitch, [6, 3])
        self.button(0, waist - 19, 8, button)
        for k in (-1, 1):
            self.curve((k * 74, waist - 38), (k * 80, waist - 82), (k * 104, waist - 104), (k * 152, waist - 108), 3)
            self.curve((k * 70, waist - 38), (k * 76, waist - 87), (k * 102, waist - 110), (k * 152, waist - 114), 1.4, stitch, [6, 3])
        if back:
            self.side('back')
            for k in (-1, 1):
                self.line(((0, waist - 84), (k * 160, waist - 58)), 2.4)
                self.patch(k * 74, waist - 92, 92, 96, stitch=stitch, point=14)
            self.line(((0, waist - 36), (0, -30)), 2.4)

    def fade(self, amount=.30):
        """Jeans are paler on the thighs and knees, with creases at the hip."""
        c = self.c
        for side in ('front', 'back'):
            self.side(side)
            for k in (-1, 1):
                for z, r, a in ((-190, 175, amount), (-430, 110, amount * .7)) if side == 'front' else ((-60, 110, amount * .6), (-420, 110, amount * .4)):
                    c.save()
                    c.translate(k * 98, z)
                    c.scale(.34, 1)
                    g = cairo.RadialGradient(0, 0, 0, 0, 0, r)
                    g.add_color_stop_rgba(0, .80, .87, .95, a)
                    g.add_color_stop_rgba(1, .80, .87, .95, 0)
                    c.set_source(g)
                    c.arc(0, 0, r, 0, 2 * math.pi)
                    c.fill()
                    c.restore()
                if side == 'front':
                    for i in range(4):
                        self.curve((k * 28, 8 - i * 26), (k * 60, -2 - i * 24), (k * 100, 14 - i * 22), (k * 150, 40 - i * 18), 5, (1, 1, 1, .10))

    def chinos(self, waist, button=(.35, .28, .2, 1), crease=False, fly=True):
        for side in ('front', 'back'):
            self.side(side)
            self.line(((-HALF, waist - 34), (HALF, waist - 34)), 2.4)
            for x in (-108, -56, 56, 108) if side == 'front' else (-100, 0, 100):
                self.box(x - 5, waist - 38, 10, 36, (0, 0, 0, .22))
            if crease:
                for k in (-1, 1):
                    self.line(((k * 84, waist - 60), (k * 92, -420), (k * 100, -900)), 2.2, (0, 0, 0, .30))
        self.side('front')
        if fly:
            self.line(((0, waist - 34), (0, -20)), 2.4)
            self.curve((24, waist - 34), (24, 60), (22, 38), (0, 24), 1.4, DARK, [6, 3])
        self.button(0, waist - 17, 6, button)
        for k in (-1, 1):
            self.line(((k * 84, waist - 36), (k * 122, waist - 160)), 3.2)
        self.side('back')
        self.line(((0, waist - 34), (0, -30)), 2.2)
        for k in (-1, 1):
            self.welt(k * 76, waist - 88, 96)
            self.button(k * 76, waist - 110, 4.4, button)

    def belt(self, waist, h=36, color=(.045, .022, .012, 1), buckle=(.70, .66, .55, 1)):
        for side in ('front', 'back'):
            self.side(side).box(-HALF, waist - h, 2 * HALF, h, color)
            self.line(((-HALF, waist - 5), (HALF, waist - 5)), 1, LIGHT, [5, 4])
            self.line(((-HALF, waist - h + 5), (HALF, waist - h + 5)), 1, LIGHT, [5, 4])
        if buckle:
            self.side('front')
            self.c.set_dash([])
            self.c.set_line_width(5.5)
            self.c.rectangle(-22, waist - h - 3, 44, h + 6)
            self.c.set_source_rgba(*buckle)
            self.c.stroke()
            self.line(((-18, waist - h / 2), (20, waist - h / 2)), 4, buckle)

    def drawstring(self, waist, color=WHITE):
        for side in ('front', 'back'):
            self.side(side)
            for z in (waist - 12, waist - 24, waist - 36):
                self.line(((-HALF, z), (HALF, z)), 1.8, (0, 0, 0, .26))
        self.side('front')
        for k in (-1, 1):
            self.curve((k * 9, waist - 20), (k * 20, waist - 50), (k * 12, waist - 90), (k * 22, waist - 122), 5, color)
            self.dot(k * 9, waist - 20, 5, (0, 0, 0, .7))
            self.line(((k * 96, waist - 44), (k * 124, waist - 150)), 3)

    def leg_stripe(self, color, width=24, x=132):
        """Down the outside of the legs: drawn at the edge of the front and the back."""
        for side in ('front', 'back'):
            self.side(side)
            for k in (-1, 1):
                self.area(((k * x, 170), (k * (x + 200), 170), (k * (x + 200), -920), (k * (x + 12), -920)), color)

    def kangaroo(self, low):
        self.side('front')
        z = low + 34
        a = ((-118, z), (118, z), (118, z + 62), (76, z + 150), (-76, z + 150), (-118, z + 62))
        self.area(a, (0, 0, 0, .07))
        self.line(a, 3, DARK, close=True)
        for k in (-1, 1):
            self.line(((k * 110, z + 60), (k * 70, z + 144)), 1.3, LIGHT, [6, 3])

    def cords(self, top=410, long=120, color=WHITE):
        self.side('front')
        for k in (-1, 1):
            self.curve((k * 38, top), (k * 44, top - 40), (k * 34, top - 80), (k * 38, top - long), 5.5, color)
            self.dot(k * 38, top - long, 5, (.6, .6, .58, 1))

    def rib(self, low, h=44):
        for side in ('front', 'back'):
            self.side(side)
            self.line(((-HALF, low + h), (HALF, low + h)), 2.6)
            for x in range(-316, 320, 9):
                self.line(((x, low), (x, low + h - 3)), 2, (0, 0, 0, .17))

    def ribbed_cuffs(self):
        self.side('sleeve')
        self.line(((-10, -92.5), (110, -92.5)), .5)
        for x in range(0, 101, 4):
            self.c.save()
            self.c.set_dash([])
            self.c.rectangle(x, -100, 1.5, 7)
            self.c.set_source_rgba(0, 0, 0, .17)
            self.c.fill()
            self.c.restore()

    def sleeve_band(self, at, h, color):
        self.side('sleeve').box(-10, -at - h, 120, h, color)

    def number(self, number, name, color, z=300):
        self.side('front').text(number, 0, z - 10, 120, color)
        self.side('back').text(number, 0, z - 40, 210, color)
        if name:
            self.text(name, 0, z + 98, 44, color)

    def star(self, x, z, r, color, n=5, inner=.42):
        self.area([(x + r * (inner if i % 2 else 1) * math.sin(math.pi * i / n), z + r * (inner if i % 2 else 1) * math.cos(math.pi * i / n)) for i in range(2 * n)], color)

    def crest(self, x, z, color=(.75, .55, .15, 1), field=(.05, .08, .2, 1), r=22):
        a = [(x - r, z + r), (x + r, z + r), (x + r, z - r * .2), (x, z - r * 1.3), (x - r, z - r * .2)]
        self.area(a, field)
        self.line(a, 3, color, close=True)
        self.star(x, z + r * .15, r * .55, color)

    def embroidery(self, vee_low, color, top=500, width=62):
        """Neck and chest ornament of a dashiki, a kaftan or an agbada."""
        self.side('front')
        z = vee_low
        for i, w in enumerate((width, width * .72, width * .44)):
            self.line(((-w, top), (-w, z - 30 + i * 12), (0, z - 92 + i * 26), (w, z - 30 + i * 12), (w, top)), 5 - i, color)
        for i in range(7):
            for k in (-1, 1):
                self.star(k * width * .58, top - 25 - i * (top - z + 10) / 7, 9, color, 4, .35)
        self.star(0, z - 118, 22, color, 8, .5)
        self.dot(0, z - 118, 6, (0, 0, 0, .5))

    def save(self, key):
        a = np.ndarray((H, W, 4), np.uint8, self.s.get_data()).astype(np.float32)
        alpha = a[..., 3:]
        rgb = np.where(alpha > 0, a[..., 2::-1] / np.maximum(alpha, 1) * 255, 0)
        im = np.concatenate([rgb, alpha], 2).clip(0, 255).round().astype(np.uint8)
        Image.fromarray(im).save(os.path.join(OUT, key + '.webp'), quality=82, alpha_quality=90, method=6)


# -- What belongs on which garment ----------------------------------------------------------------------
level = lambda t: 520 * t
CREAM, INK, GOLD_ = (.92, .90, .84, 1), (.03, .03, .035, 1), (.83, .60, .16, 1)
REFLECT, NEON = (.80, .82, .84, 1), (.80, .95, .02, 1)


def draw(key, s, d):
    c = s.cut
    has = lambda *names: any(n in names for n in (d or {}))
    low = level(c.get('hem', -.05))
    neck = level(.98 - c['vee']) if 'vee' in c else level(.96)
    waist = level(c['waist']) if 'waist' in c and s.kind in ('BOTTOM', 'SKIRT') else level(c.get('waist', 0) - .09)
    p = Sheet()
    for name, v in d.items():
        v = v if isinstance(v, dict) else {}
        if name == 'shirt':
            end = {'DRESS': v.get('low', -300), 'SUIT': 0}.get(s.kind, low)
            p.seams(low if s.kind == 'TOP' else -2000, yoke=v.get('yoke', True))
            p.side('front').placket(min(neck, 480), end, v.get('n', 6 if s.kind != 'DRESS' else 9), v.get('color', CREAM))
            if c.get('sleeve', 0) > .9:
                p.cuff(93, button=v.get('color', CREAM))
            elif c.get('sleeve', 0):
                p.side('sleeve').line(((-10, -95), (110, -95)), .35)
            for k in v.get('pockets', (1,)):
                p.side('front').patch(k * 88, 345, 76, 84, flap=v.get('flap', 0), button=v.get('color', CREAM) if v.get('flap') else None, point=9)
        elif name == 'polo':
            p.seams(low, yoke=False)
            p.side('front').placket(500, 385, 3, v.get('color', CREAM), width=14, r=5)
        elif name == 'tee':
            p.seams(low, yoke=False)
            p.side('sleeve').line(((-10, -95), (110, -95)), .35, DARK, [5, 3])
        elif name == 'henley':
            p.seams(low, yoke=False)
            p.side('front').placket(500, neck - 20, 3, v.get('color', INK), width=13, r=5)
        elif name == 'words':
            p.side('front').text(v['text'], 0, v.get('z', 330), v.get('size', 60), v.get('color', INK))
        elif name == 'sweat':
            p.rib(low)
            p.ribbed_cuffs()
        elif name == 'kangaroo':
            p.kangaroo(low + 10)
        elif name == 'cords':
            p.cords(v.get('top', 420), color=v.get('color', WHITE))
        elif name == 'number':
            p.number(v['no'], v.get('name', ''), v.get('color', WHITE), v.get('z', 290))
        elif name == 'crest':
            p.side('front').crest(88, 345, v.get('color', GOLD_), v.get('field', (.05, .08, .2, 1)))
        elif name == 'badge':
            p.side('front').star(v.get('x', 88), 345, v.get('r', 22), v.get('color', GOLD_), 6, .6)
        elif name == 'name_tag':
            p.side('front').box(-125, 335, 72, 20, v.get('color', GOLD_))
        elif name == 'epaulettes':
            for side in ('front', 'back'):
                p.side(side)
                for k in (-1, 1):
                    p.area(((k * 84, 535), (k * 165, 505), (k * 165, 470), (k * 84, 500)), v.get('color', (.02, .02, .05, 1)))
                    for i in range(v.get('bars', 3)):
                        x = 104 + 17 * i
                        p.line(((k * x, 524 - (x - 84) * .37), (k * x, 494 - (x - 84) * .37)), 5, GOLD_)
        elif name == 'chest_band':
            p.band(v.get('z', 330), v.get('h', 60), v.get('color', WHITE))
        elif name == 'sleeve_stripes':
            for i in range(v.get('n', 3)):
                p.side('sleeve').box(v.get('x', 40) + 9 * i, -100, 5, 100, v.get('color', WHITE))
        elif name == 'sleeve_bands':
            for at in v.get('at', (60, 66)):
                p.sleeve_band(at, v.get('h', 3), v.get('color', WHITE))
        elif name == 'raglan':
            p.sleeve_band(-10, 120, v['color'])
            for side in ('front', 'back'):
                p.side(side)
                for k in (-1, 1):
                    p.area(((k * 60, 700), (k * 72, 510), (k * 170, 330), (k * 400, 330), (k * 400, 700)), v['color'])
                    p.line(((k * 72, 510), (k * 170, 330)), 2.2)
        elif name == 'argyle':
            p.side('front')
            for i in range(-2, 3):
                for j in range(4):
                    x, z = i * 78 + (39 if j % 2 else 0), 395 - j * 92
                    p.area(((x, z + 80), (x + 34, z), (x, z - 80), (x - 34, z)), (*v['color'], .9) if (i + j) % 2 else (*v['color2'], .9))
            for i in range(-4, 5):
                p.line(((i * 78 - 250, 700), (i * 78 + 250, -480)), 1.6, LIGHT, [6, 4])
                p.line(((i * 78 + 250, 700), (i * 78 - 250, -480)), 1.6, LIGHT, [6, 4])
        elif name == 'heart':
            z, r = 330, v.get('r', 55)
            t = np.linspace(0, 2 * np.pi, 60)
            p.side('front').area([(r * math.sin(a) ** 3, z + r / 16 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) for a in t], v.get('color', (.8, .03, .06, 1)))
        elif name == 'sun':
            p.side('front').star(0, 320, 74, v.get('color', GOLD_), 14, .62)
            p.dot(0, 320, 34, v.get('color2', (.8, .15, .05, 1)))
        elif name == 'lion_star':
            p.side('front').star(0, 320, 70, v.get('color', GOLD_))
        elif name == 'embroidery':
            p.embroidery(neck, v.get('color', GOLD_), width=v.get('width', 62))
            if v.get('back'):
                p.side('back').star(0, 330, 90, v.get('color', GOLD_), 8, .5)
                p.star(0, 330, 48, (0, 0, 0, .3), 8, .5)
            p.sleeve_band(94.5, 1.4, v.get('color', GOLD_))
            p.sleeve_band(97, 1.0, v.get('color', GOLD_))
        elif name == 'corset':
            p.side('front')
            for x in (-96, -50, 50, 96):
                p.line(((x, 420), (x * .8, 180), (x * .95, low)), 2.6)
            for i in range(9):
                z = 372 - i * (372 - low - 20) / 8
                p.line(((-15, z), (15, z - 18)), 3, v.get('color', CREAM))
                p.line(((15, z), (-15, z - 18)), 3, v.get('color', CREAM))
        elif name == 'sash':
            z = waist + 20
            p.band(z + v.get('h', 40), v.get('h', 40), v['color'])
            if v.get('knot', 1):
                p.side('front').dot(70, z + 20, 22, v['color'])
                p.line(((62, z + 10), (54, z - 170)), 20, v['color'])
                p.line(((80, z + 10), (88, z - 145)), 20, v['color'])
                p.dot(70, z + 20, 9, (0, 0, 0, .22))
        elif name == 'hem_band':
            p.band(v['z'], v.get('h', 40), v['color'])
        elif name == 'apron':
            p.side('front')
            a = ((-62, 420), (62, 420), (70, 200), (190, 180), (200, -420), (-200, -420), (-190, 180), (-70, 200))
            p.area(a, v['color'])
            p.line(a, 3, DARK, close=True)
            p.patch(0, 60, 180, 110, fill=(0, 0, 0, .08))
            for k in (-1, 1):
                p.line(((k * 54, 420), (k * 66, 560)), 16, v['color'])
            p.band(212, 22, v['color'])
        elif name == 'bib':
            p.side('front')
            p.area(((-72, 400), (72, 400), (92, 190), (-92, 190)), (0, 0, 0, .07))
            p.line(((-72, 400), (72, 400), (92, 190), (-92, 190)), 2.8, DARK, close=True)
            p.patch(0, 350, 86, 78, stitch=(.86, .52, .18, .95), point=8)
            for k in (-1, 1):
                p.button(k * 62, 388, 8, METAL)
            p.fade(.22)
            p.jeans(205, back=True)
        elif name == 'jeans':
            p.fade(.10 if key == 'BLACK_JEANS' else .30)
            p.jeans(waist, v.get('stitch', (.86, .52, .18, .95)))
        elif name == 'ripped':
            p.side('front')
            rng = np.random.default_rng(3)
            for k, z in ((1, -420), (-1, -330), (1, -180)):
                for i in range(9):
                    w = 34 * math.sin(math.pi * (i + 1) / 10) + rng.uniform(-4, 4)
                    p.line(((k * 95 - w, z - i * 6), (k * 95 + w, z - i * 6 + rng.uniform(-2, 2))), 3.4, (.86, .88, .9, .85))
        elif name == 'chinos':
            p.chinos(waist, crease=v.get('crease', False))
        elif name == 'belt':
            p.belt(v.get('z', waist), v.get('h', 36), v.get('color', (.045, .022, .012, 1)), v.get('buckle', (.70, .66, .55, 1)))
        elif name == 'drawstring':
            p.drawstring(waist, v.get('color', WHITE))
        elif name == 'leg_stripe':
            p.leg_stripe(v.get('color', WHITE), x=v.get('x', 132))
            if v.get('three'):
                for x in (v.get('x', 132) + 9, v.get('x', 132) + 25):
                    for side in ('front', 'back'):
                        for k in (-1, 1):
                            p.side(side).line(((k * x, 170), (k * (x + 12), -920)), 7, v['three'])
        elif name == 'cargo':
            p.chinos(waist)
            for side in ('front', 'back'):
                p.side(side)
                for k in (-1, 1):
                    p.patch(k * 138, -250, 92, 120, flap=40, button=(.12, .11, .09, 1))
        elif name == 'knee_pads':
            p.side('front')
            for k in (-1, 1):
                p.patch(k * 98, -380, 120, 170, fill=(0, 0, 0, .3))
        elif name == 'leg_bands':
            for z in v.get('at', (-560, -650)):
                p.band(z, 44, NEON, REFLECT)
        elif name == 'hivis':
            for z in v.get('at', (250, 130)):
                p.band(z, 56, v.get('color', (.95, .35, .02, 1)), REFLECT)
            for side in ('front', 'back'):
                for k in (-1, 1):
                    p.side(side).box(k * 104 - 20, 250, 40, 320, v.get('color', (.95, .35, .02, 1)))
                    p.box(k * 104 - 9, 250, 18, 320, REFLECT)
            if c.get('sleeve', 0) > .8:
                p.sleeve_band(60, 7, REFLECT)
        elif name == 'zip':
            p.side('front').zip(v.get('x', 0), v.get('top', 505), v.get('low', low), v.get('color', METAL))
        elif name == 'blazer':
            p.seams(low, yoke=False)
            p.side('front')
            for i in range(v.get('n', 2)):
                p.button(v.get('x', 34), neck - 12 - i * 92, 9, v.get('color', INK))
                if v.get('double'):
                    p.button(-v.get('x', 34) - 34, neck - 12 - i * 92, 9, v.get('color', INK))
                    p.button(v.get('x', 34) + 40, neck - 12 - i * 92, 9, v.get('color', INK))
            for k in (-1, 1):
                p.welt(k * 108, 108, 118, 0, 26)
                p.line(((k * 86, 330), (k * 92, 130)), 1.8)
            p.welt(96, 352, 74, 8, 16)
            if v.get('square'):
                p.area(((66, 356), (80, 380), (94, 358), (108, 384), (126, 362)), v['square'])
            p.side('back').line(((0, 440), (0, low)), 2.2)
            for i in range(3):
                p.side('sleeve')
                p.c.save()
                p.c.translate(24, -90 - i * 2.4)
                p.c.scale(.5, .1)
                p.button(0, 0, 6, v.get('color', INK))
                p.c.restore()
        elif name == 'biker':
            p.seams(low, yoke=True)
            p.side('front').line(((-52, 330), (-30, low)), 9, (0, 0, 0, .5))
            p.line(((-52, 330), (-30, low)), 4.5, METAL, [2.2, 1.6])
            for x, z, a in ((104, 300, 24), (100, 130, 28), (-108, 150, -28)):
                p.c.save()
                p.c.translate(x, z)
                p.c.rotate(math.radians(a))
                p.line(((-44, 0), (44, 0)), 9, (0, 0, 0, .5))
                p.line(((-44, 0), (44, 0)), 4, METAL, [2.2, 1.6])
                p.c.restore()
            p.band(low + 36, 3, DARK)
        elif name == 'denim_jacket':
            o = (.86, .52, .18, .95)
            for side in ('front', 'back'):
                p.side(side).line(((-HALF, 372), (HALF, 372)), 2.6)
                p.line(((-HALF, 377), (HALF, 377)), 1.3, o, [6, 3])
                for k in (-1, 1):
                    p.line(((k * 118, 372), (k * 62, low + 40)), 2.2)
                    p.line(((k * 112, 372), (k * 56, low + 40)), 1.3, o, [6, 3])
                p.line(((-HALF, low + 42), (HALF, low + 42)), 2.6)
            p.side('front')
            for k in (-1, 1):
                p.patch(k * 100, 368, 84, 20, flap=44, button=METAL, stitch=o)
            for i in range(5 if c.get('sleeve') else 4):
                p.button(40, 470 - i * 82, 7.5, METAL)
            p.cuff(92.5, (.86, .52, .18, .95))
        elif name == 'coat':
            p.side('front')
            for i in range(v.get('n', 4)):
                p.button(v.get('x', 30), neck - 10 - i * 105, 10, v.get('color', (.10, .05, .03, 1)))
                if v.get('double'):
                    p.button(-v.get('x', 30) - 50, neck - 10 - i * 105, 10, v.get('color', (.10, .05, .03, 1)))
            for k in (-1, 1):
                p.welt(k * 128, v.get('pocket', 70), 110, 0, 34)
            p.side('back').line(((0, 440), (0, -700)), 2.4)
            p.side('sleeve').line(((-10, -88), (110, -88)), .6)
        elif name == 'lab':
            p.side('front').patch(94, 350, 80, 90)
            for i in range(3):
                p.line(((78 + 11 * i, 352), (78 + 11 * i, 372)), 5, ((.05, .1, .5, 1), (.7, .05, .05, 1), INK)[i])
            for k in (-1, 1):
                p.patch(k * 120, 60, 120, 140)
            for i in range(4):
                p.button(26, neck - 10 - i * 105, 7, CREAM)
        elif name == 'pockets4':
            p.side('front')
            for k in (-1, 1):
                p.patch(k * 96, 348, 84, 88, flap=30, button=v.get('color', INK), point=0)
                p.patch(k * 108, 118, 104, 108, flap=34, button=v.get('color', INK))
        elif name == 'scrubs':
            p.seams(low, yoke=False)
            p.side('front').patch(92, 350, 82, 92)
            p.line(((-70, 520), (0, neck - 6), (70, 520)), 6, (0, 0, 0, .28))
            for k in (-1, 1):
                p.patch(k * 100, 110, 116, 96)
        elif name == 'vest':
            p.side('front')
            for i in range(5):
                p.button(12, neck - 8 - i * (neck - low - 30) / 4.6, 6.5, v.get('color', INK))
            for k in (-1, 1):
                p.welt(k * 82, 150, 82, k * 5, 14)
                p.welt(k * 82, 292, 66, k * 5, 12)
        elif name == 'track':
            p.rib(low, 34)
            p.side('front').zip(0, 540, low + 34)
            for k in (-1, 1):
                p.line(((k * 100, 150), (k * 132, 50)), 6, (0, 0, 0, .5))
        elif name == 'chef':
            p.seams(low, yoke=False)
            p.side('front')
            p.line(((-66, 500), (-66, low)), 2.6)
            for i in range(5):
                for x in (-46, 58):
                    p.button(x, 440 - i * 84, 9, v.get('color', INK))
        elif name == 'boiler':
            p.side('front').zip(0, neck, 0)
            for k in (-1, 1):
                p.patch(k * 92, 348, 84, 84, flap=26, button=METAL)
            p.belt(205, 34, (0, 0, 0, .22), None)
            p.side('front')
            for k in (-1, 1):
                p.line(((k * 84, 165), (k * 122, 45)), 3.2)
        elif name == 'kanzu':
            m = (.62, .42, .16, 1)
            p.side('front').line(((-13, 505), (-13, 330), (13, 330), (13, 505)), 3, m)
            for i in range(5):
                p.button(0, 485 - i * 35, 4, m)
            p.line(((0, 330), (0, 250)), 4, m)
            p.dot(0, 244, 8, m)
            p.sleeve_band(95, 1.2, m)
            p.patch(90, 340, 80, 90)
        elif name == 'senator':
            m = v['color']
            p.side('front').line(((-15, 505), (-15, 250), (0, 236), (15, 250), (15, 505)), 4, m)
            for i in range(4):
                p.button(0, 480 - i * 62, 6, m)
            for k in (-1, 1):
                p.curve((k * 32, 505), (k * 44, 420), (k * 26, 330), (k * 36, 230), 3, m)
            p.welt(94, 350, 78, 0, 14)
            p.sleeve_band(94, 1.2, m)
        elif name == 'beads':
            for i, col in enumerate(((.75, .02, .03, 1), WHITE, (.02, .12, .5, 1), (.85, .5, .02, 1), (.02, .3, .1, 1), WHITE)):
                for side in ('front', 'back'):
                    p.side(side).curve((-105 - 5 * i, 560), (-90 - 6 * i, 400 - 12 * i), (90 + 6 * i, 400 - 12 * i), (105 + 5 * i, 560), 9, col)
        elif name == 'bow':
            p.side('front').area(((0, neck), (44, neck + 24), (44, neck - 26)), v.get('color', INK))
            p.area(((0, neck), (-44, neck + 24), (-44, neck - 26)), v.get('color', INK))
            p.dot(0, neck, 9, v.get('color', INK))
        elif name == 'lapels':
            p.side('front')
            for k in (-1, 1):
                p.area(((k * 40, 520), (k * 108, 420), (k * 86, 392), (k * 112, 380), (k * 14, neck), (k * 6, neck)), v['color'])
        elif name == 'sparkle':
            rng = np.random.default_rng(5)
            for side in ('front', 'back'):
                p.side(side)
                for _ in range(1500):
                    p.dot(rng.uniform(-300, 300), rng.uniform(-900, 600), rng.uniform(1.2, 3.2), (1, 1, .95, rng.uniform(.35, 1)))
        elif name == 'lace':
            for side in ('front', 'back'):
                p.side(side)
                for i in range(-9, 10):
                    p.star(i * 36, v.get('z', -780), 20, v.get('color', WHITE), 8, .55)
                    p.dot(i * 36, v.get('z', -780), 6, (0, 0, 0, .3))
    if not p.used:
        return False
    p.save(key)
    return True


def shoes(key, s, d):
    """x 0..500: the upper seen from above (toe at the top). 500..1000: seen from the side, sole at the bottom."""
    p = Sheet()
    c = p.c
    p.used = True
    kind = d.get('shoe', 'trainer')
    lace = d.get('lace', WHITE)
    c.identity_matrix()
    if kind in ('trainer', 'boot'):
        p.area(((200, 330), (300, 330), (318, 700), (182, 700)), (0, 0, 0, .28))
        for i in range(7):
            y = 350 + i * 48
            p.line(((188, y), (312, y + 26)), 15, lace)
            p.line(((312, y), (188, y + 26)), 15, lace)
        p.line(((120, 300), (180, 250), (320, 250), (380, 300)), 7)
    elif kind == 'school':
        p.line(((60, 520), (440, 520)), 60, (0, 0, 0, .5))
        p.dot(420, 520, 22, METAL)
    elif kind == 'loafer':
        p.line(((90, 560), (130, 300), (250, 230), (370, 300), (410, 560)), 9)
        p.box(110, 470, 280, 70, (0, 0, 0, .30))
        p.box(205, 485, 90, 40, d.get('metal', (0, 0, 0, .5)))
    elif kind == 'ballet':
        p.dot(215, 420, 26, d.get('bow', INK))
        p.dot(285, 420, 26, d.get('bow', INK))
        p.dot(250, 420, 14, d.get('bow', INK))
    # Seen from the side: z grows downwards in the picture, heel on the right
    side = d.get('side')
    if side == 'swoosh':
        p.area(((640, 850), (700, 900), (930, 780), (740, 850)), d.get('mark', INK))
    elif side == 'three':
        for i in range(3):
            p.line(((715 + i * 42, 790), (680 + i * 42, 895)), 17, d.get('mark', INK))
    elif side == 'cowboy':
        for i in range(3):
            p.curve((620 + i * 30, 500), (700, 300 + i * 30), (800, 300 + i * 30), (900 - i * 30, 500), 8, d.get('mark', (.9, .8, .6, .9)))
    elif side == 'panel':
        p.curve((640, 860), (700, 640), (760, 640), (800, 560), 8)
        p.line(((880, 560), (880, 880)), 7)
    if kind == 'trainer' or d.get('toe'):
        p.curve((560, 900), (580, 800), (600, 780), (640, 760), 8)
    p.save(key)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))
    done = 0
    for key, s in styles.STYLES.items():
        d = styles.DETAILS.get(key)
        if d:
            shoes(key, s, d) if s.kind == 'SHOES' else draw(key, s, d)
            done += 1
    size = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print(done, 'drawn,', size // 1024, 'KB')
