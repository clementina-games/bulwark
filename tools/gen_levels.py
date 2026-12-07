#!/usr/bin/env python3
"""BULWARK level compiler.

Reads tools/levels.txt (35 original stages), validates the DESIGN.md
"Levels" contract plus a few extra design rules, and writes:

  src/gen/levels.inc            the stage data the engine includes
  tools/LEVELS.md               the stage list (names, regions, enemy mix)
  tools/previews/levels/*.png   one preview per stage and a contact sheet

Any violation aborts with a non-zero exit and a message naming the stage
and the block or tile.

Usage: python3 tools/gen_levels.py [--no-previews] [--print]
"""
import os
import struct
import sys
import zlib
from collections import deque

BW, BH = 13, 12            # field in blocks
TW, TH = BW * 2, BH * 2    # field in tiles
NUM_LEVELS = 35
REGIONS = ["MEADOW", "DESERT", "TUNDRA", "RUINS", "VOLCANO"]
REGION_OF_STAGE = [0] * 7 + [1] * 7 + [2] * 7 + [3] * 7 + [4] * 7
KINDS = "BFPA"             # badger, ferret, pike, aurochs -> 0..3
KIND_NAMES = ["badger", "ferret", "pike", "aurochs"]

# text character -> block code (DESIGN.md table)
CODE = {".": 0, "#": 1, "]": 2, "_": 3, "[": 4, "^": 5,
        "@": 6, "}": 7, ",": 8, "{": 9, "'": 10,
        "~": 11, "%": 12, "-": 13, "B": 0}

# Quadrant masks (bit 0 TL, 1 TR, 2 BL, 3 BR) of the tiles a half block fills.
HALF = {"]": 0b1010, "_": 0b1100, "[": 0b0101, "^": 0b0011}
BRICKS = {"#": 0b1111, "]": 0b1010, "_": 0b1100, "[": 0b0101, "^": 0b0011}
STEELS = {"@": 0b1111, "}": 0b1010, ",": 0b1100, "{": 0b0101, "'": 0b0011}

BEACON = (6, 11)
FENCE = [(5, 10), (6, 10), (7, 10), (5, 11), (7, 11)]
PLAYER = (4, 11)
SPAWNS = [(0, 0), (6, 0), (12, 0)]
# Fence tiles the engine draws as brick (tile coordinates).
FENCE_TILES = ([(11, r) for r in (21, 22, 23)] + [(14, r) for r in (21, 22, 23)]
               + [(12, 21), (13, 21)])

NAME_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -!.'")

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "levels.txt")
OUT = os.path.join(HERE, "..", "src", "gen", "levels.inc")
DOC = os.path.join(HERE, "LEVELS.md")
PREV = os.path.join(HERE, "previews", "levels")


class LevelError(Exception):
    pass


def fail(where, msg):
    raise LevelError("%s: %s" % (where, msg))


# ---------------------------------------------------------------- parsing

def parse(text):
    lines = text.splitlines()
    stages = []
    i = 0
    while i < len(lines):
        raw = lines[i].rstrip()
        line = raw.strip()
        if not line or line.startswith(";"):
            i += 1
            continue
        where = "levels.txt line %d" % (i + 1)
        tok = line.split()
        if (len(tok) != 6 or tok[0] != "STAGE" or tok[2] != "REGION"
                or tok[4] != "ENEMIES"):
            fail(where, "expected 'STAGE n REGION r ENEMIES xxxx', got %r" % raw)
        try:
            num, region = int(tok[1]), int(tok[3])
        except ValueError:
            fail(where, "bad numbers in header")
        st = {"num": num, "region": region, "enemies": tok[5], "name": None,
              "where": "stage %d (%s)" % (num, where), "rows": []}
        i += 1
        if i < len(lines) and lines[i].strip().startswith("NAME "):
            st["name"] = lines[i].strip()[5:].strip()
            i += 1
        while len(st["rows"]) < BH:
            if i >= len(lines):
                fail(st["where"], "file ends after %d of %d rows" % (len(st["rows"]), BH))
            r = lines[i].rstrip("\n")
            if r.strip().startswith(";"):
                i += 1
                continue
            if r.strip().startswith("STAGE") or not r.strip():
                fail(st["where"], "only %d rows (need %d)" % (len(st["rows"]), BH))
            st["rows"].append(r.strip())
            i += 1
        stages.append(st)
    return stages


# ---------------------------------------------------------------- tile map

