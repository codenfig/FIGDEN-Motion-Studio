# SPDX-License-Identifier: GPL-3.0-or-later
"""The clothes catalogue. Every entry is a recipe for wardrobe.py, not a stored mesh, so
each one is cut to the character that wears it. Add a style by adding one line."""
from collections import OrderedDict

STYLES = OrderedDict()
WHITE, BLACK, GREY, NAVY = (.80, .80, .80), (.012, .012, .014), (.18, .18, .19), (.02, .035, .10)
RED, GREEN, TAN, BROWN = (.50, .02, .03), (.03, .13, .06), (.42, .28, .15), (.10, .045, .02)
DENIM, PINK, GOLD, SKY = (.045, .10, .24), (.72, .22, .33), (.70, .36, .03), (.20, .42, .70)

# kind: what it is and where it goes. Lower `order` is worn closer to the body.
KINDS = {  # kind: (body part, slots it occupies, order)
    'SHOES': ('FEET', {'feet'}, 0), 'BOTTOM': ('LOWER', {'lower'}, 2),
    'TOP': ('UPPER', {'upper'}, 3), 'DRESS': ('FULL', {'upper', 'lower'}, 3),
    'SUIT': ('FULL', {'upper', 'lower'}, 3),
    'SKIRT': ('LOWER', {'lower'}, 4), 'TIE': ('UPPER', {'neck'}, 5),
    'OUTER': ('UPPER', {'outer'}, 6), 'HAT': ('HEAD', {'head'}, 7),
}
PARTS = (('UPPER', 'Upper Body', 'Shirts, tops and jackets'),
         ('LOWER', 'Lower Body', 'Trousers, shorts and skirts'),
         ('FULL', 'Full Body', 'Dresses, gowns and robes'),
         ('FEET', 'Shoes', 'Shoes and boots'), ('HEAD', 'Hats', 'Hats and caps'))


class Style:
    def __init__(self, key, label, kind, who, color, color2=None, pattern=None, fabric='COTTON',
                 ease=25, thick=1.8, trim=False, slots=None, tuck=False, **cut):
        self.key, self.label, self.kind, self.who = key, label, kind, who
        self.color, self.color2, self.pattern = color, color2 or color, pattern
        self.fabric, self.ease, self.thick, self.trim = fabric, ease, thick, trim
        self.part, own, self.order = KINDS[kind]
        self.slots = slots or own
        if slots == {'upper'}:
            self.part = 'UPPER'
        if tuck:
            self.order = 1      # shirts tucked into trousers go underneath them
        self.cut = cut


def add(key, *args, **kw):
    STYLES[key] = Style(key, *args, **kw)


SHIRT_COLLAR = 'SHIRT'
STAND = ((0, 11), (0, 10))
RIB = ((0, 6), (-1, 6))
HOOD = 'HOOD'
LAPEL = ((7, 18), (14, -2), (18, -13), (14, -12))

# -- Upper body: shirts and tops ----------------------------------------------------------
add('TSHIRT', 'T-Shirt', 'TOP', 'MW', WHITE, ease=30, sleeve=.36, hem=-.04, neck=.28, collar=RIB)
add('BIG_TEE', 'Oversized Tee', 'TOP', 'MW', (.32, .30, .27), ease=70, sleeve=.50, hem=-.07, neck=.28, collar=RIB)
add('VNECK', 'V-Neck Tee', 'TOP', 'MW', GREY, ease=22, sleeve=.34, hem=-.04, vee=.24)
add('LONGSLEEVE', 'Long Sleeve', 'TOP', 'MW', NAVY, ease=22, sleeve=.95, hem=-.04, neck=.28, collar=RIB)
add('STRIPED', 'Striped Top', 'TOP', 'MW', WHITE, NAVY, 'STRIPES', ease=26, sleeve=.95, hem=-.04, neck=.34)
add('SWEATSHIRT', 'Sweatshirt', 'TOP', 'MW', GREY, fabric='WOOL', ease=45, thick=3.5, sleeve=.95,
    hem=-.05, neck=.32, collar=RIB, trim=True)
add('HOODIE', 'Hoodie', 'TOP', 'MW', (.10, .10, .11), fabric='WOOL', ease=48, thick=3.5, sleeve=.95,
    hem=-.05, neck=.36, collar=HOOD)
add('TURTLENECK', 'Turtleneck', 'TOP', 'MW', (.16, .05, .05), fabric='WOOL', ease=16, thick=2.5,
    sleeve=.95, hem=-.03, neck=.44, collar=((-2, 22), (-1, 20), (9, 0), (3, -18)))
add('JERSEY', 'Football Jersey', 'TOP', 'MW', GOLD, GREEN, fabric='SILK', ease=42, sleeve=.42,
    hem=-.06, vee=.13, trim=True)
add('TANK', 'Tank Top', 'TOP', 'MW', RED, ease=18, sleeve=0, hem=-.03, neck=.26)
add('MUSCLE_TEE', 'Muscle Tee', 'TOP', 'M', BLACK, ease=40, sleeve=0, strap=1.0, hem=-.05, neck=.34)
add('POLO', 'Polo Shirt', 'TOP', 'M', GREEN, WHITE, ease=26, sleeve=.36, hem=-.04, vee=.13,
    collar=SHIRT_COLLAR, trim=True)
add('DRESS_SHIRT', 'Dress Shirt', 'TOP', 'M', WHITE, ease=20, sleeve=.95, hem=-.03, vee=.05,
    collar=SHIRT_COLLAR, tuck=True)
add('FLANNEL', 'Flannel Shirt', 'TOP', 'M', RED, BLACK, 'PLAID', ease=36, sleeve=.95, hem=-.06,
    vee=.16, collar=SHIRT_COLLAR)
add('HAWAIIAN', 'Hawaiian Shirt', 'TOP', 'M', (.02, .25, .35), GOLD, 'FLOWERS', fabric='SILK',
    ease=48, sleeve=.44, hem=-.06, vee=.26, collar=SHIRT_COLLAR)
add('DASHIKI', 'Dashiki', 'TOP', 'MW', GOLD, (.25, .01, .02), 'AFRICAN', ease=60, sleeve=.55,
    hem=-.08, vee=.18, trim=True)
add('BLOUSE', 'Blouse', 'TOP', 'W', (.75, .62, .55), fabric='SILK', ease=34, sleeve=.95, hem=-.03,
    vee=.22, sleeve_shape='PUFF', tuck=True)
add('CROP_TOP', 'Crop Top', 'TOP', 'W', PINK, ease=6, sleeve=.18, hem=.50, neck=.28)
add('CROP_HOODIE', 'Crop Hoodie', 'TOP', 'W', (.45, .30, .55), fabric='WOOL', ease=44, thick=3,
    sleeve=.95, hem=.40, neck=.36, collar=HOOD)
add('CAMISOLE', 'Camisole', 'TOP', 'W', BLACK, fabric='SILK', ease=14, sleeve=0, strap=.66, hem=-.02,
    neck=.10, vee=.24)
add('OFF_SHOULDER', 'Off-Shoulder Top', 'TOP', 'W', WHITE, RED, 'FLOWERS', ease=16, sleeve=.45, hem=-.02,
    off=.86, sleeve_shape='PUFF')
add('TUBE_TOP', 'Tube Top', 'TOP', 'W', RED, ease=0, sleeve=0, hem=.42, off=.80)
add('SPORTS_BRA', 'Sports Bra', 'TOP', 'W', (.05, .30, .35), ease=0, sleeve=0, strap=.74, hem=.58,
    neck=.12, trim=True)
add('BELL_TOP', 'Bell Sleeve Top', 'TOP', 'W', GREEN, fabric='SILK', ease=30, sleeve=.88, hem=-.04,
    neck=.28, sleeve_shape='BELL')
add('PEPLUM', 'Peplum Top', 'DRESS', 'W', (.30, .02, .16), ease=20, slots={'upper'}, sleeve=.20,
    neck=.26, waist=.34, length=.20, flare=70, pleats=9)

# -- Upper body: worn over a top ------------------------------------------------------------
add('BLAZER', 'Blazer', 'OUTER', 'MW', NAVY, fabric='WOOL', ease=26, thick=3, sleeve=.96, hem=-.05,
    vee=.52, open=(4, 26), collar=LAPEL)
add('LEATHER_JACKET', 'Leather Jacket', 'OUTER', 'MW', BLACK, fabric='LEATHER', ease=26, thick=3,
    sleeve=.96, hem=.08, vee=.20, open=(22, 42), collar=LAPEL)
add('DENIM_JACKET', 'Denim Jacket', 'OUTER', 'MW', DENIM, pattern='DENIM', fabric='DENIM', ease=32,
    thick=3, sleeve=.96, hem=.06, vee=.08, open=(26, 44), collar=SHIRT_COLLAR)
add('BOMBER', 'Bomber Jacket', 'OUTER', 'M', GREEN, BLACK, fabric='SILK', ease=55, thick=4, sleeve=.95,
    hem=.05, open=(24, 38), collar=RIB, trim=True)
add('ZIP_HOODIE', 'Zip Hoodie', 'OUTER', 'MW', RED, fabric='WOOL', ease=44, thick=3.5, sleeve=.95,
    hem=-.03, neck=.36, open=(24, 40), collar=HOOD)
add('CARDIGAN', 'Cardigan', 'OUTER', 'W', TAN, fabric='WOOL', ease=40, thick=3, sleeve=.95, hem=-.08,
    vee=.42, open=(16, 48))
add('WAISTCOAT', 'Waistcoat', 'OUTER', 'M', GREY, fabric='WOOL', ease=8, thick=2.5, sleeve=0, hem=.06,
    vee=.44, open=(3, 5))
add('PUFFER_VEST', 'Puffer Vest', 'OUTER', 'MW', GOLD, BLACK, 'QUILT', fabric='LEATHER', ease=60, thick=8,
    sleeve=0, strap=.98, hem=.04, open=(20, 34), collar=STAND)
add('TIE', 'Necktie', 'TIE', 'M', RED, NAVY, 'STRIPES', fabric='SILK')

# -- Lower body -------------------------------------------------------------------------------
add('TROUSERS', 'Chinos', 'BOTTOM', 'MW', TAN, ease=26, leg=.95, waist=.36)
add('JEANS', 'Jeans', 'BOTTOM', 'MW', DENIM, pattern='DENIM', fabric='DENIM', ease=20, thick=2.5, leg=.95,
    waist=.34)
add('SKINNY_JEANS', 'Skinny Jeans', 'BOTTOM', 'W', (.02, .025, .05), pattern='DENIM', fabric='DENIM',
    ease=3, leg=.93, waist=.40)
add('BAGGY_JEANS', 'Baggy Jeans', 'BOTTOM', 'MW', (.10, .18, .32), pattern='DENIM', fabric='DENIM',
    ease=62, thick=2.5, leg=.96, waist=.30, shape='WIDE')
add('SUIT_TROUSERS', 'Suit Trousers', 'BOTTOM', 'M', NAVY, fabric='WOOL', ease=30, leg=.96, waist=.38)
add('JOGGERS', 'Joggers', 'BOTTOM', 'MW', GREY, fabric='WOOL', ease=42, thick=3, leg=.94, waist=.36,
    shape='CUFF', trim=True)
