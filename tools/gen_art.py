#!/usr/bin/env python3
"""Generates every graphic asset of BULWARK from code.

Run from anywhere:  python3 tools/gen_art.py [--no-preview]

Writes (DESIGN.md is the contract):
  assets/palettes/*.palette.json                 16 palette banks
  assets/palette-configs/main.palette-config.json
  assets/tilesets/sprites|ui|terrain1..5.tileset.json   (3bpp)
  assets/backgrounds/title|panel.background.json
  src/gen/art.inc                                constants and tables for the engine
and, unless --no-preview, PNG previews in tools/previews/ rendered back from
the encoded CHR bytes (so the previews also check the bit-plane encoding).

Every graphic is original. Python 3, standard library only, deterministic.
"""
import json
import math
import os
import random
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDK = os.environ.get("CLEMENTINA_SDK") or os.path.join(os.path.dirname(os.path.dirname(ROOT)), "clementina-sdk")
TAU = 2 * math.pi


def write_json(path, obj):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        json.dump(obj, f, separators=(",", ":"))
        f.write("\n")


def rgb(hexstr):
    v = int(hexstr.lstrip("#"), 16)
    r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def rgb888(c565):
    r, g, b = (c565 >> 11) & 31, (c565 >> 5) & 63, c565 & 31
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


# ===========================================================================
# Palettes
# ===========================================================================
PAL_UI, PAL_HI, PAL_HUD, PAL_LOGO = 0, 1, 2, 3
PAL_BRICK, PAL_STEEL, PAL_WATER, PAL_TREES, PAL_ICE, PAL_BASE = 4, 5, 6, 7, 8, 9
PAL_PLAYER, PAL_ENEMY, PAL_BONUS, PAL_ARMOR, PAL_FX, PAL_ITEM = 10, 11, 12, 13, 14, 15

UI_DARK = "#0a0e18"
UI_FRAME = [UI_DARK, "#020408", "#26324a", "#52688c", "#a2b6d6"]
TREAD = ["#1e2024", "#6e7078"]          # sprite colours 6, 7 (tread dark, tread light)

FIXED = {
    # 0 backdrop, 1-4 frame shades, 5-7 font light -> dark
    PAL_UI: UI_FRAME + ["#ffffff", "#d6deec", "#94a6c2"],
    PAL_HI: UI_FRAME + ["#fff6c8", "#ffcc40", "#f2861c"],
    # 0 panel grey, 1 black, 2 dark grey, 3 gold, 4 white, 5-7 dark font
    PAL_HUD: ["#6e7682", "#0c0e14", "#383e48", "#eaa824", "#f4f6fa", "#22262e", "#181b22", "#0e1016"],
    # logo: 0 backdrop, 1 outline, 2 extrusion, 3 steel dark, 4 steel mid, 5 steel light, 6 white, 7 amber
    PAL_LOGO: [UI_DARK, "#010204", "#1c2640", "#4a5c7e", "#8698ba", "#c6d4ea", "#ffffff", "#ffb02a"],
    # sprites: 1 outline, 2 dark, 3 mid, 4 light, 5 highlight, 6 tread dark, 7 tread light
    PAL_PLAYER: ["#000000", "#140c04", "#8c5410", "#dc9a1c", "#ffd250", "#fff6cc"] + TREAD,
    PAL_ENEMY: ["#000000", "#06080c", "#424c64", "#808ea8", "#c0cadc", "#ffffff"] + TREAD,
    PAL_BONUS: ["#000000", "#140404", "#7c0e0e", "#d42a1c", "#ff7a4a", "#ffe2cc"] + TREAD,
    PAL_ARMOR: ["#000000", "#040c04", "#1e4c1a", "#3e8e30", "#8cd45a", "#eeffc8"] + TREAD,
    # fx: 1 outline, 2 dark red, 3 orange, 4 yellow, 5 white, 6 smoke, 7 cyan
    PAL_FX: ["#000000", "#1a0806", "#a01e0c", "#f06a16", "#ffc83a", "#ffffff", "#74767e", "#5cd6ff"],
    # items: 1 outline, 2 plate dark, 3 plate light, 4 gold, 5 white, 6 red, 7 cyan
    PAL_ITEM: ["#000000", "#06081a", "#1c3484", "#3c6ede", "#ffc828", "#ffffff", "#e8321e", "#9ee8ff"],
}

BEACON = ["#08080c", "#3a3644", "#6c6878", "#aaa6b6", "#fffbe6", "#ffc84a", "#ea641c"]

REGIONS = [
    dict(name="MEADOW",
         ground=["#1b3317", "#28481f", "#12250e"],
         brick=["#3a2a20", "#6c2210", "#a83e1c", "#d46a32", "#f4ac78"],
         steel=["#0c0f14", "#465060", "#7a8596", "#b2bccb", "#eef2f8", "#2a313c", "#d2d8e2"],
         deep="#0a2246", wband=["#123a7c", "#1b54a4", "#2c74ca", "#1e4890"], wfx=["#7ab8f0", "#e2f4ff"],
         trees=["#061108", "#113a16", "#1f6224", "#3a9036", "#86c85a", "#4a3016", "#f4de5a"],
         ice=["#3a5876", "#6c92b6", "#a4c6e2", "#d6ecfa", "#ffffff", "#527494", "#8aaece"]),
    dict(name="DESERT",
         ground=["#55402a", "#654d33", "#45331f"],
         brick=["#3a2818", "#8a5a2c", "#bc8848", "#e0b472", "#fae2b4"],
         steel=["#120e0a", "#5c5046", "#8e8270", "#c2b6a0", "#f6eedc", "#3a3028", "#e0d4bc"],
         deep="#0a3440", wband=["#106a7a", "#188a96", "#28a8b0", "#147c8a"], wfx=["#7cdad0", "#e4fff8"],
         trees=["#120e04", "#33501a", "#577a24", "#89a83a", "#c8da70", "#7a5428", "#d0561c"],
         ice=["#8a7a64", "#b4a48a", "#d4c8b0", "#ece4d2", "#ffffff", "#9e8e76", "#c4b8a0"]),
    dict(name="TUNDRA",
         ground=["#283a52", "#384c68", "#1e2d40"],
         brick=["#162640", "#2a588c", "#4a88c2", "#84c0ea", "#e2f6ff"],
         steel=["#080c14", "#3c4c64", "#6a7e9a", "#a6b8d0", "#f0f8ff", "#22304a", "#ffffff"],
         deep="#0a1a3a", wband=["#143c6c", "#1e5890", "#3a7cb4", "#18487c"], wfx=["#9ad4f4", "#ffffff"],
         trees=["#030c12", "#0f3424", "#1c5838", "#9ab4d4", "#f4f8ff", "#4a3420", "#3e7a5a"],
         ice=["#3e78a4", "#78b4dc", "#aad8f4", "#d8f2ff", "#ffffff", "#5a98c4", "#c2e8fc"]),
    dict(name="RUINS",
         ground=["#29292d", "#37373c", "#1d1d21"],
         brick=["#18181c", "#4c443e", "#786c60", "#a29482", "#d2c6b2"],
         steel=["#0e0a08", "#4c3a2e", "#7c5c42", "#aa865c", "#dcbc8c", "#5a2e1a", "#c8642c"],
         deep="#0c2018", wband=["#1a3c2c", "#24543c", "#346e4c", "#1e4632"], wfx=["#78a87a", "#d0e8c4"],
         trees=["#050a06", "#16341a", "#285a26", "#46863a", "#8cc060", "#7a7468", "#c486e0"],
         ice=["#4a5a66", "#7a8c98", "#a8b8c2", "#d2dee4", "#f8fcff", "#62727e", "#90a2ae"]),
    dict(name="VOLCANO",
         ground=["#1b1517", "#2a2125", "#110d0f"],
         brick=["#140a08", "#5c160c", "#922a14", "#cc4e1e", "#ffae40"],
         steel=["#060508", "#2e2c32", "#4e4a52", "#7a747e", "#b0a8b4", "#1a1418", "#ff6a1e"],
         deep="#2c0604", wband=["#6c1606", "#a42a0a", "#e0520e", "#882008"], wfx=["#ffa22e", "#fff0a0"],
         trees=["#070506", "#2c2829", "#4c4646", "#767070", "#aaa2a0", "#e04c1c", "#ffa63c"],
         ice=["#1a1520", "#2e2638", "#4a3e5c", "#7a6a94", "#c4b4e6", "#3a3048", "#a08cc8"]),
]
REGION_NAMES = [r["name"] for r in REGIONS]


def water_bank(r, phase):
    R = REGIONS[r]
    B = R["wband"]
    fx = R["wfx"] if phase % 2 == 0 else [R["wfx"][1], R["wfx"][0]]
    return [R["ground"][0], R["deep"]] + [B[(k + phase) % 4] for k in range(4)] + fx


def region_banks(r):
    R = REGIONS[r]
    g = R["ground"]
    return {
        PAL_BRICK: g + R["brick"],
        PAL_STEEL: [g[0]] + R["steel"],
        PAL_WATER: water_bank(r, 0),
        PAL_TREES: [g[0]] + R["trees"],
        PAL_ICE: [g[0]] + R["ice"],
        PAL_BASE: [g[0]] + BEACON,
    }


def bank_colors(bank, region=0):
    if bank in FIXED:
        return FIXED[bank]
    return region_banks(region)[bank]


PALETTE_NAMES = {0: "ui", 1: "ui-hi", 2: "hud", 3: "logo", 4: "brick", 5: "steel", 6: "water", 7: "trees",
                 8: "ice", 9: "beacon", 10: "player", 11: "enemy", 12: "bonus", 13: "armor", 14: "fx", 15: "item"}


# ===========================================================================
# Image helpers (images are lists of rows of colour indexes)
# ===========================================================================
def new(w=16, h=16, v=0):
    return [[v] * w for _ in range(h)]


def copy(img):
    return [row[:] for row in img]


def mirror(img):
    return [row[::-1] for row in img]


def flipv(img):
    return [row[:] for row in img[::-1]]


def rotate_cw(img):
    return [list(r) for r in zip(*img[::-1])]


def outline(img, col, diag=False, wrap=False):
    h, w = len(img), len(img[0])
    out = copy(img)
    nb = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diag:
        nb += [(1, 1), (-1, -1), (1, -1), (-1, 1)]
    for y in range(h):
        for x in range(w):
            if img[y][x]:
                continue
            for dx, dy in nb:
                xx, yy = x + dx, y + dy
                if wrap:
                    xx, yy = xx % w, yy % h
                if 0 <= xx < w and 0 <= yy < h and img[yy][xx] and img[yy][xx] != col:
                    out[y][x] = col
                    break
    return out


def from_ascii(rows, cmap):
    return [[cmap[ch] for ch in r] for r in rows]


def line(img, x0, y0, x1, y1, c, wrap=False):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(n + 1):
        x = int(round(x0 + (x1 - x0) * i / n))
        y = int(round(y0 + (y1 - y0) * i / n))
        put(img, x, y, c, wrap)


def put(img, x, y, c, wrap=False):
    h, w = len(img), len(img[0])
    if wrap:
        img[y % h][x % w] = c
    elif 0 <= x < w and 0 <= y < h:
        img[y][x] = c


