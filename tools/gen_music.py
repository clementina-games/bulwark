#!/usr/bin/env python3
"""Generates every audio asset of BULWARK from code.

Run from anywhere:  python3 tools/gen_music.py

Writes the instruments, the songs and the sound effects as Clementina JSON
assets, and src/gen/music.inc (jingle lengths and the largest compiled song).
All music is original to this project.

Voices in every song: 0 lead, 1 harmony / arpeggio / counter-line, 2 bass,
3 percussion. Sound effects borrow voice 3 during play, so voice 3 only
carries rhythm and uses pan 0.

The compiled sizes come from a port of compileSong in the SDK's
@clementina/assets package (packages/assets/src/audio.ts): opcode for opcode,
the same bytes the Builder uploads to MIA. Sound sizes follow encodeSoundFile.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAR = 16          # every song: 4/4, 4 steps a beat
SPB = 4
SLOT_BYTES = 6144
SOUND_MAX_BYTES = 1024


def write(path, obj):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        json.dump(obj, f, separators=(",", ":"))
        f.write("\n")


# ---------------------------------------------------------------------------
# Pitches: semitones from C0 (A4 = 57), as the song format counts them.
# ---------------------------------------------------------------------------
NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n(s):
    base = NAMES[s[0]]
    i = 1
    while s[i] in "#b":
        base += 1 if s[i] == "#" else -1
        i += 1
    return base + 12 * int(s[i:])


def pc_of(s):
    base = NAMES[s[0]]
    for ch in s[1:]:
        base += 1 if ch == "#" else -1
    return base % 12


# ---------------------------------------------------------------------------
# Instruments. wave: WAVEFORM bits, combinable.
# Rates (MIA): attack 0 = 2 ms, 1 = 8, 2 = 16, 3 = 24, 4 = 38 ... ms;
# decay/release 1 = 24 ms, 2 = 48, 3 = 72, 4 = 114, 5 = 168, 6 = 204,
# 7 = 240, 8 = 300 ms. Sustain is a level 0..15.
# ---------------------------------------------------------------------------
# WAVEFORM bits.
SINE, TRI, SAW, PULSE, NOISE = 0x08, 0x10, 0x20, 0x40, 0x80

INSTR = {
    # leads: brass for the fanfares, softer ones under gameplay
    "brass":  dict(wave=PULSE, pulse=100, attack=1, decay=5, sustain=10, release=3, volume=160),
    "horn":   dict(wave=PULSE, pulse=116, attack=1, decay=5, sustain=8, release=3, volume=118),
    "reed":   dict(wave=PULSE, pulse=44, attack=1, decay=5, sustain=9, release=3, volume=100),
    "flute":  dict(wave=TRI, pulse=128, attack=2, decay=6, sustain=10, release=5, volume=215),
    "grit":   dict(wave=SAW, pulse=128, attack=0, decay=5, sustain=8, release=3, volume=92),
    # harmony
    "pluck":  dict(wave=PULSE, pulse=64, attack=0, decay=3, sustain=0, release=2, volume=105),
    "arp":    dict(wave=PULSE, pulse=48, attack=0, decay=3, sustain=4, release=2, volume=82),
    "clank":  dict(wave=PULSE, pulse=24, attack=0, decay=2, sustain=2, release=1, volume=100),
    "bell":   dict(wave=SINE, pulse=128, attack=0, decay=6, sustain=2, release=5, volume=150),
    "pad":    dict(wave=TRI, pulse=128, attack=6, decay=8, sustain=10, release=7, volume=150),
    # bass
    "bass":   dict(wave=TRI, pulse=128, attack=0, decay=4, sustain=10, release=2, volume=240),
    "bassp":  dict(wave=TRI, pulse=128, attack=0, decay=3, sustain=5, release=2, volume=245),
    "bsaw":   dict(wave=SAW, pulse=128, attack=0, decay=3, sustain=7, release=2, volume=118),
    # percussion (voice 3). Snare, ghost and hats share one envelope, so
    # moving between them costs a volume byte; the kick's wave and envelope
    # differ, so each kick and the hit after it re-send the voice settings,
    # and after a sound effect has used voice 3 the kit is whole again by
    # the next kick.
    "kick":   dict(wave=TRI, pulse=128, attack=0, decay=3, sustain=0, release=1, volume=255),
    "snare":  dict(wave=NOISE, pulse=128, attack=0, decay=2, sustain=0, release=2, volume=125),
    "ghost":  dict(wave=NOISE, pulse=128, attack=0, decay=2, sustain=0, release=2, volume=72),
    "hat":    dict(wave=NOISE, pulse=128, attack=0, decay=2, sustain=0, release=2, volume=50),
    "ohat":   dict(wave=NOISE, pulse=128, attack=0, decay=4, sustain=0, release=3, volume=50),
}
for name, v in INSTR.items():
    write("assets/instruments/%s.instrument.json" % name,
          dict(format="clementina-instrument", version=2, id="instrument:" + name,
               name=name.capitalize(), **v))

RELEASE_MS = [6, 24, 48, 72, 114, 168, 204, 240, 300, 750, 1500, 2400, 3000, 9000, 15000, 24000]


# ---------------------------------------------------------------------------
# Notation. A part is text: tokens "C5:4" (pitch : steps), "r:2" (rest);
# the duration may be left out to repeat the previous one; "^" before a note
# makes it legato (a TIE: new pitch, no new attack); "|" checks a bar line.
# ---------------------------------------------------------------------------
def parse(text):
    out, dur, total = [], None, 0
    for tok in text.split():
        if tok == "|":
            assert total % BAR == 0, "bar line at step %d in: %s" % (total, text[:70])
            continue
        legato = tok.startswith("^")
        tok = tok.lstrip("^")
        if ":" in tok:
            name, d = tok.split(":")
            dur = int(d)
        else:
            name = tok
        out.append((None if name == "r" else n(name), dur, legato))
        total += dur
    return out


class Voice:
    def __init__(self, pan=0):
        self.pan = pan
        self.notes = []
        self.step = 0

    def note(self, pitch, length, instr, legato=False):
        if pitch is not None:
            assert 0 <= pitch <= 95, pitch
            nt = {"step": self.step, "length": length, "pitch": pitch, "instrumentId": "instrument:" + instr}
            if legato:
                nt["legato"] = True
            self.notes.append(nt)
        self.step += length

    def add(self, text, instr, tr=0):
        for p, d, leg in parse(text):
            self.note(None if p is None else p + tr, d, instr, leg)

    def rest(self, steps):
        self.step += steps

    def asset(self):
        return {"pan": self.pan, "notes": self.notes}


QUALITIES = [("maj7", [0, 4, 7, 11]), ("m7b5", [0, 3, 6, 10]), ("m7", [0, 3, 7, 10]), ("dim", [0, 3, 6]),
             ("sus4", [0, 5, 7]), ("sus2", [0, 2, 7]), ("m", [0, 3, 7]),
             ("7", [0, 4, 7, 10]), ("5", [0, 7]), ("", [0, 4, 7])]


def chord(name):
    bass = None
    if "/" in name:
        name, bass = name.split("/")
    i = 1
    while i < len(name) and name[i] in "#b":
        i += 1
    root = pc_of(name[:i])
    rest = name[i:]
    for q, iv in QUALITIES:
        if rest == q:
            pcs = [(root + x) % 12 for x in iv]
            return root, pcs, (pc_of(bass) if bass else root), iv
    raise ValueError(name)


def near(pc, center):
    return center - 6 + ((pc - (center - 6)) % 12)


def voiced(name, center):
    _, pcs, _, _ = chord(name)
    return sorted(near(pc, center) for pc in pcs)


def prog(text, tr=0):
    """'C:16 G/B:8 Am:8' -> [(name, steps)]; '|' checks bars."""
    out, total = [], 0
    for tok in text.split():
        if tok == "|":
            assert total % BAR == 0, "progression bar line at %d" % total
            continue
        name, d = tok.split(":")
        out.append((name, int(d)))
        total += int(d)
    return out


def arp(voice, chords, pattern, rate, instr, center, hold=False):
    """Chord tones near center, one per `rate` steps, picked by pattern
    (index k >= tones wraps up an octave; None is silence, or with hold the
    previous note carries on). The pattern runs on the song's clock."""
    for name, steps in chords:
        tones = voiced(name, center)
        end = voice.step + steps
        while voice.step < end:
            k = pattern[(voice.step // rate) % len(pattern)]
            ln = min(rate, end - voice.step)
            if k is None:
                voice.rest(ln)
                continue
            if hold:
                while voice.step + ln < end and pattern[((voice.step + ln) // rate) % len(pattern)] is None:
                    ln += min(rate, end - voice.step - ln)
            pitch = tones[k % len(tones)] + 12 * (k // len(tones))
            voice.note(pitch, ln, instr)


def guide(voice, chords, rate, instr, start):
    """A counter-line of held chord tones: at each chord the tone nearest the
    one before (a common tone stays), struck again every `rate` steps."""
    prev = start
    for name, steps in chords:
        _, pcs, _, _ = chord(name)
        cands = [near(pc, prev) for pc in pcs]
        prev = min(cands, key=lambda p: (abs(p - prev), p))
        left = steps
        while left > 0:
            ln = min(rate, left)
            voice.note(prev, ln, instr)
            left -= ln


def bassline(voice, chords, pattern, instr, low=28):
    """pattern: [(degree, steps)], restarting at each chord. Degrees: R root,
    O octave, 5 fifth, 3 third, 7 seventh, L5 fifth below, r rest. The root
    sits in [low, low+11]; a slash chord's bass replaces R."""
    for name, steps in chords:
        root, pcs, bass_pc, iv = chord(name)
        r = low + ((bass_pc - low) % 12)
        rr = low + ((root - low) % 12)
        third = rr + (iv[1] if len(iv) > 2 else 4)
        fifth = rr + (6 if iv[:3] == [0, 3, 6] else 7)
        seventh = rr + (iv[3] if len(iv) > 3 and iv[3] > 7 else 10)
        deg = {"R": r, "O": r + 12, "5": fifth, "3": third, "7": seventh, "L5": fifth - 12, "O5": fifth + 12}
        used = 0
        while used < steps:
            for d, ln in pattern:
                if used >= steps:
                    break
                ln = min(ln, steps - used)
                if d == "r":
                    voice.rest(ln)
                else:
                    voice.note(deg[d], ln, instr)
                used += ln


# Drum kit: char -> (instrument, pitch).
KIT = {
    "k": ("kick", 31), "t": ("kick", 43), "T": ("kick", 36),
    "s": ("snare", 40), "g": ("ghost", 38), "h": ("hat", 47), "x": ("hat", 34), "o": ("ohat", 47),
}


def drums(voice, bars):
    """bars: 16-char strings, one char a step: a hit, or '.' to let the last
    hit ring (the kit's sustain is 0, so the track needs no rests)."""
    for b in bars:
        assert len(b) % BAR == 0 or len(bars) == 1, b
    text = "".join(bars)
    start = voice.step
    hits = [(i, c) for i, c in enumerate(text) if c != "."]
    if hits[0][0] > 0:
        voice.rest(hits[0][0])
    for j, (i, c) in enumerate(hits):
        end = hits[j + 1][0] if j + 1 < len(hits) else len(text)
        instr, pitch = KIT[c]
        voice.step = start + i
        voice.note(pitch, end - i, instr)
    voice.step = start + len(text)


# ---------------------------------------------------------------------------
# Song compiler size: a port of compileSong (SDK packages/assets/src/audio.ts).
# ---------------------------------------------------------------------------
TICKS = 24000
OP_END, OP_NOTE, OP_REST, OP_WAVE, OP_ADSR, OP_PAN, OP_VOL, OP_PULSE, OP_JUMP, OP_TIE = range(10)


def js_round(x):
    return int(math.floor(x + 0.5))


def note_freq(p):
    return min(65535, max(0, js_round(440 * 2 ** ((p - 57) / 12) * 16)))


def compile_song(s):
    at = lambda step: js_round(step * TICKS * 60 / (s["bpm"] * s["stepsPerBeat"]))
    length, loop = s["length"], s.get("loopStart")
    tracks = []
    for v in s["voices"]:
        if not v["notes"]:
            tracks.append(b"")
            continue
        segs, cur = [], 0
        for nt in v["notes"]:
            if nt["step"] > cur:
                segs.append([cur, nt["step"], None, False])
            segs.append([nt["step"], nt["step"] + nt["length"], nt, False])
            cur = nt["step"] + nt["length"]
        if cur < length:
            segs.append([cur, length, None, False])
        loop_seg = 0
        if loop is not None:
            for k, sg in enumerate(segs):
                if sg[0] < loop < sg[1]:
                    segs[k:k + 1] = [[sg[0], loop, sg[2], sg[3]], [loop, sg[1], sg[2], True]]
                    break
            loop_seg = next(k for k, sg in enumerate(segs) if sg[0] >= loop)
        out = [OP_PAN, v["pan"] & 255]
        state, gate, loop_off = {}, False, None

        def timed(op, samples, freq=0):
            while samples > 0:
                out.append(op)
                if op != OP_REST:
                    out.extend([freq & 255, freq >> 8])
                d = min(samples, 0xFFFFFF)
                out.extend([d & 255, (d >> 8) & 255, (d >> 16) & 255])
                samples -= 0xFFFFFF
                if op == OP_NOTE:
                    op = OP_TIE

        for k, (a, b, nt, cont) in enumerate(segs):
            if loop is not None and k == loop_seg:
                loop_off = len(out)
                state, gate = {}, None
            samples = at(b) - at(a)
            if nt is None:
                timed(OP_REST, samples)
                gate = False
                continue
            ins = INSTR[nt["instrumentId"].split(":")[1]]
            tie = (cont or nt.get("legato", False)) and gate is not False
            for key, op, vals in (("wave", OP_WAVE, [ins["wave"]]),
                                  ("adsr", OP_ADSR, [ins["attack"] << 4 | ins["decay"], ins["sustain"] << 4 | ins["release"]]),
                                  ("pulse", OP_PULSE, [ins["pulse"]]), ("volume", OP_VOL, [ins["volume"]])):
                val = tuple(vals)
                if state.get(key) == val:
                    continue
                state[key] = val
                out.append(op)
                out.extend(vals)
            timed(OP_TIE if tie else OP_NOTE, samples, note_freq(nt["pitch"]))
            gate = True
        if loop_off is not None:
            out.append(OP_JUMP)
            rel = (loop_off - (len(out) + 3)) & 0xFFFFFF
            out.extend([rel & 255, (rel >> 8) & 255, (rel >> 16) & 255])
        else:
            out.append(OP_END)
        tracks.append(bytes(out))
    return tracks


# ---------------------------------------------------------------------------
# A check of the note lists: lead and harmony notes on a beat that last a
# beat or more should be chord tones (or a 9th); lead against harmony should
# not hold a minor 2nd / major 7th / tritone together on a beat.
# ---------------------------------------------------------------------------
WARNINGS = []


def check(ident, voices, chords):
    timeline = []
    for name, steps in chords:
        timeline += [chord(name)[1]] * steps
    for vi in (0, 1):
        for nt in voices[vi].notes:
            st = nt["step"]
            if st >= len(timeline) or st % 4 or nt["length"] < 4:
                continue
            pcs = timeline[st]
            pc = nt["pitch"] % 12
            ok = pc in pcs or (pc - pcs[0]) % 12 == 2
            if not ok:
                WARNINGS.append("%s v%d step %d (bar %d): pitch %d not in chord %s" % (
                    ident, vi, st, st // BAR, nt["pitch"], pcs))

    def sounding(v, step):
        for nt in v.notes:
            if nt["step"] <= step < nt["step"] + nt["length"]:
                return nt["pitch"]
        return None
    for step in range(0, voices[0].step, 4):
        a, b = sounding(voices[0], step), sounding(voices[1], step)
        if a is not None and b is not None and abs(a - b) % 12 in (1, 11, 6):
            WARNINGS.append("%s step %d (bar %d): lead %d vs harmony %d" % (ident, step, step // BAR, a, b))


SONGS = {}


def song(ident, name, bpm, voices, chords, loop=None):
    length = voices[0].step
    for i, v in enumerate(voices):
        assert v.step == length, (ident, i, v.step, length)
    assert len(voices) == 4 and all(v.notes for v in voices), ident
    assert sum(s for _, s in chords) == length, (ident, sum(s for _, s in chords), length)
    assert voices[3].pan == 0
    assert all(nt["instrumentId"].split(":")[1] in ("kick", "snare", "ghost", "hat", "ohat")
               for nt in voices[3].notes), ident
    check(ident, voices, chords)
    s = {"format": "clementina-song", "version": 1, "id": "song:" + ident, "name": name, "bpm": bpm,
         "stepsPerBeat": SPB, "beatsPerBar": 4, "length": length,
         "voices": [v.asset() for v in voices]}
    if loop is not None:
        s["loopStart"] = loop
    write("assets/songs/%s.song.json" % ident, s)
    tracks = compile_song(s)
    size = sum(len(t) for t in tracks)
    seconds = length * 60.0 / (bpm * SPB)
    rel = max(RELEASE_MS[INSTR[nt["instrumentId"].split(":")[1]]["release"]]
              for v in s["voices"] for nt in v["notes"])
    SONGS[ident] = dict(name=name, bpm=bpm, steps=length, seconds=seconds, loop=loop,
                        loop_seconds=(length - loop) * 60.0 / (bpm * SPB) if loop is not None else None,
                        bytes=size, tracks=[len(t) for t in tracks], release_ms=rel)


def four():
    """lead (left), harmony (right), bass (centre), percussion (centre)."""
    return Voice(-16), Voice(20), Voice(0), Voice(0)


# ===========================================================================
# TITLE - D major with a Mixolydian bVII, dotted-rhythm brass call. 116 bpm.
# Intro 2 bars, A 8, B 8, A' 8; loops to A.
# ===========================================================================
TITLE_A = ("D5:3 A4:1 D5:2 F#5:2 A5:8 | G5:3 E5:1 C5:2 E5:2 D5:4 B4:4 | A4:3 D5:1 F#5:2 A5:2 D6:6 C#6:1 B5:1 |"
           " A5:8 E5:4 C#5:4 | D5:3 B4:1 D5:2 F#5:2 B5:8 | A5:3 G5:1 F#5:2 E5:2 D5:4 B4:4 |")
TITLE_A_END = " E5:3 F#5:1 G5:2 B5:2 A5:3 G5:1 E5:2 C#5:2 | D5:12 B4:2 C#5:2 |"
TITLE_A2_END = " E5:3 F#5:1 G5:2 B5:2 C#6:3 D6:1 E6:4 | D6:12 r:4 |"
TITLE_PA = "D:16 | C:8 G:8 | D:16 | A:16 | Bm:16 | G:16 | Em:8 A:8 | D:16"


def title():
    m, h, b, d = four()
    I = "D:16 | A:16"
    B = "G:16 | D/F#:16 | Em:16 | A:16 | G:16 | D/F#:16 | Bb:8 C:8 | A:16"
    m.add("r:16 | A4:3 A4:1 A4:2 A4:2 A4:4 C#5:4 |", "brass")
    m.add(TITLE_A + TITLE_A_END, "brass")
    m.add("D5:4 G5:4 B5:6 A5:2 | A5:4 F#5:4 D5:6 E5:2 | G5:4 B5:4 E6:6 D6:2 | C#6:8 A5:4 E5:4 |"
          " D6:4 B5:2 G5:2 D6:4 E6:4 | F#6:6 E6:2 D6:4 A5:4 | F6:4 D6:4 E6:4 G6:4 | E6:8 C#6:4 A5:4 |", "brass")
    m.add(TITLE_A + TITLE_A2_END, "brass")
    arp(h, prog(I), [0, None, 1, None, 2, None, 1, None], 2, "pluck", 57)
    arp(h, prog(TITLE_PA), [None, 1, None, 2, None, 1, None, 2], 2, "pluck", 57)
    guide(h, prog(B), 8, "pad", 62)
    arp(h, prog(TITLE_PA), [0, 1, 2, 1, 3, 2, 1, 2], 2, "arp", 60)
    bassline(b, prog(I), [("R", 4)], "bass", low=26)
    bassline(b, prog(TITLE_PA), [("R", 4), ("5", 4)], "bass", low=26)
    bassline(b, prog(B), [("R", 6), ("R", 2), ("5", 4), ("O", 4)], "bass", low=26)
    bassline(b, prog(TITLE_PA), [("R", 2), ("O", 2)], "bass", low=26)
    main, alt, fill = "k...s.gsk.k.s.g.", "k...s.gsk.k.s.gs", "k...s.gsk.s.ssss"
    lyr = "k.h.s.h.k.h.s.hh"
    drums(d, ["k...g...k...gggg", "s.gss.gss.gsssss"])
    drums(d, [main, main, main, alt, main, main, main, fill])
    drums(d, [lyr, lyr, lyr, lyr, lyr, lyr, "k.s.k.s.k.s.ssss", "s.s.s.s.ssssssss"])
    drums(d, [main, main, main, alt, main, main, main, fill])
    song("title", "Title", 116, [m, h, b, d], prog(I + " | " + TITLE_PA + " | " + B + " | " + TITLE_PA), loop=2 * BAR)


# ===========================================================================
# BATTLE 1 MEADOW - G major snare march, fife-like lead. 132 bpm.
# A 8, B 8, A 8, C 4; loops to 0.
# ===========================================================================
def battle1():
    m, h, b, d = four()
    A = "G:16 | C:8 D:8 | Em:16 | C:8 D:8 | G:16 | B7:8 Em:8 | Am:8 D:8 | G:16"
    B = "C:16 | G/B:16 | Am:16 | D:16 | C:16 | G/B:16 | Am:8 D:8 | D7:16"
    C = "Em:16 | C:16 | Am:16 | D:16"
    melA = ("D5:2 G5:2 G5:3 A5:1 B5:4 G5:4 | C6:3 B5:1 A5:2 G5:2 F#5:4 A5:4 | E5:2 G5:2 B5:3 A5:1 G5:4 E5:4 |"
            " E5:3 F#5:1 G5:2 E5:2 D5:8 | D5:2 G5:2 G5:3 A5:1 B5:4 D6:4 | D#6:3 C6:1 B5:2 A5:2 G5:4 E5:4 |"
            " C6:3 B5:1 A5:2 E5:2 F#5:3 G5:1 A5:2 F#5:2 | G5:8 D5:4 r:4 |")
    m.add(melA, "horn")
    m.add("E6:6 D6:2 C6:4 G5:4 | D6:6 C6:2 B5:4 G5:4 | C6:6 B5:2 A5:4 E5:4 | F#5:4 A5:4 D6:8 |"
          " E6:4 G6:4 E6:4 C6:4 | D6:4 B5:4 G5:4 B5:4 | A5:4 C6:4 F#5:4 A5:4 | D6:6 C6:2 A5:4 F#5:4 |", "horn")
    m.add(melA, "horn")
    m.add("B5:8 G5:4 E5:4 | G5:8 E5:4 C5:4 | A5:4 C6:4 E6:8 | D6:4 C6:2 B5:2 A5:4 F#5:2 D5:2 |", "horn")
    arp(h, prog(A), [None, 1, None, 2], 2, "pluck", 60)
    guide(h, prog(B), 8, "pad", 64)
    arp(h, prog(A), [0, 1, 2, 1], 2, "pluck", 60)
    arp(h, prog(C), [2, None, 1, None, 0, None, 1, None], 2, "arp", 60, hold=True)
    bassline(b, prog(A), [("R", 4), ("5", 4)], "bassp", low=31)
    bassline(b, prog(B), [("R", 4), ("R", 2), ("5", 2), ("O", 4), ("5", 4)], "bassp", low=31)
    bassline(b, prog(A), [("R", 4), ("5", 4)], "bassp", low=31)
    bassline(b, prog(C), [("R", 2), ("R", 2), ("5", 4), ("O", 4), ("5", 4)], "bassp", low=28)
    march, fill = "k...s.s.k...s.ss", "k...s.s.k.s.ssss"
    lift = "k.h.s.h.k.h.s.h."
    drums(d, [march, march, march, fill, march, march, march, fill])
    drums(d, [lift, lift, lift, "k.h.s.h.k.s.s.ss", lift, lift, lift, "k.s.s.s.ssssssss"])
    drums(d, [march, march, march, fill, march, march, march, fill])
    drums(d, ["k.......s...s.s.", "k.......s...s.s.", "k.......s...s.s.", "k...s.s.s.ssssss"])
    song("battle1", "Battle1", 132, [m, h, b, d], prog(A + " | " + B + " | " + A + " | " + C), loop=0)


# ===========================================================================
# BATTLE 2 DESERT - A Phrygian over a drone, 3+3+2 ostinato, nasal reed.
# 120 bpm. Intro 2, A 8, B 8, A 8; loops to A.
# ===========================================================================
def battle2():
    m, h, b, d = four()
    I = "Am:16 | Am:16"
    A = "Am:16 | Bb:16 | Am:16 | Gm:8 Bb:8 | Am:16 | Bb:16 | C:8 Bb:8 | Am:16"
    B = "Dm:16 | C:16 | Bb:16 | Am:16 | Dm:16 | C:16 | Bb:16 | A:16"
    m.add("r:16 | r:8 A4:2 Bb4:2 C5:2 D5:2 |", "reed")
    melA = ("E5:4 F5:1 E5:1 D5:2 E5:8 | F5:4 G5:1 F5:1 E5:2 D5:4 Bb4:4 | A5:4 Bb5:1 A5:1 G5:2 A5:4 E5:4 |"
            " G5:3 F5:1 D5:4 F5:3 E5:1 D5:4 | E5:2 A5:2 C6:4 Bb5:2 A5:2 G5:2 A5:2 | D6:4 C6:2 Bb5:2 F5:8 |"
            " G5:2 E5:2 G5:2 C6:2 Bb5:2 A5:2 G5:2 F5:2 |")
    m.add(melA + " E5:8 r:4 A4:2 C5:2 |", "reed")
    m.add("D5:2 F5:2 A5:6 G5:2 F5:4 | E5:2 G5:2 C6:6 Bb5:2 G5:4 | F5:2 Bb5:2 D6:6 C6:2 Bb5:4 |"
          " A5:8 G5:2 F5:2 E5:4 | A5:3 Bb5:1 A5:2 F5:2 D5:4 F5:4 | G5:3 A5:1 G5:2 E5:2 C5:4 E5:4 |"
          " F5:3 G5:1 F5:2 D5:2 Bb4:4 D5:4 | E5:4 C#5:4 A4:4 C5:2 D5:2 |", "reed")
    m.add(melA + " E5:12 r:4 |", "reed")
    ost = [0, None, None, 1, None, None, 2, None]
    arp(h, prog(I), ost, 2, "pluck", 60, hold=True)
    arp(h, prog(A), ost, 2, "pluck", 60, hold=True)
    guide(h, prog(B), 4, "arp", 62)
    arp(h, prog(A), [0, None, 2, 1, None, 2, 3, 1], 2, "pluck", 60, hold=True)
    drone = [("R", 3), ("R", 3), ("O", 2), ("R", 3), ("R", 3), ("5", 2)]
    bassline(b, prog(I + " | " + A), drone, "bass", low=33)
    bassline(b, prog(B), [("R", 6), ("R", 2), ("5", 8)], "bass", low=26)
    bassline(b, prog(A), drone, "bass", low=33)
    main, alt, fill = "k..tk.s.t..ts...", "k..tk.s.t..ts.g.", "k..tk.s.tttts.ss"
    walk = "k..t..s.k..ts.h."
    drums(d, ["k..t..t.k..t....", "k..t..t.k..tt.tt"])
    drums(d, [main, alt, main, fill, main, alt, main, fill])
    drums(d, [walk, walk, walk, "k..t..s.k.s.s.ss", walk, walk, walk, "k..tk.s.ttttssss"])
    drums(d, [main, alt, main, fill, main, alt, main, fill])
    song("battle2", "Battle2", 120, [m, h, b, d], prog(I + " | " + A + " | " + B + " | " + A), loop=2 * BAR)


# ===========================================================================
# BATTLE 3 TUNDRA - F# minor, sparse: flute over bell arpeggios. 104 bpm.
# A 8, B 8, A 8; loops to 0.
# ===========================================================================
def battle3():
    m, h, b, d = four()
    A = "F#m:16 | D:16 | E:16 | C#m:16 | F#m:16 | D:16 | Bm:16 | C#:16"
    B = "D:16 | E:16 | F#m:16 | F#m:16 | Bm:16 | C#m:16 | D:16 | C#:16"
    melA = ("C#5:4 F#5:4 A5:8 | A5:6 F#5:2 D5:8 | E5:4 G#5:4 B5:8 | B5:4 G#5:4 E5:8 |"
            " C#6:4 B5:2 A5:2 F#5:8 | F#5:4 A5:4 D6:6 C#6:2 | D6:6 C#6:2 B5:4 F#5:4 | E#5:8 G#5:4 C#5:4 |")
    m.add(melA, "flute")
    m.add("F#5:8 A5:4 D6:4 | E6:8 B5:4 G#5:4 | A5:8 C#6:4 F#6:4 | E6:6 C#6:2 A5:8 |"
          " D6:8 F#6:4 D6:4 | E6:8 G#5:4 B5:4 | A5:6 F#5:2 D6:8 | C#6:8 G#5:4 E#5:4 |", "flute")
    m.add(melA, "flute")
    arp(h, prog(A), [0, 1, 2, None, 1, None, 2, None], 2, "bell", 64, hold=True)
    arp(h, prog(B), [0, 2, 1, 3, 2, None, None, None], 2, "bell", 62, hold=True)
    arp(h, prog(A), [2, 1, 0, None, 1, None, 3, None], 2, "bell", 64, hold=True)
    bassline(b, prog(A), [("R", 12), ("5", 4)], "bass", low=30)
    bassline(b, prog(B), [("R", 8), ("O", 4), ("5", 4)], "bass", low=26)
    bassline(b, prog(A), [("R", 12), ("5", 4)], "bass", low=30)
    a1, a2 = "k.......s.....h.", "k.....k.s.......",
    b1 = "k...h...s...h..."
    drums(d, [a1, a2, a1, a2, a1, a2, a1, "k.....k.s...s.s."])
    drums(d, [b1, b1, b1, "k...h...s...s.s.", b1, b1, b1, "k...h.k.s.s.s.ss"])
    drums(d, [a1, a2, a1, a2, a1, a2, a1, "k.....k.s.s.ssss"])
    song("battle3", "Battle3", 104, [m, h, b, d], prog(A + " | " + B + " | " + A), loop=0)


# ===========================================================================
# BATTLE 4 RUINS - D minor with a gritty bII (Eb), saw riff in 3+3+2,
# clanking pulse. 120 bpm. Intro 2, A 8, B 8, A 8; loops to A.
# ===========================================================================
def battle4():
    m, h, b, d = four()
    I = "Dm:16 | Dm:16"
    A = "Dm:16 | Eb:16 | Dm:16 | C:16 | Dm:16 | Eb:16 | Bb:8 C:8 | A:16"
    B = "Gm:16 | Gm:16 | Dm:16 | Dm:16 | Eb:16 | C:16 | Eb:8 F:8 | A:16"
    m.rest(32)
    melA = ("D5:3 F5:3 A5:2 G5:2 F5:2 E5:2 D5:2 | Eb5:3 G5:3 Bb5:2 G5:8 | A5:3 F5:3 D6:2 C6:2 A5:2 F5:4 |"
            " G5:3 E5:3 C5:2 E5:8 | D5:3 F5:3 A5:2 D6:4 C6:2 A5:2 | Bb5:3 G5:3 Eb5:2 G5:4 Bb5:4 |"
            " D6:3 C6:3 Bb5:2 C6:3 G5:3 E5:2 | C#5:8 E5:4 A5:4 |")
    m.add(melA, "grit")
    m.add("G5:8 Bb5:4 D6:4 | D6:6 C6:2 Bb5:4 A5:4 | A5:8 F5:4 D5:4 | E5:4 F5:4 A5:8 |"
          " G5:8 Bb5:4 Eb6:4 | E6:6 D6:2 C6:4 G5:4 | Eb6:4 Bb5:4 F6:4 C6:4 | C#6:8 A5:4 E5:4 |", "grit")
    m.add(melA, "grit")
    clank = [0, None, 1, 0, None, 2, 1, None]
    arp(h, prog(I), [0, None, None, None, None, None, 1, None], 2, "clank", 62, hold=False)
    arp(h, prog(A), clank, 2, "clank", 62)
    guide(h, prog(B), 8, "pad", 62)
    arp(h, prog(A), clank, 2, "clank", 64)
    riff = [("R", 3), ("R", 3), ("O", 2), ("R", 2), ("R", 2), ("7", 2), ("5", 2)]
    bassline(b, prog(I + " | " + A), riff, "bsaw", low=26)
    bassline(b, prog(B), [("R", 3), ("R", 3), ("O", 2), ("R", 3), ("R", 3), ("5", 2)], "bsaw", low=26)
    bassline(b, prog(A), riff, "bsaw", low=26)
    main, alt, fill = "k.x.s.xkk.x.s.xs", "kx..s.x.k.xks.x.", "k.s.s.k.sksksss."
    drums(d, ["k.x.x.xkk.x.x.x.", "k.x.x.xkk.s.sss."])
    drums(d, [main, alt, main, alt, main, alt, main, fill])
    drums(d, ["k..xs..xk.x.s..x"] * 3 + ["k..xs..xk.x.s.ss"] + ["k..xs..xk.x.s..x"] * 3 + ["k.s.s.s.ssssssss"])
    drums(d, [main, alt, main, alt, main, alt, main, fill])
    song("battle4", "Battle4", 120, [m, h, b, d], prog(I + " | " + A + " | " + B + " | " + A), loop=2 * BAR)


# ===========================================================================
# BATTLE 5 VOLCANO - C minor with a Phrygian bII (Db), fast. 150 bpm.
# Intro 2, A 8, B 8, C 8 (half-time breakdown), A 8; loops to A.
# ===========================================================================
def battle5():
    m, h, b, d = four()
    I = "Cm:16 | G:16"
    A = "Cm:16 | Db:16 | Cm:16 | G:16 | Cm:16 | Ab:16 | Fm:8 G:8 | Cm:16"
    B = "Ab:16 | Bb:16 | Cm:16 | Cm:16 | Ab:16 | Bb:16 | Db:16 | G:16"
    C = "Fm:16 | Fm:16 | Cm:16 | Cm:16 | Db:16 | Db:16 | G:16 | G:16"
    m.add("r:16 | G4:2 B4:2 D5:2 F5:2 G5:8 |", "horn")
    melA = ("C5:2 Eb5:2 G5:2 C6:4 Bb5:2 G5:2 Eb5:2 | F5:2 Ab5:2 Db6:4 C6:2 Ab5:2 F5:4 | G5:2 C6:2 Eb6:4 D6:2 C6:2 G5:4 |"
            " B5:4 D6:4 G5:8 | C6:2 Bb5:2 G5:2 C6:4 Eb6:2 D6:2 C6:2 | Eb6:4 C6:4 Ab5:8 |"
            " Ab5:2 G5:2 F5:4 B4:2 D5:2 G5:4 | C5:12 r:4 |")
    m.add(melA, "horn")
    m.add("Eb5:4 Ab5:4 C6:8 | D6:4 Bb5:4 F5:8 | G5:4 C6:4 Eb6:8 | D6:2 Eb6:2 D6:2 C6:2 G5:8 |"
          " Ab5:4 C6:4 Eb6:8 | F6:4 D6:4 Bb5:8 | Ab5:4 F5:4 Db6:8 | B5:4 D6:4 G6:4 F6:4 |", "horn")
    m.add("C6:16 | Ab5:8 F5:8 | G5:16 | Eb5:8 G5:8 | F5:16 | Ab5:8 Db6:8 | D6:16 | B5:8 D6:4 F6:4 |", "horn")
    m.add(melA, "horn")
    arp(h, prog(I), [0, 1, 2, 1], 2, "arp", 55)
    arp(h, prog(A), [0, 1, 2, 3, 2, 1, 2, 1], 2, "arp", 55)
    arp(h, prog(B), [0, None, 2, None, 1, None, 2, None], 2, "arp", 57)
    guide(h, prog(C), 8, "pad", 60)
    arp(h, prog(A), [2, None, 1, 0, 2, None, 3, 1], 2, "arp", 55, hold=True)
    pump = [("R", 2), ("O", 2)]
    bassline(b, prog(I + " | " + A), pump, "bassp", low=24)
    bassline(b, prog(B), [("R", 4), ("O", 2), ("R", 2)], "bassp", low=24)
    bassline(b, prog(C), [("R", 4), ("R", 4), ("5", 4), ("R", 4)], "bass", low=29)
    bassline(b, prog(A), pump, "bassp", low=24)
    main, alt, fill = "k...s.h.k.k.s.hs", "k...s.h.kk..s.ss", "k...s.h.k.s.TTTT"
    half = "k...h...s...h..h"
    drums(d, ["k.k.k.k.k.k.k.k.", "kkkkssssk.s.ssss"])
    drums(d, [main, main, main, alt, main, main, main, fill])
    drums(d, [main, alt, main, alt, main, alt, "k.k.s.h.k.k.s.s.", fill])
    drums(d, [half, half, half, "k...h...s...s.s.", half, half, half, "k.s.s.s.ssssssss"])
    drums(d, [main, main, main, alt, main, main, alt, fill])
    song("battle5", "Battle5", 150, [m, h, b, d], prog(I + " | " + A + " | " + B + " | " + C + " | " + A),
         loop=2 * BAR)


# ===========================================================================
# ENDING - F major: the Title's A theme a minor third up, then a new hymn.
# 112 bpm. A 8, B 8; loops to 0.
# ===========================================================================
def ending():
    m, h, b, d = four()
    A = "F:16 | Eb:8 Bb:8 | F:16 | C:16 | Dm:16 | Bb:16 | Gm:8 C:8 | F:16"
    B = "Bb:16 | C:16 | Am:16 | Dm:16 | Gm:16 | C:16 | Bb:8 C:8 | F:16"
    m.add(TITLE_A + TITLE_A_END, "brass", tr=3)
    m.add("F5:4 Bb5:4 D6:6 C6:2 | C6:4 G5:4 E5:6 F5:2 | E5:4 A5:4 C6:4 E6:4 | D6:8 A5:4 F5:4 |"
          " G5:4 Bb5:4 D6:4 G6:4 | E6:8 C6:4 G5:4 | F6:4 D6:4 E6:4 C6:4 | F6:8 C6:4 A5:4 |", "brass")
    arp(h, prog(A), [0, 1, 2, 3, 2, 1, 2, 1], 2, "arp", 60)
    guide(h, prog(B), 4, "pad", 65)
    bassline(b, prog(A), [("R", 4), ("O", 2), ("R", 2)], "bass", low=29)
    bassline(b, prog(B), [("R", 8), ("5", 4), ("O", 4)], "bass", low=29)
    main, fill = "k.h.s.h.k.hks.h.", "k.h.s.h.k.s.ssss"
    hymn = "k...h...s...h.h."
    drums(d, [main, main, main, main, main, main, main, fill])
    drums(d, [hymn, hymn, hymn, "k...h...s.s.s.s.", hymn, hymn, hymn, "k.s.s.s.ssssssss"])
    song("ending", "Ending", 112, [m, h, b, d], prog(A + " | " + B), loop=0)


# ===========================================================================
# Jingles (no loop).
# ===========================================================================
def jingles():
    # START: F major call to arms, 120 bpm, 32 steps (4.0 s)
    m, h, b, d = four()
    m.add("C5:3 C5:1 F5:4 C5:3 F5:1 A5:4 | Bb5:3 Bb5:1 D6:2 C6:2 F6:8", "brass")
    h.add("A4:3 A4:1 C5:4 A4:3 C5:1 F5:4 | D5:3 D5:1 F5:2 E5:2 A5:8", "pluck")
    b.add("F2:4 C3:4 F2:4 A2:4 | Bb2:4 C3:4 F2:8", "bass")
    drums(d, ["k...s.gsk...s.ss", "s.s.k.k.ssssk..."])
    song("start", "Start", 120, [m, h, b, d], prog("F:16 | Bb:4 C:4 F:8"))

    # TALLY: bright G major, 140 bpm, 32 steps (3.4 s)
    m, h, b, d = four()
    m.add("G5:2 B5:2 D6:2 B5:2 C6:2 E6:2 G6:4 | F#6:2 E6:2 D6:2 C6:2 B5:4 G5:4", "horn")
    h.add("B4:4 D5:4 E5:4 C5:4 | D5:4 C5:4 B4:8", "pluck")
    b.add("G2:4 D3:4 C3:4 G2:4 | D3:4 D2:4 G2:8", "bassp")
    drums(d, ["k.h.s.h.k.h.s.h.", "k.h.s.s.k......."])
    song("tally", "Tally", 140, [m, h, b, d], prog("G:8 C:8 | D7:8 G:8"))

    # GAMEOVER: the Title's call in D minor, slow and falling. 80 bpm,
    # 24 steps (4.5 s).
    m, h, b, d = four()
    m.add("D5:3 A4:1 D5:2 F5:2 F5:3 D5:1 E5:2 C#5:2 D5:8", "horn")
    h.add("A4:8 Bb4:4 A4:4 F4:8", "pad")
    b.add("D3:8 Bb2:4 A2:4 D2:8", "bass")
    drums(d, ["k.......T...T...k......."])
    song("gameover", "GameOver", 80, [m, h, b, d], prog("Dm:8 Bb:4 A:4 Dm:8"))


title()
battle1()
battle2()
battle3()
battle4()
battle5()
ending()
jingles()


# ---------------------------------------------------------------------------
# Sound effects (60 frames a second). freq is Hz x 16. They play on voice 3,
# with sustain 15 so each frame's volume is the level.
# ---------------------------------------------------------------------------
def hz(f):
    return min(65535, max(1, int(round(f * 16))))


def fr(f, vol=160, wave=PULSE, pulse=128, gate=True):
    # Noise takes 16 new values a cycle; its f is how many it takes a second.
    freq = round(hz(f) / 16) if wave & NOISE else hz(f)
    return {"freq": freq, "volume": max(0, min(255, int(vol))), "pulse": pulse, "wave": wave, "gate": gate}


def note_hz(name):
    return 440 * 2 ** ((n(name) - 57) / 12)


def fire():
    # a noise crack, then a short falling pulse chirp: 7 frames + release
    out = [fr(3000, 200, NOISE), fr(2200, 170, NOISE)]
    for i, f in enumerate([900, 700, 540, 420, 330]):
        out.append(fr(f, 170 - 28 * i, PULSE, 80))
    return out


def brick():
    # gritty low noise that jumps around: crunch
    out = []
    fs = [1400, 500, 1100, 380, 900, 300, 700, 260, 520, 220, 400]
    for i, f in enumerate(fs):
        out.append(fr(f, 220 * (1 - i / len(fs)) + 20, NOISE))
    return out


def steel():
    # a bright narrow-pulse ping that rings off two close partials, twice
    out = []
    for k, base in enumerate([2350, 1980]):
        for i in range(7 if k == 0 else 9):
            f = base * (1.0 if i % 2 == 0 else 1.37)
            out.append(fr(f, (190 if k == 0 else 140) * (0.78 ** i), PULSE, 20))
    return out


def boom():
    out = []
    for i in range(30):
        t = i / 30.0
        out.append(fr(max(150, 2600 * 0.88 ** i), 245 * (1 - t) ** 1.4 + 6, NOISE))
    return out


def bigboom():
    # a long blast: noise falling in pitch, with low triangle rumbles woven in
    out = []
    for i in range(78):
        t = i / 78.0
        vol = 255 * (1 - t) ** 1.2 + 4
        if i % 6 == 5 and i < 60:
            out.append(fr(55 + 20 * (i % 12 == 5), vol, TRI))
        else:
            out.append(fr(max(110, 3200 * 0.93 ** i), vol, NOISE))
    return out


def appear():
    # a rising shimmer: wide-to-narrow pulse sweeping up a whole-tone ladder
    out = []
    tones = ["D6", "E6", "F#6", "G#6", "A#6", "C7"]
    for i in range(30):
        p = tones[min(len(tones) - 1, i // 4)]
        swell = min(1.0, i / 6.0) * (1 - max(0, i - 22) / 10.0)
        out.append(fr(note_hz(p) * (1.0 if i % 2 == 0 else 1.5), 40 + 110 * swell, PULSE, 32 + (i * 13) % 96))
    return out


def pickup():
    out = []
    for p in ["G5", "D6", "G6", "B6"]:
        out += [fr(note_hz(p), 150, PULSE, 64)] * 3
    out += [fr(note_hz("D7"), 150 - 22 * i, PULSE, 64) for i in range(6)]
    return out


def life():
    # a happy major arpeggio up two octaves with a trill on top
    out = []
    for p in ["A5", "C#6", "E6", "A6", "C#7", "E7"]:
        out += [fr(note_hz(p), 155, PULSE, 96)] * 4
    for i in range(10):
        out.append(fr(note_hz("A7" if i % 2 == 0 else "E7"), 150 - 11 * i, PULSE, 96))
    return out


SFX = {
    "fire": fire(),
    "brick": brick(),
    "steel": steel(),
    "boom": boom(),
    "bigboom": bigboom(),
    "appear": appear(),
    "pickup": pickup(),
    "life": life(),
    "pause": [fr(note_hz("A5"), 140, PULSE, 64)] * 5 + [fr(note_hz("A5"), 0, PULSE, 64, False)] * 3
             + [fr(note_hz("E6"), 140, PULSE, 64)] * 8,
    "select": [fr(1175, 120, PULSE, 64)] * 3 + [fr(1568, 110, PULSE, 64)] * 3,
    "tick": [fr(2093, 130, PULSE, 48), fr(2093, 70, PULSE, 48)],
}
SFX_NAMES = {"bigboom": "BigBoom"}
SFX_INFO = {}
for name, frames in SFX.items():
    snd = {"format": "clementina-sound", "version": 2, "id": "sound:" + name,
           "name": SFX_NAMES.get(name, name.capitalize()),
           "attack": 0, "decay": 0, "sustain": 15, "release": 1, "pan": 0, "frames": frames}
    write("assets/sounds/%s.sound.json" % name, snd)
    # encodeSoundFile: per entry a count byte and (register, value) pairs;
    # the entry after the last frame releases the gate.
    size, prev = 0, None
    for f in frames:
        w = 0
        if prev is None or prev["freq"] != f["freq"]:
            w += 2
        if prev is None or prev["pulse"] != f["pulse"]:
            w += 1
        if prev is None:
            w += 3     # attack/decay, sustain/release, pan
        if prev is None or prev["wave"] != f["wave"]:
            w += 1
        if prev is None or prev["volume"] != f["volume"]:
            w += 1
        if prev is None or prev["gate"] != f["gate"]:
            w += 1
        size += 1 + 2 * w
        prev = f
    size += 3 if prev["gate"] else 1
    assert size < SOUND_MAX_BYTES, (name, size)
    SFX_INFO[name] = (size, len(frames) + 1)
assert len(SFX["fire"]) + 1 <= 9 and len(SFX["tick"]) + 1 <= 3


# ---------------------------------------------------------------------------
# src/gen/music.inc
# ---------------------------------------------------------------------------
def jingle_frames(ident):
    """The song plus the longest release tail it can leave, rounded up."""
    s = SONGS[ident]
    return int(math.ceil(s["seconds"] * 60 + s["release_ms"] * 60 / 1000.0 - 1e-9))


lines = ["; Generated by tools/gen_music.py. Do not edit.",
         "",
         "; Jingle lengths in 60 Hz frames: the song plus its release tail.",
         "JINGLE_START_FRAMES = %d" % jingle_frames("start"),
         "JINGLE_TALLY_FRAMES = %d" % jingle_frames("tally"),
         "JINGLE_GAMEOVER_FRAMES = %d" % jingle_frames("gameover"),
         "",
         "; Largest compiled song (all four voice tracks), bytes; each fits a %d-byte slot." % SLOT_BYTES,
         "SONG_MAX_BYTES = %d" % max(s["bytes"] for s in SONGS.values()),
         ""]
for ident, s in SONGS.items():
    lines.append("; %-8s %5d bytes (voices %s), %.1f s" % (s["name"], s["bytes"], "/".join(map(str, s["tracks"])),
                                                         s["seconds"]))
os.makedirs(os.path.join(ROOT, "src/gen"), exist_ok=True)
with open(os.path.join(ROOT, "src/gen/music.inc"), "w") as f:
    f.write("\n".join(lines) + "\n")

for ident, s in SONGS.items():
    print("%-9s %3d bpm %5d steps %5.1f s loop=%-4s (%s s) %5d bytes %s" % (
        ident, s["bpm"], s["steps"], s["seconds"], s["loop"],
        "%.1f" % s["loop_seconds"] if s["loop_seconds"] else "-", s["bytes"], s["tracks"]))
for name, (size, entries) in SFX_INFO.items():
    print("sfx %-8s %4d bytes %3d frames (%.3f s)" % (name, size, entries, entries / 60.0))
print("jingles: start %d, tally %d, gameover %d frames" % (
    jingle_frames("start"), jingle_frames("tally"), jingle_frames("gameover")))
for w in WARNINGS:
    print("warning:", w, file=sys.stderr)
for ident, s in SONGS.items():
    assert s["bytes"] <= SLOT_BYTES, "%s compiles to %d bytes, over the %d-byte slot" % (ident, s["bytes"], SLOT_BYTES)