add('CARGO', 'Cargo Trousers', 'BOTTOM', 'M', (.10, .12, .05), (.03, .04, .02), 'CAMO', ease=44, thick=2.5,
    leg=.95, waist=.34, pockets=True)
add('FLARED', 'Flared Trousers', 'BOTTOM', 'W', BROWN, ease=8, leg=.97, waist=.42, shape='FLARE')
add('PALAZZO', 'Palazzo Trousers', 'BOTTOM', 'W', WHITE, NAVY, 'STRIPES', fabric='SILK', ease=70, leg=.95,
    waist=.46, shape='WIDE')
add('LEGGINGS', 'Leggings', 'BOTTOM', 'W', BLACK, ease=0, thick=1, leg=.95, waist=.42)
add('CAPRI', 'Capri Trousers', 'BOTTOM', 'W', PINK, ease=12, leg=.72, waist=.40)
add('SHORTS', 'Shorts', 'BOTTOM', 'MW', TAN, ease=34, leg=.44, waist=.36)
add('DENIM_SHORTS', 'Denim Shorts', 'BOTTOM', 'W', DENIM, pattern='DENIM', fabric='DENIM', ease=16, thick=2.5,
    leg=.20, waist=.42)
add('BASKETBALL', 'Basketball Shorts', 'BOTTOM', 'MW', RED, WHITE, fabric='SILK', ease=62, leg=.52, waist=.34,
    shape='WIDE', trim=True)
add('BIKER_SHORTS', 'Biker Shorts', 'BOTTOM', 'W', BLACK, ease=0, thick=1, leg=.38, waist=.44)
add('SKIRT', 'Mini Skirt', 'SKIRT', 'W', RED, ease=0, length=.38, waist=.45, flare=70, pleats=10)
add('PLEATED', 'Pleated Skirt', 'SKIRT', 'W', NAVY, WHITE, 'PLAID', ease=0, length=.44, waist=.45, flare=60,
    pleats=20, depth=.8)
add('PENCIL', 'Pencil Skirt', 'SKIRT', 'W', BLACK, fabric='WOOL', ease=0, length=.56, waist=.46, flare=6,
    pleats=0)
add('CIRCLE', 'Circle Skirt', 'SKIRT', 'W', GOLD, ease=0, length=.60, waist=.48, flare=170, pleats=9,
    depth=.55)
add('MAXI_SKIRT', 'Maxi Skirt', 'SKIRT', 'W', GREEN, fabric='SILK', ease=0, length=.93, waist=.46, flare=90,
    pleats=9)
add('PRINT_SKIRT', 'African Print Skirt', 'SKIRT', 'W', (.75, .30, .02), (.02, .06, .22), 'AFRICAN', ease=0,
    length=.72, waist=.46, flare=34, pleats=5)

# -- Full body ----------------------------------------------------------------------------------
add('DRESS', 'Summer Dress', 'DRESS', 'W', RED, ease=8, sleeve=0, neck=.24, waist=.46, length=.55,
    flare=90, pleats=10)
add('FLORAL_DRESS', 'Floral Maxi Dress', 'DRESS', 'W', (.75, .66, .55), RED, 'FLOWERS', fabric='SILK', ease=8,
    sleeve=0, strap=.70, neck=.12, vee=.22, waist=.46, length=.92, flare=100, pleats=9)
add('BODYCON', 'Bodycon Dress', 'DRESS', 'W', BLACK, ease=0, sleeve=.20, neck=.24, waist=.30, length=.42,
    flare=2, pleats=0)
add('GOWN', 'Evening Gown', 'DRESS', 'W', (.05, .01, .16), fabric='SILK', ease=0, sleeve=0, off=.82,
    waist=.42, length=.95, flare=170, pleats=11)
add('SHIRT_DRESS', 'Long Sleeve Dress', 'DRESS', 'W', SKY, ease=12, sleeve=.95, vee=.16, waist=.44, length=.52,
    flare=70, pleats=9, collar=SHIRT_COLLAR)
add('PRINT_DRESS', 'African Print Dress', 'DRESS', 'W', (.02, .10, .30), GOLD, 'AFRICAN', ease=6, sleeve=.30,
    neck=.26, waist=.44, length=.58, flare=120, pleats=10, sleeve_shape='BELL')
add('KAFTAN', 'Kaftan', 'DRESS', 'MW', (.03, .22, .25), GOLD, fabric='SILK', ease=62, sleeve=.80, vee=.18,
    waist=.50, length=.92, flare=80, pleats=6, loose=True, sleeve_shape='BELL', trim=True)
add('KANZU', 'Kanzu', 'DRESS', 'M', WHITE, TAN, ease=46, sleeve=.95, neck=.40, vee=.08, waist=.40, length=.93,
    flare=75, pleats=5, loose=True, collar=STAND)
add('LONG_COAT', 'Long Coat', 'DRESS', 'MW', TAN, fabric='WOOL', ease=38, thick=4, sleeve=.97, vee=.40,
    waist=.36, length=.62, flare=50, pleats=0, loose=True, open=(8, 26), collar=LAPEL, slots={'outer'})
STYLES['LONG_COAT'].order = 6

# -- Shoes and hats ---------------------------------------------------------------------------------
add('SHOES', 'Sneakers', 'SHOES', 'MW', WHITE, GREY, thick=3, top=18)
add('HIGH_TOPS', 'High Tops', 'SHOES', 'MW', RED, WHITE, thick=3, top=62)
add('LOAFERS', 'Loafers', 'SHOES', 'MW', BROWN, BLACK, fabric='LEATHER', thick=2, top=-4)
add('BOOTS', 'Ankle Boots', 'SHOES', 'MW', BLACK, BROWN, fabric='LEATHER', thick=4, top=95)
add('KNEE_BOOTS', 'Knee Boots', 'SHOES', 'W', BROWN, BLACK, fabric='LEATHER', thick=3, top=300)
add('BEANIE', 'Beanie', 'HAT', 'MW', (.55, .12, .02), fabric='WOOL', thick=3.5, ease=6, brim=((3, 9), (2, 9)))
add('CAP', 'Baseball Cap', 'HAT', 'MW', NAVY, RED, ease=8, thick=3, level=.055, brim='PEAK')
add('BUCKET_HAT', 'Bucket Hat', 'HAT', 'MW', TAN, ease=10, thick=3, level=.055,
    brim=((15, -13), (15, -13), (14, -12)))
add('KUFI', 'Kufi', 'HAT', 'MW', WHITE, GOLD, 'AFRICAN', ease=4, thick=3, level=.052, flat=True)
add('SUN_HAT', 'Sun Hat', 'HAT', 'W', (.70, .52, .28), BROWN, ease=10, thick=3, level=.055,
    brim=((26, -4), (26, -5), (26, -6), (22, -6)))

# -- Everyday basics ---------------------------------------------------------------------------------
OLIVE, SAND, MUSTARD, TEAL = (.06, .075, .035), (.50, .42, .32), (.48, .25, .03), (.02, .20, .22)
ORANGE, STONE, WINE = (.75, .20, .01), (.33, .30, .26), (.16, .015, .03)
add('HENLEY', 'Striped Henley', 'TOP', 'MW', (.30, .16, .08), SAND, 'PINSTRIPE', ease=14, sleeve=.95,
    hem=-.04, vee=.16, trim=True)
add('CASUAL_SHIRT', 'Rolled Sleeve Shirt', 'TOP', 'MW', STONE, ease=34, sleeve=.60, hem=-.08, vee=.20,
    collar=SHIRT_COLLAR, trim=True)
add('POLO_NECK_TANK', 'High Neck Tank', 'TOP', 'W', BLACK, ease=6, sleeve=0, hem=-.02, neck=.44, collar=STAND)
add('FITTED_CROP', 'Long Sleeve Crop', 'TOP', 'W', MUSTARD, ease=4, sleeve=.95, hem=.44, neck=.28)
add('PUFFER_JACKET', 'Puffer Jacket', 'OUTER', 'MW', ORANGE, (.35, .07, .0), 'QUILT', fabric='LEATHER', ease=74,
    thick=9, sleeve=.95, hem=.0, neck=.36, open=(18, 34), collar=HOOD)
add('KNIT_CARDIGAN', 'Chunky Knit Cardigan', 'OUTER', 'MW', (.20, .11, .06), (.09, .045, .025), 'KNIT',
    fabric='WOOL', ease=50, thick=5, sleeve=.95, hem=-.04, vee=.30, open=(40, 62))
add('CROP_BOMBER', 'Cropped Bomber', 'OUTER', 'W', OLIVE, BLACK, fabric='SILK', ease=56, thick=4, sleeve=.95,
    hem=.32, open=(24, 40), collar=RIB, trim=True)
add('UTILITY_VEST', 'Utility Vest', 'OUTER', 'M', OLIVE, BROWN, fabric='LEATHER', ease=22, thick=7, sleeve=0,
    hem=.12, vee=.18, open=(5, 8), trim=True)
add('CARGO_JOGGERS', 'Cargo Joggers', 'BOTTOM', 'MW', STONE, ease=46, thick=2.5, leg=.94, waist=.36,
    shape='CUFF', pockets=True)
add('BOOTCUT', 'Bootcut Jeans', 'BOTTOM', 'MW', (.03, .08, .20), pattern='DENIM', fabric='DENIM', ease=12,
    thick=2.5, leg=.97, waist=.36, shape='BOOT')
add('ROLLED_SHORTS', 'Rolled Denim Shorts', 'BOTTOM', 'MW', (.05, .05, .055), STONE, 'DENIM', fabric='DENIM',
    ease=30, thick=3, leg=.38, waist=.38, trim=True)
add('LEATHER_TROUSERS', 'Leather Trousers', 'BOTTOM', 'MW', BLACK, fabric='LEATHER', ease=8, leg=.95, waist=.40)
add('BOXERS', 'Boxer Shorts', 'BOTTOM', 'M', GREY, BLACK, ease=4, thick=1, leg=.18, waist=.26, trim=True)
add('SANDALS', 'Strap Sandals', 'SHOES', 'MW', (.03, .02, .015), TAN, fabric='LEATHER', thick=3, sandal=True,
    top=0)
add('HIKING_BOOTS', 'Hiking Boots', 'SHOES', 'MW', (.12, .07, .03), BLACK, fabric='LEATHER', thick=6, top=72)

# -- Streetwear with bold prints ------------------------------------------------------------------------
add('MARBLE_SWEAT', 'Marble Sweatshirt', 'TOP', 'MW', (.02, .12, .28), (.45, .62, .70), 'MARBLE', fabric='WOOL',
    ease=48, thick=3.5, sleeve=.95, hem=-.05, neck=.32, collar=RIB)
add('PAINT_SHIRT', 'Paint Splash Shirt', 'TOP', 'MW', WHITE, (.02, .25, .45), 'SPLASH', ease=40, sleeve=.44,
    hem=-.05, vee=.16, collar=SHIRT_COLLAR)