def quads(img16):
    return [[row[ox:ox + 8] for row in img16[oy:oy + 8]] for (ox, oy) in ((0, 0), (8, 0), (0, 8), (8, 8))]


# ===========================================================================
# Tilesets
# ===========================================================================
class Tileset:
    def __init__(self, ident, name):
        self.ident, self.name = ident, name
        self.tiles = [new(8, 8) for _ in range(256)]
        self.banks = [0] * 256
        self.used = [False] * 256

    def put(self, t, img8, bank):
        assert not self.used[t], (self.ident, t)
        assert len(img8) == 8 and all(len(r) == 8 for r in img8)
        assert all(0 <= v < 8 for r in img8 for v in r)
        self.tiles[t] = copy(img8)
        self.banks[t] = bank
        self.used[t] = True

    def put_meta(self, base, img16, bank):
        for i, q in enumerate(quads(img16)):
            self.put(base + i, q, bank)

    def put_big(self, base, img, bank):
        """Any w x h image (multiples of 8) as row-major tiles."""
        tw, th = len(img[0]) // 8, len(img) // 8
        for ty in range(th):
            for tx in range(tw):
                self.put(base + ty * tw + tx, [row[tx * 8:tx * 8 + 8] for row in img[ty * 8:ty * 8 + 8]], bank)

    def chr(self):
        out = [0] * 6144
        for t in range(256):
            for y in range(8):
                for p in range(3):
                    v = 0
                    for x in range(8):
                        if (self.tiles[t][y][x] >> p) & 1:
                            v |= 1 << x
                    out[p * 2048 + t * 8 + y] = v
        return out

    def asset(self):
        return {"format": "clementina-tileset", "version": 1, "id": self.ident, "name": self.name,
                "bpp": 3, "chr": self.chr(),
                "authoring": {"tilePaletteBanks": self.banks, "compositions": []}}


def decode_chr(chr_bytes):
    tiles = []
    for t in range(256):
        tile = []
        for y in range(8):
            row = []
            for x in range(8):
                v = 0
                for p in range(3):
                    if (chr_bytes[p * 2048 + t * 8 + y] >> x) & 1:
                        v |= 1 << p
                row.append(v)
            tile.append(row)
        tiles.append(tile)
    return tiles


# ===========================================================================
# Terrain (bank 4)
# ===========================================================================
T_FLOOR, T_BRICK, T_STEEL, T_WATER, T_TREES, T_ICE, T_BASE, T_BASE_DEAD = 0, 16, 32, 36, 40, 44, 48, 52


def hash01(*a):
    h = 2166136261
    for v in a:
        h = ((h ^ (v & 0xffffffff)) * 16777619) & 0xffffffff
    h ^= h >> 13
    h = (h * 1274126177) & 0xffffffff
    return (h & 0xffff) / 65536.0


# ---- floors (colours 0-2 only, sparse) -------------------------------------
def floor_meadow():
    img = new()
    for tx, ty in ((2, 3), (10, 1), (13, 8), (5, 10), (9, 13), (0, 7), (7, 6)):
        # a little grass tuft: two blades and a shadow
        put(img, tx, ty, 1, True)
        put(img, tx + 2, ty, 1, True)
        put(img, tx + 1, ty + 1, 1, True)
        put(img, tx + 1, ty + 2, 2, True)
    for (x, y) in ((14, 3), (3, 14), (11, 10), (6, 1), (1, 11)):
        img[y][x] = 2
    return img