def tile_map(rows):
    """26 x 24 tile kinds: '.' open floor, 'b' brick, 's' steel, 'w' water,
    't' trees, 'i' ice, 'B' beacon. Includes the engine-drawn fence."""
    t = [["." for _ in range(TW)] for _ in range(TH)]
    for by in range(BH):
        for bx in range(BW):
            ch = rows[by][bx]
            for q in range(4):
                c, r = bx * 2 + (q & 1), by * 2 + (q >> 1)
                if ch in BRICKS:
                    t[r][c] = "b" if BRICKS[ch] >> q & 1 else "."
                elif ch in STEELS:
                    t[r][c] = "s" if STEELS[ch] >> q & 1 else "."
                elif ch == "~":
                    t[r][c] = "w"
                elif ch == "%":
                    t[r][c] = "t"
                elif ch == "-":
                    t[r][c] = "i"
                elif ch == "B":
                    t[r][c] = "B"
    for c, r in FENCE_TILES:
        t[r][c] = "b"
    return t


def block_reach(rows, start):
    """Block BFS: brick/trees/ice/half-steel passable, steel and water block."""
    seen = {start}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < BW and 0 <= ny < BH and (nx, ny) not in seen:
                if rows[ny][nx] not in "@~B":
                    seen.add((nx, ny))
                    q.append((nx, ny))
    return seen


def tank_reach(tiles, start):
    """Tank BFS on the 8 px grid: a 2 x 2-tile tank may stand where no tile
    is steel, water or the Beacon (brick counts as passable)."""
    def ok(c, r):
        return all(tiles[r + dr][c + dc] not in "swB" for dr in (0, 1) for dc in (0, 1))
    seen = {start}
    q = deque([start])
    while q:
        c, r = q.popleft()
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if 0 <= nc <= TW - 2 and 0 <= nr <= TH - 2 and (nc, nr) not in seen and ok(nc, nr):
                seen.add((nc, nr))
                q.append((nc, nr))
    return seen


def touches_fence(c, r):
    for bx, by in FENCE:
        if bx * 2 - 1 <= c <= bx * 2 + 1 and by * 2 - 1 <= r <= by * 2 + 1:
            return True
    return False