add('TIE_DYE', 'Tie-Dye Tee', 'TOP', 'MW', (.45, .05, .40), (.02, .35, .60), 'TIEDYE', ease=40, sleeve=.42,
    hem=-.05, neck=.28, collar=RIB)
add('COLOR_HOODIE', 'Color Block Hoodie', 'TOP', 'MW', (.70, .08, .12), (.02, .12, .40), 'SPLIT', fabric='WOOL',
    ease=52, thick=3.5, sleeve=.95, hem=-.05, neck=.36, collar=HOOD)
add('SHORT_HOODIE', 'Short Sleeve Hoodie', 'TOP', 'MW', (.55, .56, .30), fabric='WOOL', ease=56, thick=3, sleeve=.48,
    hem=-.06, neck=.36, collar=HOOD)
add('VARSITY', 'Varsity Jacket', 'OUTER', 'MW', BLACK, WHITE, fabric='WOOL', ease=46, thick=4, sleeve=.95, hem=.02,
    open=(20, 34), collar=RIB, trim=True)
add('PATCHWORK_JACKET', 'Patchwork Jacket', 'OUTER', 'MW', PINK, GREEN, 'PATCHWORK', fabric='WOOL', ease=46,
    thick=4, sleeve=.95, hem=-.02, vee=.24, open=(14, 30))
add('PATCHWORK_JEANS', 'Patchwork Jeans', 'BOTTOM', 'MW', DENIM, WHITE, 'PATCHWORK', fabric='DENIM', ease=34,
    thick=2.5, leg=.95, waist=.36)
add('SPLIT_JEANS', 'Two-Tone Jeans', 'BOTTOM', 'MW', (.16, .30, .50), TAN, 'SPLIT', fabric='DENIM', ease=36,
    thick=2.5, leg=.95, waist=.36)
add('SPLASH_JOGGERS', 'Paint Splash Joggers', 'BOTTOM', 'MW', WHITE, BLACK, 'SPLASH', fabric='WOOL', ease=44, thick=3,
    leg=.94, waist=.36, shape='CUFF')
add('BLOCK_TROUSERS', 'Color Block Trousers', 'BOTTOM', 'MW', (.55, .02, .02), BLACK, 'BLOCKS', ease=38, leg=.95,
    waist=.36)
add('BOARD_SHORTS', 'Floral Board Shorts', 'BOTTOM', 'M', SAND, TEAL, 'FLOWERS', ease=42, leg=.48, waist=.34)
add('PRINT_TOPS', 'Printed High Tops', 'SHOES', 'MW', WHITE, (.55, .04, .20), 'SPLASH', thick=3, top=62)

# -- One-piece, elegant and costume -----------------------------------------------------------------------
add('JUMPSUIT', 'Jumpsuit', 'SUIT', 'W', (.05, .04, .07), ease=20, sleeve=0, neck=.24, vee=.20, leg=.95)
add('BOILER_SUIT', 'Boiler Suit', 'SUIT', 'MW', (.38, .24, .06), ease=48, thick=2.5, sleeve=.94, vee=.14, leg=.94,
    collar=SHIRT_COLLAR)
add('PLAYSUIT', 'Playsuit', 'SUIT', 'W', WHITE, RED, 'FLOWERS', ease=26, sleeve=.24, vee=.18, leg=.24)
add('CATSUIT', 'Sport Bodysuit', 'SUIT', 'MW', TEAL, ease=0, thick=1, sleeve=.95, neck=.40, leg=.95, collar=RIB)
add('MERMAID', 'Mermaid Skirt', 'SKIRT', 'W', SAND, ease=0, length=.90, waist=.46, flare=190, pleats=9, curve=5)
add('RUFFLE', 'Ruffle Skirt', 'SKIRT', 'W', OLIVE, (.12, .15, .06), 'PINSTRIPE', ease=0, length=.72, waist=.46,
    flare=50, pleats=16, tiers=7)
add('ASYMMETRIC', 'Asymmetric Skirt', 'SKIRT', 'W', TEAL, fabric='SILK', ease=0, length=.78, waist=.46, flare=70,
    pleats=6, slant=.55)
add('FLORAL_SKIRT', 'Floral Mini Skirt', 'SKIRT', 'W', (.015, .02, .02), (.45, .40, .36), 'FLOWERS', ease=0,
    length=.40, waist=.46, flare=95, pleats=8)
add('HIGH_LOW', 'High-Low Dress', 'DRESS', 'W', ORANGE, ease=6, sleeve=0, strap=.70, neck=.12, vee=.22, waist=.44,
    length=.74, flare=110, pleats=9, front=.50)
add('TIERED_DRESS', 'Tiered Dress', 'DRESS', 'W', (.60, .07, .05), ease=8, sleeve=0, neck=.22, waist=.44, length=.52,
    flare=55, pleats=10, tiers=3)
add('MERMAID_GOWN', 'Mermaid Gown', 'DRESS', 'W', WINE, fabric='SILK', ease=0, sleeve=0, off=.84, waist=.40,
    length=.95, flare=200, pleats=9, curve=5)
add('SWEATER_DRESS', 'Sweater Dress', 'DRESS', 'W', (.03, .14, .05), fabric='WOOL', ease=8, thick=2.5, sleeve=.95,
    neck=.40, waist=.30, length=.44, flare=8, pleats=0, collar=RIB)
add('KIMONO', 'Kimono Robe', 'DRESS', 'MW', (.05, .08, .18), ORANGE, ease=58, thick=2.5, sleeve=.86, vee=.34, waist=.44,
    length=.90, flare=40, pleats=0, loose=True, open=(3, 12), sleeve_shape='BELL', trim=True)
add('CHEF_COAT', 'Chef Jacket', 'TOP', 'MW', WHITE, NAVY, ease=30, thick=2.5, sleeve=.95, hem=-.08, neck=.42,
    collar=STAND, trim=True)
add('CHEF_HAT', 'Chef Hat', 'HAT', 'MW', WHITE, ease=10, thick=3, level=.050, flat=True, tall=2.6)
add('TOP_HAT', 'Top Hat', 'HAT', 'MW', BLACK, WINE, ease=6, thick=3, level=.050, flat=True, tall=2.3,
    brim=((14, -1), (14, 0), (10, 2)))

# -- African wear ---------------------------------------------------------------------------------------
KENTE, LILAC, CHARCOAL, CREAM = (.80, .42, .02), (.42, .30, .60), (.045, .05, .06), (.70, .63, .50)
add('KITENGE_SHIRT', 'Kitenge Shirt', 'TOP', 'M', (.02, .16, .36), (.85, .42, .03), 'AFRICAN', ease=36, sleeve=.42, hem=-.08,
    vee=.10, collar=SHIRT_COLLAR)
add('KENTE_TOP', 'Kente Top', 'TOP', 'MW', KENTE, (.03, .22, .07), 'KENTE', ease=34, sleeve=.44, hem=-.07, neck=.30, collar=RIB)
add('KITENGE_BLOUSE', 'Kitenge Peplum', 'DRESS', 'W', (.55, .03, .10), (.90, .55, .06), 'AFRICAN', ease=8, slots={'upper'}, sleeve=.34,
    neck=.24, waist=.34, length=.20, flare=95, pleats=9, sleeve_shape='BELL')
add('SENATOR', 'Senator Tunic', 'DRESS', 'M', (.05, .10, .20), GOLD, ease=26, slots={'upper'}, sleeve=.95, neck=.36, waist=.30, length=.42,
    flare=30, pleats=0, loose=True, collar=STAND)
add('AGBADA', 'Agbada Robe', 'DRESS', 'M', (.10, .20, .42), GOLD, fabric='SILK', ease=92, slots={'upper'}, sleeve=.90, vee=.16, waist=.48, length=.80, flare=120,
    pleats=6, loose=True, sleeve_shape='BELL', trim=True)
add('SHUKA', 'Maasai Shuka', 'DRESS', 'MW', (.62, .012, .02), (.02, .02, .10), 'SHUKA', ease=40, sleeve=.30, vee=.22, waist=.46, length=.62, flare=45,
    pleats=5, loose=True)
add('KIKOI', 'Kikoi Wrap', 'SKIRT', 'MW', (.03, .25, .42), (.85, .75, .45), 'STRIPES', ease=0, length=.74, waist=.44, flare=16, pleats=0)
add('KHANGA', 'Khanga Wrap Dress', 'DRESS', 'W', (.75, .06, .03), (.95, .75, .30), 'FLOWERS', ease=0, sleeve=0, off=.80, waist=.42, length=.62,
    flare=20, pleats=0)
add('KHANGA_SKIRT', 'Khanga Wrap Skirt', 'SKIRT', 'W', (.02, .30, .20), (.95, .80, .20), 'FLOWERS', ease=0, length=.80, waist=.46, flare=18, pleats=0)
add('BOUBOU', 'Boubou', 'DRESS', 'W', (.30, .05, .38), GOLD, fabric='SILK', ease=80, sleeve=.70, vee=.12, waist=.50, length=.94, flare=130, pleats=7,
    loose=True, sleeve_shape='BELL', trim=True)
add('ABAYA', 'Abaya', 'DRESS', 'W', (.010, .010, .013), GOLD, fabric='SILK', ease=46, sleeve=.95, neck=.36, waist=.46, length=.95, flare=70, pleats=5,
    loose=True, sleeve_shape='BELL')
add('KITENGE_MERMAID', 'Kitenge Mermaid Gown', 'DRESS', 'W', (.02, .22, .30), (.95, .42, .05), 'AFRICAN', ease=0, sleeve=.34, neck=.22, waist=.40,
    length=.94, flare=210, pleats=9, curve=5, sleeve_shape='PUFF')
add('KENTE_DRESS', 'Kente Dress', 'DRESS', 'W', KENTE, (.45, .02, .03), 'KENTE', ease=4, sleeve=0, off=.82, waist=.44, length=.60, flare=100, pleats=9)
add('GELE', 'Gele Head Wrap', 'HAT', 'W', (.75, .40, .05), (.35, .03, .12), 'AFRICAN', ease=26, thick=6, level=.050, flat=True, tall=1.25,
    brim=((9, 5), (6, 12)))
add('FILA', 'Fila Cap', 'HAT', 'M', (.10, .20, .42), GOLD, ease=6, thick=3, level=.050, flat=True)