def floor_desert():
    img = new()
    for k, (y0, x0, n) in enumerate(((2, 1, 6), (6, 9, 6), (11, 3, 7), (14, 11, 5))):
        for i in range(n):
            x = (x0 + i) % 16
            y = y0 + (1 if 1 <= i < n - 1 else 0) - (1 if i == n // 2 else 0)
            put(img, x, y, 1, True)
            put(img, x, y + 1, 2, True)
    for (x, y) in ((12, 2), (6, 8), (1, 6), (14, 9)):
        img[y][x] = 2
    return img


def floor_tundra():
    img = new()
    # soft snow drifts (colour 1) and frost specks
    for (y0, x0, n) in ((3, 2, 5), (9, 8, 6), (13, 0, 4)):
        for i in range(n):
            put(img, x0 + i, y0 - (1 if 0 < i < n - 1 else 0), 1, True)
            if 0 < i < n - 1:
                put(img, x0 + i, y0 + 0, 1, True)
            put(img, x0 + i, y0 + 1, 2, True)
    for (x, y) in ((12, 2), (6, 7), (1, 9), (14, 14), (9, 4)):
        img[y][x] = 1
    return img


def floor_ruins():
    img = new()
    # paving slabs: joints along x=0 (rows 0-7), x=8 (rows 8-15), y=0, y=8, plus a crack
    for i in range(16):
        img[0][i] = 2 if i % 4 else 0
        img[8][i] = 2 if (i + 2) % 4 else 0
    for i in range(1, 8):
        img[i][0] = 2 if i % 3 else 0
        img[8 + i][8] = 2 if i % 3 else 0
    for (x, y) in ((4, 3), (5, 4), (5, 5), (6, 6), (12, 11), (13, 12), (13, 13)):
        img[y][x] = 2
    for (x, y) in ((1, 1), (9, 9), (3, 12), (11, 5)):
        img[y][x] = 1
    return img


def floor_volcano():
    img = new()
    rnd = random.Random(29)
    pts = [(rnd.uniform(0, 16), rnd.uniform(0, 16)) for _ in range(4)]
    for y in range(16):
        for x in range(16):
            ds = sorted(math.hypot(x + .5 - px - ox, y + .5 - py - oy)
                        for px, py in pts for ox in (-16, 0, 16) for oy in (-16, 0, 16))
            if ds[1] - ds[0] < 0.75 and hash01(x, y, 3) < 0.8:
                img[y][x] = 2
    for (x, y) in ((3, 4), (12, 3), (7, 11), (14, 13), (1, 9)):
        if img[y][x] == 0:
            img[y][x] = 1
    return img


FLOORS = [floor_meadow, floor_desert, floor_tundra, floor_ruins, floor_volcano]


# ---- bricks (colours 3-7; 0 where knocked out) -----------------------------
def brick_template(r):
    """8 x 8, seamless: two 4-px courses, joints offset by half a brick."""
    t = new(8, 8)
    for y in range(8):
        course, yy = y // 4, y % 4
        off = 0 if course == 0 else 4
        for x in range(8):
            xx = (x - off) % 8
            bid = course * 2 + (1 if (x - off) % 16 >= 8 else 0)
            if yy == 3 or xx == 7:
                c = 3
            else:
                c = 5
                if yy == 0:
                    c = 6
                if xx == 0 and yy < 2:
                    c = 6
                if yy == 2 and xx > 0:
                    c = 4
                if xx == 6 and yy > 0:
                    c = 4
                if xx == 1 and yy == 0:
                    c = 7
            t[y][x] = c
    if r == 1:      # sandstone: grain specks, softer highlight
        for (x, y) in ((3, 1), (5, 5), (1, 6), (6, 1)):
            if t[y][x] == 5:
                t[y][x] = 4
        t[0][1] = 6
        t[4][5] = 7
    elif r == 2:    # ice brick: glossy streaks
        for (x, y) in ((2, 1), (3, 0), (6, 5), (7, 4)):
            if t[y][x] in (5, 6):
                t[y][x] = 7
    elif r == 3:    # old brick: cracks and a chipped corner
        t[1][3] = 4
        t[2][4] = 3
        t[5][1] = 4
        t[0][5] = 5
        t[4][6] = 3
        t[5][6] = 5
    elif r == 4:    # ember brick: glowing seams
        t[1][4] = 7
        t[2][3] = 6
        t[5][1] = 7
        t[6][0] = 6
        t[4][5] = 5
    return t


def brick_tile(tpl, mask):
    t = copy(tpl)
    for q in range(4):
        if not (mask >> q) & 1:
            ox, oy = (q & 1) * 4, (q >> 1) * 4
            for y in range(oy, oy + 4):
                for x in range(ox, ox + 4):
                    t[y][x] = 0
    # broken edges along a knocked-out quadrant read darker
    out = copy(t)
    for y in range(8):
        for x in range(8):
            if t[y][x] in (4, 5, 6, 7):
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < 8 and 0 <= yy < 8 and t[yy][xx] == 0:
                        out[y][x] = 4 if (dx, dy) in ((1, 0), (0, 1)) or t[y][x] != 6 else 5
                        break
    return out


# ---- steel (bank 5): each 8 x 8 is a whole bevelled plate ------------------
def steel_block(r):
    img = new()
    for y in range(16):
        for x in range(16):
            xx, yy = x % 8, y % 8
            if xx == 7 or yy == 7:
                c = 1
            elif xx == 0 or yy == 0:
                c = 5 if (xx + yy) < 9 else 4
            elif xx == 6 or yy == 6:
                c = 2
            else:
                c = 3
                if 2 <= xx <= 4 and 2 <= yy <= 4:
                    c = 4
                if (xx, yy) == (2, 2):
                    c = 5
            img[y][x] = c
    # sheen across the whole block
    for i in range(16):
        x, y = i, 15 - i
        if img[y][x] == 3:
            img[y][x] = 4
    if r == 0:
        pass
    elif r == 1:   # sand grit
        for (x, y) in ((4, 13), (12, 5), (13, 12)):
            img[y][x] = 6
    elif r == 2:   # frost on the plates
        for (x, y) in ((1, 1), (2, 1), (1, 2), (9, 9), (10, 9), (9, 10), (3, 9), (11, 2)):
            img[y][x] = 7
    elif r == 3:   # rust patches
        for (x, y) in ((4, 3), (5, 4), (4, 5), (11, 12), (12, 11), (12, 12), (10, 4), (3, 11)):
            img[y][x] = 7 if (x + y) % 2 else 6
    elif r == 4:   # hot rivets
        for (x, y) in ((1, 1), (9, 1), (1, 9), (9, 9)):
            img[y][x] = 7
    return img


# ---- water (bank 6): colours 2-5 are the cycling bands ---------------------
def water_block(r):
    img = new()
    for y in range(16):
        for x in range(16):
            w = 1.3 * math.sin(TAU * x / 16) + 0.7 * math.sin(TAU * 2 * x / 16 + 1.3)
            k = int(math.floor(y + w + 0.5)) % 4
            img[y][x] = 2 + k
    crests = [(2, 2), (10, 5), (6, 10), (13, 13), (0, 14)] if r != 4 else [(3, 3), (11, 6), (6, 12), (14, 1)]
    for (x, y) in crests:
        img[y][x] = 7
        img[y][(x + 1) % 16] = 6
        img[y][(x - 1) % 16] = 6
        img[(y + 1) % 16][x] = 1
    return img


# ---- trees (bank 7): wrap-seamless canopy, colour 0 gaps -------------------
def blob_canopy(blobs, rough=0.0, seed=0, tex=None):
    """blobs: (cx, cy, r). Later blobs sit on top. Shaded with 2-5 from top-left."""
    img = new()
    for y in range(16):
        for x in range(16):
            for (cx, cy, r) in blobs:
                best = None
                for ox in (-16, 0, 16):
                    for oy in (-16, 0, 16):
                        dx, dy = x + .5 - cx - ox, y + .5 - cy - oy
                        d = math.hypot(dx, dy)
                        if best is None or d < best[0]:
                            best = (d, dx, dy)
                d, dx, dy = best
                ang = math.atan2(dy, dx)
                rr = r * (1 + rough * math.sin(5 * ang + cx + seed) + rough * 0.6 * math.sin(3 * ang + cy))
                if d < rr:
                    lit = -(dx + dy) / (rr * 1.414)
                    if d > rr - 1.0 and lit < 0.2:
                        c = 2
                    elif lit > 0.25:
                        c = 4
                    else:
                        c = 3
                    if math.hypot(dx + rr * 0.38, dy + rr * 0.38) < rr * 0.22:
                        c = 5
                    img[y][x] = c
    if tex:
        tex(img)
    return outline(img, 1, wrap=True)


def trees_meadow():
    blobs = [(4, 13, 4.2), (13, 12, 4.4), (12, 4, 4.6), (3, 4, 5.0), (8, 9, 4.0)]

    def tex(img):
        for y in range(16):
            for x in range(16):
                v = img[y][x]
                if v == 3 and (x * 3 + y * 5) % 7 == 0:
                    img[y][x] = 4
                elif v == 4 and (x * 5 + y * 3) % 9 == 0:
                    img[y][x] = 3
        for (x, y) in ((2, 2), (13, 3), (7, 8), (4, 12)):
            if img[y][x]:
                img[y][x] = 7
    return blob_canopy(blobs, 0.12, 1, tex)


def trees_desert():
    img = new()
    # scrub in the corners
    sc = blob_canopy([(0, 0, 4.4), (8, 8, 2.0)], 0.2, 4)
    for y in range(16):
        for x in range(16):
            if sc[y][x] and math.hypot(min(x, 16 - x), min(y, 16 - y)) < 5:
                img[y][x] = sc[y][x]
    # a palm crown: fronds radiate from the centre
    cx, cy = 7.5, 7.5
    for k in range(8):
        a = TAU * k / 8 + 0.35
        L = 7.6
        for s in range(0, 34):
            t = s / 34 * L
            bend = 0.9 * (t / L) ** 2
            px = cx + math.cos(a) * t + math.cos(a + 1.57) * bend
            py = cy + math.sin(a) * t + math.sin(a + 1.57) * bend + 0.6 * (t / L) ** 2
            wdt = 1.9 * math.sin(math.pi * min(1, t / L * 1.05 + 0.08))
            for q in range(-3, 4):
                ox, oy = px + math.cos(a + 1.57) * q * 0.5, py + math.sin(a + 1.57) * q * 0.5
                if abs(q * 0.5) <= wdt:
                    xi, yi = int(math.floor(ox)) % 16, int(math.floor(oy)) % 16
                    side = q * 0.5
                    c = 4 if abs(side) < 0.4 else (3 if side < 0 else 2)
                    img[yi][xi] = c
    for y in range(16):
        for x in range(16):
            d = math.hypot(x + .5 - 8, y + .5 - 8)
            if d < 1.8:
                img[y][x] = 6
    img[7][8] = 7
    img[8][7] = 7
    img[6][6] = 5
    return outline(img, 1, wrap=True)


def trees_tundra():
    img = new()
    for (cx, cy, R) in ((0, 0, 5.6), (8, 8, 7.2)):
        for y in range(16):
            for x in range(16):
                best = None
                for ox in (-16, 0, 16):
                    for oy in (-16, 0, 16):
                        dx, dy = x + .5 - cx - ox, y + .5 - cy - oy
                        d = math.hypot(dx, dy)
                        if best is None or d < best[0]:
                            best = (d, dx, dy)
                d, dx, dy = best
                a = math.atan2(dy, dx)
                rr = R * (0.74 + 0.26 * abs(math.cos(4 * a + 0.4)))
                if d >= rr:
                    continue
                f = d / rr
                lit = -(dx + dy) / max(d, 0.01) / 1.414
                if f > 0.8:
                    c = 5 if lit > 0.15 else 4 if lit > -0.35 else 2
                elif f > 0.52:
                    c = 4 if lit > 0.55 else 3
                elif f > 0.4:
                    c = 2
                else:
                    c = 5 if lit > 0.2 or f < 0.15 else 3
                img[y][x] = c
    return outline(img, 1, wrap=True)


def trees_ruins():
    img = new()
    # broken stone column stubs under the ivy
    for (cx, cy) in ((3.5, 11.5), (12.5, 3.5)):
        for y in range(16):
            for x in range(16):
                if math.hypot(x + .5 - cx, y + .5 - cy) < 2.6:
                    img[y][x] = 6
    iv = blob_canopy([(6, 4, 4.4), (11, 11, 4.8), (1, 7, 3.6), (8, 15, 3.4), (15, 7, 3.0), (5, 10, 2.6)],
                     0.25, 7)
    for y in range(16):
        for x in range(16):
            if iv[y][x] and iv[y][x] != 1:
                img[y][x] = iv[y][x]
            elif iv[y][x] == 1 and img[y][x] == 0:
                img[y][x] = 1
    # small heart leaves
    for (x, y) in ((4, 2), (9, 9), (12, 13), (2, 6), (7, 14), (14, 6)):
        if img[y][x] in (2, 3, 4):
            img[y][x] = 4
            put(img, x + 1, y, 4, True)
            put(img, x, y + 1, 3, True)
    for (x, y) in ((6, 3), (11, 12), (1, 8), (14, 9)):
        if img[y][x] in (2, 3, 4):
            img[y][x] = 7
    return outline(img, 1, wrap=True)


def trees_volcano():
    # ash-grey dead foliage with charred branches and embers
    img = blob_canopy([(4, 4, 4.8), (12, 5, 4.2), (5, 12, 4.4), (13, 13, 4.6), (8, 8, 3.4)], 0.14, 11)
    for (x0, y0, x1, y1) in ((8, 8, 3, 3), (8, 8, 13, 4), (8, 8, 5, 13), (8, 8, 13, 13)):
        line(img, x0, y0, x1, y1, 1, True)
    for (x, y) in ((3, 3), (13, 4), (5, 13), (13, 13)):
        for dx, dy in ((1, 0), (0, 1)):
            put(img, x + dx, y + dy, 1, True)
    for (x, y) in ((3, 3), (12, 13), (13, 4), (5, 11)):
        img[y][x] = 6
    for (x, y) in ((8, 8), (2, 12)):
        img[y][x] = 7
    return img


TREES = [trees_meadow, trees_desert, trees_tundra, trees_ruins, trees_volcano]


# ---- ice (bank 8) ----------------------------------------------------------
def ice_block(r):
    img = new(16, 16, 3)
    for y in range(16):
        for x in range(16):
            if (x + y) % 16 in (13, 14) or (x + y + 5) % 16 == 0:
                img[y][x] = 7
    # long glints
    for (x0, y0, n) in ((2, 6, 5), (9, 13, 4), (11, 4, 3)):
        for i in range(n):
            put(img, x0 + i, y0 - i, 5 if i < n - 1 else 4, True)
            put(img, x0 + i + 1, y0 - i, 4, True)
    # hairline cracks
    for (x0, y0, x1, y1) in ((0, 11, 4, 9), (4, 9, 6, 12), (6, 12, 9, 11), (13, 0, 12, 3), (12, 3, 15, 5)):
        line(img, x0, y0, x1, y1, 6, True)
    for (x, y) in ((5, 10), (12, 2)):
        img[y][x] = 1
    # frosted corners of the slab
    img[0][0] = img[15][15] = 2
    if r == 2:
        for (x, y) in ((7, 3), (3, 14), (14, 9)):
            img[y][x] = 5
    return img


# ---- the Beacon (bank 9) ---------------------------------------------------
def beacon(dead):
    img = new()
    for y in range(16):
        for x in range(16):
            dx, dy = x + .5 - 8, y + .5 - 8
            d = max(abs(dx), abs(dy), (abs(dx) + abs(dy)) * 0.74)   # octagon
            if d < 7.6:
                if d > 6.6:
                    c = 4 if dx + dy < -2 else (2 if dx + dy > 2 else 3)
                elif d > 5.6:
                    c = 3 if dx + dy < 0 else 2
                else:
                    c = 3
                    if (x + y) % 4 == 0 and d > 3.5:
                        c = 2
                img[y][x] = c
    # stone ring and lamp well
    for y in range(16):
        for x in range(16):
            dx, dy = x + .5 - 8, y + .5 - 8
            d = math.hypot(dx, dy)
            if 3.6 < d < 4.6:
                img[y][x] = 1
            elif d <= 3.6:
                img[y][x] = 2 if dead else 7
    # four lantern posts at the octagon's flats
    for (x, y) in ((7, 1), (8, 1), (7, 14), (8, 14), (1, 7), (1, 8), (14, 7), (14, 8)):
        img[y][x] = 2 if dead else 6
    if not dead:
        # the light: a four-pointed crystal flame
        for y in range(16):
            for x in range(16):
                dx, dy = abs(x + .5 - 8), abs(y + .5 - 8)
                if dx + dy * 0.55 < 2.4 or dy + dx * 0.55 < 2.4:
                    img[y][x] = 6
                if dx + dy < 1.6:
                    img[y][x] = 5
        img[6][7] = img[6][8] = 5
    else:
        rnd = random.Random(52)
        # cracks, broken chunks, a dying ember
        for (x0, y0, x1, y1) in ((8, 8, 2, 3), (8, 8, 14, 5), (8, 8, 5, 15), (8, 8, 13, 13)):
            line(img, x0, y0, x1, y1, 1)
        for (x, y) in ((0, 7), (1, 6), (2, 5), (14, 12), (13, 13), (12, 14), (6, 0), (5, 1)):
            img[y][x] = 0
        for (x, y) in ((7, 7), (8, 8), (9, 7), (6, 9)):
            img[y][x] = 1
        img[8][7] = 7
        img[7][9] = 6
        for _ in range(6):
            x, y = rnd.randrange(16), rnd.randrange(16)
            if img[y][x] == 0:
                img[y][x] = 2
    return outline(img, 1)


def build_terrain(r):
    ts = Tileset("tileset:terrain%d" % (r + 1), "Terrain%d" % (r + 1))
    ts.put_meta(T_FLOOR, FLOORS[r](), PAL_BRICK)
    tpl = brick_template(r)
    for m in range(16):
        ts.put(T_BRICK + m, brick_tile(tpl, m), PAL_BRICK)
    ts.put_meta(T_STEEL, steel_block(r), PAL_STEEL)
    ts.put_meta(T_WATER, water_block(r), PAL_WATER)
    ts.put_meta(T_TREES, TREES[r](), PAL_TREES)
    ts.put_meta(T_ICE, ice_block(r), PAL_ICE)
    ts.put_meta(T_BASE, beacon(False), PAL_BASE)
    ts.put_meta(T_BASE_DEAD, beacon(True), PAL_BASE)
    return ts


# ===========================================================================
# Sprites (bank 2)
# ===========================================================================
SP_TANK = 0
TANK_KINDS = ["TK_P0", "TK_P1", "TK_P2", "TK_P3", "TK_BASIC", "TK_FAST", "TK_POWER", "TK_ARMOR"]
SP_SHELL_UP, SP_SHELL_RIGHT = 128, 129
SP_BOOM_S, SP_BOOM_L, SP_SPAWN, SP_SHIELD, SP_ITEM, SP_POINTS = 132, 144, 176, 192, 200, 224
ITEMS = ["STAR", "BLAST", "SHIELD", "WALL", "FREEZE", "LIFE"]

# Tank designs, facing up. x ranges are mirrored about the centre (7.5).
#  tw/tx: tread width / left tread column; ty: tread rows
#  hull: (left col, top row, bottom row); turret: (kind, size, centre row)
#  barrels: [(left col, width)], by: muzzle row
TANKS = {
    "TK_P0": dict(tw=2, tx=2, ty=(3, 13), hull=(4, 4, 13), turret=("round", 3.0, 9.0),
                  barrels=[(7, 2)], by=2),
    "TK_P1": dict(tw=2, tx=2, ty=(3, 13), hull=(4, 4, 13), turret=("round", 3.5, 9.0),
                  barrels=[(7, 2)], by=1, lights=True, collar=True),
    "TK_P2": dict(tw=2, tx=2, ty=(2, 13), hull=(4, 3, 13), turret=("square", (3, 3), 9.0),
                  barrels=[(5, 2), (9, 2)], by=1, lights=True, grille=True),
    "TK_P3": dict(tw=3, tx=1, ty=(2, 14), hull=(4, 3, 14), turret=("square", (3.6, 3.6), 9.0),
                  barrels=[(5, 2), (9, 2)], by=0, lights=True, grille=True, fenders=True, studs=True),
    "TK_BASIC": dict(tw=2, tx=2, ty=(3, 13), hull=(4, 4, 13), turret=("square", (2.6, 2.6), 9.0),
                     barrels=[(7, 2)], by=2, grille=True),
    "TK_FAST": dict(tw=2, tx=3, ty=(3, 13), hull=(5, 3, 13), turret=("round", 2.1, 8.5),
                    barrels=[(7, 2)], by=3, chamfer=True, fins=True),
    "TK_POWER": dict(tw=2, tx=2, ty=(4, 14), hull=(4, 5, 14), turret=("round", 2.9, 10.5),
                     barrels=[(7, 2)], by=0, brake=True),
    "TK_ARMOR": dict(tw=3, tx=1, ty=(2, 14), hull=(4, 3, 14), turret=("square", (3.6, 3.4), 9.5),
                     barrels=[(7, 2)], by=1, collar=True, fenders=True, studs=True, grille=True),
}


def tank_up(spec, phase):
    S = spec
    img = new()
    tw, tx = S["tw"], S["tx"]
    ty0, ty1 = S["ty"]

    def sym(x, y, c):
        img[y][x] = c
        img[y][15 - x] = c

    # treads with cleats that crawl between frames A and B
    for y in range(ty0, ty1 + 1):
        cleat = (y + phase) % 2 == 0
        for i in range(tw):
            x = tx + i
            if y in (ty0, ty1):
                c = 6
            elif i == tw - 1 and tw >= 3:
                c = 6
            else:
                c = 7 if cleat else 6
            sym(x, y, c)
    sym(tx, ty0, 0)
    sym(tx, ty1, 0)
    hx0, hy0, hy1 = S["hull"]
    hx1 = 15 - hx0
    for y in range(hy0, hy1 + 1):
        for x in range(hx0, hx1 + 1):
            c = 3
            if y == hy0:
                c = 4
            elif y == hy1:
                c = 2
            elif x in (hx0, hx1):
                c = 2
            img[y][x] = c
    if S.get("chamfer"):
        sym(hx0, hy0, 0)
        sym(hx0 + 1, hy0, 1)
    if S.get("lights"):
        sym(hx0 + 1, hy0, 5)
    if S.get("grille"):
        for y in (hy1 - 2,):
            for x in range(hx0 + 2, hx1 - 1):
                img[y][x] = 2 if x % 2 else 1
    if S.get("fenders"):
        for y in (ty0, ty0 + 1, ty1 - 1, ty1):
            for i in range(tw):
                sym(tx + i, y, 3 if y in (ty0, ty1 - 1) else 2)
        sym(tx, ty0, 0)
        sym(tx, ty1, 0)
    if S.get("fins"):
        for y in (hy1 - 1, hy1):
            sym(hx0, y, 4)
    # turret
    kind, size, cy = S["turret"]
    ring = []
    for y in range(16):
        for x in range(16):
            dx, dy = x + .5 - 8, y + .5 - cy
            if kind == "round":
                d = math.hypot(dx, dy)
                inside, edge = d < size, d < size + 1.0
                rim = d > size - 1.0
            else:
                ax, ay = size
                inside = abs(dx) < ax and abs(dy) < ay and abs(dx) + abs(dy) < ax + ay - 0.8
                edge = abs(dx) < ax + 1 and abs(dy) < ay + 1 and abs(dx) + abs(dy) < ax + ay + 0.2
                rim = abs(dx) > ax - 1 or abs(dy) > ay - 1 or abs(dx) + abs(dy) > ax + ay - 2.2
            if inside:
                img[y][x] = 3 if (rim and dy > -0.5) else 4
                if rim and dy <= -0.5 and abs(dx) < 1.5:
                    img[y][x] = 5
            elif edge:
                ring.append((x, y))
    for (x, y) in ring:
        img[y][x] = 1
    icy = int(cy)
    img[icy + 1][7] = img[icy + 1][8] = 2
    # barrels
    by = S["by"]
    bars = S["barrels"]
    bcols = set()
    for (bx, bw) in bars:
        for x in range(bx, bx + bw):
            bcols.add(x)
    top = int(cy - (size if kind == "round" else size[1]))
    for (bx, bw) in bars:
        for y in range(by, top + 1):
            for x in range(bx, bx + bw):
                img[y][x] = 5 if y == by else 4
            for x in (bx - 1, bx + bw):
                if x not in bcols:
                    img[y][x] = 1 if img[y][x] in (0, 1) else 2
    if S.get("brake"):
        for y in (by, by + 1):
            for x in range(6, 10):
                img[y][x] = 3 if y == by + 1 else 5
    if S.get("collar"):
        y = top
        for (bx, bw) in bars:
            for x in range(bx - 1, bx + bw + 1):
                img[y][x] = 2 if x in (bx - 1, bx + bw) else 3
    if S.get("studs"):
        for y in (ty0 + 4, ty1 - 4):
            sym(hx0 + 1, y, 5)
    return outline(img, 1)


def tank_frames(name):
    a = tank_up(TANKS[name], 0)
    b = tank_up(TANKS[name], 1)
    return [a, b, rotate_cw(a), rotate_cw(b)]


def shell_up():
    t = from_ascii(["........",
                    "...11...",
                    "..1551..",
                    "..1451..",
                    "..1441..",
                    "..1331..",
                    "...22...",
                    "........"], {".": 0, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5})
    return t


def fireball(size, R, lobes, frame, seed, hollow=0.0, smoke=False):
    img = new(size, size)
    c0 = size / 2
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, TAU) for _ in range(4)]
    for y in range(size):
        for x in range(size):
            dx, dy = x + .5 - c0, y + .5 - c0
            d = math.hypot(dx, dy)
            a = math.atan2(dy, dx)
            rr = R * (1 + 0.16 * math.sin(lobes * a + ph[0]) + 0.08 * math.sin((lobes + 2) * a + ph[1])
                      + 0.06 * math.sin(3 * a + ph[2]))
            t = d / rr
            if t >= 1:
                continue
            n = hash01(x, y, seed)
            if hollow and t < hollow + 0.12 * math.sin(4 * a + ph[3]):
                if smoke and n < 0.35 and t > hollow - 0.25:
                    img[y][x] = 6
                continue
            if frame == 0:
                c = 5 if t < 0.42 else 4 if t < 0.72 else 3
            elif frame == 1:
                c = 5 if t < 0.25 else 4 if t < 0.52 else 3 if t < 0.8 else 2
            else:
                c = 4 if t < 0.55 else 3 if t < 0.72 else 2
                if n < 0.25:
                    c = 6
            if n < 0.06 and c in (3, 4):
                c = c + 1
            img[y][x] = c
    return outline(img, 1)