def slots(tiles):
    """Open tiles that sit in a run exactly one tile wide between solids
    (brick, steel, water, beacon or the field edge): dead 8 px slots.
    The fence blocks are skipped: the engine draws that fence."""
    solid = set("bswB")
    bad = set()
    for r in range(TH):
        for c in range(TW):
            if tiles[r][c] in solid or (c // 2, r // 2) in FENCE:
                continue
            lft = c == 0 or tiles[r][c - 1] in solid
            rgt = c == TW - 1 or tiles[r][c + 1] in solid
            up = r == 0 or tiles[r - 1][c] in solid
            dn = r == TH - 1 or tiles[r + 1][c] in solid
            if (lft and rgt) or (up and dn):
                bad.add((c, r))
    return bad


# ---------------------------------------------------------------- validate

def validate(stages):
    if len(stages) != NUM_LEVELS:
        fail("levels.txt", "%d stages, need %d" % (len(stages), NUM_LEVELS))
    seen_maps = {}
    for n, st in enumerate(stages, 1):
        w = st["where"]
        if st["num"] != n:
            fail(w, "stage number %d out of order (expected %d)" % (st["num"], n))
        if st["region"] != REGION_OF_STAGE[n - 1]:
            fail(w, "region %d, expected %d (%s)" % (
                st["region"], REGION_OF_STAGE[n - 1], REGIONS[REGION_OF_STAGE[n - 1]]))
        e = st["enemies"]
        if len(e) != 20 or any(ch not in KINDS for ch in e):
            fail(w, "ENEMIES must be exactly 20 letters of B F P A, got %r (%d)" % (e, len(e)))
        name = st["name"]
        if not name:
            fail(w, "missing NAME line")
        if len(name) > 20 or any(ch not in NAME_CHARS for ch in name):
            fail(w, "name %r: at most 20 chars of A-Z 0-9 space - ! . '" % name)
        rows = st["rows"]
        if len(rows) != BH:
            fail(w, "%d rows, need %d" % (len(rows), BH))
        for y, r in enumerate(rows):
            if len(r) != BW:
                fail(w, "row %d has %d columns, need %d: %r" % (y, len(r), BW, r))
            for x, ch in enumerate(r):
                if ch not in CODE:
                    fail(w, "illegal character %r at block (%d,%d)" % (ch, x, y))
                if ch == "B" and (x, y) != BEACON:
                    fail(w, "'B' outside the Beacon block at (%d,%d)" % (x, y))
        if rows[BEACON[1]][BEACON[0]] != "B":
            fail(w, "block (6,11) must be the Beacon 'B'")
        for x, y in FENCE + [PLAYER] + SPAWNS:
            if rows[y][x] != ".":
                fail(w, "reserved block (%d,%d) must be '.', is %r" % (x, y, rows[y][x]))
        key = "".join(rows)
        if key in seen_maps:
            fail(w, "layout duplicates stage %d" % seen_maps[key])
        seen_maps[key] = n

        tiles = tile_map(rows)
        for sx, sy in SPAWNS + [PLAYER]:
            reach = block_reach(rows, (sx, sy))
            if not any(f in reach for f in FENCE):
                fail(w, "spawn (%d,%d) cannot reach the Beacon fence "
                     "(steel and water block)" % (sx, sy))
            treach = tank_reach(tiles, (sx * 2, sy * 2))
            if not any(touches_fence(c, r) for c, r in treach):
                fail(w, "spawn (%d,%d) reaches the fence only through a gap "
                     "narrower than a tank (half steel)" % (sx, sy))
        bad = slots(tiles)
        if bad:
            c, r = sorted(bad, key=lambda p: (p[1], p[0]))[0]
            fail(w, "%d dead one-tile slot(s), first at tile (%d,%d) in block (%d,%d)"
                 % (len(bad), c, r, c // 2, r // 2))


# ---------------------------------------------------------------- output

def emit(stages):
    out = ["; Generated by tools/gen_levels.py. Do not edit.",
           "; BULWARK stages: region byte, 20 enemy kinds (0 badger, 1 ferret,",
           "; 2 pike, 3 aurochs), 78 bytes of packed block codes (13 x 12,",
           "; row-major, first block in the high nibble).",
           "",
           "NUM_LEVELS = %d" % NUM_LEVELS,
           "",
           "level_lo: .lobytes " + ", ".join("L%d" % n for n in range(1, NUM_LEVELS + 1)),
           "level_hi: .hibytes " + ", ".join("L%d" % n for n in range(1, NUM_LEVELS + 1)),
           ""]
    for n, st in enumerate(stages, 1):
        codes = [CODE[ch] for r in st["rows"] for ch in r]
        packed = [(codes[i] << 4) | codes[i + 1] for i in range(0, len(codes), 2)]
        assert len(packed) == 78
        out.append("L%d: ; %s, %s" % (n, st["name"], REGIONS[st["region"]]))
        out.append("  .byte %d" % st["region"])
        out.append("  .byte " + ", ".join(str(KINDS.index(c)) for c in st["enemies"]))
        for i in range(0, 78, 13):
            out.append("  .byte " + ", ".join("$%02X" % b for b in packed[i:i + 13]))
    out.append("")
    out.append("; Stage names: zero-terminated uppercase ASCII, at most 20 chars.")
    out.append("level_name_lo: .lobytes " + ", ".join("LN%d" % n for n in range(1, NUM_LEVELS + 1)))
    out.append("level_name_hi: .hibytes " + ", ".join("LN%d" % n for n in range(1, NUM_LEVELS + 1)))
    for n, st in enumerate(stages, 1):
        out.append('LN%d: .byte "%s", 0' % (n, st["name"]))
    out.append("")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write("\n".join(out))


def mix(e):
    return " ".join("%d %s" % (e.count(k), KIND_NAMES[i]) for i, k in enumerate(KINDS) if e.count(k))


def write_doc(stages):
    out = ["# BULWARK stages",
           "",
           "Generated by `tools/gen_levels.py` from `tools/levels.txt`. Do not edit;",
           "edit `levels.txt` and rerun `python3 tools/gen_levels.py`.",
           "",
           "All 35 layouts are original designs for BULWARK. Previews:",
           "`tools/previews/levels/stageNN.png`, contact sheet `contact_sheet.png`.",
           "",
           "| # | Region | Name | Enemies (arrival order) | Mix |",
           "| ---: | --- | --- | --- | --- |"]
    for n, st in enumerate(stages, 1):
        out.append("| %d | %s | %s | `%s` | %s |" % (
            n, REGIONS[st["region"]], st["name"], st["enemies"], mix(st["enemies"])))
    out.append("")
    out.append("Rules checked on every build: 13 x 12 blocks, legal characters, the")
    out.append("Beacon at (6,11) with its fence blocks empty, player spawn (4,11) and")
    out.append("enemy spawns (0,0) (6,0) (12,0) empty, exactly 20 enemies, every spawn")
    out.append("reaches the fence by block BFS and by a 16 px tank on the 8 px grid")
    out.append("(brick, trees and ice passable; steel and water block), and no dead")
    out.append("one-tile (8 px) slots anywhere.")
    out.append("")
    with open(DOC, "w") as f:
        f.write("\n".join(out))


# ---------------------------------------------------------------- previews

FLOOR = [(92, 120, 60), (196, 168, 110), (150, 160, 178), (96, 92, 88), (58, 36, 32)]
COL = {"b": (178, 84, 50), "s": (180, 186, 196), "w": (40, 90, 200), "t": (34, 110, 40),
       "i": (200, 240, 255), "B": (250, 210, 40)}
LAVA = (255, 196, 40)
GRID = (0, 0, 0)

DIGITS = ["111101101101111", "010110010010111", "111001111100111", "111001111001111",
          "101101111001001", "111100111001111", "111100111101111", "111001001001001",
          "111101111101111", "111101111001111"]


def render(st, scale):
    tiles = tile_map(st["rows"])
    reg = st["region"]
    W, H = TW * 8 * scale // 2, TH * 8 * scale // 2  # 4*scale px per 8 px tile
    px = [[FLOOR[reg]] * W for _ in range(H)]
    ts = 4 * scale
    for r in range(TH):
        for c in range(TW):
            k = tiles[r][c]
            if k == ".":
                continue
            col = COL[k]
            if k == "w" and reg == 4:
                col = LAVA
            for y in range(ts):
                row = px[r * ts + y]
                for x in range(ts):
                    cc = col
                    if k == "b" and (y == ts - 1 or (x == ts - 1 and y < ts // 2)):
                        cc = (110, 50, 30)
                    elif k == "s" and (y == 0 or x == 0):
                        cc = (230, 232, 240)
                    elif k == "t" and (x + y) % 3 == 0:
                        cc = (20, 70, 26)
                    row[c * ts + x] = cc
    return px


def stamp_number(px, n, x0, y0, s=2):
    for i, ch in enumerate(str(n)):
        g = DIGITS[int(ch)]
        for gy in range(5):
            for gx in range(3):
                if g[gy * 3 + gx] == "1":
                    for yy in range(s):
                        for xx in range(s):
                            px[y0 + gy * s + yy][x0 + (i * 4 + gx) * s + xx] = (255, 255, 255)


def write_png(path, px):
    h, w = len(px), len(px[0])
    raw = b"".join(b"\x00" + bytes(v for p in row for v in p) for row in px)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


def write_previews(stages):
    os.makedirs(PREV, exist_ok=True)
    cols, gap = 7, 6
    cw, ch = TW * 4, TH * 4       # 1x scale: 104 x 96 per stage
    sheet_w = cols * cw + (cols + 1) * gap
    sheet_h = 5 * ch + 6 * gap
    sheet = [[(20, 20, 24)] * sheet_w for _ in range(sheet_h)]
    for n, st in enumerate(stages, 1):
        big = render(st, 4)
        write_png(os.path.join(PREV, "stage%02d.png" % n), big)
        small = render(st, 1)
        stamp_number(small, n, 2, 2, 2)
        ox = gap + ((n - 1) % cols) * (cw + gap)
        oy = gap + ((n - 1) // cols) * (ch + gap)
        for y in range(ch):
            sheet[oy + y][ox:ox + cw] = small[y]
    write_png(os.path.join(PREV, "contact_sheet.png"), sheet)


def main():
    try:
        with open(SRC) as f:
            stages = parse(f.read())
        validate(stages)
    except LevelError as e:
        print("gen_levels: ERROR: %s" % e, file=sys.stderr)
        sys.exit(1)
    emit(stages)
    write_doc(stages)
    if "--no-previews" not in sys.argv:
        write_previews(stages)
    if "--print" in sys.argv:
        for n, st in enumerate(stages, 1):
            print("%2d %-20s %s" % (n, st["name"], mix(st["enemies"])))
    print("gen_levels: %d stages OK -> %s" % (len(stages), os.path.relpath(OUT)))


if __name__ == "__main__":
    main()
