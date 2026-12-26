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


SHIRT_COLLAR = ((3, 24), (13, -5), (13, -22))
STAND = ((1, 13), (1, 13))
RIB = ((1, 10), (1, 9))
HOOD = 'HOOD'
LAPEL = ((4, 14), (15, -5), (17, -12), (14, -12))

# -- Upper body: shirts and tops ----------------------------------------------------------
add('TSHIRT', 'T-Shirt', 'TOP', 'MW', WHITE, ease=30, sleeve=.36, hem=-.04, collar=RIB)
add('BIG_TEE', 'Oversized Tee', 'TOP', 'MW', (.32, .30, .27), ease=70, sleeve=.50, hem=-.07, collar=RIB)
add('VNECK', 'V-Neck Tee', 'TOP', 'MW', GREY, ease=22, sleeve=.34, hem=-.04, vee=.24)
add('LONGSLEEVE', 'Long Sleeve', 'TOP', 'MW', NAVY, ease=22, sleeve=.95, hem=-.04, collar=RIB)
add('STRIPED', 'Striped Top', 'TOP', 'MW', WHITE, NAVY, 'STRIPES', ease=26, sleeve=.95, hem=-.04, neck=.34)
add('SWEATSHIRT', 'Sweatshirt', 'TOP', 'MW', GREY, fabric='WOOL', ease=45, thick=3.5, sleeve=.95,
    hem=-.05, neck=.42, collar=RIB, trim=True)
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
add('BASKETBALL', 'Basketball Shorts', 'BOTTOM', 'M', RED, WHITE, fabric='SILK', ease=62, leg=.52, waist=.34,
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
    ease=48, thick=3.5, sleeve=.95, hem=-.05, neck=.42, collar=RIB)
add('PAINT_SHIRT', 'Paint Splash Shirt', 'TOP', 'MW', WHITE, (.02, .25, .45), 'SPLASH', ease=40, sleeve=.44,
    hem=-.05, vee=.16, collar=SHIRT_COLLAR)
add('TIE_DYE', 'Tie-Dye Tee', 'TOP', 'MW', (.45, .05, .40), (.02, .35, .60), 'TIEDYE', ease=40, sleeve=.42,
    hem=-.05, collar=RIB)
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

OUTFITS = OrderedDict((
    ('SUIT', ('Suit and Tie', 'M', ('LOAFERS', 'DRESS_SHIRT', 'SUIT_TROUSERS', 'TIE', 'BLAZER'))),
    ('RAPPER', ('Rapper', 'M', ('HIGH_TOPS', 'BAGGY_JEANS', 'BIG_TEE', 'BOMBER', 'CAP'))),
    ('STREET', ('Street', 'MW', ('SHOES', 'JOGGERS', 'HOODIE', 'BEANIE'))),
    ('CASUAL', ('Casual', 'MW', ('SHOES', 'JEANS', 'TSHIRT'))),
    ('BIKER', ('Biker', 'MW', ('BOOTS', 'JEANS', 'TANK', 'LEATHER_JACKET'))),
    ('BASKETBALL', ('Basketball', 'M', ('HIGH_TOPS', 'BASKETBALL', 'MUSCLE_TEE'))),
    ('SWAHILI', ('Kanzu and Kufi', 'M', ('LOAFERS', 'KANZU', 'KUFI'))),
    ('AFRICAN', ('Dashiki Style', 'MW', ('LOAFERS', 'TROUSERS', 'DASHIKI', 'KUFI'))),
    ('WINTER', ('Winter', 'MW', ('HIKING_BOOTS', 'BOOTCUT', 'HENLEY', 'PUFFER_JACKET'))),
    ('URBAN', ('Urban Print', 'MW', ('PRINT_TOPS', 'PATCHWORK_JEANS', 'MARBLE_SWEAT'))),
    ('WEEKEND', ('Weekend', 'MW', ('SANDALS', 'CARGO_JOGGERS', 'VNECK', 'KNIT_CARDIGAN'))),
    ('CHEF', ('Chef', 'MW', ('LOAFERS', 'TROUSERS', 'CHEF_COAT', 'CHEF_HAT'))),
    ('OFFICE', ('Office', 'W', ('LOAFERS', 'BLOUSE', 'PENCIL', 'BLAZER'))),
    ('PARTY', ('Party', 'W', ('KNEE_BOOTS', 'CROP_TOP', 'SKIRT'))),
    ('GALA', ('Evening', 'W', ('LOAFERS', 'GOWN'))),
    ('SUMMER', ('Summer', 'W', ('SHOES', 'DRESS', 'SUN_HAT'))),
    ('GYM', ('Gym', 'W', ('SHOES', 'LEGGINGS', 'SPORTS_BRA'))),
    ('PRINT', ('African Print', 'W', ('LOAFERS', 'PRINT_DRESS'))),
))
WHO_ITEMS = [('W', 'Women', 'Styles for women'), ('M', 'Men', 'Styles for men')]


def listing(part, who):
    return [s for s in STYLES.values() if s.part == part and who in s.who]