# -- Work and uniforms --------------------------------------------------------------------------------------
HIVIS = (.62, .80, .01)
add('WORK_SHIRT', 'Work Shirt', 'TOP', 'MW', (.05, .11, .22), ease=32, thick=2.2, sleeve=.95, hem=-.03, vee=.06, collar=SHIRT_COLLAR, tuck=True)
add('GUARD_SHIRT', 'Guard Shirt', 'TOP', 'MW', (.24, .34, .50), ease=24, sleeve=.42, hem=-.03, vee=.06, collar=SHIRT_COLLAR, tuck=True)
add('PILOT_SHIRT', 'Pilot Shirt', 'TOP', 'MW', WHITE, ease=20, sleeve=.42, hem=-.03, vee=.06, collar=SHIRT_COLLAR, tuck=True)
add('OFFICE_SHIRT', 'Fitted Shirt', 'TOP', 'W', (.62, .72, .85), ease=10, sleeve=.95, hem=-.03, vee=.14, collar=SHIRT_COLLAR, tuck=True)
add('SCRUBS', 'Scrubs Top', 'TOP', 'MW', (.02, .26, .30), ease=42, sleeve=.42, hem=-.10, vee=.16)
add('SCRUB_TROUSERS', 'Scrubs Trousers', 'BOTTOM', 'MW', (.02, .26, .30), ease=42, leg=.94, waist=.36)
add('LAB_COAT', 'Lab Coat', 'DRESS', 'MW', WHITE, ease=30, thick=2.4, sleeve=.95, vee=.34, waist=.36, length=.56, flare=40, pleats=0, loose=True,
    open=(6, 24), collar=LAPEL, slots={'outer'})
add('HIVIS_VEST', 'Safety Vest', 'OUTER', 'MW', HIVIS, (.95, .35, .02), ease=34, thick=2, sleeve=0, strap=.98, hem=-.04, vee=.22, open=(3, 6), trim=True)
add('HIVIS_JACKET', 'Safety Jacket', 'OUTER', 'MW', (.85, .24, .01), (.05, .06, .10), fabric='LEATHER', ease=52, thick=4, sleeve=.95, hem=-.06,
    neck=.36, collar=STAND, trim=True)
add('WORK_TROUSERS', 'Work Trousers', 'BOTTOM', 'MW', (.06, .07, .09), ease=36, thick=2.6, leg=.95, waist=.36, pockets=True)
add('APRON_DRESS', 'Apron and Shirt', 'TOP', 'MW', (.30, .32, .35), ease=26, sleeve=.60, hem=-.08, vee=.10, collar=SHIRT_COLLAR)
add('SAFARI_SHIRT', 'Safari Shirt', 'TOP', 'MW', (.40, .31, .18), ease=32, sleeve=.60, hem=-.07, vee=.12, collar=SHIRT_COLLAR)
add('MECHANIC', 'Mechanic Overalls', 'SUIT', 'MW', (.03, .07, .17), ease=46, thick=2.6, sleeve=.94, vee=.10, leg=.94, collar=SHIRT_COLLAR)
add('NURSE_DRESS', 'Nurse Dress', 'DRESS', 'W', WHITE, (.05, .20, .45), ease=10, sleeve=.38, vee=.10, waist=.44, length=.50, flare=28, pleats=0,
    collar=SHIRT_COLLAR, trim=True)
add('GRADUATION', 'Graduation Gown', 'DRESS', 'MW', (.012, .012, .02), GOLD, ease=64, sleeve=.86, vee=.30, waist=.46, length=.74, flare=80, pleats=7,
    loose=True, sleeve_shape='BELL', slots={'outer'})
STYLES['GRADUATION'].order = STYLES['LAB_COAT'].order = 6
add('HARD_HAT', 'Hard Hat', 'HAT', 'MW', (.90, .55, .01), fabric='SILK', ease=22, thick=4, level=.050, brim=((14, -3), (12, -4)))
add('PEAKED_CAP', 'Uniform Cap', 'HAT', 'MW', (.015, .02, .06), BLACK, ease=9, thick=3, level=.050, flat=True, brim='PEAK')
add('SAFETY_BOOTS', 'Safety Boots', 'SHOES', 'MW', (.30, .16, .04), BLACK, fabric='LEATHER', thick=7, top=88)
add('CLOGS', 'Work Clogs', 'SHOES', 'MW', WHITE, WHITE, fabric='LEATHER', thick=6, top=-8)

# -- Formal --------------------------------------------------------------------------------------------------
add('TUXEDO', 'Tuxedo Jacket', 'OUTER', 'M', BLACK, fabric='WOOL', ease=18, thick=3, sleeve=.96, hem=-.05, vee=.50, open=(3, 20), collar=LAPEL)
add('TUX_TROUSERS', 'Tuxedo Trousers', 'BOTTOM', 'M', BLACK, fabric='WOOL', ease=24, leg=.96, waist=.38)
add('DOUBLE_BLAZER', 'Double-Breasted Blazer', 'OUTER', 'MW', (.16, .10, .06), fabric='WOOL', ease=18, thick=3, sleeve=.96, hem=-.05, vee=.38,
    open=(2, 9), collar=LAPEL)
add('CHECK_BLAZER', 'Checked Blazer', 'OUTER', 'MW', (.30, .24, .17), (.08, .06, .05), 'PLAID', fabric='WOOL', ease=20, thick=3, sleeve=.96, hem=-.05,
    vee=.50, open=(4, 24), collar=LAPEL)
add('BOW_TIE', 'Bow Tie Shirt', 'TOP', 'M', WHITE, ease=18, sleeve=.95, hem=-.03, vee=.04, collar=SHIRT_COLLAR, tuck=True)
add('CIGARETTE', 'Slim Office Trousers', 'BOTTOM', 'W', CHARCOAL, fabric='WOOL', ease=8, leg=.86, waist=.42)
add('WEDDING_GOWN', 'Wedding Gown', 'DRESS', 'W', (.85, .83, .79), fabric='SILK', ease=0, sleeve=0, off=.82, waist=.44, length=.96, flare=300, pleats=12)
add('LACE_GOWN', 'Lace Sleeve Gown', 'DRESS', 'W', (.85, .82, .76), fabric='SILK', ease=2, sleeve=.90, vee=.22, waist=.42, length=.96, flare=180, pleats=11)
add('BALL_GOWN', 'Ball Gown', 'DRESS', 'W', (.03, .10, .36), fabric='SILK', ease=0, sleeve=.16, off=.88, waist=.46, length=.95, flare=330, pleats=13)
add('SEQUIN', 'Sequin Dress', 'DRESS', 'W', (.45, .30, .08), fabric='SILK', ease=0, sleeve=.94, vee=.20, waist=.34, length=.40, flare=6, pleats=0)
add('COCKTAIL', 'Cocktail Dress', 'DRESS', 'W', (.02, .14, .10), fabric='SILK', ease=2, sleeve=0, strap=.78, vee=.20, waist=.46, length=.50, flare=60, pleats=8)
add('WRAP_DRESS', 'Wrap Dress', 'DRESS', 'W', (.35, .03, .08), WHITE, 'DOTS', fabric='SILK', ease=8, sleeve=.60, vee=.30, waist=.46, length=.56, flare=70, pleats=8)

# -- Sport ----------------------------------------------------------------------------------------------------
add('TRACK_TOP', 'Track Jacket', 'OUTER', 'MW', (.02, .04, .16), WHITE, fabric='SILK', ease=30, thick=2.5, sleeve=.95, hem=-.02, neck=.36, collar=STAND)
add('TRACK_PANTS', 'Track Trousers', 'BOTTOM', 'MW', (.02, .04, .16), WHITE, fabric='SILK', ease=30, leg=.94, waist=.36, shape='CUFF')
add('BASKET_JERSEY', 'Basketball Jersey', 'TOP', 'MW', (.70, .30, .01), (.10, .01, .14), fabric='SILK', ease=40, sleeve=0, strap=.86, hem=-.08, vee=.16, trim=True)
add('KEEPER', 'Goalkeeper Jersey', 'TOP', 'MW', (.55, .75, .02), BLACK, fabric='SILK', ease=34, sleeve=.95, hem=-.06, neck=.32, collar=RIB)
add('RUGBY', 'Rugby Shirt', 'TOP', 'MW', (.02, .12, .05), (.80, .62, .10), 'HOOPS', ease=36, sleeve=.95, hem=-.06, vee=.10, collar=SHIRT_COLLAR)
add('FOOTBALL_SHORTS', 'Football Shorts', 'BOTTOM', 'MW', WHITE, GREEN, fabric='SILK', ease=44, leg=.36, waist=.34, shape='WIDE')
add('TENNIS_SKIRT', 'Tennis Skirt', 'SKIRT', 'W', WHITE, ease=0, length=.30, waist=.44, flare=62, pleats=22, depth=.8)
add('RUN_VEST', 'Running Vest', 'TOP', 'MW', (.02, .40, .55), WHITE, fabric='SILK', ease=16, sleeve=0, strap=.76, hem=-.03, neck=.22, trim=True)
add('YOGA_TOP', 'Yoga Top', 'TOP', 'W', LILAC, ease=0, sleeve=.95, hem=.36, neck=.24)
add('GI', 'Karate Suit Top', 'DRESS', 'MW', WHITE, ease=40, thick=3, slots={'upper'}, sleeve=.80, vee=.36, waist=.30, length=.22, flare=20, pleats=0, loose=True)
add('GI_TROUSERS', 'Karate Trousers', 'BOTTOM', 'MW', WHITE, ease=52, thick=2.6, leg=.90, waist=.36, shape='WIDE')
add('RUNNERS', 'Running Shoes', 'SHOES', 'MW', (.02, .30, .60), WHITE, thick=3, top=12)
add('HEADBAND', 'Sweatband', 'HAT', 'MW', WHITE, fabric='WOOL', ease=2, thick=4, band=True, level=.050)

# -- More everyday ----------------------------------------------------------------------------------------------
add('GRAPHIC_TEE', 'Sun Print Tee', 'TOP', 'MW', (.05, .06, .07), ease=38, sleeve=.40, hem=-.05, neck=.28, collar=RIB)
add('HEART_TEE', 'Heart Tee', 'TOP', 'MW', WHITE, ease=22, sleeve=.34, hem=-.04, neck=.28, collar=RIB)
add('RAGLAN', 'Baseball Tee', 'TOP', 'MW', WHITE, ease=28, sleeve=.72, hem=-.05, neck=.28, collar=RIB)
add('KNIT_SWEATER', 'Cable Knit Sweater', 'TOP', 'MW', CREAM, (.50, .43, .32), 'KNIT', fabric='WOOL', ease=40, thick=4, sleeve=.95, hem=-.05, neck=.34, collar=RIB)
add('ARGYLE', 'Argyle Sweater', 'TOP', 'MW', (.05, .09, .20), fabric='WOOL', ease=26, thick=3, sleeve=.95, hem=-.04, vee=.18, trim=True)
add('SWEATER_VEST', 'Sweater Vest', 'OUTER', 'MW', (.28, .04, .05), CREAM, fabric='WOOL', ease=14, thick=3, sleeve=0, hem=-.02, vee=.26, trim=True)
add('CHECK_SHIRT', 'Gingham Shirt', 'TOP', 'MW', WHITE, (.04, .16, .42), 'GINGHAM', ease=28, sleeve=.95, hem=-.06, vee=.10, collar=SHIRT_COLLAR)
add('STRIPE_SHIRT', 'Fine Stripe Shirt', 'TOP', 'MW', WHITE, (.10, .22, .50), 'PIN', ease=22, sleeve=.95, hem=-.03, vee=.08, collar=SHIRT_COLLAR, tuck=True)
add('DENIM_SHIRT', 'Denim Shirt', 'TOP', 'MW', (.10, .20, .36), pattern='DENIM', fabric='DENIM', ease=28, sleeve=.95, hem=-.06, vee=.12, collar=SHIRT_COLLAR)
add('SAILOR_TOP', 'Breton Top', 'TOP', 'W', WHITE, (.02, .05, .16), 'HOOPS', ease=14, sleeve=.72, hem=-.03, neck=.20)
add('HALTER', 'Halter Top', 'TOP', 'W', MUSTARD, fabric='SILK', ease=8, sleeve=0, strap=.52, hem=.18, neck=.34)
add('CORSET', 'Corset Top', 'TOP', 'W', WINE, fabric='LEATHER', ease=0, sleeve=0, hem=.10, off=.80)
add('ANIMAL_BLOUSE', 'Leopard Blouse', 'TOP', 'W', (.55, .33, .12), (.03, .015, .008), 'LEOPARD', fabric='SILK', ease=26, sleeve=.95, hem=-.03, vee=.24, tuck=True)
add('TRENCH', 'Trench Coat', 'DRESS', 'MW', (.48, .36, .22), fabric='COTTON', ease=32, thick=3.5, sleeve=.97, vee=.28, waist=.40, length=.60, flare=60, pleats=0,
    loose=True, open=(2, 9), collar=LAPEL, slots={'outer'})