def spawn_star(frame):
    img = new()
    L = [(2.5, 0), (4.5, 2.2), (7.2, 4.4), (4.0, 5.6)][frame]
    for y in range(16):
        for x in range(16):
            dx, dy = abs(x + .5 - 8), abs(y + .5 - 8)
            plus = (dx < 0.8 and dy < L[0]) or (dy < 0.8 and dx < L[0])
            diag = abs(dx - dy) < 0.8 and dx + dy < L[1] * 1.4 if L[1] else False
            d = math.hypot(dx, dy)
            if plus or diag:
                img[y][x] = 5 if d < 2.2 else 7
            if frame in (1, 2) and d < 1.6:
                img[y][x] = 5
    if frame == 2:
        for y in range(16):
            for x in range(16):
                d = math.hypot(x + .5 - 8, y + .5 - 8)
                if 5.3 < d < 6.2 and img[y][x] == 0 and hash01(x, y, 2) < 0.5:
                    img[y][x] = 4
    if frame == 3:
        for (x, y) in ((2, 2), (13, 2), (2, 13), (13, 13)):
            img[y][x] = 5
    return img


def shield_ring(frame):
    img = new()
    for y in range(16):
        for x in range(16):
            dx, dy = x + .5 - 8, y + .5 - 8
            d = math.hypot(dx, dy)
            a = (math.atan2(dy, dx) / TAU * 12 + frame * 0.5) % 1.0
            if 6.7 <= d < 7.9:
                if a < 0.62:
                    img[y][x] = 7
            elif 5.9 <= d < 6.7:
                if a < 0.3:
                    img[y][x] = 5
    return img


ITEM_MAP = {".": 0, "k": 1, "d": 2, "b": 3, "g": 4, "w": 5, "r": 6, "c": 7}
ICONS = {
    "STAR": ["............",
             ".....ww.....",
             "....wggw....",
             "...wggggw...",
             "..wggrrggw..",
             ".wggr..rggw.",
             ".ggr.ww.rgg.",
             "..r.wggw.r..",
             "...wggggw...",
             "..wggrrggw..",
             ".wggr..rggw.",
             ".ggr....rgg."],
    "SHIELD": ["............",
               ".wwwwwwwwww.",
               ".wccccggbbw.",
               ".wccccggbbw.",
               ".wccccggbbw.",
               ".wggggggggw.",
               ".wbbbbggccw.",
               ".wbbbbggccw.",
               "..wbbbggcw..",
               "...wbbgcw...",
               "....wggw....",
               ".....ww....."],
    "WALL": ["............",
             "........www.",
             "......wwwww.",
             "....wwwwww..",
             "ggbwwwwww...",
             ".g..ww......",
             "rrrkrrrrkrrr",
             "rrrkrrrrkrrr",
             "kkkkkkkkkkkk",
             "rkrrrrkrrrrk",
             "rkrrrrkrrrrk",
             "kkkkkkkkkkkk"],
    "FREEZE": ["............",
               ".....c......",
               ".c..wcw..c..",
               "..c..c..c...",
               "..wc.c.cw...",
               "....cwc.....",
               "cccccwccccc.",
               "....cwc.....",
               "..wc.c.cw...",
               "..c..c..c...",
               ".c..wcw..c..",
               ".....c......"],
    "LIFE": ["............",
             ".....ww.....",
             ".....gg.....",
             ".kkk.gg.kkk.",
             ".kbkggggkbk.",
             ".kkkgwwgkkk.",
             ".kbkgwwgkbk.",
             ".kkkggggkkk.",
             ".kbkggggkbk.",
             ".kkkrrrrkkk.",
             "............",
             "............"],
}