add('PARKA', 'Parka', 'OUTER', 'MW', OLIVE, (.40, .32, .22), ease=56, thick=6, sleeve=.95, hem=-.30, neck=.36, open=(4, 18), collar=HOOD)
add('RAINCOAT', 'Raincoat', 'DRESS', 'MW', (.90, .62, .01), fabric='SILK', ease=48, thick=2.5, sleeve=.95, neck=.36, waist=.40, length=.46, flare=70, pleats=0,
    loose=True, open=(2, 7), collar=HOOD, slots={'outer'})
STYLES['TRENCH'].order = STYLES['RAINCOAT'].order = 6
add('DENIM_VEST', 'Denim Vest', 'OUTER', 'MW', DENIM, pattern='DENIM', fabric='DENIM', ease=26, thick=3, sleeve=0, strap=.98, hem=.06, vee=.08, open=(20, 38),
    collar=SHIRT_COLLAR)
add('SUEDE_JACKET', 'Suede Jacket', 'OUTER', 'MW', (.26, .12, .045), fabric='WOOL', ease=28, thick=3.5, sleeve=.96, hem=.02, vee=.16, open=(14, 32), collar=SHIRT_COLLAR)
add('RIPPED_JEANS', 'Ripped Jeans', 'BOTTOM', 'MW', (.12, .20, .34), pattern='DENIM', fabric='DENIM', ease=16, thick=2.5, leg=.95, waist=.36)
add('BLACK_JEANS', 'Black Jeans', 'BOTTOM', 'MW', (.014, .015, .018), pattern='DENIM', fabric='DENIM', ease=12, thick=2.5, leg=.95, waist=.36)
add('CHECK_TROUSERS', 'Checked Trousers', 'BOTTOM', 'MW', (.22, .20, .18), (.05, .05, .05), 'PLAID', fabric='WOOL', ease=24, leg=.95, waist=.40)
add('LINEN_TROUSERS', 'Linen Trousers', 'BOTTOM', 'MW', CREAM, ease=46, leg=.95, waist=.38, shape='WIDE')
add('CULOTTES', 'Culottes', 'BOTTOM', 'W', (.35, .10, .05), ease=44, leg=.66, waist=.46, shape='WIDE')
add('CARGO_SHORTS', 'Cargo Shorts', 'BOTTOM', 'MW', (.16, .15, .09), ease=40, thick=2.5, leg=.50, waist=.36, pockets=True)
add('DUNGAREES', 'Dungarees', 'SUIT', 'MW', DENIM, pattern='DENIM', fabric='DENIM', ease=34, thick=2.8, sleeve=0, strap=.62, neck=.10, vee=.24, leg=.95,
    slots={'outer', 'lower'})
STYLES['DUNGAREES'].order = 5
add('DENIM_SKIRT', 'Denim Skirt', 'SKIRT', 'W', DENIM, pattern='DENIM', fabric='DENIM', ease=0, length=.36, waist=.46, flare=22, pleats=0)
add('POLKA_SKIRT', 'Polka Dot Skirt', 'SKIRT', 'W', (.55, .02, .03), WHITE, 'DOTS', ease=0, length=.52, waist=.48, flare=150, pleats=9, depth=.55)
add('TIERED_MAXI', 'Tiered Maxi Skirt', 'SKIRT', 'W', (.60, .30, .20), ease=0, length=.92, waist=.46, flare=110, pleats=12, tiers=4)
add('LEATHER_SKIRT', 'Leather Skirt', 'SKIRT', 'W', BLACK, fabric='LEATHER', ease=0, length=.38, waist=.46, flare=14, pleats=0)
add('SLIP_DRESS', 'Slip Dress', 'DRESS', 'W', (.45, .36, .28), fabric='SILK', ease=4, sleeve=0, strap=.62, vee=.22, waist=.40, length=.70, flare=34, pleats=4)
add('OMBRE_DRESS', 'Sunset Dress', 'DRESS', 'W', (.85, .30, .06), (.35, .02, .25), 'OMBRE', fabric='SILK', ease=6, sleeve=0, strap=.70, neck=.12, vee=.20, waist=.46,
    length=.86, flare=130, pleats=9)
add('POLO_DRESS', 'Polo Dress', 'DRESS', 'W', (.03, .10, .24), WHITE, ease=12, sleeve=.34, vee=.12, waist=.42, length=.40, flare=34, pleats=0, collar=SHIRT_COLLAR, trim=True)
add('SCHOOL_SHOES', 'School Shoes', 'SHOES', 'MW', BLACK, BLACK, fabric='LEATHER', thick=2.5, top=2)
add('BALLET', 'Ballet Flats', 'SHOES', 'W', (.55, .25, .22), BROWN, fabric='LEATHER', thick=1.6, top=-22)
add('COWBOY_BOOTS', 'Cowboy Boots', 'SHOES', 'MW', (.22, .09, .03), BLACK, fabric='LEATHER', thick=3, top=210)
add('RAIN_BOOTS', 'Rain Boots', 'SHOES', 'MW', (.90, .62, .01), (.05, .05, .05), fabric='SILK', thick=5, top=230)
add('SLIDES', 'Slides', 'SHOES', 'MW', (.02, .02, .025), WHITE, thick=3, sandal=True, straps=(.40,), top=0)
add('COWBOY_HAT', 'Cowboy Hat', 'HAT', 'MW', (.24, .12, .05), fabric='LEATHER', ease=8, thick=3, level=.050, tall=1.35, flat=True,
    brim='COWBOY')
add('FEDORA', 'Fedora', 'HAT', 'MW', (.05, .05, .055), fabric='WOOL', ease=6, thick=3, level=.050, tall=1.5, flat=True, brim=((18, -2), (18, -2), (12, 0)))
add('STRAW_HAT', 'Straw Hat', 'HAT', 'MW', (.72, .55, .28), (.35, .22, .09), 'KNIT', ease=8, thick=3, level=.050, tall=1.15, flat=True,
    brim=((24, -2), (24, -3), (20, -2)))
add('TURBAN', 'Turban', 'HAT', 'MW', (.35, .02, .05), GOLD, 'QUILT', ease=26, thick=7, level=.044)