def item_icon(name):
    img = new()
    # plate: rounded square, bevelled
    for y in range(1, 15):
        for x in range(1, 15):
            if (x in (1, 14) and y in (1, 14)):
                continue
            if x == 1 or y == 1:
                c = 3
            elif x == 14 or y == 14:
                c = 1
            elif x == 13 or y == 13:
                c = 2
            else:
                c = 2
                if x == 2 or y == 2:
                    c = 3
            img[y][x] = c
    layer = new()
    if name in ICONS:
        for iy, row in enumerate(ICONS[name]):
            for ix, ch in enumerate(row):
                if ch != ".":
                    layer[2 + iy][2 + ix] = ITEM_MAP[ch]
    elif name == "BLAST":
        for y in range(16):
            for x in range(16):
                dx, dy = x + .5 - 8, y + .5 - 8
                d = math.hypot(dx, dy)
                a = math.atan2(dy, dx)
                R = 2.6 + 2.6 * abs(math.cos(4 * a + 0.4)) ** 3 + 0.6 * abs(math.cos(2 * a))
                if d < R:
                    t = d / R
                    layer[y][x] = 5 if t < 0.3 else 4 if t < 0.6 else 6
    elif name == "FREEZE_OLD":
        for k in range(8):
            a = TAU * k / 8
            ln = 5.2 if k % 2 == 0 else 4.3
            for s in range(0, 22):
                t = s / 22 * ln
                put(layer, int(math.floor(8 + math.cos(a) * t)), int(math.floor(8 + math.sin(a) * t)), 7)
            for side in (-1, 1):
                for s in range(0, 8):
                    t = 2.8 + s * 0.22
                    bx = 8 + math.cos(a) * t + math.cos(a + side * 2.2) * s * 0.3
                    by = 8 + math.sin(a) * t + math.sin(a + side * 2.2) * s * 0.3
                    put(layer, int(math.floor(bx)), int(math.floor(by)), 5)
        for y in range(6, 10):
            for x in range(6, 10):
                if abs(x - 7.5) + abs(y - 7.5) < 2.5:
                    layer[y][x] = 5
    # icon outline on the plate
    ol = outline(layer, 1)
    for y in range(16):
        for x in range(16):
            if layer[y][x]:
                img[y][x] = layer[y][x]
            elif ol[y][x] == 1 and img[y][x] and 2 <= x <= 13 and 2 <= y <= 13:
                img[y][x] = 1
    return outline(img, 1)


DIG3 = {"0": ["XXX", "X.X", "X.X", "X.X", "XXX"], "1": [".X.", "XX.", ".X.", ".X.", "XXX"],
        "2": ["XXX", "..X", "XXX", "X..", "XXX"], "3": ["XXX", "..X", ".XX", "..X", "XXX"],
        "4": ["X.X", "X.X", "XXX", "..X", "..X"], "5": ["XXX", "X..", "XXX", "..X", "XXX"]}


def points(n):
    img = new(16, 8)
    s = str(n)
    x0 = 2
    for i, ch in enumerate(s):
        g = DIG3[ch]
        for y in range(5):
            for x in range(3):
                if g[y][x] == "X":
                    img[1 + y][x0 + i * 4 + x] = 5 if y < 2 else 4
    return outline(img, 1, diag=True)


def build_sprites():
    ts = Tileset("tileset:sprites", "Sprites")
    frames = []   # (label, base, bank, w_tiles, h_tiles) for previews
    for k, name in enumerate(TANK_KINDS):
        bank = PAL_PLAYER if k < 4 else PAL_ENEMY
        for f, img in enumerate(tank_frames(name)):
            base = SP_TANK + k * 16 + f * 4
            ts.put_meta(base, img, bank)
            frames.append(("%s f%d" % (name, f), base, bank, 2, 2))
    s = shell_up()
    ts.put(SP_SHELL_UP, s, PAL_FX)
    ts.put(SP_SHELL_RIGHT, rotate_cw(s), PAL_FX)
    for f, (R, hol) in enumerate(((3.4, 0), (5.6, 0), (7.0, 0.42))):
        img = fireball(16, R, 5, f, 40 + f, hollow=hol, smoke=True)
        ts.put_meta(SP_BOOM_S + f * 4, img, PAL_FX)
        frames.append(("boom_s%d" % f, SP_BOOM_S + f * 4, PAL_FX, 2, 2))
    for f, (R, hol) in enumerate(((11.5, 0), (15.0, 0.38))):
        img = fireball(32, R, 6, 1 if f == 0 else 2, 70 + f, hollow=hol, smoke=True)
        ts.put_big(SP_BOOM_L + f * 16, img, PAL_FX)
        frames.append(("boom_l%d" % f, SP_BOOM_L + f * 16, PAL_FX, 4, 4))
    for f in range(4):
        ts.put_meta(SP_SPAWN + f * 4, spawn_star(f), PAL_FX)
        frames.append(("spawn%d" % f, SP_SPAWN + f * 4, PAL_FX, 2, 2))
    for f in range(2):
        ts.put_meta(SP_SHIELD + f * 4, shield_ring(f), PAL_FX)
        frames.append(("shield%d" % f, SP_SHIELD + f * 4, PAL_FX, 2, 2))
    for i, n in enumerate(ITEMS):
        ts.put_meta(SP_ITEM + i * 4, item_icon(n), PAL_ITEM)
        frames.append(("item_" + n, SP_ITEM + i * 4, PAL_ITEM, 2, 2))
    for i, n in enumerate((100, 200, 300, 400, 500)):
        img = points(n)
        ts.put(SP_POINTS + i * 2, [row[0:8] for row in img], PAL_FX)
        ts.put(SP_POINTS + i * 2 + 1, [row[8:16] for row in img], PAL_FX)
        frames.append(("pts%d" % n, SP_POINTS + i * 2, PAL_FX, 2, 1))
    return ts, frames


# ===========================================================================
# UI tileset (bank 3)
# ===========================================================================
UI_BLANK, UI_BORDER, UI_ENEMY, UI_LIFE, UI_FLAG = 0, 1, 2, 3, 4
UI_BOX0 = 8               # 8..15: TL T TR L R BL B BR
UI_ARROW_L, UI_ARROW_R, UI_CURSOR = 16, 17, 18
UI_DIV = 19               # 19..21 divider left, middle, right
UI_TWINKLE = 22           # 22, 23
BOX_NAMES = ("TL", "T", "TR", "L", "R", "BL", "B", "BR")


def ui_font(ts):
    video = json.load(open(os.path.join(SDK, "specs/video.json")))
    glyphs = video["chr"]["default"]["glyphs"]
    GRAD = [5, 5, 5, 6, 6, 7, 7, 7]
    for code in range(32, 96):
        rows = bytes.fromhex(glyphs[code])
        t = new(8, 8)
        if code != 32:
            for y in range(8):
                for x in range(8):
                    if (rows[y] >> x) & 1:
                        t[y][x] = GRAD[y]
        ts.put(code, t, PAL_UI)


def mini_tank(body, tread, dark):
    rows = ["...bb...",
            "tt.bb.tt",
            "tTkhhkTt",
            "tTkbbkTt",
            "tTbhhbTt",
            "tTkbbkTt",
            "tTkkkkTt",
            "tt....tt"]
    m = {".": 0, "t": tread, "T": dark, "k": dark, "b": body, "h": body}
    return from_ascii(rows, m)


def ui_tiles(ts):
    ts.put(UI_BLANK, new(8, 8), PAL_UI)
    ts.put(UI_BORDER, new(8, 8), PAL_HUD)
    # HUD icons (PAL_HUD: 1 black, 2 dark grey, 3 gold, 4 white)
    en = from_ascii(["...11...",
                     "22.11.22",
                     "21211212",
                     "22111122",
                     "21122112",
                     "22111122",
                     "21211212",
                     "22....22"], {".": 0, "1": 1, "2": 2})
    ts.put(UI_ENEMY, en, PAL_HUD)
    lf = from_ascii(["...44...",
                     "11.33.11",
                     "12133121",
                     "11344311",
                     "12343321",
                     "11333311",
                     "12111121",
                     "11....11"], {".": 0, "1": 1, "2": 2, "3": 3, "4": 4})
    ts.put(UI_LIFE, lf, PAL_HUD)
    flag = new()
    for y in range(1, 16):
        flag[y][3] = 2
        flag[y][4] = 1
    flag[0][3] = flag[0][4] = 4
    flag[1][3] = 4
    for y in range(2, 11):
        for x in range(5, 15):
            wav = int(round(0.9 * math.sin((x - 5) / 9 * TAU)))
            yy = y + wav
            if 2 <= yy < 16:
                flag[yy][x] = 3 if y < 10 else 1
    # emblem: a beacon star
    for (x, y) in ((9, 5), (10, 5), (9, 6), (10, 6), (9, 4), (10, 7), (8, 5), (11, 6)):
        flag[y + int(round(0.9 * math.sin((x - 5) / 9 * TAU)))][x] = 4
    for x in range(1, 7):
        flag[15][x] = 1
        flag[14][x] = 2 if 2 <= x <= 5 else flag[14][x]
    ts.put_meta(UI_FLAG, flag, PAL_HUD)
    # box frame: a bevelled steel bar with bolted corners (PAL_UI frame shades)
    PROF = [1, 3, 4, 3, 2, 1, 0, 0]

    def corner(x, y):
        if x <= 4 and y <= 4:
            if (x, y) in ((0, 0),):
                return 0
            if x == 0 or y == 0 or x == 4 or y == 4:
                return 1
            if (x, y) == (2, 2):
                return 4
            return 3 if x + y < 4 else 2
        return PROF[min(x, y)]
    ts.put(UI_BOX0 + 0, [[corner(x, y) for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 1, [[PROF[y] for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 2, [[corner(7 - x, y) for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 3, [[PROF[x] for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 4, [[PROF[7 - x] for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 5, [[corner(x, 7 - y) for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 6, [[PROF[7 - y] for x in range(8)] for y in range(8)], PAL_UI)
    ts.put(UI_BOX0 + 7, [[corner(7 - x, 7 - y) for x in range(8)] for y in range(8)], PAL_UI)
    # arrows (font colours so they follow PAL_UI / PAL_HI / PAL_HUD)
    al = new(8, 8)
    for y in range(8):
        for x in range(8):
            h = abs(y - 3.5)
            if 0.5 <= y <= 6.5 and x >= 1 + h * 1.15 and x <= 6:
                al[y][x] = 5 if y < 3 else 6 if y < 5 else 7
    ts.put(UI_ARROW_L, al, PAL_UI)
    ts.put(UI_ARROW_R, mirror(al), PAL_UI)
    cur = rotate_cw(from_ascii(["...55...",
                                "33.55.33",
                                "32444423",
                                "33455433",
                                "32455423",
                                "33444433",
                                "32444423",
                                "33....33"], {".": 0, "2": 2, "3": 3, "4": 4, "5": 5}))
    ts.put(UI_CURSOR, cur, PAL_UI)
    # divider: thin rule with a diamond stud at each end
    d_l, d_m, d_r = new(8, 8), new(8, 8), new(8, 8)
    for x in range(8):
        d_m[3][x] = 3
        d_m[4][x] = 2
    for x in range(8):
        if x >= 4:
            d_l[3][x] = 3
            d_l[4][x] = 2
    for (x, y) in ((2, 2), (1, 3), (3, 3), (2, 4), (1, 4), (3, 4), (2, 5), (2, 3)):
        d_l[y][x] = 4 if y < 4 else 3
    d_r = mirror(d_l)
    ts.put(UI_DIV, d_l, PAL_UI)
    ts.put(UI_DIV + 1, d_m, PAL_UI)
    ts.put(UI_DIV + 2, d_r, PAL_UI)
    tw1 = new(8, 8)
    tw1[3][3] = 5
    tw1[2][3] = tw1[4][3] = tw1[3][2] = tw1[3][4] = 4
    ts.put(UI_TWINKLE, tw1, PAL_UI)
    tw2 = new(8, 8)
    tw2[5][5] = 4
    ts.put(UI_TWINKLE + 1, tw2, PAL_UI)


# ---- the BULWARK logo -------------------------------------------------------
LOGO_GLYPHS = {
    "B": ["XXXXXXX.", "XXXXXXXX", "XX....XX", "XX....XX", "XXXXXXX.",
          "XXXXXXX.", "XX....XX", "XX....XX", "XXXXXXXX", "XXXXXXX."],
    "U": ["XX....XX", "XX....XX", "XX....XX", "XX....XX", "XX....XX",
          "XX....XX", "XX....XX", "XX....XX", "XXXXXXXX", ".XXXXXX."],
    "L": ["XX......", "XX......", "XX......", "XX......", "XX......",
          "XX......", "XX......", "XX......", "XXXXXXXX", "XXXXXXXX"],
    "W": ["XX......XX", "XX......XX", "XX......XX", "XX..XX..XX", "XX..XX..XX",
          "XX..XX..XX", "XX..XX..XX", "XX..XX..XX", "XXXXXXXXXX", ".XXX..XXX."],
    "A": [".XXXXXX.", "XXXXXXXX", "XX....XX", "XX....XX", "XXXXXXXX",
          "XXXXXXXX", "XX....XX", "XX....XX", "XX....XX", "XX....XX"],
    "R": ["XXXXXXX.", "XXXXXXXX", "XX....XX", "XX....XX", "XXXXXXX.",
          "XXXXXX..", "XX..XX..", "XX...XX.", "XX....XX", "XX....XX"],
    "K": ["XX....XX", "XX...XX.", "XX..XX..", "XX.XX...", "XXXX....",
          "XXXX....", "XX.XX...", "XX..XX..", "XX...XX.", "XX....XX"],
}
LOGO_CELL = 4
LOGO_COLS, LOGO_ROWS = 36, 6
LOGO_COL, LOGO_ROW = 2, 1


def logo_bitmap():
    W, H = LOGO_COLS * 8, LOGO_ROWS * 8
    cells = {}
    x0, y0 = 4, 2
    lx = x0
    for ch in "BULWARK":
        g = LOGO_GLYPHS[ch]
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                if v == "X":
                    cells[(lx // LOGO_CELL + c, y0 // LOGO_CELL + r)] = True
        lx += len(g[0]) * LOGO_CELL + 8
    mask = [[0] * W for _ in range(H)]
    for (cx, cy) in cells:
        for yy in range(LOGO_CELL):
            for xx in range(LOGO_CELL):
                mask[cy * LOGO_CELL + yy + (y0 % LOGO_CELL)][cx * LOGO_CELL + xx + (x0 % LOGO_CELL)] = 1
    # chamfer convex cell corners
    for (cx, cy) in cells:
        up, dn = (cx, cy - 1) in cells, (cx, cy + 1) in cells
        lf, rt = (cx - 1, cy) in cells, (cx + 1, cy) in cells
        px, py = cx * LOGO_CELL + (x0 % LOGO_CELL), cy * LOGO_CELL + (y0 % LOGO_CELL)
        for yy in range(LOGO_CELL):
            for xx in range(LOGO_CELL):
                kill = False
                if not up and not lf and xx + yy < 2:
                    kill = True
                if not up and not rt and (3 - xx) + yy < 2:
                    kill = True
                if not dn and not lf and xx + (3 - yy) < 2:
                    kill = True
                if not dn and not rt and (3 - xx) + (3 - yy) < 2:
                    kill = True
                if kill:
                    mask[py + yy][px + xx] = 0
    gh = 10 * LOGO_CELL
    img = [[0] * W for _ in range(H)]
    # extrusion down-right
    for y in range(H):
        for x in range(W):
            if not mask[y][x]:
                for k in (1, 2, 3):
                    if y - k >= 0 and x - k >= 0 and mask[y - k][x - k]:
                        img[y][x] = 2
                        break

    def m(x, y):
        return 0 <= x < W and 0 <= y < H and mask[y][x]
    for y in range(H):
        for x in range(W):
            if not mask[y][x]:
                continue
            t = (y - y0) / gh
            if not m(x, y - 1) or not m(x - 1, y):
                c = 6
            elif not m(x, y + 1) or not m(x + 1, y):
                c = 3
            elif not m(x - 1, y - 1) or not m(x, y - 2):
                c = 5
            else:
                c = 5 if t < 0.42 else 4
                if 0.42 <= t < 0.5 and (x % 2 == 0):
                    c = 5
            # armour seam with rivets across the middle
            if y - y0 == 21 and c in (4, 5):
                c = 3
            if y - y0 == 22 and c in (4, 5):
                c = 5
            img[y][x] = c
    # amber running light along the top of the plates
    for y in range(H):
        for x in range(W):
            if img[y][x] == 6 and y - y0 < 2 and m(x, y + 1) and (x // 4) % 3 == 0:
                img[y][x] = 7
    out = [row[:] for row in img]
    for y in range(H):
        for x in range(W):
            if img[y][x] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < W and 0 <= yy < H and img[yy][xx]:
                        out[y][x] = 1
                        break
    return out


def build_logo(ui):
    bmp = logo_bitmap()
    nxt = 96
    seen = {}
    cells = []
    for tr in range(LOGO_ROWS):
        for tc in range(LOGO_COLS):
            t = [row[tc * 8:tc * 8 + 8] for row in bmp[tr * 8:tr * 8 + 8]]
            if not any(any(r) for r in t):
                continue
            key = tuple(tuple(r) for r in t)
            if key not in seen:
                assert nxt < 256, "logo needs too many tiles"
                ui.put(nxt, t, PAL_LOGO)
                seen[key] = nxt
                nxt += 1
            cells.append((tc, tr, seen[key]))
    return cells, nxt - 96


def build_ui():
    ts = Tileset("tileset:ui", "UI")
    ui_tiles(ts)
    ui_font(ts)
    return ts


# ===========================================================================
# Backgrounds
# ===========================================================================
class Screen:
    W, H = 40, 25

    def __init__(self, fill=UI_BLANK, bank=PAL_UI):
        self.cells = [[dict(tile=fill, paletteBank=bank, flipX=False, flipY=False, priority=False, chrAlt=False)
                       for _ in range(self.W)] for _ in range(self.H)]

    def set(self, c, r, tile, bank=PAL_UI, alt=False):
        if 0 <= c < self.W and 0 <= r < self.H:
            self.cells[r][c] = dict(tile=tile, paletteBank=bank, flipX=False, flipY=False, priority=False,
                                    chrAlt=alt)

    def text(self, c, r, s, bank=PAL_UI):
        for i, ch in enumerate(s):
            self.set(c + i, r, ord(ch), bank)

    def center(self, r, s, bank=PAL_UI):
        c = (self.W - len(s)) // 2
        self.text(c, r, s, bank)
        return c

    def box(self, c0, r0, c1, r1):
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                if r == r0:
                    t = 0 if c == c0 else 2 if c == c1 else 1
                elif r == r1:
                    t = 5 if c == c0 else 7 if c == c1 else 6
                elif c == c0:
                    t = 3
                elif c == c1:
                    t = 4
                else:
                    continue
                self.set(c, r, UI_BOX0 + t)

    def block(self, c, r, base, bank, parity=True):
        """A 2 x 2 terrain block from the alternate CHR."""
        for i, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            self.set(c + dx, r + dy, base + (i if parity else 0), bank, alt=True)

    def asset(self, ident, name):
        return {"format": "clementina-background", "version": 1, "id": ident, "name": name,
                "width": self.W, "height": self.H, "tilesetId": "tileset:ui",
                "altTilesetId": "tileset:terrain1",
                "cells": [cell for row in self.cells for cell in row]}


def build_title(logo):
    s = Screen()
    lay = {}
    for (tc, tr, t) in logo:
        s.set(LOGO_COL + tc, LOGO_ROW + tr, t, PAL_LOGO)
    for (c, r, k) in ((1, 0, 0), (38, 1, 1), (3, 8, 1), (36, 8, 0), (20, 0, 1), (12, 0, 0), (29, 0, 1)):
        s.set(c, r, UI_TWINKLE + k)
    # tag line framed by dividers
    tag = "DEFEND THE BEACON"
    tc = s.center(8, tag, PAL_HI)
    s.set(tc - 3, 8, UI_DIV)
    s.set(tc - 2, 8, UI_DIV + 1)
    s.set(tc + len(tag) + 1, 8, UI_DIV + 1)
    s.set(tc + len(tag) + 2, 8, UI_DIV + 2)
    # TOP score: label here, 6 digits written by the engine
    s.text(15, 11, "TOP", PAL_HI)
    lay["TITLE_TOP_COL"], lay["TITLE_TOP_ROW"] = 19, 11
    # PUSH START (engine writes / blinks it)
    lay["TITLE_PRESS_COL"], lay["TITLE_PRESS_ROW"], lay["TITLE_PRESS_LEN"] = 15, 13, 10
    # tank parade lane: rows 15-16 of open ground
    for c in range(0, 40, 2):
        s.block(c, 15, T_FLOOR, PAL_BRICK)
    lay["TITLE_LANE_Y"] = 15 * 8
    # the wall and the Beacon below the lane
    for c in range(0, 40, 2):
        kind = "brick"
        if c in (0, 38):
            kind = "trees"
        elif c in (2, 36):
            kind = "trees"
        elif c in (8, 30):
            kind = "steel"
        elif c in (14, 24):
            kind = "water"
        elif c == 18 or c == 20:
            kind = "fence"
        if kind == "brick":
            s.block(c, 17, T_BRICK + 15, PAL_BRICK, parity=False)
        elif kind == "trees":
            s.block(c, 17, T_TREES, PAL_TREES)
        elif kind == "steel":
            s.block(c, 17, T_STEEL, PAL_STEEL)
        elif kind == "water":
            s.block(c, 17, T_WATER, PAL_WATER)
        else:
            s.block(c, 17, T_BRICK + 15, PAL_BRICK, parity=False)
    for c in range(0, 40, 2):
        if c in (0, 2, 36, 38):
            s.block(c, 19, T_TREES, PAL_TREES)
        elif c in (16, 22):
            s.block(c, 19, T_BRICK + 15, PAL_BRICK, parity=False)
        elif c in (18, 20):
            s.block(c, 19, T_FLOOR, PAL_BRICK)
        else:
            s.block(c, 19, T_FLOOR, PAL_BRICK)
    s.block(19, 19, T_BASE, PAL_BASE)
    # wall row 17 above the beacon opens onto it
    s.block(18, 17, T_BRICK + 15, PAL_BRICK, parity=False)
    s.block(20, 17, T_BRICK + 15, PAL_BRICK, parity=False)
    for c in range(40):
        s.set(c, 21, UI_BOX0 + 1)
    s.center(23, "AN ORIGINAL GAME FOR CLEMENTINA", PAL_UI)
    return s, lay


def build_panel(logo):
    s = Screen()
    # brick band from the current region's terrain, steel at the corners
    for r in range(25):
        for c in range(40):
            if r < 2 or r > 22 or c < 2 or c > 37:
                s.set(c, r, T_BRICK + 15, PAL_BRICK, alt=True)
    for (c, r) in ((0, 0), (38, 0), (0, 23), (38, 23)):
        s.block(c, r, T_STEEL, PAL_STEEL)
    for (c, r) in ((19, 0), (19, 23), (0, 11), (38, 11)):
        s.block(c, r, T_STEEL, PAL_STEEL)
    s.box(2, 2, 37, 22)
    return s


# ===========================================================================
# Output: art.inc
# ===========================================================================
def le_bytes(cols):
    out = []
    for c in cols:
        v = rgb(c)
        out += [v & 255, v >> 8]
    return out


def write_inc(lay):
    L = ["; Generated by tools/gen_art.py. Do not edit.", ""]

    def eq(n, v, cmt=None):
        L.append("%s = %d%s" % (n, v, ("  ; " + cmt) if cmt else ""))
    L.append("; Terrain tiles (bank 4 CHR); parity variants: BASE + (r & 1) * 2 + (c & 1)")
    for n, v in (("T_FLOOR", T_FLOOR), ("T_BRICK", T_BRICK), ("T_STEEL", T_STEEL), ("T_WATER", T_WATER),
                 ("T_TREES", T_TREES), ("T_ICE", T_ICE), ("T_BASE", T_BASE), ("T_BASE_DEAD", T_BASE_DEAD)):
        eq(n, v)
    L.append("")
    L.append("; Terrain palette banks (rewritten per region from theme_pal)")
    for n, v in (("PAL_BRICK", PAL_BRICK), ("PAL_STEEL", PAL_STEEL), ("PAL_WATER", PAL_WATER),
                 ("PAL_TREES", PAL_TREES), ("PAL_ICE", PAL_ICE), ("PAL_BASE", PAL_BASE)):
        eq(n, v)
    L.append("")
    L.append("; Sprite tiles (bank 2 CHR); tank kind k frame f at SP_TANK + k*16 + f*4")
    eq("SP_TANK", SP_TANK)
    for k, n in enumerate(TANK_KINDS):
        eq(n, k)
    for n, v in (("SP_SHELL_UP", SP_SHELL_UP), ("SP_SHELL_RIGHT", SP_SHELL_RIGHT), ("SP_BOOM_S", SP_BOOM_S),
                 ("SP_BOOM_L", SP_BOOM_L), ("SP_SPAWN", SP_SPAWN), ("SP_SHIELD", SP_SHIELD),
                 ("SP_ITEM", SP_ITEM), ("SP_POINTS", SP_POINTS)):
        eq(n, v)
    L.append("")
    L.append("; Palette banks")
    for n, v in (("PAL_PLAYER", PAL_PLAYER), ("PAL_ENEMY", PAL_ENEMY), ("PAL_BONUS", PAL_BONUS),
                 ("PAL_ARMOR", PAL_ARMOR), ("PAL_FX", PAL_FX), ("PAL_ITEM", PAL_ITEM),
                 ("PAL_UI", PAL_UI), ("PAL_HI", PAL_HI), ("PAL_HUD", PAL_HUD), ("PAL_LOGO", PAL_LOGO)):
        eq(n, v)
    L.append("")
    L.append("; UI tiles (bank 3 CHR); the font sits at its ASCII codes 32-95")
    eq("UI_BLANK", UI_BLANK)
    eq("UI_BORDER", UI_BORDER)
    eq("UI_ENEMY", UI_ENEMY)
    eq("UI_LIFE", UI_LIFE)
    eq("UI_FLAG", UI_FLAG, "16x16: TL TR BL BR")
    for i, n in enumerate(BOX_NAMES):
        eq("UI_BOX_" + n, UI_BOX0 + i)
    eq("UI_ARROW_L", UI_ARROW_L)
    eq("UI_ARROW_R", UI_ARROW_R)
    eq("UI_CURSOR", UI_CURSOR)
    L.append("")
    L.append("; Title screen layout (scroll 0, 0)")
    for k in ("TITLE_PRESS_COL", "TITLE_PRESS_ROW", "TITLE_PRESS_LEN", "TITLE_TOP_COL", "TITLE_TOP_ROW",
              "TITLE_LANE_Y"):
        eq(k, lay[k])
    L.append("")

    def table(name, vals, per, comment):
        L.append("; " + comment)
        L.append("%s:" % name)
        for i in range(0, len(vals), per):
            L.append("  .byte " + ",".join("$%02X" % v for v in vals[i:i + per]))
    tp = []
    for r in range(5):
        banks = region_banks(r)
        for b in range(4, 10):
            tp += le_bytes(banks[b])
    assert len(tp) == 480
    table("theme_pal", tp, 16, "5 regions (MEADOW DESERT TUNDRA RUINS VOLCANO) x banks 4..9 x 8 colours, "
                               "RGB565 little-endian (96 bytes a region)")
    L.append("")
    wc = []
    for r in range(5):
        for p in range(4):
            wc += le_bytes(water_bank(r, p))
    assert len(wc) == 320
    table("water_cycle", wc, 16, "5 regions x 4 phases x bank 6 (8 colours), RGB565 little-endian "
                                 "(16 bytes a phase, 64 a region)")
    L.append("")
    full = os.path.join(ROOT, "src/gen/art.inc")
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write("\n".join(L) + "\n")


# ===========================================================================
# Previews (rendered back from the encoded CHR bytes)
# ===========================================================================
def write_png(path, w, h, pixels):
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in pixels)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


class Canvas:
    def __init__(self, w, h, bg=(40, 40, 48)):
        self.w, self.h = w, h
        self.p = [[bg] * w for _ in range(h)]

    def tile(self, tiles, t, pal, x0, y0, transparent=False, fx=False, fy=False):
        for y in range(8):
            for x in range(8):
                v = tiles[t][7 - y if fy else y][7 - x if fx else x]
                if transparent and v == 0:
                    continue
                if 0 <= x0 + x < self.w and 0 <= y0 + y < self.h:
                    self.p[y0 + y][x0 + x] = pal[v]

    def rect(self, x0, y0, w, h, c):
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                if 0 <= x < self.w and 0 <= y < self.h:
                    self.p[y][x] = c

    def save(self, path, scale=1):
        rows = []
        for row in self.p:
            r = [px for px in row for _ in range(scale)]
            rows += [r] * scale
        write_png(path, self.w * scale, self.h * scale, rows)


def pal888(bank, region=0, water_phase=0):
    cols = list(bank_colors(bank, region))
    if bank == PAL_WATER:
        cols = water_bank(region, water_phase)
    return [rgb888(rgb(c)) for c in cols]


def sheet(ts_tiles, banks, region, path):
    cv = Canvas(16 * 9 + 1, 16 * 9 + 1, (90, 90, 100))
    for t in range(256):
        cv.tile(ts_tiles, t, pal888(banks[t], region), 1 + (t % 16) * 9, 1 + (t // 16) * 9)
    cv.save(path, 4)


def draw_meta(cv, tiles, base, bank, x, y, w=2, h=2, fx=False, fy=False, region=0):
    pal = pal888(bank, region)
    for ty in range(h):
        for tx in range(w):
            t = base + ty * w + tx
            px = x + ((w - 1 - tx) if fx else tx) * 8
            py = y + ((h - 1 - ty) if fy else ty) * 8
            cv.tile(tiles, t, pal, px, py, transparent=True, fx=fx, fy=fy)


def draw_screen(cv, scr, ui_tiles, alt_tiles, region=0):
    for r in range(25):
        for c in range(40):
            cell = scr.cells[r][c]
            tiles = alt_tiles if cell["chrAlt"] else ui_tiles
            cv.tile(tiles, cell["tile"], pal888(cell["paletteBank"], region), c * 8, r * 8)


MOCK = [
    ".#.#..._#..#.",
    ".#.#.@.@.#.#.",
    ".#.#.....#.#.",
    "%%....#......",
    "%%.##.~~~.@@.",
    "...##.~~~....",
    "--..]...[.%%.",
    "--.#.#.#.#%%.",
    ".....^...^...",
    ".#.#.....#.#.",
    ".#.#.....#.#.",
    ".#.#..B..#.#.",
]


def mock_screen(r, ter, ui, sp, path):
    TER, UI = "ter", "ui"
    table = [[(UI, UI_BORDER, PAL_HUD) for _ in range(40)] for _ in range(25)]
    trees = set()
    rnd = random.Random(100 + r)
    for by in range(12):
        for bx in range(13):
            ch = MOCK[by][bx]
            for i, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                c, rr = bx * 2 + dx, by * 2 + dy
                par = (rr & 1) * 2 + (c & 1)
                cell = (TER, T_FLOOR + par, PAL_BRICK)
                full = {"#": True, "]": dx == 1, "_": dy == 1, "[": dx == 0, "^": dy == 0}
                if ch in full and full[ch]:
                    cell = (TER, T_BRICK + 15, PAL_BRICK)
                elif ch == "@":
                    cell = (TER, T_STEEL + par, PAL_STEEL)
                elif ch == "~":
                    cell = (TER, T_WATER + par, PAL_WATER)
                elif ch == "%":
                    cell = (TER, T_TREES + par, PAL_TREES)
                    trees.add((c, rr))
                elif ch == "-":
                    cell = (TER, T_ICE + par, PAL_ICE)
                elif ch == "B":
                    cell = (TER, T_BASE + i, PAL_BASE)
                table[1 + rr][2 + c] = cell
    # the Beacon's fence
    for (c, rr) in [(11, 21), (11, 22), (11, 23), (14, 21), (14, 22), (14, 23), (12, 21), (13, 21)]:
        table[1 + rr][2 + c] = (TER, T_BRICK + 15, PAL_BRICK)
    # shell damage: knocked-out quadrants
    for (c, rr, m) in ((1, 2, 0b1100), (3, 3, 0b0011), (6, 15, 0b1010), (7, 15, 0b0101), (19, 9, 0b0111),
                       (18, 9, 0b1011), (12, 21, 0b1100), (14, 22, 0b1010), (3, 18, 0b0001), (22, 3, 0b1110),
                       (6, 8, 0b1000), (7, 9, 0b0100), (19, 5, 0b0011), (8, 1, 0b0000)):
        table[1 + rr][2 + c] = (TER, T_BRICK + m, PAL_BRICK)
    # HUD content (mock; the engine owns the real layout)
    for i in range(16):
        table[2 + i // 2][32 + (i % 2)] = (UI, UI_ENEMY, PAL_HUD)
    for i, ch in enumerate("1P"):
        table[14][31 + i] = (UI, ord(ch), PAL_HUD)
    table[15][31] = (UI, UI_LIFE, PAL_HUD)
    table[15][32] = (UI, ord("2"), PAL_HUD)
    for i, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
        table[18 + dy][31 + dx] = (UI, UI_FLAG + i, PAL_HUD)
    stage = str(1 + r * 7)
    for i, ch in enumerate(stage.rjust(2)):
        table[20][31 + i] = (UI, ord(ch), PAL_HUD)
    for i, ch in enumerate("042100"):
        table[23][30 + i] = (UI, ord(ch), PAL_HUD)
    cv = Canvas(320, 200)

    def cell_at(c, rr, y):
        src, t, b = table[rr][c]
        tiles = ter if src == TER else ui
        cv.tile(tiles, t, pal888(b, r, 1), c * 8, y)
    for rr in range(25):
        for c in range(40):
            cell_at(c, rr, rr * 8 - 4)
    for c in range(40):
        cell_at(c, 0, 196)

    def fp(bx, by, ox=0, oy=0):   # field block -> screen pixel
        return 16 + bx * 16 + ox, 4 + by * 16 + oy

    def tank(k, f, bank, bx, by, fx=False, fy=False, ox=0, oy=0):
        x, y = fp(bx, by, ox, oy)
        draw_meta(cv, sp, SP_TANK + k * 16 + f * 4, bank, x, y, fx=fx, fy=fy)
    tank(1, 0, PAL_PLAYER, 4, 11, oy=-6)                  # the Wren, level 1, moving up
    x, y = fp(4, 10, 4, -2)
    cv.tile(sp, SP_SHELL_UP, pal888(PAL_FX), x, y, transparent=True)
    tank(4, 0, PAL_ENEMY, 0, 1, fy=True, oy=4)            # badger, down
    tank(5, 3, PAL_ENEMY, 9, 3, fx=True, ox=2)            # ferret, left
    tank(6, 1, PAL_ENEMY, 12, 5, fy=True)                 # pike, down
    tank(7, 2, PAL_ARMOR, 7, 2, ox=4)                     # aurochs, right
    tank(4, 1, PAL_BONUS, 2, 8, fy=True, ox=0)            # bonus tank flashing red
    tank(5, 0, PAL_ENEMY, 0, 3, ox=6, oy=4)               # half hidden under the trees
    tank(3, 2, PAL_PLAYER, 10, 9)                         # a level-3 Wren for comparison
    x, y = fp(11, 9, 0, 0)
    draw_meta(cv, sp, SP_SHIELD, PAL_FX, x - 16, y)
    x, y = fp(12, 0)
    draw_meta(cv, sp, SP_SPAWN + 8, PAL_FX, x, y)
    x, y = fp(1, 1, -2, 6)
    cv.tile(sp, SP_SHELL_UP, pal888(PAL_FX), x + 4, y + 18, transparent=True, fy=True)
    x, y = fp(3, 7)
    draw_meta(cv, sp, SP_BOOM_S + 4, PAL_FX, x, y)
    x, y = fp(8, 6, -8, -8)
    draw_meta(cv, sp, SP_BOOM_L, PAL_FX, x, y, 4, 4)
    x, y = fp(6, 8)
    draw_meta(cv, sp, SP_ITEM + 4 * (r % 6), PAL_ITEM, x, y)
    x, y = fp(10, 1, 0, 4)
    draw_meta(cv, sp, SP_POINTS + 4, PAL_FX, x, y, 2, 1)
    # trees are drawn with priority, over the sprites
    for (c, rr) in trees:
        src, t, b = table[1 + rr][2 + c]
        cv.tile(ter, t, pal888(b, r), (2 + c) * 8, (1 + rr) * 8 - 4, transparent=True)
    cv.save(path, 3)


def previews(ui, sprites, terrains, title, panel, frames):
    out = os.path.join(ROOT, "tools/previews")
    os.makedirs(out, exist_ok=True)
    ui_t = decode_chr(ui.chr())
    sp_t = decode_chr(sprites.chr())
    tt = [decode_chr(t.chr()) for t in terrains]
    sheet(ui_t, ui.banks, 0, os.path.join(out, "sheet_ui.png"))
    sheet(sp_t, sprites.banks, 0, os.path.join(out, "sheet_sprites.png"))
    for r in range(5):
        sheet(tt[r], terrains[r].banks, r, os.path.join(out, "sheet_terrain%d.png" % (r + 1)))
        mock_screen(r, tt[r], ui_t, sp_t, os.path.join(out, "mock_%s.png" % REGION_NAMES[r].lower()))
    # title with a tank parade in the lane
    cv = Canvas(320, 200)
    draw_screen(cv, title, ui_t, tt[0])
    for i, ch in enumerate("012300"):
        cv.tile(ui_t, ord(ch), pal888(PAL_UI), (19 + i) * 8, 11 * 8)
    for i, ch in enumerate("PUSH START"):
        cv.tile(ui_t, ord(ch), pal888(PAL_UI), (15 + i) * 8, 13 * 8)
    lane = [(0, PAL_PLAYER), (7, PAL_ENEMY), (4, PAL_ENEMY), (6, PAL_BONUS), (5, PAL_ENEMY), (7, PAL_ARMOR)]
    for i, (k, b) in enumerate(lane):
        draw_meta(cv, sp_t, SP_TANK + k * 16 + 2 * 4 + (i % 2) * 4, b, 248 - i * 40, 120)
    cv.save(os.path.join(out, "title.png"), 3)
    for r in range(5):
        cv = Canvas(320, 200)
        draw_screen(cv, panel, ui_t, tt[r], r)
        for i, ch in enumerate("STAGE %d" % (1 + r * 7)):
            cv.tile(ui_t, ord(ch), pal888(PAL_HI), (16 + i) * 8, 9 * 8)
        for i, ch in enumerate(REGION_NAMES[r]):
            cv.tile(ui_t, ord(ch), pal888(PAL_UI), (17 + i) * 8, 12 * 8)
        cv.save(os.path.join(out, "panel%s.png" % ("" if r == 0 else "_" + REGION_NAMES[r].lower())), 3)
    # every sprite frame (and the engine's flips for tanks) on two grounds
    per = 12
    cells = []
    for (name, base, bank, w, h) in frames:
        cells.append((base, bank, w, h, False, False))
        if name.startswith("TK_") and name.endswith(("f0", "f2")):
            fl = name.endswith("f0")
            cells.append((base, bank, w, h, False, fl) if fl else (base, bank, w, h, True, False))
    rows = (len(cells) + per - 1) // per
    cv = Canvas(per * 36 + 4, rows * 72 + 4, (60, 60, 72))
    for i, (base, bank, w, h, fx, fy) in enumerate(cells):
        x, y = 4 + (i % per) * 36, 4 + (i // per) * 72
        for k, rg in enumerate((0, 1)):
            g = pal888(PAL_BRICK, (0, 4)[k])[0]
            cv.rect(x - 1, y - 1 + k * 34, 34, 34, g)
            draw_meta(cv, sp_t, base, bank, x + (16 - w * 4), y + k * 34 + (16 - h * 4), w, h, fx, fy)
    cv.save(os.path.join(out, "sprites.png"), 3)
    # water phases strip per region
    cv = Canvas(4 * 36, 5 * 36, (20, 20, 20))
    for r in range(5):
        for p in range(4):
            for i, (dx, dy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
                for ox, oy in ((0, 0), (16, 0), (0, 16), (16, 16)):
                    cv.tile(tt[r], T_WATER + i, pal888(PAL_WATER, r, p), p * 36 + 2 + ox + dx, r * 36 + 2 + oy + dy)
    cv.save(os.path.join(out, "water_cycle.png"), 4)
    # brick masks, all 16, on each region
    cv = Canvas(16 * 20 + 4, 5 * 20 + 4, (20, 20, 20))
    for r in range(5):
        for m in range(16):
            for dx in (0, 8):
                for dy in (0, 8):
                    cv.tile(tt[r], T_BRICK + m, pal888(PAL_BRICK, r), 4 + m * 20 + dx, 4 + r * 20 + dy)
    cv.save(os.path.join(out, "brick_masks.png"), 4)


# ===========================================================================
def main():
    # palettes
    bank_ids = []
    keep = set()
    for b in range(16):
        cols = bank_colors(b, 0)
        assert len(cols) == 8, b
        name = PALETTE_NAMES[b]
        pid = "palette:" + name
        bank_ids.append(pid)
        fn = "assets/palettes/%s.palette.json" % name
        keep.add(os.path.basename(fn))
        write_json(fn, {"format": "clementina-palette", "version": 1, "id": pid,
                        "name": "".join(p.capitalize() for p in name.split("-")),
                        "colors": [rgb(c) for c in cols]})
    pdir = os.path.join(ROOT, "assets/palettes")
    for f in os.listdir(pdir):
        if f.endswith(".palette.json") and f not in keep:
            os.remove(os.path.join(pdir, f))
    write_json("assets/palette-configs/main.palette-config.json", {
        "format": "clementina-palette-config", "version": 1, "id": "palette-config:main",
        "name": "Main", "banks": bank_ids})
    for r in range(5):
        bk = region_banks(r)
        for b in range(5, 10):
            assert bk[b][0] == bk[4][0]

    terrains = [build_terrain(r) for r in range(5)]
    sprites, frames = build_sprites()
    ui = build_ui()
    logo, nlogo = build_logo(ui)
    title, lay = build_title(logo)
    panel = build_panel(logo)
    for ts in terrains + [sprites, ui]:
        fname = ts.ident.split(":")[1]
        write_json("assets/tilesets/%s.tileset.json" % fname, ts.asset())
    write_json("assets/backgrounds/title.background.json", title.asset("background:title", "Title"))
    write_json("assets/backgrounds/panel.background.json", panel.asset("background:panel", "Panel"))
    write_inc(lay)
    print("logo tiles: %d (UI tiles 96..%d)" % (nlogo, 95 + nlogo))
    if "--no-preview" not in sys.argv:
        previews(ui, sprites, terrains, title, panel, frames)
        print("previews in tools/previews/")


if __name__ == "__main__":
    main()