# -- Tailoring: what tools/make_tailoring.py draws on each style ---------------------------------------------
_i, _w, _g, _s = (.03, .03, .035, 1), (1, 1, 1, .95), (.83, .60, .16, 1), (.35, .28, .2, 1)
_dark, _tan = (.10, .05, .03, 1), (.45, .25, .10, 1)
DETAILS = {
    **{k: {'tee': 1} for k in ('TSHIRT', 'BIG_TEE', 'VNECK', 'LONGSLEEVE', 'STRIPED', 'CROP_TOP', 'TIE_DYE', 'SAILOR_TOP', 'KENTE_TOP')},
    'JERSEY': {'tee': 1, 'number': dict(no='10', name='FIGDEN', color=(.02, .10, .05, 1))},
    'SWEATSHIRT': {'sweat': 1}, 'MARBLE_SWEAT': {'sweat': 1}, 'HOODIE': {'sweat': 1, 'kangaroo': 1, 'cords': 1},
    'COLOR_HOODIE': {'sweat': 1, 'kangaroo': 1, 'cords': 1}, 'SHORT_HOODIE': {'kangaroo': 1, 'cords': 1}, 'CROP_HOODIE': {'sweat': 1, 'cords': 1},
    'MUSCLE_TEE': {'tee': 1, 'number': dict(no='23', color=_w)}, 'POLO': {'polo': 1},
    'DRESS_SHIRT': {'shirt': dict(pockets=())}, 'FLANNEL': {'shirt': dict(pockets=(-1, 1), color=_i)},
    'HAWAIIAN': {'shirt': dict(color=(.35, .2, .08, 1), pockets=())}, 'BLOUSE': {'shirt': dict(pockets=(), yoke=False)}, 'DASHIKI': {'embroidery': 1},
    'CASUAL_SHIRT': {'shirt': 1}, 'HENLEY': {'henley': 1}, 'PAINT_SHIRT': {'shirt': dict(pockets=())}, 'CHEF_COAT': {'chef': 1},
    'TURTLENECK': {'sweat': 1}, 'BLAZER': {'blazer': 1}, 'LEATHER_JACKET': {'biker': 1}, 'DENIM_JACKET': {'denim_jacket': 1},
    'BOMBER': {'track': 1}, 'CROP_BOMBER': {'zip': 1}, 'ZIP_HOODIE': {'sweat': 1}, 'WAISTCOAT': {'vest': 1},
    'UTILITY_VEST': {'pockets4': 1}, 'VARSITY': {'raglan': dict(color=(.78, .76, .70, 1)), 'sweat': 1, 'badge': dict(r=26)}, 'KNIT_CARDIGAN': {'sweat': 1},
    'CARDIGAN': {'vest': dict(color=_tan)}, 'PATCHWORK_JACKET': {'pockets4': 1},
    'TROUSERS': {'chinos': 1, 'belt': 1}, 'SUIT_TROUSERS': {'chinos': dict(crease=True), 'belt': dict(color=_i)}, 'JEANS': {'jeans': 1}, 'SKINNY_JEANS': {'jeans': 1},
    'BAGGY_JEANS': {'jeans': 1}, 'BOOTCUT': {'jeans': 1}, 'SPLIT_JEANS': {'jeans': dict(stitch=(1, 1, 1, .8))}, 'PATCHWORK_JEANS': {'jeans': 1},
    'DENIM_SHORTS': {'jeans': 1}, 'ROLLED_SHORTS': {'jeans': 1}, 'JOGGERS': {'drawstring': 1}, 'SPLASH_JOGGERS': {'drawstring': dict(color=_i)},
    'CARGO_JOGGERS': {'drawstring': 1, 'cargo': 1}, 'CARGO': {'cargo': 1, 'belt': dict(color=(.05, .06, .03, 1))}, 'SHORTS': {'chinos': 1, 'belt': 1},
    'BASKETBALL': {'drawstring': 1, 'leg_stripe': 1}, 'LEATHER_TROUSERS': {'chinos': 1}, 'FLARED': {'chinos': 1}, 'PALAZZO': {'chinos': dict(fly=False)},
    'BLOCK_TROUSERS': {'chinos': 1}, 'CAPRI': {'chinos': 1}, 'BOARD_SHORTS': {'drawstring': 1}, 'LEGGINGS': {}, 'PENCIL': {'belt': dict(color=(.05, .05, .055, 1))},
    'SHIRT_DRESS': {'shirt': dict(pockets=(), low=-330, yoke=False), 'belt': dict(z=195, color=_tan)}, 'KAFTAN': {'embroidery': 1}, 'KANZU': {'kanzu': 1},
    'LONG_COAT': {'coat': 1}, 'BOILER_SUIT': {'boiler': 1}, 'JUMPSUIT': {'belt': dict(z=200, color=_i, buckle=(.8, .6, .2, 1))}, 'CATSUIT': {'zip': dict(low=100)},
    'KIMONO': {'sash': dict(color=(.75, .20, .01, 1), h=70, knot=0)}, 'SPORTS_BRA': {}, 'BODYCON': {}, 'PRINT_DRESS': {'belt': dict(z=195, h=30, color=(.45, .02, .02, 1), buckle=None)},
    # African wear
    'KITENGE_SHIRT': {'shirt': dict(color=_i)}, 'SENATOR': {'senator': dict(color=_g)}, 'AGBADA': {'embroidery': dict(width=96, back=1)},
    'SHUKA': {'beads': 1, 'belt': dict(z=195, h=30, color=(.55, .02, .02, 1), buckle=None)}, 'KIKOI': {'hem_band': dict(z=-560, h=16, color=(.9, .85, .7, 1))},
    'KHANGA': {'hem_band': dict(z=-470, h=30, color=(.02, .02, .03, 1))}, 'KHANGA_SKIRT': {'hem_band': dict(z=-590, h=34, color=(.02, .02, .03, 1))},
    'BOUBOU': {'embroidery': dict(width=84)}, 'ABAYA': {'embroidery': dict(width=40)}, 'KITENGE_BLOUSE': {},
    # Work
    'WORK_SHIRT': {'shirt': dict(pockets=(-1, 1), flap=28), 'name_tag': dict(color=(.9, .9, .88, 1))},
    'GUARD_SHIRT': {'shirt': dict(pockets=(-1, 1), flap=28), 'epaulettes': dict(bars=2), 'badge': dict(r=20)},
    'PILOT_SHIRT': {'shirt': dict(pockets=(-1, 1), flap=26), 'epaulettes': dict(bars=4), 'name_tag': 1},
    'OFFICE_SHIRT': {'shirt': dict(pockets=(), yoke=False)}, 'SCRUBS': {'scrubs': 1}, 'SCRUB_TROUSERS': {'drawstring': 1}, 'LAB_COAT': {'lab': 1},
    'HIVIS_VEST': {'hivis': dict(color=(.95, .35, .02, 1)), 'zip': 1}, 'HIVIS_JACKET': {'hivis': dict(color=(.55, .75, .01, 1)), 'zip': 1},
    'WORK_TROUSERS': {'cargo': 1, 'knee_pads': 1, 'leg_bands': 1, 'belt': 1}, 'APRON_DRESS': {'shirt': dict(pockets=()), 'apron': dict(color=(.09, .035, .015, 1))},
    'SAFARI_SHIRT': {'shirt': dict(pockets=(-1, 1), flap=30, color=_dark), 'epaulettes': dict(bars=0, color=(.36, .27, .15, 1))},
    'MECHANIC': {'boiler': 1, 'name_tag': dict(color=(.85, .1, .05, 1)), 'leg_bands': dict(at=(-600,))},
    'NURSE_DRESS': {'shirt': dict(pockets=(1,), low=-280, yoke=False), 'belt': dict(z=195, color=(.05, .20, .45, 1))},
    'GRADUATION': {'sash': dict(color=(0, 0, 0, 0), knot=0), 'lapels': dict(color=(.75, .50, .08, 1))},
    # Formal
    'TUXEDO': {'blazer': dict(n=1, square=(.95, .95, .95, 1))}, 'TUX_TROUSERS': {'chinos': dict(crease=True), 'leg_stripe': dict(color=(.10, .10, .11, 1), width=14, x=138)},
    'DOUBLE_BLAZER': {'blazer': dict(double=1, color=_g, square=(.8, .75, .65, 1))}, 'CHECK_BLAZER': {'blazer': dict(color=_dark, square=(.5, .05, .05, 1))},
    'BOW_TIE': {'shirt': dict(pockets=(), color=_i), 'bow': 1}, 'CIGARETTE': {'chinos': dict(crease=True), 'belt': dict(color=_i, h=26)},
    'SEQUIN': {'sparkle': 1}, 'BALL_GOWN': {'sparkle': 1, 'sash': dict(color=(.02, .06, .24, 1), knot=0)}, 'WEDDING_GOWN': {'lace': 1, 'sash': dict(color=(.75, .70, .62, 1), h=32, knot=0)},
    'LACE_GOWN': {'lace': dict(z=-760), 'sparkle': 1}, 'COCKTAIL': {'sash': dict(color=(.01, .06, .045, 1), h=36)}, 'WRAP_DRESS': {'sash': dict(color=(.22, .02, .05, 1), h=34)},
    # Sport
    'TRACK_TOP': {'track': 1, 'sleeve_stripes': 1, 'crest': 1}, 'TRACK_PANTS': {'drawstring': 1, 'leg_stripe': 1}, 'BASKET_JERSEY': {'number': dict(no='7', name='FIGDEN', color=(.95, .92, .85, 1))},
    'KEEPER': {'number': dict(no='1', name='FIGDEN', color=_i), 'raglan': dict(color=_i)}, 'RUGBY': {'polo': 1, 'crest': 1}, 'FOOTBALL_SHORTS': {'drawstring': dict(color=_i), 'leg_stripe': dict(color=(.03, .13, .06, 1))},
    'RUN_VEST': {'number': dict(no='42', color=_w, z=280)}, 'GI': {'sash': dict(color=_i, h=40)}, 'GI_TROUSERS': {'drawstring': 1},
    # Everyday
    'GRAPHIC_TEE': {'tee': 1, 'sun': 1, 'words': dict(text='JUA KALI', z=205, size=36, color=(.95, .85, .6, 1))}, 'HEART_TEE': {'tee': 1, 'heart': 1},
    'RAGLAN': {'raglan': dict(color=(.45, .03, .04, 1))}, 'KNIT_SWEATER': {'sweat': 1}, 'ARGYLE': {'argyle': dict(color=(.45, .05, .06), color2=(.60, .52, .38))},
    'SWEATER_VEST': {'sweat': 1}, 'CHECK_SHIRT': {'shirt': 1}, 'STRIPE_SHIRT': {'shirt': 1}, 'DENIM_SHIRT': {'shirt': dict(pockets=(-1, 1), flap=30, color=(.8, .78, .72, 1))},
    'CORSET': {'corset': 1}, 'ANIMAL_BLOUSE': {'shirt': dict(pockets=(), color=_i, yoke=False)}, 'TRENCH': {'coat': dict(double=1, x=36), 'belt': dict(z=185, h=40, color=(.36, .26, .15, 1), buckle=(.12, .07, .03, 1))},
    'PARKA': {'pockets4': dict(color=_dark), 'zip': dict(low=-160)}, 'RAINCOAT': {'coat': dict(color=(.03, .03, .03, 1))}, 'DENIM_VEST': {'denim_jacket': 1},
    'SUEDE_JACKET': {'pockets4': dict(color=_dark)}, 'RIPPED_JEANS': {'jeans': 1, 'ripped': 1}, 'BLACK_JEANS': {'jeans': dict(stitch=(.4, .4, .42, .8))},
    'CHECK_TROUSERS': {'chinos': dict(crease=True), 'belt': 1}, 'LINEN_TROUSERS': {'drawstring': dict(color=(.5, .42, .3, 1))}, 'CULOTTES': {'chinos': dict(fly=False), 'belt': dict(color=_dark)},
    'CARGO_SHORTS': {'cargo': 1, 'belt': 1}, 'DUNGAREES': {'bib': 1}, 'DENIM_SKIRT': {'jeans': 1}, 'LEATHER_SKIRT': {'zip': dict(x=60, top=230, low=60)},
    'POLKA_SKIRT': {'belt': dict(color=_i)}, 'POLO_DRESS': {'polo': 1, 'crest': 1, 'belt': dict(z=195, h=24, color=(1, 1, 1, .95), buckle=None)},
    # Shoes
    'SHOES': dict(shoe='trainer', lace=(.85, .85, .85, 1), side='three', mark=(.25, .25, .27, 1)), 'HIGH_TOPS': dict(shoe='trainer', side='panel'),
    'RUNNERS': dict(shoe='trainer', side='swoosh', mark=(1, 1, 1, 1)), 'PRINT_TOPS': dict(shoe='trainer', lace=_i, side='panel'), 'LOAFERS': dict(shoe='loafer'),
    'BOOTS': dict(shoe='boot', lace=_i, side='panel'), 'HIKING_BOOTS': dict(shoe='boot', lace=(.6, .1, .05, 1), side='panel', toe=1),
    'SAFETY_BOOTS': dict(shoe='boot', lace=(.8, .6, .2, 1), side='panel', toe=1), 'SCHOOL_SHOES': dict(shoe='school'), 'BALLET': dict(shoe='ballet', bow=_dark),
    'COWBOY_BOOTS': dict(shoe='plain', side='cowboy'), 'KNEE_BOOTS': dict(shoe='plain', side='panel'),
}


# -- Complete outfits ---------------------------------------------------------------------------------------------
# An item is a style, or (style, colour). Items are put on from the skin outwards.
GROUPS = (('EVERYDAY', 'Everyday'), ('STREET', 'Street'), ('OFFICE', 'Office'), ('PARTY', 'Party'), ('AFRICAN', 'African'),
          ('WORK', 'Work'), ('SPORT', 'Sport'), ('SEASON', 'Seasons'))
OUTFITS = OrderedDict()


def outfit(key, group, label, who, *items):
    assert key not in OUTFITS, key
    OUTFITS[key] = (label, who, items, group)


def item(entry):
    """(style, colour or None) of one item of an outfit."""
    return (entry, None) if isinstance(entry, str) else entry


_cream, _blue, _ice, _rose, _rust = (.70, .63, .50), (.03, .09, .30), (.50, .68, .82), (.62, .28, .30), (.42, .10, .03)
_mint, _coral, _sage, _royal, _teal = (.35, .65, .50), (.85, .20, .13), (.22, .30, .18), (.02, .06, .45), (.01, .22, .24)
O = lambda key, label, who, *items: outfit(key, _group, label, who, *items)
_group = 'EVERYDAY'
O('CASUAL', 'Classic Casual', 'MW', 'SHOES', 'JEANS', 'TSHIRT')
O('WEEKEND', 'Weekend', 'MW', 'SANDALS', 'CARGO_JOGGERS', 'VNECK', 'KNIT_CARDIGAN')
O('DENIM_DAY', 'Double Denim', 'MW', ('SHOES', GREY), 'BLACK_JEANS', 'TSHIRT', 'DENIM_JACKET')
O('CHECKED', 'Checked Shirt', 'MW', 'BOOTS', 'BLACK_JEANS', 'CHECK_SHIRT')
O('LINEN', 'Linen Day', 'M', 'LOAFERS', 'LINEN_TROUSERS', ('CASUAL_SHIRT', _ice), 'STRAW_HAT')
O('POLO_DAY', 'Smart Polo', 'M', ('SHOES', WHITE), 'TROUSERS', ('POLO', NAVY))
O('HENLEY_DAY', 'Henley and Boots', 'M', 'HIKING_BOOTS', 'BOOTCUT', 'HENLEY')
O('DUNGAREE', 'Dungarees', 'MW', ('HIGH_TOPS', WHITE), ('LONGSLEEVE', MUSTARD), 'DUNGAREES')
O('BRETON', 'Breton', 'W', 'BALLET', 'SKINNY_JEANS', 'SAILOR_TOP')
O('CHERRY', 'Heart Tee', 'W', ('SHOES', RED), 'DENIM_SKIRT', 'HEART_TEE')
O('POLKA', 'Polka Dot', 'W', ('BALLET', BLACK), ('TSHIRT', WHITE), 'POLKA_SKIRT')
O('SUMMER', 'Summer Dress', 'W', 'SANDALS', 'DRESS', 'SUN_HAT')
O('FLORAL', 'Floral Maxi', 'W', 'SANDALS', 'FLORAL_DRESS')
O('BOHO', 'Boho', 'W', 'SANDALS', ('BELL_TOP', _cream), 'TIERED_MAXI')
O('RELAXED', 'Soft Lounge', 'W', 'SLIDES', ('JOGGERS', _cream), ('CROP_HOODIE', _cream))
O('RETRO', 'Seventies', 'W', 'BOOTS', 'FLARED', ('OFF_SHOULDER', _cream))
O('PREPPY', 'Preppy', 'MW', 'LOAFERS', 'TROUSERS', 'CHECK_SHIRT', 'SWEATER_VEST')
O('SCHOOL', 'School Day', 'MW', 'SCHOOL_SHOES', ('TROUSERS', CHARCOAL), 'STRIPE_SHIRT', ('SWEATER_VEST', NAVY))
O('SCHOOL_SKIRT', 'School Skirt', 'W', 'SCHOOL_SHOES', ('OFFICE_SHIRT', WHITE), 'PLEATED', ('CARDIGAN', NAVY))
O('ARGYLE_DAY', 'Argyle', 'MW', 'LOAFERS', ('TROUSERS', _cream), 'ARGYLE')
_group = 'STREET'
O('RAPPER', 'Rapper', 'M', 'HIGH_TOPS', 'BAGGY_JEANS', 'BIG_TEE', 'BOMBER', 'CAP')
O('STREET', 'Hoodie Set', 'MW', 'SHOES', 'JOGGERS', 'HOODIE', 'BEANIE')
O('URBAN', 'Urban Print', 'MW', 'PRINT_TOPS', 'PATCHWORK_JEANS', 'MARBLE_SWEAT')
O('JUA_KALI', 'Jua Kali', 'MW', ('HIGH_TOPS', WHITE), 'RIPPED_JEANS', 'GRAPHIC_TEE', ('CAP', RED))
O('VARSITY', 'Varsity', 'MW', 'SHOES', 'BLACK_JEANS', ('TSHIRT', GREY), 'VARSITY')
O('SKATER', 'Skater', 'MW', ('HIGH_TOPS', BLACK), 'CARGO_SHORTS', 'TIE_DYE', 'BUCKET_HAT')
O('SPLASH', 'Paint Splash', 'MW', 'PRINT_TOPS', 'SPLASH_JOGGERS', ('BIG_TEE', BLACK))
O('BLOCKS', 'Color Block', 'MW', 'SHOES', 'BLOCK_TROUSERS', 'COLOR_HOODIE')
O('CARGO', 'Cargo', 'M', 'BOOTS', 'CARGO', ('BIG_TEE', BLACK), 'UTILITY_VEST')
O('BIKER', 'Biker', 'MW', 'BOOTS', 'BLACK_JEANS', ('TSHIRT', GREY), 'LEATHER_JACKET')
O('ROCKER', 'Rocker', 'MW', 'BOOTS', 'LEATHER_TROUSERS', ('TANK', BLACK), 'DENIM_VEST')
O('ALL_WHITE', 'All White', 'MW', 'SHOES', ('JOGGERS', WHITE), ('SWEATSHIRT', WHITE), ('CAP', WHITE))
O('MONO_GREEN', 'Green on Green', 'MW', ('RUNNERS', WHITE), ('JOGGERS', _sage), ('ZIP_HOODIE', _sage), ('TSHIRT', WHITE))
O('RAGLAN_DAY', 'Baseball Tee', 'MW', 'SHOES', 'JEANS', 'RAGLAN', 'CAP')
O('CROPPED', 'Cropped Bomber', 'W', 'HIGH_TOPS', 'CARGO_JOGGERS', ('FITTED_CROP', BLACK), 'CROP_BOMBER')
O('Y2K', 'Baggy and Tube', 'W', 'SHOES', 'BAGGY_JEANS', ('TUBE_TOP', PINK), 'ZIP_HOODIE')
O('BIKE_SHORTS', 'Bike Shorts', 'W', 'SHOES', 'BIKER_SHORTS', 'BIG_TEE', 'BUCKET_HAT')
O('LEOPARD', 'Leopard Leather', 'W', 'KNEE_BOOTS', 'ANIMAL_BLOUSE', 'LEATHER_SKIRT')
_group = 'OFFICE'
O('SUIT', 'Suit and Tie', 'M', 'LOAFERS', 'DRESS_SHIRT', 'SUIT_TROUSERS', 'TIE', 'BLAZER')
O('GREY_SUIT', 'Grey Suit', 'M', ('LOAFERS', BLACK), 'STRIPE_SHIRT', ('SUIT_TROUSERS', GREY), 'TIE', ('BLAZER', GREY))
O('THREE_PIECE', 'Three Piece', 'M', 'LOAFERS', 'DRESS_SHIRT', ('SUIT_TROUSERS', CHARCOAL), 'TIE', ('WAISTCOAT', CHARCOAL))
O('BROWN_SUIT', 'Double-Breasted', 'M', 'LOAFERS', ('DRESS_SHIRT', _cream), ('SUIT_TROUSERS', (.16, .10, .06)), ('TIE', _rust), 'DOUBLE_BLAZER')
O('PROFESSOR', 'Professor', 'M', 'LOAFERS', ('DRESS_SHIRT', _ice), 'TROUSERS', ('TIE', GREEN), 'CHECK_BLAZER')
O('SMART', 'Smart Casual', 'M', 'LOAFERS', 'JEANS', 'DRESS_SHIRT', 'BLAZER')
O('ROLLNECK', 'Roll Neck Blazer', 'M', ('LOAFERS', BLACK), 'CHECK_TROUSERS', ('TURTLENECK', BLACK), ('BLAZER', (.22, .12, .06)))
O('SHIRT_TIE', 'Shirt and Tie', 'M', 'LOAFERS', ('DRESS_SHIRT', _ice), ('SUIT_TROUSERS', NAVY), 'TIE')
O('OFFICE', 'Office', 'W', ('LOAFERS', BLACK), ('CAMISOLE', _cream), 'PENCIL', 'BLAZER')
O('OFFICE_BLUE', 'Pencil Skirt Set', 'W', 'BALLET', 'OFFICE_SHIRT', 'PENCIL')
O('TROUSER_SUIT', 'Trouser Suit', 'W', ('LOAFERS', BLACK), ('OFFICE_SHIRT', WHITE), 'CIGARETTE', ('BLAZER', CHARCOAL))
O('RED_BLAZER', 'Red Blazer', 'W', ('BALLET', BLACK), ('CAMISOLE', WHITE), 'CIGARETTE', ('DOUBLE_BLAZER', (.48, .015, .03)))
O('CREAM_SUIT', 'Cream Suit', 'W', 'LOAFERS', ('CAMISOLE', WINE), ('PALAZZO', _cream), ('BLAZER', _cream))
O('SHIRT_DRESS', 'Shirt Dress', 'W', 'BALLET', 'SHIRT_DRESS')
O('CULOTTE', 'Culottes', 'W', 'LOAFERS', ('BLOUSE', _cream), 'CULOTTES')
O('ROLLNECK_W', 'Roll Neck Checks', 'W', ('LOAFERS', BLACK), 'CHECK_TROUSERS', ('TURTLENECK', _cream))
_group = 'PARTY'
O('TUXEDO', 'Tuxedo', 'M', ('LOAFERS', BLACK), 'BOW_TIE', 'TUX_TROUSERS', 'TUXEDO')
O('WHITE_TUX', 'White Tuxedo', 'M', ('LOAFERS', BLACK), 'BOW_TIE', 'TUX_TROUSERS', ('TUXEDO', (.78, .76, .70)))
O('GROOM', 'Groom', 'M', 'LOAFERS', 'DRESS_SHIRT', ('SUIT_TROUSERS', _blue), ('TIE', _g[:3]), ('BLAZER', _blue))
O('GENTLEMAN', 'Top Hat', 'M', ('LOAFERS', BLACK), 'BOW_TIE', 'TUX_TROUSERS', ('WAISTCOAT', WINE), 'TOP_HAT')
O('CLUB', 'Club Night', 'M', 'BOOTS', 'LEATHER_TROUSERS', ('CASUAL_SHIRT', WINE))
O('HAWAII', 'Hawaii Party', 'M', 'SANDALS', ('SHORTS', _cream), 'HAWAIIAN', 'STRAW_HAT')
O('PARTY', 'Party', 'W', 'KNEE_BOOTS', 'CROP_TOP', 'SKIRT')
O('GALA', 'Evening Gown', 'W', 'BALLET', 'GOWN')
O('WEDDING', 'Wedding Gown', 'W', ('BALLET', WHITE), 'WEDDING_GOWN')
O('LACE', 'Lace Wedding', 'W', ('BALLET', WHITE), 'LACE_GOWN')
O('PRINCESS', 'Ball Gown', 'W', ('BALLET', SKY), 'BALL_GOWN')
O('SPARKLE', 'Sequins', 'W', ('BALLET', GOLD), 'SEQUIN')
O('COCKTAIL', 'Cocktail', 'W', ('BALLET', BLACK), 'COCKTAIL')
O('LITTLE_BLACK', 'Little Black Dress', 'W', ('BALLET', BLACK), 'BODYCON')
O('MERMAID', 'Mermaid Gown', 'W', ('BALLET', WINE), 'MERMAID_GOWN')
O('CORSET', 'Corset and Leather', 'W', 'KNEE_BOOTS', 'LEATHER_TROUSERS', 'CORSET')
O('SATIN', 'Satin Slip', 'W', 'SANDALS', 'SLIP_DRESS')
O('SUNSET', 'Sunset', 'W', 'SANDALS', 'OMBRE_DRESS')
O('GRADUATE', 'Graduate', 'MW', ('LOAFERS', BLACK), 'STRIPE_SHIRT', ('TROUSERS', CHARCOAL), 'GRADUATION')
_group = 'AFRICAN'
O('SWAHILI', 'Kanzu and Kufi', 'M', 'SANDALS', 'KANZU', 'KUFI')
O('SWAHILI_GROOM', 'Kanzu and Blazer', 'M', 'LOAFERS', 'KANZU', ('BLAZER', CHARCOAL), 'KUFI')
O('AFRICAN', 'Dashiki', 'MW', 'LOAFERS', 'TROUSERS', 'DASHIKI', 'KUFI')
O('KITENGE', 'Kitenge Shirt', 'M', 'LOAFERS', ('TROUSERS', _cream), 'KITENGE_SHIRT')
O('SENATOR', 'Senator', 'M', 'LOAFERS', ('SUIT_TROUSERS', (.05, .10, .20)), 'SENATOR')
O('SENATOR_WHITE', 'White Senator', 'M', 'LOAFERS', ('SUIT_TROUSERS', WHITE), ('SENATOR', WHITE), ('FILA', WINE))
O('AGBADA', 'Agbada', 'M', 'LOAFERS', ('SUIT_TROUSERS', (.10, .20, .42)), 'AGBADA', 'FILA')
O('AGBADA_WHITE', 'White Agbada', 'M', 'LOAFERS', ('SUIT_TROUSERS', WHITE), ('AGBADA', (.78, .76, .70)), ('FILA', GOLD))
O('MAASAI', 'Maasai Shuka', 'MW', 'SANDALS', 'SHUKA')
O('MAASAI_BLUE', 'Blue Shuka', 'MW', 'SANDALS', ('SHUKA', (.03, .05, .38)))
O('KIKOI', 'Kikoi on the Beach', 'M', 'SANDALS', ('TANK', WHITE), 'KIKOI', 'KUFI')
O('KENTE', 'Kente Top', 'MW', 'LOAFERS', ('TROUSERS', BLACK), 'KENTE_TOP')
O('PRINT', 'African Print Dress', 'W', 'BALLET', 'PRINT_DRESS')
O('PRINT_GELE', 'Print and Gele', 'W', 'BALLET', ('PRINT_DRESS', (.35, .03, .12)), 'GELE')
O('PEPLUM', 'Kitenge Peplum', 'W', 'BALLET', ('CIGARETTE', BLACK), 'KITENGE_BLOUSE')
O('KITENGE_SKIRT', 'Kitenge Skirt', 'W', 'SANDALS', ('CAMISOLE', WHITE), 'PRINT_SKIRT')
O('KITENGE_GOWN', 'Kitenge Mermaid', 'W', 'BALLET', 'KITENGE_MERMAID')
O('KENTE_GOWN', 'Kente Dress', 'W', 'BALLET', 'KENTE_DRESS')
O('KHANGA', 'Khanga', 'W', 'SANDALS', 'KHANGA')
O('KHANGA_SET', 'Khanga and Tee', 'W', 'SANDALS', ('TSHIRT', WHITE), 'KHANGA_SKIRT')
O('BOUBOU', 'Boubou', 'W', 'SANDALS', 'BOUBOU', ('GELE', (.30, .05, .38)))
O('ABAYA', 'Abaya', 'W', ('BALLET', BLACK), 'ABAYA')
O('KAFTAN', 'Kaftan', 'MW', 'SANDALS', 'KAFTAN')
_group = 'WORK'
O('CHEF', 'Chef', 'MW', ('CLOGS', BLACK), 'CHECK_TROUSERS', 'CHEF_COAT', 'CHEF_HAT')
O('DOCTOR', 'Doctor', 'MW', 'LOAFERS', 'STRIPE_SHIRT', ('TROUSERS', CHARCOAL), 'LAB_COAT')
O('SURGEON', 'Scrubs', 'MW', 'CLOGS', 'SCRUB_TROUSERS', 'SCRUBS')
O('NURSE', 'Nurse', 'W', 'CLOGS', 'NURSE_DRESS')
O('BUILDER', 'Builder', 'MW', 'SAFETY_BOOTS', 'WORK_TROUSERS', ('TSHIRT', GREY), 'HIVIS_VEST', 'HARD_HAT')
O('ROAD_CREW', 'Road Crew', 'MW', 'SAFETY_BOOTS', ('WORK_TROUSERS', (.85, .24, .01)), ('TSHIRT', NAVY), 'HIVIS_JACKET', ('HARD_HAT', WHITE))
O('MECHANIC', 'Mechanic', 'MW', 'SAFETY_BOOTS', 'MECHANIC', ('CAP', NAVY))
O('ELECTRICIAN', 'Technician', 'MW', 'SAFETY_BOOTS', 'WORK_SHIRT', 'WORK_TROUSERS', 'HARD_HAT')
O('GUARD', 'Security Guard', 'MW', ('BOOTS', BLACK), 'GUARD_SHIRT', ('TROUSERS', NAVY), 'PEAKED_CAP')
O('PILOT', 'Pilot', 'MW', ('LOAFERS', BLACK), 'PILOT_SHIRT', ('TROUSERS', NAVY), 'PEAKED_CAP')
O('WAITER', 'Waiter', 'MW', ('LOAFERS', BLACK), ('TROUSERS', BLACK), ('APRON_DRESS', WHITE))
O('BARISTA', 'Barista', 'MW', 'SHOES', 'BLACK_JEANS', 'APRON_DRESS', ('CAP', BROWN))
O('FARMER', 'Farmer', 'MW', ('RAIN_BOOTS', (.03, .10, .04)), 'CHECK_SHIRT', 'DUNGAREES', 'STRAW_HAT')
O('RANGER', 'Safari Guide', 'MW', 'HIKING_BOOTS', ('CARGO_SHORTS', (.33, .25, .14)), 'SAFARI_SHIRT', ('BUCKET_HAT', (.33, .25, .14)))
O('TEACHER', 'Teacher', 'W', 'BALLET', ('BLOUSE', _ice), ('CIRCLE', NAVY))
O('ARTIST', 'Artist', 'MW', 'SHOES', 'JEANS', 'PAINT_SHIRT')
_group = 'SPORT'
O('BASKETBALL', 'Basketball', 'MW', 'HIGH_TOPS', ('BASKETBALL', (.70, .30, .01)), 'BASKET_JERSEY', 'HEADBAND')
O('FOOTBALL', 'Footballer', 'MW', 'RUNNERS', 'FOOTBALL_SHORTS', 'JERSEY')
O('FOOTBALL_BLUE', 'Blue Team', 'MW', ('RUNNERS', RED), ('FOOTBALL_SHORTS', _royal), ('JERSEY', (.75, .78, .85)))
O('KEEPER', 'Goalkeeper', 'MW', ('RUNNERS', BLACK), ('FOOTBALL_SHORTS', BLACK), 'KEEPER')
O('TRACKSUIT', 'Tracksuit', 'MW', 'RUNNERS', 'TRACK_PANTS', ('TSHIRT', WHITE), 'TRACK_TOP')
O('TRACKSUIT_RED', 'Red Tracksuit', 'MW', 'SHOES', ('TRACK_PANTS', RED), ('TSHIRT', WHITE), ('TRACK_TOP', RED))
O('RUNNER', 'Runner', 'MW', 'RUNNERS', ('FOOTBALL_SHORTS', NAVY), 'RUN_VEST')
O('GYM_MAN', 'Gym', 'M', 'RUNNERS', ('SHORTS', BLACK), 'MUSCLE_TEE')
O('GYM', 'Workout', 'W', 'RUNNERS', 'LEGGINGS', 'SPORTS_BRA')
O('YOGA', 'Yoga', 'W', 'SLIDES', ('LEGGINGS', LILAC), 'YOGA_TOP')
O('TENNIS', 'Tennis', 'W', 'SHOES', ('TANK', WHITE), 'TENNIS_SKIRT', 'HEADBAND')
O('KARATE', 'Karate', 'MW', 'SANDALS', 'GI_TROUSERS', 'GI')
O('RUGBY', 'Rugby', 'M', 'RUNNERS', 'FOOTBALL_SHORTS', 'RUGBY')
O('BEACH', 'Beach', 'M', 'SLIDES', 'BOARD_SHORTS', 'TANK')
O('BODYSUIT', 'Sport Bodysuit', 'MW', 'RUNNERS', 'CATSUIT')
_group = 'SEASON'
O('WINTER', 'Winter Puffer', 'MW', 'HIKING_BOOTS', 'BOOTCUT', 'HENLEY', 'PUFFER_JACKET')
O('KNITS', 'Cozy Knits', 'MW', 'BOOTS', 'JEANS', 'KNIT_SWEATER', ('BEANIE', (.30, .02, .04)))
O('PARKA', 'Parka', 'MW', 'HIKING_BOOTS', 'BLACK_JEANS', ('SWEATSHIRT', GREY), 'PARKA', 'BEANIE')
O('TRENCH', 'Trench Coat', 'MW', ('LOAFERS', BLACK), ('TROUSERS', CHARCOAL), ('TURTLENECK', BLACK), 'TRENCH')
O('LONG_COAT', 'Long Coat', 'MW', 'BOOTS', 'BLACK_JEANS', ('TURTLENECK', _cream), 'LONG_COAT')
O('RAINY', 'Rainy Day', 'MW', 'RAIN_BOOTS', 'JEANS', ('LONGSLEEVE', WHITE), 'RAINCOAT')
O('AUTUMN', 'Autumn Suede', 'MW', 'BOOTS', ('TROUSERS', OLIVE), 'KNIT_SWEATER', 'SUEDE_JACKET')
O('RANCH', 'Ranch', 'MW', 'COWBOY_BOOTS', 'JEANS', 'DENIM_SHIRT', 'COWBOY_HAT')
O('DETECTIVE', 'Detective', 'M', 'LOAFERS', 'DRESS_SHIRT', ('SUIT_TROUSERS', (.10, .07, .05)), 'TIE', 'TRENCH', 'FEDORA')
O('SWEATER_DRESS', 'Sweater Dress', 'W', 'KNEE_BOOTS', 'SWEATER_DRESS')
O('SPRING', 'Spring Wrap', 'W', 'BALLET', 'WRAP_DRESS')
O('HIGH_LOW', 'High-Low', 'W', 'SANDALS', 'HIGH_LOW')
O('KIMONO', 'Kimono', 'MW', 'SANDALS', 'KIMONO')
O('TURBAN', 'Turban and Tunic', 'M', 'SANDALS', ('SUIT_TROUSERS', WHITE), ('SENATOR', _cream), 'TURBAN')
WHO_ITEMS = [('W', 'Women', 'Styles for women'), ('M', 'Men', 'Styles for men')]


def listing(part, who):
    return [s for s in STYLES.values() if s.part == part and who in s.who]
